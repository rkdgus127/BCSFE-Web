import asyncio
import os
import sys
from pathlib import Path

from fastapi import WebSocket


MAX_INPUT_LENGTH = 4096


class BCSFETerminal:
    def __init__(self, workspace: Path):
        self.workspace = workspace
        self.process = None

    async def start(self):
        env = os.environ.copy()
        env.update({
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
            "TERM": "xterm-256color",
        })

        self.process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-u",
            "-m",
            "bcsfe",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=self.workspace,
            env=env,
        )
        return self.process

    async def stop(self):
        process = self.process
        if process is None:
            return

        if process.returncode is None:
            try:
                process.terminate()
                await asyncio.wait_for(process.wait(), timeout=3)
            except ProcessLookupError:
                pass
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()

        self.process = None

    async def send_output(self, websocket: WebSocket, process):
        while chunk := await process.stdout.read(4096):
            await websocket.send_json({
                "type": "output",
                "data": chunk.decode("utf-8", errors="replace"),
            })

        await websocket.send_json({
            "type": "exit",
            "data": str(await process.wait()),
        })

    async def receive_input(self, websocket: WebSocket, process):
        while True:
            message = await websocket.receive_json()
            if not isinstance(message, dict):
                continue

            if message.get("type") == "stop":
                return

            if message.get("type") != "input" or process.returncode is not None:
                continue

            value = str(message.get("data", ""))[:MAX_INPUT_LENGTH]
            process.stdin.write(value.encode("utf-8") + b"\n")
            await process.stdin.drain()

    async def run(self, websocket: WebSocket):
        process = await self.start()
        await websocket.send_json({"type": "status", "data": "BCSFE 실행 중"})

        tasks = {
            asyncio.create_task(self.send_output(websocket, process)),
            asyncio.create_task(self.receive_input(websocket, process)),
        }

        try:
            done, pending = await asyncio.wait(
                tasks,
                return_when=asyncio.FIRST_COMPLETED,
            )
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
            await self.stop()
