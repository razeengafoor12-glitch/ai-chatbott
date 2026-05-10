import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
INDEX_FILE = BASE_DIR / "index.html"


def load_env(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        key, sep, value = line.partition("=")
        if not sep:
            continue

        key = key.strip()
        value = value.strip()
        if key and key not in os.environ:
            os.environ[key] = value


def extract_output_text(data: dict) -> str:
    text = data.get("output_text")
    if isinstance(text, str) and text.strip():
        return text.strip()

    parts = []
    for item in data.get("output", []):
        content = item.get("content") if isinstance(item, dict) else None
        if not isinstance(content, list):
            continue

        for chunk in content:
            if isinstance(chunk, dict) and chunk.get("type") == "output_text":
                piece = chunk.get("text")
                if isinstance(piece, str):
                    parts.append(piece)

    return "\n".join(parts).strip()


def call_openai(message: str, history: list[dict]) -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing OPENAI_API_KEY. Add it in your .env file.")

    model = os.environ.get("OPENAI_MODEL", "gpt-5.4-mini")
    instructions = os.environ.get("OPENAI_SYSTEM_PROMPT", "You are a helpful AI assistant.")

    payload = {
        "model": model,
        "input": [
            {"role": "developer", "content": instructions},
            *history,
            {"role": "user", "content": message},
        ],
    }

    req = Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urlopen(req, timeout=90) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
            message = parsed.get("error", {}).get("message")
        except json.JSONDecodeError:
            message = None
        raise RuntimeError(message or f"OpenAI request failed with status {exc.code}.") from exc
    except URLError as exc:
        raise RuntimeError(f"Network error: {exc.reason}") from exc

    text = extract_output_text(data)
    return text or "I could not generate a response."


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.serve_index()
            return

        if self.path == "/health":
            self.send_json(200, {"ok": True})
            return

        self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/api/chat":
            self.send_json(404, {"error": "Not found"})
            return

        try:
            raw_length = self.headers.get("Content-Length", "0")
            length = int(raw_length)
            if length > 1_000_000:
                raise RuntimeError("Request too large.")

            raw_body = self.rfile.read(length).decode("utf-8") if length else "{}"
            body = json.loads(raw_body)

            message = str(body.get("message", "")).strip()
            if not message:
                self.send_json(400, {"error": "Message is required."})
                return

            history_input = body.get("history", [])
            history = []
            if isinstance(history_input, list):
                for item in history_input[-12:]:
                    if not isinstance(item, dict):
                        continue
                    role = item.get("role")
                    content = item.get("content")
                    if role in ("user", "assistant") and isinstance(content, str):
                        history.append({"role": role, "content": content[:2000]})

            reply = call_openai(message, history)
            self.send_json(200, {"reply": reply})
        except json.JSONDecodeError:
            self.send_json(400, {"error": "Invalid JSON body."})
        except Exception as exc:
            self.send_json(500, {"error": str(exc)})

    def serve_index(self):
        if not INDEX_FILE.exists():
            self.send_json(500, {"error": "index.html not found."})
            return

        html = INDEX_FILE.read_text(encoding="utf-8")
        body = html.encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    load_env(BASE_DIR / ".env")
    port = int(os.environ.get("PORT", "3000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"AI app running on http://localhost:{port}")
    server.serve_forever()
