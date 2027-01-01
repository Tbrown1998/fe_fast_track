# dw_sql_defs.py

def create_dw_schema_sql():
    return "CREATE SCHEMA IF NOT EXISTS dw;"


def create_dim_date_sql():
    return """
    CREATE TABLE IF NOT EXISTS dw.dim_date (
        date_id DATE PRIMARY KEY,
        day SMALLINT,
        month SMALLINT,
        year SMALLINT,
        quarter SMALLINT,
        is_weekend BOOLEAN
    );
    """


def create_dim_category_sql():
    return """
    CREATE TABLE IF NOT EXISTS dw.dim_category (
        category_sk BIGSERIAL PRIMARY KEY,
        category_name TEXT UNIQUE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """


def create_dim_customer_sql():
    return """
    CREATE TABLE IF NOT EXISTS dw.dim_customer (
        customer_sk BIGSERIAL PRIMARY KEY,
        customer_id TEXT,
        full_name TEXT,
        username TEXT,
        password TEXT,
        email TEXT,
        phone TEXT,
        full_address TEXT,
        geolocation TEXT,
        start_date TIMESTAMP,
        end_date TIMESTAMP,
        is_current BOOLEAN DEFAULT TRUE,
        data_hash TEXT,
        UNIQUE (customer_id, start_date)
    );
    """


def create_dim_product_sql():
    return """
    CREATE TABLE IF NOT EXISTS dw.dim_product (
        product_sk BIGSERIAL PRIMARY KEY,
        product_id TEXT UNIQUE,
        title TEXT,
        price NUMERIC,
        description TEXT,
        image_url TEXT,
        rating_rate DOUBLE PRECISION,
        rating_count NUMERIC,
        data_hash TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        category_sk BIGINT REFERENCES dw.dim_category (category_sk)
    );
    """


def create_fact_cart_sql():
    return """
    CREATE TABLE IF NOT EXISTS dw.fact_cart (
        cart_sk BIGSERIAL PRIMARY KEY,
        cart_id TEXT UNIQUE,
        customer_sk BIGINT REFERENCES dw.dim_customer (customer_sk),
        cart_date DATE,
        total_items INTEGER,
        total_value NUMERIC
    );
    """


def create_fact_cart_item_sql():
    return """
    CREATE TABLE IF NOT EXISTS dw.fact_cart_item (
        cart_item_sk BIGSERIAL PRIMARY KEY,
        cart_sk BIGINT REFERENCES dw.fact_cart (cart_sk),
        product_sk BIGINT REFERENCES dw.dim_product (product_sk),
        quantity INTEGER,
        price NUMERIC,
        total NUMERIC,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """


def proc_load_dim_date_sql():
    # SCD Type 0: insert missing dates only, never update
    return """
    CREATE OR REPLACE PROCEDURE dw.usp_load_dim_date(
        IN start_date DATE DEFAULT (CURRENT_DATE - INTERVAL '5 years'),
        IN end_date DATE DEFAULT (CURRENT_DATE + INTERVAL '5 years'))
    LANGUAGE plpgsql
    AS $$
    BEGIN
        INSERT INTO dw.dim_date (date_id, day, month, year, quarter, is_weekend)
        SELECT
            d::date,
            EXTRACT(DAY FROM d),
            EXTRACT(MONTH FROM d),
            EXTRACT(YEAR FROM d),
            EXTRACT(QUARTER FROM d),
            EXTRACT(ISODOW FROM d) IN (6, 7)
        FROM generate_series(start_date::timestamp, end_date::timestamp, INTERVAL '1 day') AS d
        ON CONFLICT (date_id) DO NOTHING;
    END;
    $$;
    """


def proc_upsert_dim_category_sql():
    # SCD Type 1: insert new categories from staging products
    return """
    CREATE OR REPLACE PROCEDURE dw.usp_upsert_dim_category()
    LANGUAGE plpgsql
    AS $$
    BEGIN
        INSERT INTO dw.dim_category (category_name)
        SELECT DISTINCT trim(s.category)
        FROM staging.stg_products s
        WHERE s.category IS NOT NULL
        ON CONFLICT (category_name) DO NOTHING;
    END;
    $$;
    """


def proc_upsert_dim_product_sql():
    # SCD Type 1: overwrite products whose hash changed
    return """
    CREATE OR REPLACE PROCEDURE dw.usp_upsert_dim_product()
    LANGUAGE plpgsql
    AS $$
    BEGIN
        INSERT INTO dw.dim_product (
            product_id, title, price, description, category_sk, image_url,
            rating_rate, rating_count, data_hash
        )
        SELECT
            s.id,
            s.title,
            s.price,
            s.description,
            c.category_sk,
            s.image,
            s.rating_rate,
            s.rating_count,
            md5(concat_ws('|', s.title, s.category, s.price, s.description, s.image))
        FROM staging.stg_products s
        JOIN dw.dim_category c ON c.category_name = trim(s.category)
        ON CONFLICT (product_id) DO UPDATE SET
            title = EXCLUDED.title,
            price = EXCLUDED.price,
            description = EXCLUDED.description,
            category_sk = EXCLUDED.category_sk,
            image_url = EXCLUDED.image_url,
            rating_rate = EXCLUDED.rating_rate,
            rating_count = EXCLUDED.rating_count,
            data_hash = EXCLUDED.data_hash,
            updated_at = CURRENT_TIMESTAMP
        WHERE dw.dim_product.data_hash IS DISTINCT FROM EXCLUDED.data_hash;
    END;
    $$;
    """


def proc_scd2_customer_sql():
    # SCD Type 2: expire changed customers and insert a new current version
    return """
    CREATE OR REPLACE PROCEDURE dw.usp_scd2_customer()
    LANGUAGE plpgsql
    AS $$
    BEGIN
        CREATE TEMP TABLE tmp_customer ON COMMIT DROP AS
        SELECT
            s.id::text AS customer_id,
            concat_ws(' ', s.name_first, s.name_last) AS full_name,
            s.username,
            s.password,
            s.email,
            s.phone,
            concat_ws(', ', s.address_number, s.address_street, s.address_city, s.address_zipcode) AS full_address,
            concat_ws(', ', s.address_geolocation_lat, s.address_geolocation_long) AS geolocation,
            md5(concat_ws('|', s.name_first, s.name_last, s.username, s.password, s.email, s.phone,
                s.address_number, s.address_street, s.address_city, s.address_zipcode,
                s.address_geolocation_lat, s.address_geolocation_long)) AS data_hash
        FROM staging.stg_users s;

        UPDATE dw.dim_customer d
        SET end_date = CURRENT_TIMESTAMP, is_current = FALSE
        FROM tmp_customer t
        WHERE d.customer_id = t.customer_id
          AND d.is_current
          AND d.data_hash IS DISTINCT FROM t.data_hash;

        INSERT INTO dw.dim_customer (
            customer_id, full_name, username, password, email, phone,
            full_address, geolocation, start_date, is_current, data_hash
        )
        SELECT
            t.customer_id, t.full_name, t.username, t.password, t.email, t.phone,
            t.full_address, t.geolocation, CURRENT_TIMESTAMP, TRUE, t.data_hash
        FROM tmp_customer t
        WHERE NOT EXISTS (
            SELECT 1 FROM dw.dim_customer d
            WHERE d.customer_id = t.customer_id AND d.is_current
        );

        DROP TABLE tmp_customer;
    END;
    $$;
    """


def proc_load_fact_cart_sql():
    # one row per cart, skips carts already loaded
    return """
    CREATE OR REPLACE PROCEDURE dw.usp_load_fact_cart()
    LANGUAGE plpgsql
    AS $$
    BEGIN
        INSERT INTO dw.fact_cart (cart_id, customer_sk, cart_date, total_items, total_value)
        SELECT
            c.cart_id::text,
            dc.customer_sk,
            c.date::date,
            SUM(c.quantity),
            SUM(c.quantity * p.price)
        FROM staging.stg_carts c
        JOIN dw.dim_product p ON p.product_id = c.product_id::text
        LEFT JOIN dw.dim_customer dc ON dc.customer_id = c.user_id::text AND dc.is_current
        GROUP BY c.cart_id, dc.customer_sk, c.date
        ON CONFLICT (cart_id) DO NOTHING;
    END;
    $$;
    """


def proc_load_fact_cart_item_sql():
    # one row per product in a cart, skips lines already loaded
    return """
    CREATE OR REPLACE PROCEDURE dw.usp_load_fact_cart_item()
    LANGUAGE plpgsql
    AS $$
    BEGIN
        INSERT INTO dw.fact_cart_item (cart_sk, product_sk, quantity, price, total)
        SELECT
            fc.cart_sk,
            p.product_sk,
            c.quantity,
            p.price,
            c.quantity * p.price
        FROM staging.stg_carts c
        JOIN dw.fact_cart fc ON fc.cart_id = c.cart_id::text
        JOIN dw.dim_product p ON p.product_id = c.product_id::text
        WHERE NOT EXISTS (
            SELECT 1 FROM dw.fact_cart_item fi
            WHERE fi.cart_sk = fc.cart_sk AND fi.product_sk = p.product_sk
        );
    END;
    $$;
    """


# tables in dependency order
DW_TABLES = [
    ("dw.dim_date", create_dim_date_sql),
    ("dw.dim_category", create_dim_category_sql),
    ("dw.dim_customer", create_dim_customer_sql),
    ("dw.dim_product", create_dim_product_sql),
    ("dw.fact_cart", create_fact_cart_sql),
    ("dw.fact_cart_item", create_fact_cart_item_sql),
]

DW_PROCEDURES = [
    ("dw.usp_load_dim_date", proc_load_dim_date_sql),
    ("dw.usp_upsert_dim_category", proc_upsert_dim_category_sql),
    ("dw.usp_upsert_dim_product", proc_upsert_dim_product_sql),
    ("dw.usp_scd2_customer", proc_scd2_customer_sql),
    ("dw.usp_load_fact_cart", proc_load_fact_cart_sql),
    ("dw.usp_load_fact_cart_item", proc_load_fact_cart_item_sql),
]

# run order: dimensions before facts
PROCEDURE_RUN_ORDER = [
    "dw.usp_load_dim_date",
    "dw.usp_upsert_dim_category",
    "dw.usp_scd2_customer",
    "dw.usp_upsert_dim_product",
    "dw.usp_load_fact_cart",
    "dw.usp_load_fact_cart_item",
]
