"""Project Miku: a stand-in for the hosted model, to time and test the voice loop without an API key.

It answers POST /v1/chat/completions on this PC with fixed lines in her reply formats, so what you measure with it is
everything except the model: voice activity detection, speech recognition, the brain's own work and the voice.

    envs\\brain\\Scripts\\python.exe scripts\\miku_mock_llm.py [--port 8765] [--delay-ms 0] [--log FILE]

Point her at it with MIKU_LLM_BASE_URL=http://127.0.0.1:8765/v1, any NVIDIA_API_KEY and MIKU_LLM_MODEL, then
scripts\\miku_brain.py apply (keep a copy of brain\\.env, config\\llm_roles.json and config\\openai_compat.json first:
apply rewrites them). Nothing leaves this PC.
"""
import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SURFACE = "status: ok\ntone: casual_playful\nmode: say\nreply: Hmm, okay senpai.\n"
DEEP = ('[casual_happy]"So, I was grinding ranked all afternoon."'
        '[casual_playful]"You totally missed the best play of my life, senpai."'
        '[casual_caring]"Anyway, how was your day?"')
ARGS = None


def pick(body):
    system = " ".join(str(m.get("content")) for m in body.get("messages") or [] if m.get("role") == "system")
    everything = json.dumps(body.get("messages"), ensure_ascii=False)
    if "status: ok / unfinished / not-for-me" in everything:
        return "surface", SURFACE
    if "register_emotion" in everything or "[casual_" in system:
        return "deep", DEEP
    return "other", "{}"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, data):
        raw = json.dumps(data).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self._json({"object": "list", "data": [{"id": "mock-nemotron", "object": "model"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        role, text = pick(body)
        if ARGS.log:
            with open(ARGS.log, "a", encoding="utf-8") as f:
                f.write(json.dumps({"t": time.time(), "role": role, "stream": bool(body.get("stream")),
                                    "system_chars": len(json.dumps(body.get("messages"), ensure_ascii=False))}) + "\n")
        time.sleep(ARGS.delay_ms / 1000)
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        if not body.get("stream"):
            self._json({"id": "mock", "object": "chat.completion", "model": body.get("model"), "usage": usage,
                        "choices": [{"index": 0, "finish_reason": "stop",
                                     "message": {"role": "assistant", "content": text}}]})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        try:
            for i in range(0, len(text), 8):
                chunk = {"id": "mock", "object": "chat.completion.chunk", "model": body.get("model"),
                         "choices": [{"index": 0, "delta": {"content": text[i:i + 8]}, "finish_reason": None}]}
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode("utf-8"))
                self.wfile.flush()
                time.sleep(0.01)
            last = {"id": "mock", "object": "chat.completion.chunk", "model": body.get("model"), "usage": usage,
                    "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
            self.wfile.write(f"data: {json.dumps(last)}\n\ndata: [DONE]\n\n".encode("utf-8"))
        except (BrokenPipeError, ConnectionError):
            pass        # she was interrupted and closed the stream


def main():
    global ARGS
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--delay-ms", type=int, default=0, help="wait this long before answering, to imitate a slow model")
    ap.add_argument("--log", help="append one line per request (role and size, never the text)")
    ARGS = ap.parse_args()
    print(f"[miku-mock] stand-in model on http://127.0.0.1:{ARGS.port}/v1 (nothing leaves this PC)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", ARGS.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
