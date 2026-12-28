import asyncio
import importlib.util
import logging
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from terminal import BCSFETerminal


ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
WORKSPACE = Path(os.getenv("BCSFE_WORKSPACE", "/tmp/bcsfe-workspace"))
ACCESS_KEY = os.getenv("BCSFE_WEB_KEY", "").strip()
PORT = int(os.getenv("PORT", "10000"))

WORKSPACE.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger(__name__)
terminal = BCSFETerminal(WORKSPACE)
session_lock = asyncio.Lock()
session_busy = False


def is_bcsfe_installed():
    return importlib.util.find_spec("bcsfe") is not None


def check_access_key(value):
    if not ACCESS_KEY:
        raise HTTPException(status_code=503, detail="서버 접속 코드가 설정되지 않았습니다.")
    if not value or not secrets.compare_digest(value, ACCESS_KEY):
        raise HTTPException(status_code=401, detail="접속 코드가 올바르지 않습니다.")


async def send_error(websocket, message, code):
    await websocket.send_json({"type": "error", "data": message})
    await websocket.close(code=code)


async def authenticate_websocket(websocket):
    await websocket.accept()

    try:
        message = await asyncio.wait_for(websocket.receive_json(), timeout=10)
    except (asyncio.TimeoutError, WebSocketDisconnect):
        await websocket.close(code=4401)
        return False

    key = message.get("key") if isinstance(message, dict) else None
    if not ACCESS_KEY or not key or not secrets.compare_digest(str(key), ACCESS_KEY):
        await websocket.close(code=4401)
        return False

    return True


@asynccontextmanager
async def lifespan(_):
    yield
    await terminal.stop()


app = FastAPI(title="BCSFE Web Console", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")


@app.get("/")
async def home():
    return FileResponse(FRONTEND / "index.html")


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/api/status")
async def status(x_access_key: str | None = Header(default=None)):
    check_access_key(x_access_key)
    return {"ready": is_bcsfe_installed(), "busy": session_busy}


@app.websocket("/ws")
async def terminal_socket(websocket: WebSocket):
    global session_busy

    if not await authenticate_websocket(websocket):
        return

    if not is_bcsfe_installed():
        await send_error(websocket, "서버에서 BCSFE를 찾을 수 없습니다.", 1011)
        return

    async with session_lock:
        already_busy = session_busy
        if not already_busy:
            session_busy = True

    if already_busy:
        await send_error(websocket, "이미 다른 사용자가 실행 중입니다.", 4409)
        return

    try:
        await terminal.run(websocket)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("BCSFE 실행 중 오류가 발생했습니다.")
        try:
            await send_error(websocket, "실행 중 오류가 발생했습니다. 서버 로그를 확인해 주세요.", 1011)
        except Exception:
            pass
    finally:
        await terminal.stop()
        async with session_lock:
            session_busy = False


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
