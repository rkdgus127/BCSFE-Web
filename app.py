import asyncio
import importlib.util
import os
import secrets
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
DATA = Path(os.getenv("BCSFE_DATA_DIR", ROOT / "data"))
WORKSPACE = DATA / "workspace"
ACCESS_KEY = os.getenv("BCSFE_WEB_KEY", "").strip()
PORT = int(os.getenv("PORT", "8000"))

WORKSPACE.mkdir(parents=True, exist_ok=True)

session = {
    "process": None,
    "busy": False,
    "lock": asyncio.Lock(),
}


def check_access_key(value):
    if not ACCESS_KEY:
        raise HTTPException(status_code=503, detail="서버 접속 코드가 설정되지 않았습니다.")
    if not value or not secrets.compare_digest(value, ACCESS_KEY):
        raise HTTPException(status_code=401, detail="접속 코드가 올바르지 않습니다.")


async def stop_process(process):
    if process.returncode is not None:
        return

    process.terminate()
    try:
        await asyncio.wait_for(process.wait(), timeout=3)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()


async def send(websocket, kind, data):
    await websocket.send_json({"type": kind, "data": data})


async def run_bcsfe():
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


async def read_output(websocket, process):
    while chunk := await process.stdout.read(4096):
        await send(websocket, "output", chunk.decode("utf-8", errors="replace"))

    await send(websocket, "exit", str(await process.wait()))


async def read_input(websocket, process):
    while True:
        message = await websocket.receive_json()
        if not isinstance(message, dict):
            continue

        if message.get("type") == "stop":
            await stop_process(process)
            return

        if message.get("type") == "input" and process.returncode is None:
            value = str(message.get("data", ""))[:4096]
            process.stdin.write(value.encode("utf-8") + b"\n")
            await process.stdin.drain()


async def run_terminal(websocket):
    process = await run_bcsfe()
    session["process"] = process
    await send(websocket, "status", "BCSFE 실행 중")

    tasks = {
        asyncio.create_task(read_output(websocket, process)),
        asyncio.create_task(read_input(websocket, process)),
    }

    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await stop_process(process)


@asynccontextmanager
async def lifespan(_):
    yield
    process = session["process"]
    if process and process.returncode is None:
        await stop_process(process)


app = FastAPI(lifespan=lifespan)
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
    return {
        "ready": importlib.util.find_spec("bcsfe") is not None,
        "busy": session["busy"],
    }


@app.websocket("/ws")
async def terminal(websocket: WebSocket):
    key = websocket.query_params.get("key")
    if not ACCESS_KEY or not key or not secrets.compare_digest(key, ACCESS_KEY):
        await websocket.close(code=4401)
        return

    await websocket.accept()

    async with session["lock"]:
        if session["busy"]:
            await send(websocket, "error", "이미 다른 사용자가 실행 중입니다.")
            await websocket.close(code=4409)
            return

        if importlib.util.find_spec("bcsfe") is None:
            await send(websocket, "error", "BCSFE를 불러올 수 없습니다.")
            await websocket.close(code=1011)
            return

        session["busy"] = True

    try:
        await run_terminal(websocket)
    except WebSocketDisconnect:
        pass
    except Exception as error:
        try:
            await send(websocket, "error", f"실행 오류: {error}")
        except Exception:
            pass
    finally:
        session["process"] = None
        session["busy"] = False


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
