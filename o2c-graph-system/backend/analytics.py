import sqlite3
from typing import Dict, Any, List
from database import get_connection

class FlowHealthAnalyzer:
    def __init__(self):
        self.conn = get_connection()

    def __del__(self):
        if hasattr(self, 'conn') and self.conn:
            self.conn.close()

    def get_health_stats(self) -> Dict[str, Any]:
        cursor = self.conn.cursor()

        # 1. Total Sales Orders
        cursor.execute("SELECT COUNT(*) as count FROM sales_order_headers")
        total_so = cursor.fetchone()["count"]

        # 2. Delivered but NOT Billed (Broken Flow 1)
        # Using overall_status, assuming 'C' is complete, 'A'/'B' partial
        # But let's check actual data. The dataset might have 'Completed' or 'C'.
        # For safety, let's look for SOs that have a delivery but no billing document.
        cursor.execute("""
            SELECT DISTINCT soh.sales_order
            FROM sales_order_headers soh
            JOIN delivery_items di ON di.reference_sd_document = soh.sales_order
            LEFT JOIN billing_document_items bdi ON bdi.reference_sd_document = di.delivery_document
            WHERE bdi.billing_document IS NULL
        """)
        delivered_not_billed_rows = cursor.fetchall()
        delivered_not_billed_ids = [f"SO:{r['sales_order']}" for r in delivered_not_billed_rows]

        # 3. Billed but no Delivery?! (Should be rare, but maybe service orders)
        cursor.execute("""
            SELECT DISTINCT soh.sales_order
            FROM sales_order_headers soh
            JOIN billing_document_items bdi 
                 -- It might link directly to SO for services, but mostly to delivery. 
                 -- If it links to delivery, and delivery is missing? In SAP, delivery is reference_sd_document.
                 -- If reference is SO but no delivery exists...
            ON (bdi.reference_sd_document = soh.sales_order)
            LEFT JOIN delivery_items di ON di.reference_sd_document = soh.sales_order
            WHERE di.delivery_document IS NULL
        """)
        billed_no_delivery_rows = cursor.fetchall()
        billed_no_delivery_ids = [f"SO:{r['sales_order']}" for r in billed_no_delivery_rows]

        # 4. Open Sales Orders (No delivery)
        cursor.execute("""
            SELECT sales_order FROM sales_order_headers
            WHERE sales_order NOT IN (
                SELECT DISTINCT reference_sd_document FROM delivery_items WHERE reference_sd_document IS NOT NULL
            )
            AND sales_order NOT IN (
                SELECT DISTINCT reference_sd_document FROM billing_document_items WHERE reference_sd_document IS NOT NULL
            )
        """)
        open_so_rows = cursor.fetchall()
        open_so_ids = [f"SO:{r['sales_order']}" for r in open_so_rows]

        # 5. Complete Flows (SO -> Del -> Bill)
        cursor.execute("""
            SELECT DISTINCT soh.sales_order
            FROM sales_order_headers soh
            JOIN delivery_items di ON di.reference_sd_document = soh.sales_order
            JOIN billing_document_items bdi ON bdi.reference_sd_document = di.delivery_document
            JOIN billing_document_headers bdh ON bdh.billing_document = bdi.billing_document
        """)
        complete_so_rows = cursor.fetchall()
        complete_so_ids = [f"SO:{r['sales_order']}" for r in complete_so_rows]

        return {
            "total_sales_orders": total_so,
            "metrics": [
                {
                    "label": "Complete Flow",
                    "description": "SO → Delivery → Billing",
                    "count": len(complete_so_ids),
                    "percentage": round(len(complete_so_ids) / max(total_so, 1) * 100),
                    "color": "#34D399",  # green
                    "nodes": complete_so_ids[:50]  # limit payload size
                },
                {
                    "label": "Delivered, Not Billed",
                    "description": "Missing Invoice",
                    "count": len(delivered_not_billed_ids),
                    "percentage": round(len(delivered_not_billed_ids) / max(total_so, 1) * 100),
                    "color": "#FBBF24",  # yellow
                    "nodes": delivered_not_billed_ids[:50]
                },
                {
                    "label": "Open Orders",
                    "description": "No delivery yet",
                    "count": len(open_so_ids),
                    "percentage": round(len(open_so_ids) / max(total_so, 1) * 100),
                    "color": "#60A5FA",  # blue
                    "nodes": open_so_ids[:50]
                },
                {
                    "label": "Billed Without Delivery",
                    "description": "Service/Anomaly",
                    "count": len(billed_no_delivery_ids),
                    "percentage": round(len(billed_no_delivery_ids) / max(total_so, 1) * 100),
                    "color": "#F87171",  # red
                    "nodes": billed_no_delivery_ids[:50]
                }
            ]
        }
