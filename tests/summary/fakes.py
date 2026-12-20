import json
import socket
import threading
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


@dataclass
class FakeOllama:
    lines: list[dict[str, Any]] = field(default_factory=list)
    status: int = 200
    requests: list[dict[str, Any]] = field(default_factory=list)
    url: str = ""
    tags: dict[str, Any] = field(default_factory=dict)
    json_reply: str = '{"title": "Nimbus ships Friday", "tags": ["nimbus", "Release Plan"]}'


def reply(*parts: str, done_reason: str = "stop", prompt_tokens: int = 120, output_tokens: int = 30) -> list[dict]:
    chunks: list[dict[str, Any]] = [{"message": {"role": "assistant", "content": p}, "done": False} for p in parts]
    chunks.append(
        {
            "message": {"role": "assistant", "content": ""},
            "done": True,
            "done_reason": done_reason,
            "prompt_eval_count": prompt_tokens,
            "eval_count": output_tokens,
        }
    )
    return chunks


@contextmanager
def fake_ollama(fake: FakeOllama) -> Generator[FakeOllama]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            fake.requests.append({"path": self.path, **json.loads(body)})
            self.send_response(fake.status)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            lines = reply(fake.json_reply) if "format" in fake.requests[-1] and fake.status == 200 else fake.lines
            for line in lines:
                self.wfile.write(json.dumps(line).encode() + b"\n")
                self.wfile.flush()

        def do_GET(self) -> None:
            fake.requests.append({"path": self.path})
            self.send_response(fake.status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(fake.tags).encode())

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fake.url = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
    thread.start()
    try:
        yield fake
    finally:
        server.shutdown()
        server.server_close()


def closed_port_url() -> str:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"
