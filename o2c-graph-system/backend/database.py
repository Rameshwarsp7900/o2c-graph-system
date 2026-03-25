"""
database.py  —  SQLite schema matching real SAP O2C data
Tables map 1:1 to SAP entities from the JSONL dataset.
Python 3.9+ compatible.
"""
import sqlite3
import os
from pathlib import Path

DB_PATH = os.getenv("DB_PATH", "../data/o2c.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = get_connection()
    conn.executescript("""
    -- ── Customers (business_partners) ───────────────────────────────────────
    CREATE TABLE IF NOT EXISTS customers (
        customer_id           TEXT PRIMARY KEY,
        full_name             TEXT,
        grouping              TEXT,
        industry              TEXT,
        is_blocked            INTEGER DEFAULT 0
    );

    -- ── Products ────────────────────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS products (
        product_id            TEXT PRIMARY KEY,
        product_type          TEXT,
        product_group         TEXT,
        base_unit             TEXT,
        gross_weight          REAL,
        net_weight            REAL,
        weight_unit           TEXT,
        division              TEXT,
        description           TEXT
    );

    -- ── Plants ──────────────────────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS plants (
        plant_id              TEXT PRIMARY KEY,
        plant_name            TEXT,
        sales_organization    TEXT,
        distribution_channel  TEXT,
        division              TEXT
    );

    -- ── Sales Order Headers ──────────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS sales_order_headers (
        sales_order           TEXT PRIMARY KEY,
        sales_order_type      TEXT,
        sales_organization    TEXT,
        distribution_channel  TEXT,
        sold_to_party         TEXT,
        creation_date         TEXT,
        total_net_amount      REAL,
        currency              TEXT,
        overall_delivery_status     TEXT,
        overall_billing_status      TEXT,
        requested_delivery_date     TEXT,
        customer_payment_terms      TEXT,
        pricing_date                TEXT,
        FOREIGN KEY (sold_to_party) REFERENCES customers(customer_id)
    );

    -- ── Sales Order Items ────────────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS sales_order_items (
        sales_order           TEXT,
        sales_order_item      TEXT,
        material              TEXT,
        requested_quantity    REAL,
        quantity_unit         TEXT,
        net_amount            REAL,
        currency              TEXT,
        material_group        TEXT,
        production_plant      TEXT,
        storage_location      TEXT,
        PRIMARY KEY (sales_order, sales_order_item),
        FOREIGN KEY (sales_order) REFERENCES sales_order_headers(sales_order)
    );

    -- ── Outbound Delivery Headers ────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS delivery_headers (
        delivery_document             TEXT PRIMARY KEY,
        shipping_point                TEXT,
        creation_date                 TEXT,
        overall_goods_movement_status TEXT,
        overall_picking_status        TEXT,
        actual_goods_movement_date    TEXT,
        header_billing_block_reason   TEXT
    );

    -- ── Outbound Delivery Items (links delivery → sales order) ───────────────
    CREATE TABLE IF NOT EXISTS delivery_items (
        delivery_document       TEXT,
        delivery_document_item  TEXT,
        reference_sd_document   TEXT,
        reference_sd_document_item TEXT,
        plant                   TEXT,
        actual_delivery_qty     REAL,
        delivery_qty_unit       TEXT,
        storage_location        TEXT,
        batch                   TEXT,
        PRIMARY KEY (delivery_document, delivery_document_item),
        FOREIGN KEY (delivery_document) REFERENCES delivery_headers(delivery_document)
    );

    -- ── Billing Document Headers ─────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS billing_document_headers (
        billing_document          TEXT PRIMARY KEY,
        billing_document_type     TEXT,
        billing_document_date     TEXT,
        creation_date             TEXT,
        sold_to_party             TEXT,
        total_net_amount          REAL,
        currency                  TEXT,
        company_code              TEXT,
        fiscal_year               TEXT,
        accounting_document       TEXT,
        is_cancelled              INTEGER DEFAULT 0,
        cancelled_billing_doc     TEXT,
        FOREIGN KEY (sold_to_party) REFERENCES customers(customer_id)
    );

    -- ── Billing Document Items (links billing → delivery) ─────────────────────
    CREATE TABLE IF NOT EXISTS billing_document_items (
        billing_document          TEXT,
        billing_document_item     TEXT,
        material                  TEXT,
        billing_quantity          REAL,
        quantity_unit             TEXT,
        net_amount                REAL,
        currency                  TEXT,
        reference_sd_document     TEXT,
        reference_sd_document_item TEXT,
        PRIMARY KEY (billing_document, billing_document_item),
        FOREIGN KEY (billing_document) REFERENCES billing_document_headers(billing_document)
    );

    -- ── Journal Entry Items (AR) ─────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS journal_entries (
        company_code              TEXT,
        fiscal_year               TEXT,
        accounting_document       TEXT,
        accounting_document_item  TEXT,
        gl_account                TEXT,
        reference_document        TEXT,
        customer                  TEXT,
        amount_tc                 REAL,
        currency_tc               TEXT,
        amount_cc                 REAL,
        currency_cc               TEXT,
        posting_date              TEXT,
        document_date             TEXT,
        accounting_document_type  TEXT,
        profit_center             TEXT,
        cost_center               TEXT,
        clearing_date             TEXT,
        financial_account_type    TEXT,
        PRIMARY KEY (accounting_document, accounting_document_item),
        FOREIGN KEY (customer) REFERENCES customers(customer_id)
    );

    -- ── Payments (AR) ────────────────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS payments (
        accounting_document       TEXT,
        accounting_document_item  TEXT,
        company_code              TEXT,
        fiscal_year               TEXT,
        customer                  TEXT,
        amount_tc                 REAL,
        currency_tc               TEXT,
        amount_cc                 REAL,
        currency_cc               TEXT,
        clearing_date             TEXT,
        invoice_reference         TEXT,
        sales_document            TEXT,
        posting_date              TEXT,
        document_date             TEXT,
        gl_account                TEXT,
        profit_center             TEXT,
        PRIMARY KEY (accounting_document, accounting_document_item),
        FOREIGN KEY (customer) REFERENCES customers(customer_id)
    );

    -- ── Business Partner Addresses ────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS business_partner_addresses (
        business_partner      TEXT,
        address_id            TEXT,
        city_name             TEXT,
        country               TEXT,
        region                TEXT,
        postal_code           TEXT,
        street_name           TEXT,
        address_timezone      TEXT,
        PRIMARY KEY (business_partner, address_id),
        FOREIGN KEY (business_partner) REFERENCES customers(customer_id)
    );

    -- ── Customer Company Assignments ─────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS customer_company_assignments (
        customer              TEXT,
        company_code          TEXT,
        reconciliation_account TEXT,
        payment_terms         TEXT,
        payment_blocking_reason TEXT,
        customer_account_group TEXT,
        is_deleted            INTEGER DEFAULT 0,
        PRIMARY KEY (customer, company_code),
        FOREIGN KEY (customer) REFERENCES customers(customer_id)
    );

    -- ── Customer Sales Area Assignments ──────────────────────────────────────
    CREATE TABLE IF NOT EXISTS customer_sales_area_assignments (
        customer              TEXT,
        sales_organization    TEXT,
        distribution_channel  TEXT,
        division              TEXT,
        currency              TEXT,
        customer_payment_terms TEXT,
        incoterms             TEXT,
        incoterms_location    TEXT,
        shipping_condition    TEXT,
        billing_is_blocked    TEXT,
        PRIMARY KEY (customer, sales_organization, distribution_channel, division),
        FOREIGN KEY (customer) REFERENCES customers(customer_id)
    );

    -- ── Product Plants ───────────────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS product_plants (
        product               TEXT,
        plant                 TEXT,
        profit_center         TEXT,
        mrp_type              TEXT,
        availability_check_type TEXT,
        country_of_origin     TEXT,
        PRIMARY KEY (product, plant),
        FOREIGN KEY (product) REFERENCES products(product_id),
        FOREIGN KEY (plant) REFERENCES plants(plant_id)
    );

    -- ── Product Storage Locations ────────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS product_storage_locations (
        product               TEXT,
        plant                 TEXT,
        storage_location      TEXT,
        PRIMARY KEY (product, plant, storage_location),
        FOREIGN KEY (product) REFERENCES products(product_id),
        FOREIGN KEY (plant) REFERENCES plants(plant_id)
    );

    -- ── Sales Order Schedule Lines ───────────────────────────────────────────
    CREATE TABLE IF NOT EXISTS sales_order_schedule_lines (
        sales_order           TEXT,
        sales_order_item      TEXT,
        schedule_line         TEXT,
        confirmed_delivery_date TEXT,
        order_quantity_unit   TEXT,
        confirmed_quantity    REAL,
        PRIMARY KEY (sales_order, sales_order_item, schedule_line),
        FOREIGN KEY (sales_order) REFERENCES sales_order_headers(sales_order)
    );

    -- ── Indexes for fast joins ───────────────────────────────────────────────
    CREATE INDEX IF NOT EXISTS idx_so_customer    ON sales_order_headers(sold_to_party);
    CREATE INDEX IF NOT EXISTS idx_soi_so         ON sales_order_items(sales_order);
    CREATE INDEX IF NOT EXISTS idx_di_ref         ON delivery_items(reference_sd_document);
    CREATE INDEX IF NOT EXISTS idx_di_del         ON delivery_items(delivery_document);
    CREATE INDEX IF NOT EXISTS idx_bdi_ref        ON billing_document_items(reference_sd_document);
    CREATE INDEX IF NOT EXISTS idx_bdh_customer   ON billing_document_headers(sold_to_party);
    CREATE INDEX IF NOT EXISTS idx_bdh_acc        ON billing_document_headers(accounting_document);
    CREATE INDEX IF NOT EXISTS idx_je_ref         ON journal_entries(reference_document);
    CREATE INDEX IF NOT EXISTS idx_je_acc         ON journal_entries(accounting_document);
    CREATE INDEX IF NOT EXISTS idx_pay_customer   ON payments(customer);
    CREATE INDEX IF NOT EXISTS idx_pay_inv        ON payments(invoice_reference);
    CREATE INDEX IF NOT EXISTS idx_bpa_bp         ON business_partner_addresses(business_partner);
    CREATE INDEX IF NOT EXISTS idx_cca_cust       ON customer_company_assignments(customer);
    CREATE INDEX IF NOT EXISTS idx_csaa_cust      ON customer_sales_area_assignments(customer);
    CREATE INDEX IF NOT EXISTS idx_pp_product     ON product_plants(product);
    CREATE INDEX IF NOT EXISTS idx_pp_plant       ON product_plants(plant);
    CREATE INDEX IF NOT EXISTS idx_psl_product    ON product_storage_locations(product);
    CREATE INDEX IF NOT EXISTS idx_sosl_so        ON sales_order_schedule_lines(sales_order);
    """)
    conn.commit()
    conn.close()
    print(f"[DB] Initialized at {DB_PATH}")


def get_schema_description() -> str:
    return """
DATABASE SCHEMA (SQLite) — Real SAP Order-to-Cash Data

TABLE: customers
  customer_id (PK), full_name, grouping, industry, is_blocked

TABLE: products
  product_id (PK), product_type, product_group, base_unit, gross_weight, net_weight, weight_unit, division, description

TABLE: plants
  plant_id (PK), plant_name, sales_organization, distribution_channel, division

TABLE: sales_order_headers  [SAP: VBAK]
  sales_order (PK), sales_order_type, sales_organization, distribution_channel, sold_to_party (FK→customers),
  creation_date, total_net_amount, currency, overall_delivery_status, overall_billing_status,
  requested_delivery_date, customer_payment_terms, pricing_date

TABLE: sales_order_items  [SAP: VBAP]
  sales_order (FK→sales_order_headers), sales_order_item, material (FK→products),
  requested_quantity, quantity_unit, net_amount, currency, material_group, production_plant, storage_location

TABLE: delivery_headers  [SAP: LIKP]
  delivery_document (PK), shipping_point, creation_date, overall_goods_movement_status,
  overall_picking_status, actual_goods_movement_date, header_billing_block_reason

TABLE: delivery_items  [SAP: LIPS]
  delivery_document (FK→delivery_headers), delivery_document_item,
  reference_sd_document (=sales_order via SO items), reference_sd_document_item,
  plant, actual_delivery_qty, delivery_qty_unit, storage_location, batch

TABLE: billing_document_headers  [SAP: VBRK]
  billing_document (PK), billing_document_type, billing_document_date, creation_date,
  sold_to_party (FK→customers), total_net_amount, currency, company_code, fiscal_year,
  accounting_document, is_cancelled, cancelled_billing_doc

TABLE: billing_document_items  [SAP: VBRP]
  billing_document (FK→billing_document_headers), billing_document_item, material,
  billing_quantity, quantity_unit, net_amount, currency,
  reference_sd_document (=delivery_document), reference_sd_document_item

TABLE: journal_entries  [SAP: BSID/BKPF]
  accounting_document (links to billing_document_headers.accounting_document),
  accounting_document_item, gl_account,
  reference_document (=billing_document), customer (FK→customers),
  amount_tc, currency_tc, posting_date, document_date, accounting_document_type,
  profit_center, cost_center, clearing_date, financial_account_type

TABLE: payments  [SAP: BSAD]
  accounting_document, accounting_document_item, customer (FK→customers),
  amount_tc, currency_tc, clearing_date, invoice_reference, sales_document,
  posting_date, gl_account, profit_center

TABLE: business_partner_addresses
  business_partner (FK→customers), address_id, city_name, country, region,
  postal_code, street_name, address_timezone

TABLE: customer_company_assignments
  customer (FK→customers), company_code, reconciliation_account, payment_terms,
  payment_blocking_reason, customer_account_group, is_deleted

TABLE: customer_sales_area_assignments
  customer (FK→customers), sales_organization, distribution_channel, division,
  currency, customer_payment_terms, incoterms, incoterms_location, shipping_condition,
  billing_is_blocked

TABLE: product_plants
  product (FK→products), plant (FK→plants), profit_center, mrp_type,
  availability_check_type, country_of_origin

TABLE: product_storage_locations
  product (FK→products), plant (FK→plants), storage_location

TABLE: sales_order_schedule_lines
  sales_order (FK→sales_order_headers), sales_order_item, schedule_line,
  confirmed_delivery_date, order_quantity_unit, confirmed_quantity

KEY RELATIONSHIPS (O2C Flow):
  Customer → SalesOrder (sold_to_party)
  SalesOrder → SalesOrderItem (sales_order)
  SalesOrderItem → DeliveryItem (reference_sd_document ≈ sales_order, reference_sd_document_item)
  DeliveryItem → DeliveryHeader (delivery_document)
  DeliveryHeader → BillingDocumentItem (reference_sd_document = delivery_document)
  BillingDocumentItem → BillingDocumentHeader (billing_document)
  BillingDocumentHeader → JournalEntry (accounting_document = accounting_document OR billing_document = reference_document)
  Customer → Payment (customer)
  Customer → BusinessPartnerAddress (business_partner)
  Customer → CustomerCompanyAssignment (customer)
  Customer → CustomerSalesAreaAssignment (customer)
  Product → ProductPlant (product)
  Product → ProductStorageLocation (product)
  SalesOrderItem → ScheduleLine (sales_order, sales_order_item)

IMPORTANT JOIN PATTERNS:
  -- Sales Order to Delivery:
  FROM sales_order_items soi
  JOIN delivery_items di ON di.reference_sd_document = soi.sales_order

  -- Delivery to Billing:
  FROM delivery_headers dh
  JOIN billing_document_items bdi ON bdi.reference_sd_document = dh.delivery_document

  -- Billing to Journal Entry:
  FROM billing_document_headers bdh
  JOIN journal_entries je ON je.accounting_document = bdh.accounting_document

  -- Customer with address:
  FROM customers c
  JOIN business_partner_addresses bpa ON bpa.business_partner = c.customer_id

  -- Product with plant info:
  FROM products p
  JOIN product_plants pp ON pp.product = p.product_id
  JOIN plants pl ON pl.plant_id = pp.plant

  -- Sales Order with schedule lines (confirmed dates):
  FROM sales_order_items soi
  JOIN sales_order_schedule_lines sosl ON sosl.sales_order = soi.sales_order AND sosl.sales_order_item = soi.sales_order_item

  -- Full flow trace:
  SELECT soh.sales_order, dh.delivery_document, bdh.billing_document, je.accounting_document
  FROM sales_order_headers soh
  JOIN delivery_items di ON di.reference_sd_document = soh.sales_order
  JOIN delivery_headers dh ON dh.delivery_document = di.delivery_document
  JOIN billing_document_items bdi ON bdi.reference_sd_document = dh.delivery_document
  JOIN billing_document_headers bdh ON bdh.billing_document = bdi.billing_document
  JOIN journal_entries je ON je.accounting_document = bdh.accounting_document
  WHERE soh.sales_order = '<id>'
"""
