from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import get_settings
from .db import init_databases
from .services import chat_stream, create_avatar, get_avatar, get_messages, list_avatars


class CreateAvatarRequest(BaseModel):
    description: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)


def build_app() -> FastAPI:
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    init_databases()

    app = FastAPI(title="Digital Avatar")
    app.mount("/static", StaticFiles(directory=settings.static_dir), name="static")

    @app.middleware("http")
    async def no_cache_frontend(request: Request, call_next):
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store, max-age=0"
        return response

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(settings.static_dir / "index.html")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/avatars")
    def api_list_avatars() -> dict[str, object]:
        return {"avatars": list_avatars()}

    @app.post("/api/avatars")
    def api_create_avatar(payload: CreateAvatarRequest) -> dict[str, object]:
        try:
            return create_avatar(payload.description)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/avatars/{avatar_id}")
    def api_get_avatar(avatar_id: int) -> dict[str, object]:
        try:
            return get_avatar(avatar_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Avatar not found") from exc

    @app.get("/api/avatars/{avatar_id}/messages")
    def api_get_messages(avatar_id: int) -> dict[str, object]:
        try:
            get_avatar(avatar_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Avatar not found") from exc
        return {"messages": get_messages(avatar_id)}

    @app.post("/api/avatars/{avatar_id}/chat")
    def api_chat(avatar_id: int, payload: ChatRequest) -> StreamingResponse:
        return StreamingResponse(
            chat_stream(avatar_id, payload.message),
            media_type="text/event-stream; charset=utf-8",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app


app = build_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=False)
