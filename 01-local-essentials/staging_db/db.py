# db.py
import logging

import psycopg2
from psycopg2 import sql

from config.config import PG_DB, PG_HOST, PG_PASSWORD, PG_PORT, PG_USER


def connect_postgres(dbname=None):
    dbname = dbname or PG_DB
    try:
        conn = psycopg2.connect(
            host=PG_HOST,
            dbname=dbname,
            user=PG_USER,
            password=PG_PASSWORD,
            port=PG_PORT
        )
        conn.autocommit = True
        logging.info(f"=== Connected to PostgreSQL database '{dbname}' ===")
        return conn
    except psycopg2.Error as e:
        logging.error("=== Error connecting to PostgreSQL: %s ===", e)
        return None


def ensure_database(dbname=None):
    """Create the target database if it does not exist. Returns True on success."""
    dbname = dbname or PG_DB
    conn = connect_postgres("postgres")
    if not conn:
        return False
    cur = conn.cursor()
    try:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (dbname,))
        if cur.fetchone():
            logging.info(f"=== Database '{dbname}' already exists. ===")
        else:
            cur.execute(sql.SQL("CREATE DATABASE {};").format(sql.Identifier(dbname)))
            logging.info(f"=== Database '{dbname}' created successfully. ===")
        return True
    except psycopg2.Error as e:
        logging.error(f"=== Error ensuring database '{dbname}': {e} ===")
        return False
    finally:
        cur.close()
        conn.close()


def ensure_staging_schema(conn):
    cur = conn.cursor()
    try:
        cur.execute("CREATE SCHEMA IF NOT EXISTS staging;")
        logging.info("=== Ensured 'staging' schema exists. ===")
    except Exception as e:
        logging.error("=== Error ensuring staging schema: %s ===", e)
        raise
    finally:
        cur.close()


def execute_create_table(conn, create_sql, table_name):
    """Create table from CREATE SQL. Does NOT truncate. Logs and re-raises errors."""
    cur = conn.cursor()
    try:
        cur.execute(create_sql)
        logging.info(f"=== Successfully created/ensured table {table_name}. ===")
    except Exception as e:
        logging.error(f"=== Error creating table {table_name}: {e} ===")
        raise
    finally:
        cur.close()


def execute_ddl(conn, ddl_sql, label):
    """Run a DDL statement (schema, table, procedure). Logs and re-raises errors."""
    cur = conn.cursor()
    try:
        cur.execute(ddl_sql)
        logging.info(f"=== Successfully created/ensured {label}. ===")
    except Exception as e:
        logging.error(f"=== Error creating {label}: {e} ===")
        raise
    finally:
        cur.close()


def truncate_table(conn, table_name):
    cur = conn.cursor()
    try:
        cur.execute(f"TRUNCATE TABLE {table_name};")
        logging.info(f"=== Table {table_name} truncated successfully. ===")
    except Exception as e:
        logging.error(f"=== Error truncating table {table_name}: {e} ===")
        raise
    finally:
        cur.close()
