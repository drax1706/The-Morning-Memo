from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.ai.provider import AIProviderError

from app.routes.auth import router as auth_router
from app.routes.config import router as config_router
from app.routes.memo import router as memo_router
from app.routes.settings import router as settings_router
from app.routes.updates import router as updates_router


app = FastAPI(
    title="The Morning Memo",
    version="1.0.0-stage5",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.include_router(auth_router)
app.include_router(config_router)
app.include_router(settings_router)
app.include_router(updates_router)
app.include_router(memo_router)

UI_DIR = Path(__file__).resolve().parent / "ui"
app.mount("/ui", StaticFiles(directory=UI_DIR), name="ui")


@app.exception_handler(AIProviderError)
async def ai_provider_error_handler(_request, _exc: AIProviderError) -> JSONResponse:
    return JSONResponse(
        status_code=502,
        content={"detail": "Memo generation is unavailable. Try again later."},
    )


@app.get("/")
def index() -> FileResponse:
    return FileResponse(UI_DIR / "index.html")


@app.get("/workspace")
@app.get("/workspace/team-note")
@app.get("/workspace/updates")
@app.get("/workspace/memo")
def workspace() -> FileResponse:
    return FileResponse(UI_DIR / "workspace.html")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
