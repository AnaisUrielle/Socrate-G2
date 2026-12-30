"""How simulators reach a /chat service: in-process (fast, CI) or real HTTP server."""
from __future__ import annotations

import threading
import time
from typing import Optional

import httpx


class InProcessEndpoint:
    """Calls the FastAPI app directly (no network, no port)."""

    url: Optional[str] = None

    def __init__(self, app) -> None:
        from fastapi.testclient import TestClient

        self.client = TestClient(app, raise_server_exceptions=False)

    def close(self) -> None:
        self.client.close()


class ServedEndpoint:
    """Serves the app on 127.0.0.1 (random port): needed by simulators that take an `engine_url`."""

    def __init__(self, app) -> None:
        import uvicorn

        self._server = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()
        deadline = time.time() + 15
        while not self._server.started:
            if time.time() > deadline or not self._thread.is_alive():
                raise RuntimeError("the local /chat server did not start")
            time.sleep(0.05)
        port = self._server.servers[0].sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        self.client = httpx.Client(base_url=self.url, timeout=60.0)

    def close(self) -> None:
        self.client.close()
        self._server.should_exit = True
        self._thread.join(timeout=10)
