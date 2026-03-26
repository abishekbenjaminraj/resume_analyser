from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import HTTPException as FastAPIHTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes.resumes import router as resumes_router
from app.core.config import settings


FRONTEND_DIST_DIR = Path(settings.frontend_dist_dir)
FRONTEND_ASSETS_DIR = FRONTEND_DIST_DIR / "assets"


@asynccontextmanager
async def lifespan(_: FastAPI):
    Path(settings.resume_storage_dir).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name}


app.include_router(resumes_router)
app.include_router(resumes_router, prefix="/api/v1")


if FRONTEND_ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_ASSETS_DIR), name="assets")


@app.get("/", include_in_schema=False)
def serve_home() -> FileResponse:
    index_file = FRONTEND_DIST_DIR / "index.html"
    if not index_file.exists():
        raise FastAPIHTTPException(status_code=503, detail="Frontend build not found. Run `npm run build` inside `frontend`.")
    return FileResponse(index_file)


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa(full_path: str) -> FileResponse:
    if full_path.startswith(("upload", "analyze", "resumes", "api", "health", "docs", "openapi.json", "redoc")):
        raise FastAPIHTTPException(status_code=404, detail="Not found")

    index_file = FRONTEND_DIST_DIR / "index.html"
    if not index_file.exists():
        raise FastAPIHTTPException(status_code=503, detail="Frontend build not found. Run `npm run build` inside `frontend`.")
    return FileResponse(index_file)
