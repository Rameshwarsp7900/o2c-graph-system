"""
llm_service.py  —  Multi-provider LLM with auto-fallback
Priority: Groq (fast/free) → Gemini → OpenRouter → Cohere
Python 3.9+ compatible.
"""
import os, re, json, sqlite3
from typing import Any, List, Optional, Tuple
from database import get_connection, get_schema_description

# ── Domain keywords (guardrail layer 1) ──────────────────────────────────────
O2C_KEYWORDS = {
    "order","orders","delivery","deliveries","billing","invoice","invoices",
    "payment","payments","customer","customers","material","materials",
    "product","products","plant","plants","journal","entry","entries",
    "sales","shipment","shipments","dispatch","dispatches",
    "po","so","bd","je","gl","erp","sap","inr","usd","o2c",
    "fiscal","accounting","vendor","vendors","supplier","suppliers",
    "logistics","warehouse","stock","quantity","amount","amounts",
    "value","values","currency","status","flow","flows",
    "transaction","transactions","document","documents","item","items",
    "line","tax","net","total","revenue",
    "trace","incomplete","broken","open","closed","complete",
    "billed","unbilled","shipped","unshipped","delivered","paid","overdue",
}

OFF_TOPIC_RESPONSE = (
    "This system is designed to answer questions related to the "
    "Order-to-Cash (O2C) dataset only. I can help you with queries about "
    "sales orders, deliveries, billing documents, journal entries, "
    "customers, and materials."
)

SYSTEM_PROMPT = """You are a Graph Agent for an Order-to-Cash (O2C) ERP analytics system.
You have access to a SQLite database with the following schema:

{schema}

RULES:
1. Only answer questions about this O2C dataset. Off-topic → set is_domain_relevant: false.
2. Always generate a SQL SELECT query to answer data questions.
3. Return ONLY valid JSON (no markdown, no backticks, no preamble):
   {{"sql":"<SELECT query or null>","reasoning":"<brief>","is_domain_relevant":true,"answer_template":"<template>"}}
4. Use JOINs appropriately. Limit to 50 rows max.
5. For broken flows: sales orders with delivery but no billing_doc, or vice versa.
6. SELECT only. Never INSERT/UPDATE/DELETE/DROP.
""".format(schema=get_schema_description())

ANSWER_PROMPT = """Answer this question in clear natural language based on the SQL results.

Question: {question}
SQL: {sql}
Results: {results}

Rules: Be specific with numbers/IDs. If no results say "no matching records found".
Do NOT mention SQL or technical details. 2-5 sentences max."""


# ═══════════════════════════════════════════════════════════════════════════════
#  Provider implementations
#  IMPORTANT: Non-streaming and streaming MUST be separate functions.
#  Python treats any function with `yield` as a generator — even branches
#  that don't yield will return a generator object instead of a string.
# ═══════════════════════════════════════════════════════════════════════════════

def _call_groq(api_key: str, prompt: str) -> str:
    from groq import Groq
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1, max_tokens=1024,
    )
    return resp.choices[0].message.content.strip()

def _stream_groq(api_key: str, prompt: str):
    from groq import Groq
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1, max_tokens=1024, stream=True,
    )
    for chunk in resp:
        if chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


def _call_gemini(api_key: str, prompt: str) -> str:
    from google import genai
    from google.genai import types as gtypes
    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(
        model="gemini-2.0-flash", contents=prompt,
        config=gtypes.GenerateContentConfig(temperature=0.1, max_output_tokens=1024),
    )
    return resp.text.strip()

def _stream_gemini(api_key: str, prompt: str):
    from google import genai
    from google.genai import types as gtypes
    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content_stream(
        model="gemini-2.0-flash", contents=prompt,
        config=gtypes.GenerateContentConfig(temperature=0.1, max_output_tokens=1024),
    )
    for chunk in resp:
        if chunk.text:
            yield chunk.text


def _call_openrouter(api_key: str, prompt: str) -> str:
    import requests as req
    resp = req.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": "mistralai/mistral-7b-instruct:free",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1, "max_tokens": 1024,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()

def _stream_openrouter(api_key: str, prompt: str):
    import requests as req
    resp = req.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": "mistralai/mistral-7b-instruct:free",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1, "max_tokens": 1024, "stream": True,
        },
        timeout=30, stream=True,
    )
    resp.raise_for_status()
    for line in resp.iter_lines():
        if line:
            line = line.decode('utf-8')
            if line.startswith('data: '):
                data_str = line[6:]
                if data_str == '[DONE]':
                    break
                try:
                    data = json.loads(data_str)
                    if data['choices'][0].get('delta', {}).get('content'):
                        yield data['choices'][0]['delta']['content']
                except:
                    pass


def _call_cohere(api_key: str, prompt: str) -> str:
    import requests as req
    resp = req.post(
        "https://api.cohere.com/v1/generate",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": "command", "prompt": prompt, "max_tokens": 1024, "temperature": 0.1},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["generations"][0]["text"].strip()

def _stream_cohere(api_key: str, prompt: str):
    import requests as req
    resp = req.post(
        "https://api.cohere.com/v1/generate",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": "command", "prompt": prompt, "max_tokens": 1024, "temperature": 0.1, "stream": True},
        timeout=30, stream=True,
    )
    resp.raise_for_status()
    for line in resp.iter_lines():
        if line:
            try:
                data = json.loads(line.decode('utf-8'))
                if 'text' in data:
                    yield data['text']
            except:
                pass


# Provider registry — (env_var, call_fn, stream_fn)
PROVIDERS = [
    ("GROQ_API_KEY",       _call_groq,       _stream_groq),
    ("GEMINI_API_KEY",     _call_gemini,      _stream_gemini),
    ("OPENROUTER_API_KEY", _call_openrouter,  _stream_openrouter),
    ("COHERE_API_KEY",     _call_cohere,      _stream_cohere),
]


# ═══════════════════════════════════════════════════════════════════════════════
#  LLMService
# ═══════════════════════════════════════════════════════════════════════════════

class LLMService:
    def __init__(self):
        self.active_provider = None
        self.active_key = None
        self.active_fn = None
        self.active_stream_fn = None

        for env_var, fn, stream_fn in PROVIDERS:
            key = os.getenv(env_var, "").strip()
            if key and key not in ("your_key_here", ""):
                self.active_provider = env_var.replace("_API_KEY", "")
                self.active_key = key
                self.active_fn = fn
                self.active_stream_fn = stream_fn
                break

        if not self.active_fn:
            raise ValueError(
                "No LLM API key found. Set at least one of: "
                + ", ".join(e for e, _, _ in PROVIDERS)
                + " in backend/.env"
            )
        print(f"[LLM] Using provider: {self.active_provider}")

    def _call(self, prompt: str) -> str:
        return self.active_fn(self.active_key, prompt)

    def _call_stream(self, prompt: str):
        return self.active_stream_fn(self.active_key, prompt)

    @staticmethod
    def _parse_llm_json(raw: str) -> dict:
        """Robustly parse JSON from LLM output, handling markdown fences,
        extra data after JSON, and other common LLM output issues."""
        # Strip markdown code fences
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE).strip()
        
        # Try direct parse first
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
        
        # Try to find a JSON object with balanced braces
        depth = 0
        start = -1
        for i, c in enumerate(raw):
            if c == '{':
                if depth == 0:
                    start = i
                depth += 1
            elif c == '}':
                depth -= 1
                if depth == 0 and start >= 0:
                    try:
                        return json.loads(raw[start:i+1])
                    except json.JSONDecodeError:
                        continue
        
        # Last resort: greedy regex
        m = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', raw)
        if m:
            try:
                return json.loads(m.group())
            except json.JSONDecodeError:
                pass
        
        return {}

    def _is_domain_relevant(self, query: str) -> bool:
        words = set(re.findall(r'\b\w+\b', query.lower()))
        return bool(words & O2C_KEYWORDS)

    def _execute_sql(self, sql: str) -> Tuple[List[dict], Optional[str]]:
        try:
            conn = get_connection()
            cur = conn.cursor()
            if not sql.strip().upper().startswith("SELECT"):
                return [], "Only SELECT queries are permitted."
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchmany(50)]
            conn.close()
            return rows, None
        except sqlite3.Error as e:
            return [], str(e)

    def _history_ctx(self, history: List[dict]) -> str:
        if not history:
            return ""
        parts = ["Recent conversation:"]
        for t in history[-6:]:
            role = "User" if t.get("role") == "user" else "Assistant"
            parts.append(f"{role}: {t.get('content','')[:250]}")
        return "\n".join(parts) + "\n\n"

    async def process_query(self, question: str, history: Optional[List[dict]] = None) -> dict:
        history = history or []

        # Guardrail 1 — keyword pre-check
        if not self._is_domain_relevant(question):
            return {
                "answer": OFF_TOPIC_RESPONSE,
                "sql": None, "results": [], "result_count": 0,
                "is_domain_relevant": False, "highlighted_nodes": [],
            }

        # Step 1 — Generate SQL
        prompt = (
            SYSTEM_PROMPT + "\n\n"
            + self._history_ctx(history)
            + f"User question: {question}\n\n"
            + "Respond with JSON only:"
        )

        try:
            raw = self._call(prompt)
            plan = self._parse_llm_json(raw)
        except Exception as e:
            return {"answer": f"LLM error: {e}", "sql": None, "results": [], "result_count": 0,
                    "is_domain_relevant": True, "highlighted_nodes": []}

        # Guardrail 2 — LLM domain check
        if not plan.get("is_domain_relevant", True):
            return {"answer": OFF_TOPIC_RESPONSE, "sql": None, "results": [], "result_count": 0,
                    "is_domain_relevant": False, "highlighted_nodes": []}

        # Step 2 — Execute SQL
        sql = plan.get("sql") or ""
        results: List[dict] = []
        sql_error: Optional[str] = None

        if sql.strip().upper() not in ("NULL", "NONE", ""):
            results, sql_error = self._execute_sql(sql)

        highlighted_nodes = _extract_node_ids(results)

        # Step 3 — Natural language answer
        results_str = (
            json.dumps(results[:20], indent=2) if results
            else (f"SQL Error: {sql_error}" if sql_error else "No matching records found.")
        )
        answer_prompt = ANSWER_PROMPT.format(
            question=question, sql=sql or "none", results=results_str
        )
        try:
            answer = self._call(answer_prompt)
        except Exception as e:
            answer = f"Error generating answer: {e}"

        return {
            "answer": answer,
            "sql": sql or None,
            "results": results[:20],
            "result_count": len(results),
            "is_domain_relevant": True,
            "highlighted_nodes": highlighted_nodes,
            "reasoning": plan.get("reasoning", ""),
            "provider": self.active_provider,
        }

    async def process_query_stream(self, question: str, history: Optional[List[dict]] = None):
        history = history or []

        # Guardrail 1
        if not self._is_domain_relevant(question):
            yield json.dumps({
                "type": "metadata", "sql": None, "results": [], "result_count": 0,
                "is_domain_relevant": False, "highlighted_nodes": []
            }) + "\n"
            yield json.dumps({"type": "token", "content": OFF_TOPIC_RESPONSE}) + "\n"
            return

        # Step 1 — Generate SQL
        prompt = (
            SYSTEM_PROMPT + "\n\n"
            + self._history_ctx(history)
            + f"User question: {question}\n\n"
            + "Respond with JSON only:"
        )

        try:
            raw = self._call(prompt)
            plan = self._parse_llm_json(raw)
        except Exception as e:
            yield json.dumps({"type": "token", "content": f"LLM error: {e}"}) + "\n"
            return

        # Guardrail 2
        if not plan.get("is_domain_relevant", True):
            yield json.dumps({
                "type": "metadata", "sql": None, "results": [], "result_count": 0,
                "is_domain_relevant": False, "highlighted_nodes": []
            }) + "\n"
            yield json.dumps({"type": "token", "content": OFF_TOPIC_RESPONSE}) + "\n"
            return

        # Step 2 — Execute SQL
        sql = plan.get("sql") or ""
        results = []
        sql_error = None

        if sql.strip().upper() not in ("NULL", "NONE", ""):
            results, sql_error = self._execute_sql(sql)

        highlighted_nodes = _extract_node_ids(results)

        # Emit metadata BEFORE generating answer
        yield json.dumps({
            "type": "metadata",
            "sql": sql or None,
            "results": results[:20],
            "result_count": len(results),
            "is_domain_relevant": True,
            "highlighted_nodes": highlighted_nodes,
            "reasoning": plan.get("reasoning", "")
        }) + "\n"

        # Step 3 — Stream Natural language answer
        results_str = (
            json.dumps(results[:20], indent=2) if results
            else (f"SQL Error: {sql_error}" if sql_error else "No matching records found.")
        )
        answer_prompt = ANSWER_PROMPT.format(
            question=question, sql=sql or "none", results=results_str
        )
        
        try:
            for token in self._call_stream(answer_prompt):
                yield json.dumps({"type": "token", "content": token}) + "\n"
        except Exception as e:
            yield json.dumps({"type": "token", "content": f" Error generating answer: {e}"}) + "\n"


def _extract_node_ids(results: List[dict]) -> List[str]:
    """Extract graph node IDs from SQL result rows.
    Maps actual DB column names to graph node prefixes."""
    col_to_prefix = {
        # Sales Orders
        "sales_order": "SO",
        # Deliveries
        "delivery_document": "D",
        # Billing
        "billing_document": "BD",
        # Journal Entries
        "accounting_document": "JE",
        # Customers
        "customer_id": "C",
        "sold_to_party": "C",
        "customer": "C",
        # Products / Materials
        "material": "P",
        "product_id": "P",
        # Payments
        "invoice_reference": "BD",
        # Plants
        "plant": "PL",
        "plant_id": "PL",
        "production_plant": "PL",
    }
    seen = set()
    for row in results:
        for col, prefix in col_to_prefix.items():
            v = row.get(col)
            if v and str(v).strip():
                seen.add(f"{prefix}:{v}")
    return list(seen)[:50]
