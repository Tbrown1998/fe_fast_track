# main.py
from config.logging_config import configure_logging
from staging_db.db import truncate_table
from staging_db.db import connect_postgres, ensure_database, ensure_staging_schema, execute_create_table, execute_ddl
from staging_sql_ddl.sql_defs import (
    create_products_sql,
    create_users_sql,
    create_carts_sql,
    create_categories_sql
)
from dw_sql_scripts.dw_sql_defs import create_dw_schema_sql, DW_TABLES, DW_PROCEDURES, PROCEDURE_RUN_ORDER

from staging_etl.extract import fetch_api_data
from staging_etl.transform import normalize_data, flatten_carts_df
from staging_etl.load import (
    load_products_to_staging,
    load_users_to_staging,
    load_carts_to_staging,
    load_categories_to_staging
)
import logging
import sys
from staging_db.run_procedures import run_procedure_sequence

def main():
    configure_logging()
    logging.info("=== Starting ETL pipeline for staging_ecommerce... ===")

    try:
        products, users, carts, categories = fetch_api_data()
        df_products, df_users, df_carts, df_categories = normalize_data(products, users, carts, categories)
        flattened_carts = flatten_carts_df(df_carts)
    except Exception:
        logging.exception("=== Extract/transform failed. Terminating ETL process. ===")
        return 1

    if not ensure_database():
        logging.critical("=== Could not create or verify database. Terminating ETL process. ===")
        return 1

    conn = connect_postgres()
    if not conn:
        logging.critical("=== Database connection failed. Terminating ETL process. ===")
        return 1

    try:
        ensure_staging_schema(conn)

        execute_create_table(conn, create_products_sql(), "staging.stg_products")
        execute_create_table(conn, create_users_sql(), "staging.stg_users")
        execute_create_table(conn, create_carts_sql(), "staging.stg_carts")
        execute_create_table(conn, create_categories_sql(), "staging.stg_categories")

        execute_ddl(conn, create_dw_schema_sql(), "schema dw")
        for table_name, table_sql in DW_TABLES:
            execute_ddl(conn, table_sql(), f"table {table_name}")
        for proc_name, proc_sql in DW_PROCEDURES:
            execute_ddl(conn, proc_sql(), f"procedure {proc_name}")

        truncate_table(conn, "staging.stg_products")
        truncate_table(conn, "staging.stg_users")
        truncate_table(conn, "staging.stg_carts")
        truncate_table(conn, "staging.stg_categories")

        with conn.cursor() as cur:
            load_products_to_staging(cur, conn, df_products)
            load_users_to_staging(cur, conn, df_users)
            load_carts_to_staging(cur, conn, flattened_carts)
            load_categories_to_staging(cur, conn, df_categories)

        logging.info("=== Executing stored procedures ===")
        run_procedure_sequence(conn, PROCEDURE_RUN_ORDER)
        logging.info("=== Stored Procedures Run Completed Successfully! ===")

        logging.info("=== Full Pipeline Completed Successfully! ===")
        return 0

    except Exception:
        logging.exception("=== Pipeline failed. Remaining steps skipped. ===")
        return 1

    finally:
        conn.close()
        logging.info("=== Connection closed. ===")


if __name__ == "__main__":
    sys.exit(main())
