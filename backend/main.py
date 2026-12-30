"""Stock Hub FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.db import USE_PG, init_db
from backend.routers import ai, auth, companies, market, tools, trades

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("stock-hub")

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
STATIC_DIR = ROOT_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Stock Hub API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register domain routers
app.include_router(auth.router)
app.include_router(companies.router)
app.include_router(trades.router)
app.include_router(market.router)
app.include_router(tools.router)
app.include_router(ai.router)


@app.get("/api/health")
def health():
    return JSONResponse({
        "status": "ok",
        "version": "2.0.0",
        "db": "postgresql" if USE_PG else "sqlite",
        "frontend_built": (FRONTEND_DIST / "index.html").exists(),
    })


# Serve PWA assets if present
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend-assets")


@app.get("/manifest.json")
def manifest():
    p = ROOT_DIR / "manifest.json"
    return FileResponse(str(p)) if p.exists() else JSONResponse({"name": "Stock Hub"})


@app.get("/sw.js")
def sw():
    p = STATIC_DIR / "sw.js"
    return FileResponse(str(p), media_type="application/javascript") if p.exists() else JSONResponse({})


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    """Serve built React SPA for all non-API routes."""
    if full_path.startswith("api/"):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file), headers={"Cache-Control": "no-cache"})
    return JSONResponse({
        "message": "Stock Hub API is running. Build frontend with `cd frontend && npm run build`.",
        "docs": "/docs",
    })
