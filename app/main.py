from fastapi import FastAPI

from app.routes.auth import router as auth_router
from app.routes.config import router as config_router
from app.routes.memo import router as memo_router
from app.routes.settings import router as settings_router
from app.routes.updates import router as updates_router


app = FastAPI(
    title="The Morning Memo",
    version="1.0.0-stage2",
)

app.include_router(auth_router)
app.include_router(config_router)
app.include_router(settings_router)
app.include_router(updates_router)
app.include_router(memo_router)


@app.get("/")
def index() -> dict[str, str]:
    return {"service": "The Morning Memo", "stage": "2"}


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}
