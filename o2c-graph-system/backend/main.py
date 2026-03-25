"""
main.py  —  FastAPI application for O2C Graph System
Python 3.9+ compatible.
"""
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional, List

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

# Load .env from backend directory
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    from dotenv import load_dotenv
    load_dotenv(env_path)


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("=" * 55)
    print("  O2C Graph System  —  Starting")
    print("=" * 55)

    from database import init_db
    from data_loader import load_all
    from graph_builder import GraphBuilder
    from llm_service import LLMService

    try:
        from analytics import FlowHealthAnalyzer
        app.state.analytics = FlowHealthAnalyzer()
    except Exception as e:
        print(f"[WARN] Analytics not available: {e}")
        app.state.analytics = None

    # 1. Init DB schema
    init_db()

    # 2. Load JSONL data
    load_all()

    # 3. Build graph
    graph = GraphBuilder()
    graph.build_graph()
    app.state.graph = graph

    # 4. Init LLM
    try:
        app.state.llm = LLMService()
    except ValueError as e:
        print(f"[WARN] LLM not available: {e}")
        app.state.llm = None

    print("[STARTUP] System ready!")
    yield
    print("[SHUTDOWN] Bye!")


app = FastAPI(
    title="O2C Graph Query System",
    description="SAP Order-to-Cash Graph Visualization & AI Query Interface",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Models ────────────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str
    history: Optional[List[dict]] = []

class ExpandRequest(BaseModel):
    node_id: str


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/api/health")
def health():
    llm_ok = app.state.llm is not None
    provider = getattr(app.state.llm, "active_provider", None) if llm_ok else None
    return {"status": "ok", "llm": llm_ok, "provider": provider}


# ── Stats ─────────────────────────────────────────────────────────────────────
@app.get("/api/stats")
def get_stats():
    return app.state.graph.get_stats()

@app.get("/api/analytics/flow-health")
def get_flow_health():
    if not app.state.analytics:
        return {"error": "Analytics not initialized"}
    return app.state.analytics.get_health_stats()


# ── Graph data ────────────────────────────────────────────────────────────────
@app.get("/api/graph")
def get_graph(limit: int = Query(400, ge=10, le=2000)):
    return app.state.graph.get_graph_data(limit=limit)


@app.get("/api/graph/node/{node_type}/{node_id}")
def get_node(node_type: str, node_id: str):
    result = app.state.graph.get_node_details(node_type, node_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@app.post("/api/graph/expand")
def expand(req: ExpandRequest):
    return app.state.graph.expand_node(req.node_id)


@app.post("/api/graph/trace")
def trace(req: ExpandRequest):
    return app.state.graph.trace_flow(req.node_id)


@app.get("/api/graph/search")
def search(q: str = Query(..., min_length=1)):
    return app.state.graph.search_nodes(q)


# ── Chat ──────────────────────────────────────────────────────────────────────
@app.post("/api/chat")
async def chat(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Empty message")
    if not app.state.llm:
        return JSONResponse(status_code=503, content={
            "answer": "LLM not configured. Please set GROQ_API_KEY or GEMINI_API_KEY in backend/.env",
            "sql": None, "results": [], "highlighted_nodes": [],
        })
    result = await app.state.llm.process_query(req.message, req.history)
    return result

@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Empty message")
    if not app.state.llm:
        async def mock_stream():
            yield "data: {\"type\": \"token\", \"content\": \"LLM not configured. Please set API key.\"}\n\n"
        return StreamingResponse(mock_stream(), media_type="text/event-stream")

    async def event_generator():
        # process_query_stream yields string chunks with \n
        async for chunk in app.state.llm.process_query_stream(req.message, req.history):
            yield f"data: {chunk}\n"
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ── Serve frontend build ──────────────────────────────────────────────────────
frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    assets = frontend_dist / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/", include_in_schema=False)
    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str = ""):
        # Don't intercept API routes
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404)
        index = frontend_dist / "index.html"
        if index.exists():
            return FileResponse(str(index))
        raise HTTPException(status_code=404, detail="Frontend not built")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000)),
        reload=os.getenv("ENV", "production") == "development",
        log_level="info",
    )
