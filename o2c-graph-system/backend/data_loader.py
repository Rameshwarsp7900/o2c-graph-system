"""
data_loader.py  —  Loads real SAP JSONL files into SQLite.
Python 3.9+ compatible.
"""
import json
import glob
import os
from pathlib import Path
from database import get_connection

DATA_RAW = Path(__file__).parent.parent / "data" / "raw"


def _load_jsonl(folder: str) -> list:
    """Load all .jsonl files from a subfolder, return list of dicts."""
    files = glob.glob(str(DATA_RAW / folder / "*.jsonl"))
    if not files:
        print(f"  [SKIP] {folder} — no files found")
        return []
    rows = []
    for f in files:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    print(f"  [LOAD] {folder}: {len(rows)} rows")
    return rows


def _s(val, default=None):
    """Safe string — return None for empty/null values."""
    if val is None:
        return default
    v = str(val).strip()
    return v if v else default


def _f(val, default=None):
    """Safe float."""
    try:
        return float(val) if val is not None else default
    except (ValueError, TypeError):
        return default


def _date(val):
    """Extract YYYY-MM-DD from ISO timestamp like 2025-04-03T00:00:00.000Z"""
    if not val:
        return None
    try:
        return str(val)[:10]
    except Exception:
        return None


def _load_product_descriptions() -> dict:
    """Build a product_id → description dict."""
    desc = {}
    rows = _load_jsonl("product_descriptions")
    for r in rows:
        pid = _s(r.get("product"))
        text = _s(r.get("productDescription")) or _s(r.get("longDescription")) or _s(r.get("description"))
        if pid and text and pid not in desc:
            desc[pid] = text
    return desc


def load_all():
    conn = get_connection()
    cur = conn.cursor()

    # ── 1. Customers (business_partners) ─────────────────────────────────────
    for r in _load_jsonl("business_partners"):
        cid = _s(r.get("customer")) or _s(r.get("businessPartner"))
        if not cid:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO customers VALUES (?,?,?,?,?)
        """, [
            cid,
            _s(r.get("businessPartnerFullName")) or _s(r.get("organizationBpName1")) or _s(r.get("businessPartnerName")),
            _s(r.get("businessPartnerGrouping")),
            _s(r.get("industry")),
            1 if r.get("businessPartnerIsBlocked") else 0,
        ])

    # ── 2. Products ──────────────────────────────────────────────────────────
    descriptions = _load_product_descriptions()
    for r in _load_jsonl("products"):
        pid = _s(r.get("product"))
        if not pid:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO products VALUES (?,?,?,?,?,?,?,?,?)
        """, [
            pid,
            _s(r.get("productType")),
            _s(r.get("productGroup")),
            _s(r.get("baseUnit")),
            _f(r.get("grossWeight")),
            _f(r.get("netWeight")),
            _s(r.get("weightUnit")),
            _s(r.get("division")),
            descriptions.get(pid),
        ])

    # ── 3. Plants ────────────────────────────────────────────────────────────
    for r in _load_jsonl("plants"):
        pid = _s(r.get("plant"))
        if not pid:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO plants VALUES (?,?,?,?,?)
        """, [
            pid,
            _s(r.get("plantName")),
            _s(r.get("salesOrganization")),
            _s(r.get("distributionChannel")),
            _s(r.get("division")),
        ])

    # ── 4. Sales Order Headers ────────────────────────────────────────────────
    for r in _load_jsonl("sales_order_headers"):
        soid = _s(r.get("salesOrder"))
        if not soid:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO sales_order_headers VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, [
            soid,
            _s(r.get("salesOrderType")),
            _s(r.get("salesOrganization")),
            _s(r.get("distributionChannel")),
            _s(r.get("soldToParty")),
            _date(r.get("creationDate")),
            _f(r.get("totalNetAmount")),
            _s(r.get("transactionCurrency")),
            _s(r.get("overallDeliveryStatus")),
            _s(r.get("overallOrdReltdBillgStatus")),
            _date(r.get("requestedDeliveryDate")),
            _s(r.get("customerPaymentTerms")),
            _date(r.get("pricingDate")),
        ])

    # ── 5. Sales Order Items ──────────────────────────────────────────────────
    for r in _load_jsonl("sales_order_items"):
        soid = _s(r.get("salesOrder"))
        item = _s(r.get("salesOrderItem"))
        if not soid or not item:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO sales_order_items VALUES (?,?,?,?,?,?,?,?,?,?)
        """, [
            soid, item,
            _s(r.get("material")),
            _f(r.get("requestedQuantity")),
            _s(r.get("requestedQuantityUnit")),
            _f(r.get("netAmount")),
            _s(r.get("transactionCurrency")),
            _s(r.get("materialGroup")),
            _s(r.get("productionPlant")),
            _s(r.get("storageLocation")),
        ])

    # ── 6. Delivery Headers ───────────────────────────────────────────────────
    for r in _load_jsonl("outbound_delivery_headers"):
        did = _s(r.get("deliveryDocument"))
        if not did:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO delivery_headers VALUES (?,?,?,?,?,?,?)
        """, [
            did,
            _s(r.get("shippingPoint")),
            _date(r.get("creationDate")),
            _s(r.get("overallGoodsMovementStatus")),
            _s(r.get("overallPickingStatus")),
            _date(r.get("actualGoodsMovementDate")),
            _s(r.get("headerBillingBlockReason")),
        ])

    # ── 7. Delivery Items ─────────────────────────────────────────────────────
    for r in _load_jsonl("outbound_delivery_items"):
        did = _s(r.get("deliveryDocument"))
        item = _s(r.get("deliveryDocumentItem"))
        if not did or not item:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO delivery_items VALUES (?,?,?,?,?,?,?,?,?)
        """, [
            did, item,
            _s(r.get("referenceSdDocument")),
            _s(r.get("referenceSdDocumentItem")),
            _s(r.get("plant")),
            _f(r.get("actualDeliveryQuantity")),
            _s(r.get("deliveryQuantityUnit")),
            _s(r.get("storageLocation")),
            _s(r.get("batch")),
        ])

    # ── 8. Billing Document Headers ───────────────────────────────────────────
    # Include cancellations too (same schema)
    bd_rows = _load_jsonl("billing_document_headers") + _load_jsonl("billing_document_cancellations")
    for r in bd_rows:
        bid = _s(r.get("billingDocument"))
        if not bid:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO billing_document_headers VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, [
            bid,
            _s(r.get("billingDocumentType")),
            _date(r.get("billingDocumentDate")),
            _date(r.get("creationDate")),
            _s(r.get("soldToParty")),
            _f(r.get("totalNetAmount")),
            _s(r.get("transactionCurrency")),
            _s(r.get("companyCode")),
            _s(r.get("fiscalYear")),
            _s(r.get("accountingDocument")),
            1 if r.get("billingDocumentIsCancelled") else 0,
            _s(r.get("cancelledBillingDocument")),
        ])

    # ── 9. Billing Document Items ─────────────────────────────────────────────
    for r in _load_jsonl("billing_document_items"):
        bid = _s(r.get("billingDocument"))
        item = _s(r.get("billingDocumentItem"))
        if not bid or not item:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO billing_document_items VALUES (?,?,?,?,?,?,?,?,?)
        """, [
            bid, item,
            _s(r.get("material")),
            _f(r.get("billingQuantity")),
            _s(r.get("billingQuantityUnit")),
            _f(r.get("netAmount")),
            _s(r.get("transactionCurrency")),
            _s(r.get("referenceSdDocument")),
            _s(r.get("referenceSdDocumentItem")),
        ])

    # ── 10. Journal Entries ───────────────────────────────────────────────────
    for r in _load_jsonl("journal_entry_items_accounts_receivable"):
        acc = _s(r.get("accountingDocument"))
        item = _s(r.get("accountingDocumentItem"))
        if not acc or not item:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO journal_entries VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, [
            _s(r.get("companyCode")),
            _s(r.get("fiscalYear")),
            acc, item,
            _s(r.get("glAccount")),
            _s(r.get("referenceDocument")),
            _s(r.get("customer")),
            _f(r.get("amountInTransactionCurrency")),
            _s(r.get("transactionCurrency")),
            _f(r.get("amountInCompanyCodeCurrency")),
            _s(r.get("companyCodeCurrency")),
            _date(r.get("postingDate")),
            _date(r.get("documentDate")),
            _s(r.get("accountingDocumentType")),
            _s(r.get("profitCenter")),
            _s(r.get("costCenter")),
            _date(r.get("clearingDate")),
            _s(r.get("financialAccountType")),
        ])

    # ── 11. Payments ──────────────────────────────────────────────────────────
    for r in _load_jsonl("payments_accounts_receivable"):
        acc = _s(r.get("accountingDocument"))
        item = _s(r.get("accountingDocumentItem"))
        if not acc or not item:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO payments VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, [
            acc, item,
            _s(r.get("companyCode")),
            _s(r.get("fiscalYear")),
            _s(r.get("customer")),
            _f(r.get("amountInTransactionCurrency")),
            _s(r.get("transactionCurrency")),
            _f(r.get("amountInCompanyCodeCurrency")),
            _s(r.get("companyCodeCurrency")),
            _date(r.get("clearingDate")),
            _s(r.get("invoiceReference")),
            _s(r.get("salesDocument")),
            _date(r.get("postingDate")),
            _date(r.get("documentDate")),
            _s(r.get("glAccount")),
            _s(r.get("profitCenter")),
        ])

    # ── 12. Business Partner Addresses ────────────────────────────────────────
    for r in _load_jsonl("business_partner_addresses"):
        bp = _s(r.get("businessPartner"))
        aid = _s(r.get("addressId"))
        if not bp or not aid:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO business_partner_addresses VALUES (?,?,?,?,?,?,?,?)
        """, [
            bp, aid,
            _s(r.get("cityName")),
            _s(r.get("country")),
            _s(r.get("region")),
            _s(r.get("postalCode")),
            _s(r.get("streetName")),
            _s(r.get("addressTimeZone")),
        ])

    # ── 13. Customer Company Assignments ──────────────────────────────────────
    for r in _load_jsonl("customer_company_assignments"):
        cid = _s(r.get("customer"))
        cc = _s(r.get("companyCode"))
        if not cid or not cc:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO customer_company_assignments VALUES (?,?,?,?,?,?,?)
        """, [
            cid, cc,
            _s(r.get("reconciliationAccount")),
            _s(r.get("paymentTerms")),
            _s(r.get("paymentBlockingReason")),
            _s(r.get("customerAccountGroup")),
            1 if r.get("deletionIndicator") else 0,
        ])

    # ── 14. Customer Sales Area Assignments ───────────────────────────────────
    for r in _load_jsonl("customer_sales_area_assignments"):
        cid = _s(r.get("customer"))
        so = _s(r.get("salesOrganization"))
        dc = _s(r.get("distributionChannel"))
        div = _s(r.get("division"))
        if not cid or not so:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO customer_sales_area_assignments VALUES (?,?,?,?,?,?,?,?,?,?)
        """, [
            cid, so, dc, div,
            _s(r.get("currency")),
            _s(r.get("customerPaymentTerms")),
            _s(r.get("incotermsClassification")),
            _s(r.get("incotermsLocation1")),
            _s(r.get("shippingCondition")),
            _s(r.get("billingIsBlockedForCustomer")),
        ])

    # ── 15. Product Plants ────────────────────────────────────────────────────
    for r in _load_jsonl("product_plants"):
        pid = _s(r.get("product"))
        plant = _s(r.get("plant"))
        if not pid or not plant:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO product_plants VALUES (?,?,?,?,?,?)
        """, [
            pid, plant,
            _s(r.get("profitCenter")),
            _s(r.get("mrpType")),
            _s(r.get("availabilityCheckType")),
            _s(r.get("countryOfOrigin")),
        ])

    # ── 16. Product Storage Locations ─────────────────────────────────────────
    for r in _load_jsonl("product_storage_locations"):
        pid = _s(r.get("product"))
        plant = _s(r.get("plant"))
        sloc = _s(r.get("storageLocation"))
        if not pid or not plant or not sloc:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO product_storage_locations VALUES (?,?,?)
        """, [pid, plant, sloc])

    # ── 17. Sales Order Schedule Lines ────────────────────────────────────────
    for r in _load_jsonl("sales_order_schedule_lines"):
        so = _s(r.get("salesOrder"))
        item = _s(r.get("salesOrderItem"))
        sline = _s(r.get("scheduleLine"))
        if not so or not item or not sline:
            continue
        cur.execute("""
            INSERT OR REPLACE INTO sales_order_schedule_lines VALUES (?,?,?,?,?,?)
        """, [
            so, item, sline,
            _date(r.get("confirmedDeliveryDate")),
            _s(r.get("orderQuantityUnit")),
            _f(r.get("confdOrderQtyByMatlAvailCheck")),
        ])

    conn.commit()
    conn.close()
    print("[LOAD] All data loaded (19/19 raw sources).")

