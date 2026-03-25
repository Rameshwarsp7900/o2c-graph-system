"""
graph_builder.py  —  NetworkX graph from real SAP O2C data.
Python 3.9+ compatible.
"""
import networkx as nx
from database import get_connection

NODE_CONFIG = {
    "Customer":           {"color": "#B44FFF", "size": 52, "shape": "ellipse"},
    "SalesOrder":         {"color": "#4F9EFF", "size": 36, "shape": "rectangle"},
    "SalesOrderItem":     {"color": "#7EC8FF", "size": 20, "shape": "ellipse"},
    "Product":            {"color": "#FFB347", "size": 32, "shape": "diamond"},
    "Delivery":           {"color": "#3DFFC0", "size": 36, "shape": "rectangle"},
    "BillingDocument":    {"color": "#FF5E7A", "size": 36, "shape": "hexagon"},
    "JournalEntry":       {"color": "#C87CFF", "size": 28, "shape": "ellipse"},
    "Payment":            {"color": "#FDE68A", "size": 26, "shape": "ellipse"},
    "Plant":              {"color": "#94A3B8", "size": 24, "shape": "rectangle"},
}

EDGE_COLORS = {
    "PLACED":        "#8A5CF6",
    "HAS_ITEM":      "#4F9EFF",
    "USES_PRODUCT":  "#FFB347",
    "FULFILLED_VIA": "#3DFFC0",
    "BILLED_AS":     "#FF5E7A",
    "POSTED_AS":     "#C87CFF",
    "PAID_BY":       "#FDE68A",
    "SHIPS_FROM":    "#94A3B8",
}


class GraphBuilder:
    def __init__(self):
        self.G = nx.DiGraph()
        self._built = False

    def _node(self, nid, ntype, label, entity_id, **props):
        cfg = NODE_CONFIG.get(ntype, {"color": "#888", "size": 24, "shape": "ellipse"})
        self.G.add_node(nid,
            type=ntype, label=label[:30] if label else nid, id=entity_id,
            color=cfg["color"], size=cfg["size"], shape=cfg["shape"],
            **props)

    def _edge(self, src, dst, rel):
        if src in self.G and dst in self.G:
            self.G.add_edge(src, dst,
                rel=rel,
                color=EDGE_COLORS.get(rel, "#555"),
                label=rel.lower().replace("_", " "))

    def build_graph(self):
        print("[GRAPH] Building from real SAP data...")
        self.G.clear()
        conn = get_connection()
        c = conn.cursor()

        # ── Customers ─────────────────────────────────────────────────────
        for r in c.execute("SELECT * FROM customers").fetchall():
            cid = r["customer_id"]
            self._node(f"C:{cid}", "Customer",
                r["full_name"] or cid, cid,
                full_name=r["full_name"],
                industry=r["industry"],
                grouping=r["grouping"],
                is_blocked=r["is_blocked"])

        # ── Products ──────────────────────────────────────────────────────
        for r in c.execute("SELECT * FROM products").fetchall():
            pid = r["product_id"]
            label = r["description"] or r["product_id"]
            self._node(f"P:{pid}", "Product",
                label[:28], pid,
                description=r["description"],
                product_type=r["product_type"],
                product_group=r["product_group"],
                base_unit=r["base_unit"])

        # ── Plants ────────────────────────────────────────────────────────
        for r in c.execute("SELECT * FROM plants").fetchall():
            pid = r["plant_id"]
            self._node(f"PL:{pid}", "Plant",
                r["plant_name"] or pid, pid,
                plant_name=r["plant_name"],
                sales_organization=r["sales_organization"])

        # ── Sales Orders ──────────────────────────────────────────────────
        for r in c.execute("SELECT * FROM sales_order_headers").fetchall():
            so = r["sales_order"]
            nid = f"SO:{so}"
            self._node(nid, "SalesOrder",
                f"SO {so}", so,
                sales_order_type=r["sales_order_type"],
                sold_to_party=r["sold_to_party"],
                creation_date=r["creation_date"],
                total_net_amount=r["total_net_amount"],
                currency=r["currency"],
                delivery_status=r["overall_delivery_status"],
                billing_status=r["overall_billing_status"],
                requested_delivery_date=r["requested_delivery_date"])
            self._edge(f"C:{r['sold_to_party']}", nid, "PLACED")

        # ── Sales Order Items ─────────────────────────────────────────────
        for r in c.execute("SELECT * FROM sales_order_items").fetchall():
            so = r["sales_order"]
            item = r["sales_order_item"]
            nid = f"SOI:{so}_{item}"
            self._node(nid, "SalesOrderItem",
                f"Item {item.lstrip('0') or item}", f"{so}_{item}",
                sales_order=so,
                material=r["material"],
                requested_quantity=r["requested_quantity"],
                quantity_unit=r["quantity_unit"],
                net_amount=r["net_amount"],
                production_plant=r["production_plant"])
            self._edge(f"SO:{so}", nid, "HAS_ITEM")
            if r["material"]:
                self._edge(nid, f"P:{r['material']}", "USES_PRODUCT")

        # ── Delivery Headers ──────────────────────────────────────────────
        for r in c.execute("SELECT * FROM delivery_headers").fetchall():
            did = r["delivery_document"]
            nid = f"D:{did}"
            self._node(nid, "Delivery",
                f"DEL {did}", did,
                shipping_point=r["shipping_point"],
                creation_date=r["creation_date"],
                goods_movement_status=r["overall_goods_movement_status"],
                picking_status=r["overall_picking_status"],
                actual_goods_date=r["actual_goods_movement_date"])

        # Delivery Items → link delivery to sales order
        so_to_delivery = {}
        for r in c.execute("SELECT DISTINCT delivery_document, reference_sd_document FROM delivery_items WHERE reference_sd_document IS NOT NULL").fetchall():
            delnid = f"D:{r['delivery_document']}"
            sonid  = f"SO:{r['reference_sd_document']}"
            if delnid in self.G and sonid in self.G:
                self._edge(sonid, delnid, "FULFILLED_VIA")
            # Build lookup for billing
            so_to_delivery[r["reference_sd_document"]] = r["delivery_document"]

        # ── Billing Documents ─────────────────────────────────────────────
        # Billing items link to delivery via reference_sd_document = delivery_document
        del_to_billing = {}
        for r in c.execute("""
            SELECT bdh.billing_document, bdh.sold_to_party, bdh.total_net_amount,
                   bdh.currency, bdh.billing_document_date, bdh.billing_document_type,
                   bdh.is_cancelled, bdh.fiscal_year, bdh.accounting_document, bdh.company_code,
                   bdi.reference_sd_document as delivery_ref
            FROM billing_document_headers bdh
            LEFT JOIN (
                SELECT billing_document, MIN(reference_sd_document) as reference_sd_document
                FROM billing_document_items GROUP BY billing_document
            ) bdi ON bdi.billing_document = bdh.billing_document
        """).fetchall():
            bid  = r["billing_document"]
            nid  = f"BD:{bid}"
            self._node(nid, "BillingDocument",
                f"BILL {bid}", bid,
                sold_to_party=r["sold_to_party"],
                total_net_amount=r["total_net_amount"],
                currency=r["currency"],
                billing_date=r["billing_document_date"],
                billing_type=r["billing_document_type"],
                is_cancelled=r["is_cancelled"],
                fiscal_year=r["fiscal_year"],
                accounting_document=r["accounting_document"],
                company_code=r["company_code"])
            del_ref = r["delivery_ref"]
            if del_ref:
                src = f"D:{del_ref}"
                if src in self.G:
                    self._edge(src, nid, "BILLED_AS")
                else:
                    # Fallback: link via SO if delivery not in graph
                    so_ref = None
                    for so, d in so_to_delivery.items():
                        if d == del_ref:
                            so_ref = so
                            break
                    if so_ref:
                        self._edge(f"SO:{so_ref}", nid, "BILLED_AS")
            del_to_billing[del_ref] = bid

        # ── Journal Entries ───────────────────────────────────────────────
        # JE links to billing via: billing.accounting_document = je.accounting_document
        bd_acc_map = {}
        for r in c.execute("SELECT billing_document, accounting_document FROM billing_document_headers WHERE accounting_document IS NOT NULL").fetchall():
            bd_acc_map[r["accounting_document"]] = r["billing_document"]

        seen_je = set()
        for r in c.execute("""
            SELECT DISTINCT accounting_document, MIN(accounting_document_item) as item,
                   gl_account, reference_document, customer, amount_tc, currency_tc,
                   posting_date, document_date, accounting_document_type, profit_center
            FROM journal_entries
            GROUP BY accounting_document
        """).fetchall():
            acc = r["accounting_document"]
            if acc in seen_je:
                continue
            seen_je.add(acc)
            nid = f"JE:{acc}"
            self._node(nid, "JournalEntry",
                f"JE {acc}", acc,
                gl_account=r["gl_account"],
                reference_document=r["reference_document"],
                customer=r["customer"],
                amount=r["amount_tc"],
                currency=r["currency_tc"],
                posting_date=r["posting_date"],
                document_date=r["document_date"],
                doc_type=r["accounting_document_type"],
                profit_center=r["profit_center"])
            # Link to billing document
            bd = bd_acc_map.get(acc)
            if bd:
                bd_nid = f"BD:{bd}"
                if bd_nid in self.G:
                    self._edge(bd_nid, nid, "POSTED_AS")

        # ── Payments ──────────────────────────────────────────────────────
        seen_pay = set()
        for r in c.execute("""
            SELECT DISTINCT accounting_document, MIN(accounting_document_item) as item,
                   customer, amount_tc, currency_tc, clearing_date, invoice_reference,
                   posting_date, gl_account, profit_center
            FROM payments
            GROUP BY accounting_document
        """).fetchall():
            acc = r["accounting_document"]
            if acc in seen_pay:
                continue
            seen_pay.add(acc)
            nid = f"PAY:{acc}"
            self._node(nid, "Payment",
                f"PAY {acc}", acc,
                customer=r["customer"],
                amount=r["amount_tc"],
                currency=r["currency_tc"],
                clearing_date=r["clearing_date"],
                invoice_reference=r["invoice_reference"],
                posting_date=r["posting_date"])
            cust = r["customer"]
            if cust and f"C:{cust}" in self.G:
                self._edge(f"C:{cust}", nid, "PAID_BY")

        conn.close()
        self._built = True
        print(f"[GRAPH] {self.G.number_of_nodes()} nodes, {self.G.number_of_edges()} edges")

    # ── Public API ────────────────────────────────────────────────────────────

    def get_graph_data(self, limit: int = 400):
        if not self._built:
            self.build_graph()

        # Smart sampling: all small types + quota for large ones
        priority   = {"Customer", "Product", "Plant", "Payment"}
        secondary  = {"SalesOrder", "Delivery", "BillingDocument", "JournalEntry"}
        tertiary   = {"SalesOrderItem"}

        sampled = []
        type_counts = {}

        for nid, d in self.G.nodes(data=True):
            t = d.get("type", "")
            type_counts[t] = type_counts.get(t, 0) + 1
            if t in priority:
                sampled.append(nid)

        for nid, d in self.G.nodes(data=True):
            t = d.get("type", "")
            if t in secondary and len(sampled) < limit:
                sampled.append(nid)

        for nid, d in self.G.nodes(data=True):
            t = d.get("type", "")
            if t in tertiary and len(sampled) < limit:
                sampled.append(nid)

        sampled_set = set(sampled)
        nodes = []
        for nid in sampled_set:
            d = self.G.nodes[nid]
            nodes.append({"data": {
                "id": nid,
                "label": d.get("label", nid),
                "type": d.get("type"),
                "entity_id": d.get("id"),
                "color": d.get("color", "#888"),
                "size": d.get("size", 24),
                "shape": d.get("shape", "ellipse"),
            }})

        edges = []
        for src, dst, ed in self.G.edges(data=True):
            if src in sampled_set and dst in sampled_set:
                edges.append({"data": {
                    "id": f"{src}TO{dst}",
                    "source": src, "target": dst,
                    "rel": ed.get("rel", ""),
                    "label": ed.get("label", ""),
                    "color": ed.get("color", "#555"),
                }})

        return {
            "nodes": nodes, "edges": edges,
            "stats": {
                "total_nodes": self.G.number_of_nodes(),
                "total_edges": self.G.number_of_edges(),
                "shown_nodes": len(nodes),
                "shown_edges": len(edges),
                "type_counts": type_counts,
            }
        }

    def get_node_details(self, node_type: str, node_id: str):
        prefix_map = {
            "Customer": "C", "SalesOrder": "SO", "SalesOrderItem": "SOI",
            "Product": "P", "Delivery": "D", "BillingDocument": "BD",
            "JournalEntry": "JE", "Payment": "PAY", "Plant": "PL",
        }
        prefix = prefix_map.get(node_type, node_type[:2].upper())
        # Try exact first, then search
        candidates = [f"{prefix}:{node_id}"]
        # Also search by entity_id
        found = None
        for nid, d in self.G.nodes(data=True):
            if str(d.get("id","")) == str(node_id):
                found = nid
                break
        nid = found or candidates[0]
        if nid not in self.G:
            return {"error": f"Node not found: {node_id}"}
        d = dict(self.G.nodes[nid])
        skip = {"color","shape","size","label","type","id"}
        conns = []
        for nb in list(self.G.predecessors(nid)) + list(self.G.successors(nid)):
            nd = self.G.nodes[nb]
            ed = self.G.edges.get((nb, nid)) or self.G.edges.get((nid, nb)) or {}
            conns.append({
                "node_id": nb, "label": nd.get("label", nb),
                "type": nd.get("type"), "rel": ed.get("rel",""),
                "direction": "in" if (nb, nid) in self.G.edges else "out",
            })
        return {
            "node_id": nid, "type": d.get("type"), "label": d.get("label"),
            "properties": {k: v for k, v in d.items() if k not in skip},
            "connections": conns, "connection_count": len(conns),
        }

    def expand_node(self, node_id: str):
        if node_id not in self.G:
            return {"nodes": [], "edges": []}
        related = {node_id}
        for nb in list(self.G.predecessors(node_id)) + list(self.G.successors(node_id)):
            related.add(nb)
        nodes, edges = [], []
        for nid in related:
            d = self.G.nodes[nid]
            nodes.append({"data": {
                "id": nid, "label": d.get("label", nid),
                "type": d.get("type"), "entity_id": d.get("id"),
                "color": d.get("color","#888"),
                "size": d.get("size", 24),
                "shape": d.get("shape","ellipse"),
            }})
        for src, dst, ed in self.G.edges(data=True):
            if src in related and dst in related:
                edges.append({"data": {
                    "id": f"{src}TO{dst}", "source": src, "target": dst,
                    "rel": ed.get("rel",""), "label": ed.get("label",""),
                    "color": ed.get("color","#555"),
                }})
        return {"nodes": nodes, "edges": edges}

    def trace_flow(self, str_id: str):
        if not self._built:
            self.build_graph()

        # Resolve node_id like get_node_details
        found = None
        for nid, d in self.G.nodes(data=True):
            if str(d.get("id","")) == str(str_id) or nid == str_id:
                found = nid
                break
        
        node_id = found or str_id

        if node_id not in self.G:
            return {"error": "Node not found", "trace_edges": [], "trace_nodes": []}

        # Find the weakly connected component containing this node
        component = None
        for comp in nx.weakly_connected_components(self.G):
            if node_id in comp:
                component = comp
                break
                
        if not component:
             return {"trace_edges": [], "trace_nodes": []}
            
        # O2C Flow order
        stage_map = {
            "PLACED": 1,
            "HAS_ITEM": 2,
            "USES_PRODUCT": 2,
            "FULFILLED_VIA": 3,
            "BILLED_AS": 4,
            "POSTED_AS": 5,
            "PAID_BY": 6
        }
        
        trace_edges = []
        trace_nodes = set()
        
        # Extract edges in component
        for src, dst, ed in self.G.edges(data=True):
            if src in component and dst in component:
                rel = ed.get("rel", "")
                stage = stage_map.get(rel, 99)
                edge_id = f"{src}TO{dst}"
                trace_edges.append((stage, edge_id, src, dst))
                
        # Sort by stage
        trace_edges.sort(key=lambda x: x[0])
        
        # Format for frontend
        ordered_edge_ids = []
        for _, edge_id, src, dst in trace_edges:
            ordered_edge_ids.append(edge_id)
            trace_nodes.add(src)
            trace_nodes.add(dst)
            
        return {
            "trace_edges": ordered_edge_ids,
            "trace_nodes": list(trace_nodes)
        }

    def get_stats(self):
        if not self._built:
            self.build_graph()
        tc = {}
        for _, d in self.G.nodes(data=True):
            t = d.get("type","Unknown")
            tc[t] = tc.get(t, 0) + 1
        return {"node_count": self.G.number_of_nodes(),
                "edge_count": self.G.number_of_edges(), "type_counts": tc}

    def search_nodes(self, query: str, limit: int = 20):
        q = query.lower()
        results = []
        for nid, d in self.G.nodes(data=True):
            label = str(d.get("label","")).lower()
            eid   = str(d.get("id","")).lower()
            if q in label or q in eid:
                results.append({
                    "node_id": nid, "label": d.get("label"),
                    "type": d.get("type"), "entity_id": d.get("id"),
                    "color": d.get("color","#888"),
                })
                if len(results) >= limit:
                    break
        return results
