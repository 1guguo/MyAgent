"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from server.api.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: consolidate memories."""
    try:
        from server.memory.store import MemoryStore
        store = MemoryStore()
        store.load()
        result = store.consolidate()
        if result.get("merged") or result.get("pruned"):
            print(f"[Memory] Consolidation: {result}")
    except Exception as e:
        print(f"[Memory] Consolidation skipped: {e}")
    yield


app = FastAPI(
    title="Agent System API",
    description="ReAct Agent with SSE streaming",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server.main:app", host="0.0.0.0", port=8000, reload=True)
