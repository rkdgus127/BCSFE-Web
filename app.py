from __future__ import annotations

import asyncio
import importlib.util
import os
import secrets
import socket
import sys
import uuid

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import (
    FastAPI,
    File,
    Header,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles


ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
UPLOADS = ROOT / "uploads"
WORKSPACE = ROOT / "workspace"

UPLOAD_LIMIT = 20 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024
MAX_FILENAME_LENGTH = 120
MAX_INPUT_LENGTH = 4096

VERSION = "0.1.1"
HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "8765"))

ACCESS_KEY = (
    os.environ.get("BCSFE_WEB_KEY", "").strip()
    or secrets.token_urlsafe(9)
)

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("BCSFE_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

UPLOADS.mkdir(parents=True, exist_ok=True)
WORKSPACE.mkdir(parents=True, exist_ok=True)


runtime: dict[str, Any] = {
    "busy": False,
    "process": None,
    "guard": asyncio.Lock(),
}


def get_lan_ip() -> str:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("192.0.2.1", 80))
            return str(sock.getsockname()[0])
        except OSError:
            return "127.0.0.1"


def is_bcsfe_available() -> bool:
    return importlib.util.find_spec("bcsfe") is not None


def check_key(value: str | None) -> None:
    if not value or not secrets.compare_digest(value, ACCESS_KEY):
        raise HTTPException(
            status_code=401,
            detail="인증 코드가 올바르지 않습니다.",
        )


def sanitize_filename(filename: str | None) -> str:
    name = Path(filename or "save-file").name

    name = "".join(
        char
        for char in name
        if char.isalnum() or char in "._- "
    ).strip()

    name = name[:MAX_FILENAME_LENGTH].strip()

    return name or "save-file"


async def stop_process(process: asyncio.subprocess.Process) -> None:
    if process.returncode is not None:
        return

    try:
        process.terminate()
        await asyncio.wait_for(process.wait(), timeout=3)

    except asyncio.TimeoutError:
        process.kill()
        await process.wait()

    except ProcessLookupError:
        pass


async def send_message(
    websocket: WebSocket,
    message_type: str,
    data: str,
) -> None:
    await websocket.send_json({
        "type": message_type,
        "data": data,
    })


async def upload_stream(file: UploadFile, destination: Path) -> int:
    size = 0

    try:
        with destination.open("wb") as output:
            while chunk := await file.read(CHUNK_SIZE):
                size += len(chunk)

                if size > UPLOAD_LIMIT:
                    raise HTTPException(
                        status_code=413,
                        detail="파일 크기는 20MB 이하만 가능합니다.",
                    )

                output.write(chunk)

        return size

    except BaseException:
        destination.unlink(missing_ok=True)
        raise

    finally:
        await file.close()


async def create_bcsfe_process() -> asyncio.subprocess.Process:
    env = os.environ.copy()

    env.update({
        "PYTHONUNBUFFERED": "1",
        "PYTHONIOENCODING": "utf-8",
        "TERM": "xterm-256color",
    })

    return await asyncio.create_subprocess_exec(
        sys.executable,
        "-u",
        "-m",
        "bcsfe",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        cwd=WORKSPACE,
        env=env,
    )


async def acquire_runtime() -> bool:
    async with runtime["guard"]:
        if runtime["busy"]:
            return False

        if not is_bcsfe_available():
            return False

        runtime["busy"] = True
        return True


async def release_runtime() -> None:
    async with runtime["guard"]:
        runtime["process"] = None
        runtime["busy"] = False


async def read_process_output(
    websocket: WebSocket,
    process: asyncio.subprocess.Process,
) -> None:
    if process.stdout is None:
        return

    while chunk := await process.stdout.read(4096):
        await send_message(
            websocket,
            "output",
            chunk.decode("utf-8", errors="replace"),
        )

    code = await process.wait()

    await send_message(
        websocket,
        "exit",
        str(code),
    )


async def read_websocket_input(
    websocket: WebSocket,
    process: asyncio.subprocess.Process,
) -> None:
    while True:
        message = await websocket.receive_json()

        if not isinstance(message, dict):
            continue

        message_type = message.get("type")

        if message_type == "input":
            if process.stdin is None or process.returncode is not None:
                continue

            value = str(message.get("data", ""))[:MAX_INPUT_LENGTH]

            process.stdin.write(
                value.encode("utf-8") + b"\n"
            )

            await process.stdin.drain()

        elif message_type == "stop":
            await stop_process(process)
            return


async def run_terminal(websocket: WebSocket) -> None:
    process = await create_bcsfe_process()

    runtime["process"] = process

    await send_message(
        websocket,
        "status",
        "BCSFE 실행 중",
    )

    output_task = asyncio.create_task(
        read_process_output(websocket, process)
    )

    input_task = asyncio.create_task(
        read_websocket_input(websocket, process)
    )

    tasks = {output_task, input_task}

    try:
        done, pending = await asyncio.wait(
            tasks,
            return_when=asyncio.FIRST_COMPLETED,
        )

        for task in pending:
            task.cancel()

        await asyncio.gather(
            *pending,
            return_exceptions=True,
        )

        for task in done:
            task.result()

    finally:
        for task in tasks:
            if not task.done():
                task.cancel()

        await asyncio.gather(
            *tasks,
            return_exceptions=True,
        )

        await stop_process(process)


@asynccontextmanager
async def lifespan(_: FastAPI):
    print("\nBCSFE Web Console")
    print(f"로컬 접속: http://127.0.0.1:{PORT}")
    print(f"같은 Wi-Fi 접속: http://{get_lan_ip()}:{PORT}")
    print(f"접속 코드: {ACCESS_KEY}")
    print("외부 인터넷에 포트를 공개하지 마세요.\n")

    yield

    process = runtime["process"]

    if process and process.returncode is None:
        await stop_process(process)


app = FastAPI(
    title="BCSFE Web Console",
    version=VERSION,
    lifespan=lifespan,
)


if ALLOWED_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=[
            "Content-Type",
            "X-Access-Key",
        ],
    )


app.mount(
    "/assets",
    StaticFiles(directory=FRONTEND / "assets"),
    name="assets",
)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(FRONTEND / "index.html")


@app.get("/config.js")
async def config() -> FileResponse:
    return FileResponse(
        FRONTEND / "config.js",
        media_type="application/javascript",
    )


@app.get("/api/status")
async def status(
    x_access_key: str | None = Header(default=None),
) -> JSONResponse:
    check_key(x_access_key)

    return JSONResponse({
        "ready": is_bcsfe_available(),
        "busy": runtime["busy"],
        "version": VERSION,
    })


@app.post("/api/upload")
async def upload_file(
    file: UploadFile = File(...),
    x_access_key: str | None = Header(default=None),
) -> JSONResponse:
    check_key(x_access_key)

    filename = sanitize_filename(file.filename)

    destination = UPLOADS / (
        f"{uuid.uuid4().hex}_{filename}"
    )

    size = await upload_stream(
        file,
        destination,
    )

    return JSONResponse({
        "name": filename,
        "path": str(destination.resolve()),
        "size": size,
    })


@app.websocket("/ws")
async def terminal(websocket: WebSocket) -> None:
    key = websocket.query_params.get("key")

    if not key or not secrets.compare_digest(key, ACCESS_KEY):
        await websocket.close(
            code=4401,
            reason="인증 코드가 올바르지 않습니다.",
        )
        return

    await websocket.accept()

    if not await acquire_runtime():
        if not is_bcsfe_available():
            await send_message(
                websocket,
                "error",
                "BCSFE 패키지를 찾을 수 없습니다. 서버 폴더에서 설치 명령을 실행해 주세요.",
            )

            await websocket.close(code=1011)
            return

        await send_message(
            websocket,
            "error",
            "이미 다른 브라우저에서 실행 중입니다.",
        )

        await websocket.close(code=4409)
        return

    try:
        await run_terminal(websocket)

    except WebSocketDisconnect:
        pass

    except Exception as exc:
        try:
            await send_message(
                websocket,
                "error",
                f"실행 오류: {exc}",
            )
        except Exception:
            pass

    finally:
        await release_runtime()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=HOST,
        port=PORT,
    )
