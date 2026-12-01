from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes_auth import router as auth_router
from app.api.routes_clients import router as clients_router
from app.api.routes_outbound import router as outbound_router
from app.api.routes_system import router as system_router
from app.api.routes_voice import router as voice_router
from app.db.database import init_db

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "static" / "dist"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Relay — Autonomous Outbound & AI Voice Operations",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(system_router)
app.include_router(auth_router)
app.include_router(clients_router)
app.include_router(outbound_router)
app.include_router(voice_router)

if (DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(DIST_DIR / "assets")), name="assets")


@app.get("/{full_path:path}")
async def serve_spa(full_path: str, request: Request):
    if full_path.startswith(("api/", "widget/")):
        return JSONResponse({"detail": "Not found"}, status_code=404)

    candidate = DIST_DIR / full_path
    if full_path and candidate.is_file():
        return FileResponse(str(candidate))

    index_html = DIST_DIR / "index.html"
    if index_html.is_file():
        return FileResponse(
            str(index_html),
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
            },
        )

    return JSONResponse(
        {
            "status": "Relay API running",
            "message": "Frontend bundle not built yet. Run npm run build inside frontend/.",
        }
    )
