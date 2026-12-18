"""Project Miku: point her brain at NVIDIA's Nemotron API (or any OpenAI-compatible server) from brain/.env.

Everything comes from brain/.env (git-ignored; template: .env.example). Nothing is hard-coded but the default address:

    NVIDIA_API_KEY=nvapi-...                     your key from build.nvidia.com (never commit it, never paste it in chat)
    MIKU_LLM_BASE_URL=https://integrate.api.nvidia.com/v1      (the default)
    MIKU_LLM_MODEL=<model id>                    the model for all four roles (run `list` to see the ids)
    MIKU_LLM_MODEL_SURFACE=<model id>            optional, per role: SURFACE, DEEP, REFLECTION, MEMORY_WRITE
    MIKU_LLM_THINKING=off                        off: ask the model not to think out loud (faster replies); on; default

Run it with her brain's Python, from her folder, while she is stopped:

    envs\\brain\\Scripts\\python.exe scripts\\miku_brain.py list     the models the server offers
    envs\\brain\\Scripts\\python.exe scripts\\miku_brain.py test     one short call per model: reachable? how fast?
    envs\\brain\\Scripts\\python.exe scripts\\miku_brain.py apply    write config/openai_compat.json, copy the key to
                                                                     OPENAI_COMPAT_API_KEY and select the models

`apply` writes only git-ignored files and the "selections" of config/llm_roles.json (model ids, no secrets).
The key is never printed: only its last four characters.
"""
import argparse
import json
import os
import re
import socket
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / "brain" / ".env"
COMPAT_FILE = ROOT / "config" / "openai_compat.json"
ROLES_FILE = ROOT / "config" / "llm_roles.json"
DEFAULT_BASE = "https://integrate.api.nvidia.com/v1"
ROLES = ("surface", "deep", "reflection", "memory_write")
KEY_RE = re.compile(r"""(?:(?!["#$'\\`])[\x21-\x7e]){1,1024}""")     # what brain/f_compat.py accepts in brain/.env
BRAIN_PORT = 5202


class Problem(Exception):
    """A failure with a message the person can act on."""


def read_env(path=None):
    path = path or ENV_FILE
    out = {}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return out
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out[name.strip()] = value
    return out


def set_env_value(name, value, path=None):
    """Set NAME=value in brain/.env, keeping every other line as it is."""
    path = path or ENV_FILE
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    done = False
    for i, line in enumerate(lines):
        if re.match(rf"\s*{re.escape(name)}\s*=", line):
            lines[i] = f"{name}={value}"
            done = True
    if not done:
        lines.append(f"{name}={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def settings(env=None):
    env = read_env() if env is None else env
    get = lambda name: (os.environ.get(name) or env.get(name) or "").strip()
    base = (get("MIKU_LLM_BASE_URL") or DEFAULT_BASE).rstrip("/")
    if urlsplit(base).scheme != "https" and urlsplit(base).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise Problem(f"MIKU_LLM_BASE_URL must be an https address (or a server on this PC): {base}")
    key = get("NVIDIA_API_KEY") or get("OPENAI_COMPAT_API_KEY")
    default = get("MIKU_LLM_MODEL")
    models = {role: get("MIKU_LLM_MODEL_" + role.upper()) or default for role in ROLES}
    thinking = (get("MIKU_LLM_THINKING") or "off").lower()
    if thinking not in ("off", "on", "default"):
        raise Problem("MIKU_LLM_THINKING must be off, on or default")
    return {"base": base, "key": key, "models": models, "thinking": thinking}


def need_key(cfg):
    if not cfg["key"]:
        raise Problem(f"No API key: put NVIDIA_API_KEY=... in {ENV_FILE} (get one at build.nvidia.com; never paste it "
                      "into a chat or commit it).")
    if not KEY_RE.fullmatch(cfg["key"]):
        raise Problem("The API key in brain/.env has a space or a character a key cannot contain ($ # \" ' ` \\).")


def need_models(cfg):
    missing = [role for role, model in cfg["models"].items() if not model]
    if missing:
        raise Problem(f"No model for {', '.join(missing)}: set MIKU_LLM_MODEL=<model id> in {ENV_FILE} "
                      "(run `miku_brain.py list` to see the ids).")


def explain(error, base, model=None):
    """A failed call, in words: what went wrong and what to do."""
    host = urlsplit(base).hostname
    if isinstance(error, HTTPError):
        body = ""
        try:
            body = error.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
        if error.code in (401, 403):
            return f"{host} refused the API key (HTTP {error.code}): check NVIDIA_API_KEY in brain/.env."
        if error.code == 404:
            return (f"{host} does not know the model {model!r} (HTTP 404): run `miku_brain.py list` and fix "
                    "MIKU_LLM_MODEL in brain/.env." if model else f"{base} answered HTTP 404: check MIKU_LLM_BASE_URL.")
        if error.code == 429:
            return f"{host} is rate-limiting this key (HTTP 429): wait a minute and try again."
        return f"{host} answered HTTP {error.code}: {body.strip() or error.reason}"
    reason = getattr(error, "reason", error)
    if isinstance(reason, socket.gaierror):
        return f"Cannot find {host}: no internet connection, or DNS is blocked. Check your connection."
    if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in str(reason):
        return f"{host} did not answer in time: check your internet connection, firewall or proxy."
    return f"Cannot reach {host} ({reason}): check your internet connection, firewall or proxy."


def call(base, path, key, body=None, timeout=60):
    headers = {"Accept": "application/json", "User-Agent": "ProjectMiku/1"}
    if key:
        headers["Authorization"] = "Bearer " + key
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    return urlopen(Request(base + path, data=data, headers=headers), timeout=timeout)


def list_models(cfg, needle):
    try:
        with call(cfg["base"], "/models", cfg["key"], timeout=20) as response:
            data = json.loads(response.read()).get("data") or []
    except (HTTPError, URLError, OSError) as error:
        raise Problem(explain(error, cfg["base"])) from None
    ids = sorted(str(m.get("id")) for m in data if isinstance(m, dict) and m.get("id"))
    return [i for i in ids if needle.lower() in i.lower()] if needle else ids


def chat_extra(cfg):
    if cfg["thinking"] == "off":
        return {"chat_template_kwargs": {"enable_thinking": False}}
    if cfg["thinking"] == "on":
        return {"chat_template_kwargs": {"enable_thinking": True}}
    return {}


def test_model(cfg, model):
    """One streamed call; seconds to the first text and to the end, and the reply."""
    body = {"model": model, "stream": True, "max_tokens": 60, "temperature": 0.6,
            "messages": [{"role": "system", "content": "You are Miku, a snarky anime girl. Answer in one short sentence."},
                         {"role": "user", "content": "Hey Miku, can you hear me?"}], **chat_extra(cfg)}
    t0 = time.perf_counter()
    first, text = None, []
    try:
        with call(cfg["base"], "/chat/completions", cfg["key"], body, timeout=90) as response:
            for raw in response:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    delta = (json.loads(payload).get("choices") or [{}])[0].get("delta") or {}
                except ValueError:
                    continue
                piece = delta.get("content")
                if piece:
                    if first is None:
                        first = time.perf_counter() - t0
                    text.append(piece)
    except HTTPError as error:
        if error.code == 400 and chat_extra(cfg):
            raise Problem(f"{model} refused chat_template_kwargs (HTTP 400): set MIKU_LLM_THINKING=default in "
                          "brain/.env and run this again.") from None
        raise Problem(explain(error, cfg["base"], model)) from None
    except (URLError, OSError) as error:
        raise Problem(explain(error, cfg["base"], model)) from None
    return first, time.perf_counter() - t0, "".join(text).strip()


def brain_running():
    try:
        with socket.create_connection(("127.0.0.1", BRAIN_PORT), timeout=0.5):
            return True
    except OSError:
        return False


def apply(cfg, force=False):
    need_key(cfg)
    need_models(cfg)
    if brain_running() and not force:
        raise Problem("Project Miku is running: stop her first (Stop_ProjectMiku.bat), then run this again.")
    if not ROLES_FILE.exists():     # not in git: the launcher makes it from config/defaults/ on her first run
        ROLES_FILE.write_bytes((ROLES_FILE.parent / "defaults" / ROLES_FILE.name).read_bytes())
    roles = json.loads(ROLES_FILE.read_text(encoding="utf-8-sig"))
    entries = []
    for model in dict.fromkeys(cfg["models"].values()):
        entry = {"name": model}
        entry.update(chat_extra(cfg))
        entries.append(entry)
    COMPAT_FILE.write_text(json.dumps({"base_url": cfg["base"], "key_base_url": cfg["base"], "models": entries},
                                      indent=2) + "\n", encoding="utf-8")
    if read_env().get("OPENAI_COMPAT_API_KEY") != cfg["key"]:
        set_env_value("OPENAI_COMPAT_API_KEY", cfg["key"])
    roles["selections"] = {role: f"{role}:compat:{cfg['models'][role]}" for role in ROLES}
    ROLES_FILE.write_text(json.dumps(roles, ensure_ascii=False) + "\n", encoding="utf-8")
    return roles["selections"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=("list", "test", "apply"))
    ap.add_argument("--filter", default="nemotron", help="list: only ids containing this (default nemotron; '' = all)")
    ap.add_argument("--force", action="store_true", help="apply: even while she is running (she keeps the old models "
                                                         "until she restarts)")
    args = ap.parse_args(argv)
    try:
        cfg = settings()
        print(f"[miku-brain] server {cfg['base']} · key " + (f"…{cfg['key'][-4:]}" if cfg["key"] else "missing"))
        if args.command == "list":
            for model_id in list_models(cfg, args.filter):
                print("  " + model_id)
        elif args.command == "test":
            need_key(cfg)
            need_models(cfg)
            for model in dict.fromkeys(cfg["models"].values()):
                roles = [r for r, m in cfg["models"].items() if m == model]
                first, total, reply = test_model(cfg, model)
                shown = reply if len(reply) <= 160 else reply[:157] + "..."
                print(f"  OK {model} ({', '.join(roles)}): first text after "
                      + (f"{first:.2f} s" if first is not None else "— (no text)") + f", done after {total:.2f} s")
                print(f"     reply: {shown!r}")
                if not reply:
                    print("     !! the model answered with no text: with MIKU_LLM_THINKING=on/default it may have spent "
                          "its tokens thinking")
        else:
            picks = apply(cfg, args.force)
            for role, key in picks.items():
                print(f"  {role:<13} {key}")
            print("[miku-brain] saved: config/openai_compat.json, brain/.env (OPENAI_COMPAT_API_KEY), "
                  "config/llm_roles.json selections. Start her with Start_ProjectMiku.bat.")
    except Problem as problem:
        print(f"[miku-brain] !! {problem}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
