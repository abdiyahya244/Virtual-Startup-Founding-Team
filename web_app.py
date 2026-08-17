import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from llm_client import LLMError, build_llm_client
from orchestrator import OrchestrationError, StartupOrchestrator


ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"


def run_startup_idea(startup_idea: str, max_revisions: int = 3, max_agent_turns: int = 15) -> dict:
    events = []
    orchestrator = StartupOrchestrator(build_llm_client(), ROOT / "agents")
    state = orchestrator.run(
        startup_idea,
        max_revisions=max_revisions,
        max_agent_turns=max_agent_turns,
        verbose=False,
        event_callback=events.append,
    )
    return {
        "state": state.to_context(),
        "events": events,
    }


def resolve_static_path(requested: str) -> Path | None:
    if not requested.startswith("static/"):
        return None

    path = (ROOT / requested).resolve()
    static_root = STATIC_DIR.resolve()
    if path == static_root or static_root not in path.parents:
        return None
    return path


class StartupRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/":
            self._send_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
            return

        requested = unquote(self.path.lstrip("/"))
        file_path = resolve_static_path(requested)
        if file_path:
            self._send_file(file_path, self._content_type(file_path))
            return

        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        if self.path != "/api/run":
            self._send_json({"error": "Not found"}, status=404)
            return

        try:
            payload = self._read_json()
            startup_idea = str(payload.get("startup_idea", "")).strip()
            max_revisions = int(payload.get("max_revisions", 3))
            max_agent_turns = int(payload.get("max_agent_turns", 15))

            if not startup_idea:
                self._send_json({"error": "Startup idea is required."}, status=400)
                return

            result = run_startup_idea(startup_idea, max_revisions=max_revisions, max_agent_turns=max_agent_turns)
            self._send_json(result)
        except LLMError as exc:
            self._send_json({"error": str(exc)}, status=500)
        except OrchestrationError as exc:
            self._send_json({"error": str(exc)}, status=500)
        except Exception as exc:
            self._send_json({"error": f"Unexpected server error: {exc}"}, status=500)

    def log_message(self, format: str, *args) -> None:
        return

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def _send_json(self, data: dict, status: int = 200) -> None:
        body = json.dumps(data, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, content_type: str) -> None:
        if not path.exists() or not path.is_file():
            self._send_json({"error": "File not found"}, status=404)
            return

        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _content_type(self, path: Path) -> str:
        if path.suffix == ".css":
            return "text/css; charset=utf-8"
        if path.suffix == ".js":
            return "application/javascript; charset=utf-8"
        return "text/plain; charset=utf-8"


def main() -> None:
    host = "127.0.0.1"
    port = 8000
    server = ThreadingHTTPServer((host, port), StartupRequestHandler)
    print(f"Frontend running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    server.serve_forever()


if __name__ == "__main__":
    main()
