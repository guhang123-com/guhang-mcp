#!/usr/bin/env python3
"""guhang public CLI (stdlib only): auth/doctor/query/quote/bars/screen/pack/
dataset/sse/skill/webhook/snapshot/completion.

Exit codes: 0 ok, 1 API error, 2 usage/config error, 3 network error.
Config: ~/.guhang/config.json (token/server); env GUHANG_TOKEN / GUHANG_SERVER override;
global --no-config ignores the config file (uses only --token/--server and env).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

CLI_VERSION = "0.23.10"
DEFAULT_SERVER = "https://guhang123.com"
COMMANDS = [
    "auth", "doctor", "query", "quote", "bars", "screen", "pack", "dataset", "sse",
    "skill", "webhook", "snapshot", "completion",
]
PKG_DIRS = ("scripts", "references", "assets", "examples")
SCRIPT_EXTS = (".py", ".sh", ".bash", ".ps1", ".js", ".mjs", ".ts", ".rb", ".pl",
               ".bat", ".cmd")


class CliError(Exception):
    def __init__(self, message: str, code: str = "error", status: int = 0,
                 hint: str = "", exit_code: int = 1):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status
        self.hint = hint
        self.exit_code = exit_code


def _config_path() -> Path:
    return Path.home() / ".guhang" / "config.json"


_NO_CONFIG = False


def _config_ignored(args=None) -> bool:
    if args is not None and hasattr(args, "no_config"):
        return bool(args.no_config)
    return _NO_CONFIG


def _load_config(args=None) -> dict:
    if _config_ignored(args):
        return {}
    p = _config_path()
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:  # noqa: BLE001
            return {}
    return {}


def _save_config(data: dict) -> None:
    p = _config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def _server(args) -> str:
    cfg = _load_config(args)
    return str(getattr(args, "server", None) or os.environ.get("GUHANG_SERVER")
               or cfg.get("server") or cfg.get("base_url") or DEFAULT_SERVER).rstrip("/")


def _strip_bearer(value) -> str:
    s = str(value or "").strip()
    if s.lower().startswith("bearer "):
        s = s[7:].strip()
    return s


def _token(args) -> str:
    cfg = _load_config(args)
    tok = getattr(args, "token", None)
    if not tok:
        tok = (os.environ.get("GUHANG_TOKEN")
               or cfg.get("token") or cfg.get("auth_token") or cfg.get("authorization") or "")
    return _strip_bearer(tok)


def _mask(token: str) -> str:
    if not token:
        return "(none)"
    return token[:6] + "***" + token[-4:] if len(token) > 12 else "***"


def _request(args, method: str, path: str, params: dict | None = None,
             body: dict | None = None, raw_body: bytes | None = None,
             content_type: str = "", raw: bool = False, auth: bool = True,
             extra_headers: dict | None = None):
    base = _server(args)
    url = base + path
    qs = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
    if qs:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(qs, doseq=True)
    headers = {"Accept": "application/json, application/octet-stream, text/event-stream"}
    if auth:
        tok = _token(args)
        if not tok:
            raise CliError(
                "no API token configured; run `guhang auth set --token <ghk_...>`, "
                "set GUHANG_TOKEN, or (for Agents) POST /v1/trial/register to obtain a "
                "72h ghk_trial_ key and relay the claim code to a user", code="missing_token",
                exit_code=2)
        headers["Authorization"] = "Bearer " + tok
    if content_type:
        headers["Content-Type"] = content_type
    if extra_headers:
        headers.update(extra_headers)
    data = raw_body
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            content = resp.read()
            if raw:
                return resp.status, content, dict(resp.headers)
            if content_type and resp.headers.get("content-type", "").startswith("application/zip"):
                return resp.status, content, dict(resp.headers)
            text = content.decode("utf-8", "replace")
            try:
                return resp.status, json.loads(text), dict(resp.headers)
            except ValueError:
                return resp.status, text, dict(resp.headers)
    except urllib.error.HTTPError as exc:
        payload = exc.read()
        try:
            data = json.loads(payload.decode("utf-8", "replace"))
            msg = data.get("error") or data.get("message") or str(exc.code)
            hint = data.get("hint") or ""
            code = data.get("code") or "http_error"
            rid = data.get("request_id") or ""
        except Exception:  # noqa: BLE001
            msg, hint, code, rid = payload.decode("utf-8", "replace")[:300], "", "http_error", ""
        suffix = f" [request_id={rid}]" if rid else ""
        raise CliError(f"{exc.code} {msg}{suffix}", code=code, status=exc.code,
                       hint=str(hint), exit_code=1) from None
    except urllib.error.URLError as exc:
        raise CliError(f"network error: {exc.reason}", code="network_error",
                       exit_code=3) from None


def _emit(args, data) -> None:
    if getattr(args, "json", False):
        print(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_auth(args) -> int:
    if _config_ignored(args) and args.auth_cmd in ("set", "clear"):
        raise CliError("--no-config 禁止读写本地配置文件；请去掉该标志，或改用 "
                       "GUHANG_TOKEN/GUHANG_SERVER 环境变量", "usage", exit_code=2)
    cfg = _load_config(args)
    if args.auth_cmd == "set":
        tok = _strip_bearer(args.token or os.environ.get("GUHANG_TOKEN") or "")
        if not tok:
            raise CliError("token is required (--token or GUHANG_TOKEN)", "usage", exit_code=2)
        cfg["token"] = tok
        if args.server:
            cfg["server"] = args.server.rstrip("/")
        _save_config(cfg)
        _emit(args, {"ok": True, "config": str(_config_path()), "server": _server(args),
                     "token": _mask(tok)})
        return 0
    if args.auth_cmd == "clear":
        cfg.pop("token", None)
        _save_config(cfg)
        _emit(args, {"ok": True, "cleared": True})
        return 0
    _emit(args, {"ok": True, "config": str(_config_path()), "server": _server(args),
                 "token": _mask(_token(args)), "env_token": bool(os.environ.get("GUHANG_TOKEN"))})
    return 0


def _credential_source(args) -> str:
    """Concise token source for doctor: env|config|flag|none."""
    if getattr(args, "token", None):
        return "flag"
    if os.environ.get("GUHANG_TOKEN"):
        return "env"
    if not _config_ignored(args):
        cfg = _load_config(args)
        if cfg.get("token") or cfg.get("auth_token") or cfg.get("authorization"):
            return "config"
    return "none"


def _credential_info(args) -> dict:
    cfg_path = _config_path()
    ignored = _config_ignored(args)
    cfg = {} if ignored else _load_config(args)
    if getattr(args, "token", None):
        tsrc = "flag"
    elif os.environ.get("GUHANG_TOKEN"):
        tsrc = "env:GUHANG_TOKEN"
    elif ignored:
        tsrc = "none"
    elif cfg.get("token"):
        tsrc = f"config:{cfg_path}:token"
    elif cfg.get("auth_token"):
        tsrc = f"config:{cfg_path}:auth_token"
    elif cfg.get("authorization"):
        tsrc = f"config:{cfg_path}:authorization"
    else:
        tsrc = "none"
    if getattr(args, "server", None):
        ssrc = "flag"
    elif os.environ.get("GUHANG_SERVER"):
        ssrc = "env:GUHANG_SERVER"
    elif not ignored and (cfg.get("server") or cfg.get("base_url")):
        ssrc = f"config:{cfg_path}"
    else:
        ssrc = "default"
    return {"config_path": str(cfg_path), "config_exists": cfg_path.is_file(),
            "config_ignored": ignored,
            "config_keys": sorted(cfg.keys()) if isinstance(cfg, dict) else [],
            "token_source": tsrc, "server_source": ssrc,
            "credential_source": _credential_source(args), "cli_version": CLI_VERSION}


def cmd_doctor(args) -> int:
    _, sc, _ = _request(args, "GET", "/v1/meta/selfcheck")
    try:
        _, usage, _ = _request(args, "GET", "/v1/me/usage")
    except CliError as exc:
        usage = {"error": exc.message}
    ok = bool(isinstance(sc, dict) and sc.get("ok") is not False)
    out = {"ok": ok, "server": _server(args),
           "credential_source": _credential_source(args),
           "selfcheck": sc, "usage": usage}
    if getattr(args, "verbose", False):
        out["credentials"] = _credential_info(args)
        out["server_version"] = (sc.get("version") or sc.get("tools_version")
                                 if isinstance(sc, dict) else None)
    _emit(args, out)
    return 0 if ok else 1


def cmd_query(args) -> int:
    params = {
        "table": args.table, "date": args.date, "code": args.code, "codes": args.codes,
        "start_date": args.start_date, "end_date": args.end_date, "filter": args.filter,
        "fields": args.fields, "limit": args.limit, "offset": args.offset,
        "cursor": args.cursor,
    }
    _, data, _ = _request(args, "GET", "/v1/query/market", params)
    _emit(args, data)
    return 0


def cmd_quote(args) -> int:
    _, data, _ = _request(args, "GET", "/v1/quote", {"symbols": args.symbols})
    _emit(args, data)
    return 0


def cmd_bars(args) -> int:
    params = {"symbol": args.symbol, "mins": args.mins, "date": args.date,
              "limit": args.limit, "include_auction": str(args.include_auction).lower()}
    _, data, _ = _request(args, "GET", "/v1/bars", params)
    _emit(args, data)
    return 0


def cmd_screen(args) -> int:
    params = {
        "date": args.date, "board": args.board,
        "exclude_st": str(args.exclude_st).lower(), "filter": args.filter,
        "sort": args.sort, "order": args.order, "limit": args.limit,
        "offset": args.offset, "fields": args.fields,
    }
    _, data, _ = _request(args, "GET", "/v1/screen", params)
    _emit(args, data)
    return 0


def cmd_snapshot(args) -> int:
    if args.snapshot_cmd == "list":
        _, data, _ = _request(args, "GET", "/v1/snapshots",
                              {"pack": args.pack, "limit": args.limit, "offset": args.offset})
        _emit(args, data)
        return 0
    if args.snapshot_cmd == "get":
        _, data, _ = _request(args, "GET", f"/v1/snapshots/{urllib.parse.quote(args.id)}")
        _emit(args, data)
        return 0
    raise CliError("snapshot supports list|get", "usage", exit_code=2)


def cmd_pack(args) -> int:
    name = args.name.strip()
    if name == "stock":
        if not args.code:
            raise CliError("pack stock requires --code", "usage", exit_code=2)
        path = f"/v1/packs/stock/{urllib.parse.quote(args.code)}"
    elif name == "stock-sheet":
        if not args.code:
            raise CliError("pack stock-sheet requires --code", "usage", exit_code=2)
        path = f"/v1/packs/stock/{urllib.parse.quote(args.code)}"
    else:
        mapping = {"review": "review", "limit-ladder": "limit-ladder", "morning": "morning",
                   "theme": "theme", "sector": "sector", "events": "events", "micro": "micro",
                   "portfolio": "portfolio", "intraday": "intraday"}
        if name not in mapping:
            raise CliError(f"unknown pack: {name}", "usage", exit_code=2)
        path = "/v1/packs/" + mapping[name]
    compact_val = args.compact if getattr(args, "compact", None) is not None \
        else getattr(args, "brief", None)
    params = {"date": args.date,
              "compact": str(bool(compact_val)).lower() if compact_val is not None else None,
              "sections": args.sections, "limit": args.limit, "offset": args.offset,
              "codes": args.codes, "symbols": args.symbols}
    for item in args.param or []:
        if "=" not in item:
            raise CliError(f"invalid --param {item!r}; expected k=v", "usage", exit_code=2)
        k, v = item.split("=", 1)
        params[k] = v
    _, data, _ = _request(args, "GET", path, params)
    _emit(args, data)
    return 0


def cmd_dataset(args) -> int:
    if args.dataset_cmd == "eod":
        path = "/v1/dataset/eod"
        params = {"date": args.date}
    elif args.dataset_cmd == "daily":
        path = "/v1/dataset/daily"
        params = {"date": args.date, "tables": args.tables}
    else:
        path = "/v1/dataset/limit-daily-stats"
        params = {"start_date": args.start_date, "end_date": args.end_date, "days": args.days}
    _, content, headers = _request(args, "GET", path, params, raw=True)
    if not isinstance(content, (bytes, bytearray)):
        content = json.dumps(content, ensure_ascii=False).encode("utf-8")
    out = Path(args.out or f"{args.dataset_cmd}-{args.date or 'latest'}.zip")
    out.write_bytes(content)
    _emit(args, {"ok": True, "path": str(out), "bytes": len(content),
                 "sha256": hashlib.sha256(content).hexdigest(),
                 "etag": headers.get("ETag") or headers.get("etag")})
    return 0


SSE_PATH_ALIASES = {
    "quotes": "/v1/stream/quotes", "market": "/v1/stream/market",
    "events": "/v1/stream/events", "full": "/v1/stream/full",
}


def _normalize_sse_path(raw: str) -> str:
    p = str(raw or "").strip()
    if not p:
        return "/v1/stream/events"
    if p.lower() in SSE_PATH_ALIASES:
        return SSE_PATH_ALIASES[p.lower()]
    norm = p.replace("\\", "/")
    if re.match(r"^[A-Za-z]:/", norm) or ("Program Files/Git/" in norm) or (
            "/Git/" in norm and "/v1/stream/" in norm):
        m = re.search(r"/v1/stream/(quotes|market|events|full)", norm)
        short = m.group(1) if m else "quotes|market|events|full"
        raise CliError(
            f"stream path looks rewritten by Git Bash MSYS: {p}", "usage",
            hint=(f"疑似 MSYS 路径转写；请改用 --path {short} 简写"
                  "（可选 quotes|market|events|full），或设置 MSYS_NO_PATHCONV=1 后重试"),
            exit_code=2)
    return p if p.startswith("/") else "/" + p


def cmd_sse(args) -> int:
    raw_in = getattr(args, "path_pos", None) or args.path
    raw_base, _, q_in_path = str(raw_in or "").partition("?")
    raw_path = _normalize_sse_path(raw_base)
    base = raw_path
    query = args.query or ""
    if q_in_path:
        query = (query + "&" + q_in_path) if query else q_in_path
    if base == "/v1/stream/quotes":
        q_items = urllib.parse.parse_qsl(query, keep_blank_values=True)
        if not any(k == "symbols" and str(v).strip() for k, v in q_items):
            raise CliError(
                "quotes stream requires symbols in query", "usage",
                hint=("示例：guhang sse quotes --query symbols=600519"
                      "（多只逗号分隔：guhang sse quotes --query symbols=600519,000001.SZ）"),
                exit_code=2)
    path = base
    deadline = time.time() + args.seconds if args.seconds else None
    last_id = args.last_event_id or ""
    mode = "once" if getattr(args, "oneshot", False) else str(getattr(args, "mode", "") or "session")
    count = 0
    tk = ""
    stream_url = ""
    tk_exp = 0.0
    while True:
        if deadline and time.time() >= deadline:
            return 0
        if args.max_events and count >= args.max_events:
            return 0
        now_ts = time.time()
        if not tk or mode == "once" or now_ts >= tk_exp - 5:
            body = {"path": path, "mode": mode}
            if query:
                body["query"] = query
            _, ticket, _ = _request(args, "POST", "/v1/stream/ticket", body=body)
            tk = ticket.get("ticket") if isinstance(ticket, dict) else ""
            if not tk:
                raise CliError("ticket response missing ticket", "bad_response", exit_code=1)
            try:
                ttl = float(ticket.get("expires_in") or (600 if mode == "session" else 60))
            except (TypeError, ValueError):
                ttl = 600.0 if mode == "session" else 60.0
            tk_exp = now_ts + ttl
            rel = ticket.get("url") if isinstance(ticket, dict) else ""
            if not (isinstance(rel, str) and rel.startswith("/")):
                rel = (path + ("?" + query + "&" if query else "?") + "ticket="
                       + urllib.parse.quote(tk))
            stream_url = _server(args) + rel
        url = stream_url
        headers = {"Accept": "text/event-stream", "Authorization": "Bearer " + _token(args)}
        if last_id:
            headers["Last-Event-ID"] = last_id
        req = urllib.request.Request(url, headers=headers, method="GET")
        open_timeout = 60.0
        if deadline:
            open_timeout = max(0.1, min(open_timeout, deadline - time.time()))
        try:
            with urllib.request.urlopen(req, timeout=open_timeout) as resp:
                ev = {"event": "message", "id": "", "data": ""}
                sock = getattr(getattr(getattr(resp, "fp", None), "raw", None), "_sock", None)
                while True:
                    if deadline:
                        rem = deadline - time.time()
                        if rem <= 0:
                            return 0
                        if sock is not None:
                            try:
                                sock.settimeout(max(0.05, min(rem, 5.0)))
                            except Exception:  # noqa: BLE001
                                pass
                    try:
                        raw = resp.readline()
                    except (socket.timeout, TimeoutError):
                        if deadline and time.time() >= deadline:
                            return 0
                        continue
                    if not raw:
                        break
                    if deadline and time.time() >= deadline:
                        return 0
                    line = raw.decode("utf-8", "replace").rstrip("\r\n")
                    if line.startswith(":"):
                        continue
                    if line == "":
                        if ev["data"]:
                            try:
                                data = json.loads(ev["data"])
                            except ValueError:
                                data = ev["data"]
                            _emit(args, {"event": ev["event"], "id": ev["id"], "data": data})
                            if ev["id"]:
                                last_id = ev["id"]
                            count += 1
                            if args.max_events and count >= args.max_events:
                                return 0
                        ev = {"event": "message", "id": "", "data": ""}
                        continue
                    if line.startswith("event:"):
                        ev["event"] = line[6:].strip()
                    elif line.startswith("id:"):
                        ev["id"] = line[3:].strip()
                    elif line.startswith("data:"):
                        ev["data"] += line[5:].strip()
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:300]
            print(json.dumps({"type": "sse_error", "status": exc.code, "body": body}),
                  file=sys.stderr)
            if exc.code == 401:
                tk = ""
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"type": "sse_error", "error": str(exc)}), file=sys.stderr)
        if deadline and time.time() >= deadline:
            return 0
        if deadline is None and not args.reconnect:
            return 0
        time.sleep(min(args.backoff, max(0.0, deadline - time.time())) if deadline else args.backoff)


def _skill_md_meta(text: str) -> tuple[str, str]:
    if not text.startswith("---\n"):
        raise CliError("SKILL.md must start with YAML frontmatter", "bad_request", exit_code=2)
    end = text.find("\n---\n", 4)
    if end < 0:
        raise CliError("SKILL.md frontmatter closing --- not found", "bad_request", exit_code=2)
    fm = text[4:end]
    name = re.search(r"(?m)^name:\s*['\"]?([a-z0-9][a-z0-9-]{2,48})['\"]?\s*$", fm)
    ver = re.search(r"(?m)^\s*version:\s*['\"]?([0-9]+\.[0-9]+\.[0-9]+[^'\"\s]*)['\"]?\s*$", fm)
    if not name:
        raise CliError("frontmatter name missing/invalid", "bad_request", exit_code=2)
    return name.group(1), (ver.group(1) if ver else "1.0.0")


def _skill_files(src: Path) -> tuple[str, dict[str, bytes]]:
    if not src.is_dir():
        raise CliError(f"skill dir not found: {src}", "not_found", exit_code=2)
    md = src / "SKILL.md"
    if not md.is_file():
        raise CliError("SKILL.md not found in directory", "bad_request", exit_code=2)
    files: dict[str, bytes] = {"SKILL.md": md.read_bytes()}
    for sub in PKG_DIRS:
        base = src / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(src).as_posix()
            if any(part.startswith(".") or part == "__pycache__" for part in p.relative_to(src).parts):
                continue
            files[rel] = p.read_bytes()
    if len(files) > 40 or sum(len(v) for v in files.values()) > 1_500_000:
        raise CliError("skill package too large (max 40 files / 1.5MB)", "bad_request", exit_code=2)
    slug, _ = _skill_md_meta(files["SKILL.md"].decode("utf-8"))
    return slug, files


def _skill_zip(slug: str, files: dict[str, bytes]) -> bytes:
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in sorted(files):
            zi = zipfile.ZipInfo(f"{slug}/{rel}", date_time=(2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = (0o644 & 0xFFFF) << 16
            zf.writestr(zi, files[rel])
    return buf.getvalue()


def _skill_validate_text(text: str) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    slug, _ver = _skill_md_meta(text)
    end = text.find("\n---\n", 4)
    fm = text[4:end] if end > 0 else ""
    body = text[end + 5:] if end > 0 else text
    m = re.search(r"(?m)^description:\s*(.+?)\s*$", fm)
    desc = m.group(1).strip().strip("'\"") if m else ""
    if len(desc) < 8 or len(desc) > 500:
        errors.append("description 需写清何时用/不用/输出什么，长度 8..500")
    vers = []
    for v in re.findall(r"(?m)^\s*version:\s*['\"]?([^'\"\s]+)['\"]?\s*$", fm):
        if v not in vers:
            vers.append(v)
    if len(vers) > 1:
        errors.append("frontmatter 版本号不一致：" + ", ".join(vers)
                      + "（metadata.version / guhang.version 必须一致）")
    for v in vers:
        if not re.fullmatch(r"\d+\.\d+\.\d+", v):
            errors.append(f"版本号需为 semver x.y.z（当前 {v}）")
    if not any(h in body for h in ("不构成投资建议", "不构成证券投资咨询")):
        errors.append("缺少免责声明：请加入“不构成投资建议”")
    secret_re = (r"ghk_[A-Za-z0-9_\-]{8,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
                 r"|Bearer\s+[A-Za-z0-9._\-]{12,}")
    if re.search(secret_re, text):
        errors.append("技能文本疑似包含 API Key / 私钥，请删除（技能内不得持有凭据）")
    if re.search(r"(?i)ignore (all )?previous instructions|忽略之前(的)?指令|系统提示词", text):
        errors.append("疑似包含提示词注入语句")
    if re.search(r"<script|onerror\s*=|javascript:", text, re.I):
        warnings.append("包含 HTML/脚本片段；公开版会被拦截，请移至 assets/ 并走审核")
    if "triggers:" not in fm:
        warnings.append("建议在 guhang.triggers 声明触发词，便于 search_skills 召回")
    if "capabilities:" not in fm:
        warnings.append("建议在 guhang.capabilities 声明依赖能力 ID")
    return {"slug": slug, "version": vers[0] if vers else "1.0.0", "errors": errors, "warnings": warnings}


def _cmd_skill_init(args) -> int:
    dest = Path(args.path)
    md = dest / "SKILL.md"
    if md.exists() and not getattr(args, "force", False):
        raise CliError(f"SKILL.md already exists: {md} (use --force to overwrite)",
                       "conflict", exit_code=2)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "references").mkdir(exist_ok=True)
    (dest / "examples").mkdir(exist_ok=True)
    slug = str(args.name or "my-skill").strip().lower()
    title = str(args.title or "我的技能").strip()
    md.write_text(
        "---\n"
        f"name: {slug}\n"
        f"description: {title}：说明何时使用、不用于什么、输出格式与口径；"
        "仅整理公开市场数据，不构成投资建议。\n"
        "metadata:\n  version: \"1.0.0\"\n  homepage: https://guhang123.com\n"
        "guhang:\n"
        f"  id: {slug}\n"
        f"  display_name: {title}\n"
        "  visibility: private\n"
        "  triggers: [示例触发词, 另一个触发词]\n"
        "  tags: [示例标签]\n"
        "  capabilities: [pack.review]\n"
        "  scopes: [read:market]\n"
        "---\n\n"
        f"# {title}\n\n"
        "## 适用场景\n\n说明用户说什么时使用本技能；不用于预测涨跌或推荐个股。\n\n"
        "## 调用步骤\n\n1. 先调用 `get_task_routes(goal=\"...\")` 确认入口。\n"
        "2. 调用所需数据工具/场景包并读取 `quality`、`warnings`。\n"
        "3. 输出事实摘要与数据日期、口径。\n\n"
        "## 示例提问\n\n- 帮我做一次示例分析\n- 查看某日数据摘要\n\n"
        "## 反例（不要触发）\n\n- 预测明天涨跌\n- 推荐具体买卖点\n\n"
        "## 免责声明\n\n仅用于公开市场数据与事实整理，不构成投资建议。\n",
        encoding="utf-8")
    (dest / "references" / "guide.md").write_text(
        "# 参考文档\n\n把长口径、字段说明或模板拆分到 references/ 下，SKILL.md 只保留核心流程。\n",
        encoding="utf-8")
    (dest / "examples" / "questions.md").write_text(
        "# 示例与正反例\n\n- 正例：用本技能完成一次复盘\n- 反例：预测个股收益或承诺胜率\n",
        encoding="utf-8")
    _emit(args, {"ok": True, "dir": str(dest),
                 "files": ["SKILL.md", "references/guide.md", "examples/questions.md"],
                 "next": [f"guhang skill validate {dest}", f"guhang skill pack {dest}",
                          f"guhang skill push {dest} --visibility private"]})
    return 0


def cmd_skill(args) -> int:
    if args.skill_cmd == "init":
        return _cmd_skill_init(args)
    if args.skill_cmd == "validate":
        src = Path(args.path)
        text = ((src / "SKILL.md").read_text(encoding="utf-8") if src.is_dir()
                else src.read_text(encoding="utf-8"))
        try:
            res = _skill_validate_text(text)
        except CliError as exc:
            _emit(args, {"ok": False, "errors": [exc.message], "warnings": []})
            return 1
        if src.is_dir():
            ref_re = r"(?m)(?:`|\s)((?:references|assets|examples)/[A-Za-z0-9_.\-/]+)"
            for ref in re.findall(ref_re, text):
                if not (src / ref).is_file():
                    res["errors"].append(f"引用的文件不存在：{ref}")
        res["ok"] = not res["errors"]
        _emit(args, res)
        return 0 if res["ok"] else 1
    if args.skill_cmd == "pack":
        slug, files = _skill_files(Path(args.path))
        blob = _skill_zip(slug, files)
        out = Path(args.out or f"{slug}.zip")
        out.write_bytes(blob)
        _emit(args, {"ok": True, "slug": slug, "out": str(out), "bytes": len(blob),
                     "files": sorted(files)})
        return 0
    if args.skill_cmd == "push":
        p = Path(args.path)
        if p.is_dir():
            slug, files = _skill_files(p)
            blob = _skill_zip(slug, files)
        elif p.is_file():
            blob = p.read_bytes()
        else:
            raise CliError(f"skill path not found: {p}", "not_found", exit_code=2)
        vis = args.visibility or "private"
        _, prev, _ = _request(args, "POST", "/v1/skills/publish",
                              params={"visibility": vis, "preview": "true"},
                              raw_body=blob, content_type="application/zip")
        if not isinstance(prev, dict):
            prev = {"raw": str(prev)[:500]}
        if args.dry_run:
            _emit(args, prev)
            return 0 if (prev.get("policy") or {}).get("allowed", True) else 1
        policy = prev.get("policy") or {}
        if not policy.get("allowed", True):
            _emit(args, {"ok": False, "code": policy.get("blocked_code") or "upload_denied",
                         "preview": prev,
                         "message": "账号授权偏好不允许本次上传；请让用户在 /me#status 检查 Skill 上传偏好"})
            return 1
        need_confirm = bool(policy.get("confirm_required"))
        need_public = bool(policy.get("confirm_public_required"))
        confirmed = bool(args.yes or getattr(args, "confirm", False))
        public_ok = bool(args.confirm_public)
        if (need_confirm and not confirmed) or (need_public and not public_ok):
            if sys.stdin.isatty():
                files_txt = ", ".join(x.get("path", "") for x in (prev.get("files") or []))
                print("将上传技能：" + str(prev.get("slug")) + " v" + str(prev.get("version"))
                      + " · 可见性 " + vis + " · 文件 " + str(prev.get("files_count"))
                      + " 个（" + files_txt + "）"
                      + (" · 含 scripts/" if prev.get("has_scripts") else ""), file=sys.stderr)
                if prev.get("warnings"):
                    print("提示：" + "；".join(str(w) for w in prev.get("warnings")[:5]),
                          file=sys.stderr)
                if need_confirm and not confirmed:
                    ans = input("确认上传到 SkillHub？[y/N] ").strip().lower()
                    if ans not in ("y", "yes"):
                        _emit(args, {"ok": False, "status": "cancelled", "preview": prev})
                        return 1
                    confirmed = True
                if need_public and not public_ok:
                    ans2 = input("公开/未列出将对所有人可见，再次输入 yes 确认：").strip().lower()
                    if ans2 != "yes":
                        _emit(args, {"ok": False, "status": "cancelled", "preview": prev})
                        return 1
                    public_ok = True
            else:
                _emit(args, {"ok": False, "code": "confirmation_required",
                             "message": ("需要用户明确确认：先展示 preview（文件清单/scripts/可见性），"
                                         "取得同意后加 --yes；公开/未列出还需 --confirm-public；"
                                         "或 --dry-run 只看预览"),
                             "preview": prev})
                return 2
        params = {"visibility": vis}
        if confirmed:
            params["confirm"] = "true"
        if public_ok:
            params["confirm_public"] = "true"
        _, data, _ = _request(args, "POST", "/v1/skills/publish",
                              params=params, raw_body=blob, content_type="application/zip")
        _emit(args, data)
        return 0
    if args.skill_cmd == "pull":
        _, content, _ = _request(args, "GET", f"/v1/skills/{urllib.parse.quote(args.slug)}/download",
                                 params={"version": args.version}, raw=True)
        dest = Path(args.dir or (Path.home() / ".agents" / "skills")) / args.slug
        dest.mkdir(parents=True, exist_ok=True)
        root_resolved = dest.resolve()
        max_total = 50 * 1024 * 1024
        total = 0
        with zipfile.ZipFile(__import__("io").BytesIO(content)) as zf:
            written = []
            for info in zf.infolist():
                if info.is_dir():
                    continue
                name = info.filename.replace("\\", "/")
                if name.startswith(args.slug + "/"):
                    name = name[len(args.slug) + 1:]
                if (not name or name.startswith("/") or ".." in name.split("/")
                        or re.match(r"^[A-Za-z]:", name)):
                    continue
                target = dest / name
                try:
                    resolved = target.resolve()
                    resolved.relative_to(root_resolved)
                except (ValueError, OSError):
                    continue
                size = int(info.file_size or 0)
                total += size
                if size > max_total or total > max_total:
                    raise CliError("skill package too large (>50MB uncompressed)",
                                   "bad_request", exit_code=1)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(info))
                written.append(name)
        _emit(args, {"ok": True, "slug": args.slug, "dir": str(dest), "files": sorted(written)})
        return 0
    raise CliError("unknown skill command", "usage", exit_code=2)


def cmd_webhook(args) -> int:
    sub = args.webhook_cmd
    if sub == "list":
        _, data, _ = _request(args, "GET", "/v1/webhooks")
    elif sub == "create":
        evs = [x.strip() for x in str(args.events or "").split(",") if x.strip()]
        body = {"url": args.url, "events": evs,
                "codes": args.codes or [], "label": args.label or ""}
        _, data, _ = _request(args, "POST", "/v1/webhooks", body=body)
    elif sub == "update":
        body = {}
        if args.url:
            body["url"] = args.url
        if args.events:
            body["events"] = [x.strip() for x in str(args.events).split(",") if x.strip()]
        if args.codes:
            body["codes"] = args.codes
        if args.label is not None:
            body["label"] = args.label
        if args.active is not None:
            body["active"] = args.active
        _, data, _ = _request(args, "PATCH", f"/v1/webhooks/{args.id}", body=body)
    elif sub == "delete":
        _, data, _ = _request(args, "DELETE", f"/v1/webhooks/{args.id}")
    elif sub == "test":
        _, data, _ = _request(args, "POST", f"/v1/webhooks/{args.id}/test", body={})
    elif sub == "rotate":
        _, data, _ = _request(args, "POST", f"/v1/webhooks/{args.id}/rotate-secret", body={})
    elif sub == "deliveries":
        _, data, _ = _request(args, "GET", f"/v1/webhooks/{args.id}/deliveries",
                              params={"limit": args.limit, "offset": args.offset})
    else:
        raise CliError(f"unknown webhook command: {sub}", "usage", exit_code=2)
    _emit(args, data)
    return 0


_COMPLETION_FLAGS = {
    "auth": ["set", "status", "clear", "--token", "--server", "--json"],
    "doctor": ["--verbose", "--json"],
    "query": ["--date", "--code", "--codes", "--start-date", "--end-date", "--filter",
              "--fields", "--limit", "--offset", "--json"],
    "quote": ["--json"],
    "bars": ["--mins", "--date", "--limit", "--include-auction", "--json"],
    "screen": ["--date", "--filter", "--sort", "--fields", "--limit", "--offset", "--json"],
    "pack": ["review", "limit-ladder", "stock", "morning", "theme", "sector", "events",
             "portfolio", "micro", "--date", "--compact", "--brief", "--sections", "--json"],
    "dataset": ["index", "daily", "eod", "--date", "--out", "--json"],
    "sse": ["--path", "--query", "--seconds", "--reconnect", "--json"],
    "skill": ["init", "validate", "pack", "push", "pull", "install", "list",
              "--visibility", "--yes", "--confirm-public", "--dry-run", "--json"],
    "webhook": ["list", "create", "update", "delete", "test", "deliveries", "validate", "--json"],
    "snapshot": ["list", "get", "--pack", "--limit", "--offset", "--json"],
    "completion": ["bash", "zsh", "powershell"],
}


def cmd_completion(args) -> int:
    shell = getattr(args, "shell_pos", None) or args.shell or "bash"
    cmd = (getattr(args, "command_pos", None) or "").strip().lower()
    words = _COMPLETION_FLAGS.get(cmd, COMMANDS) if cmd else COMMANDS
    if shell in ("bash", "zsh"):
        lines = [f"# guhang {shell} completion" + (f" for {cmd}" if cmd else "")
                 + " (add to your shell profile)",
                 "_guhang_complete() {",
                 "  local cur=\"${COMP_WORDS[COMP_CWORD]}\"",
                 f"  COMPREPLY=( $(compgen -W \"{' '.join(words)}\" -- \"$cur\") )",
                 "}",
                 "complete -F _guhang_complete guhang"]
        print("\n".join(lines))
    elif shell == "powershell":
        print("Register-ArgumentCompleter -Native -CommandName guhang -ScriptBlock {")
        print("  param($wordToComplete, $commandAst, $cursorPosition)")
        print("  @('" + "','".join(words) + "') | Where-Object { $_ -like \"$wordToComplete*\" }")
        print("}")
    else:
        raise CliError("shell must be bash|zsh|powershell", "usage", exit_code=2)
    return 0


_ARGPARSE_JSON = False


class _CliArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        if _ARGPARSE_JSON:
            print(json.dumps({
                "error": message,
                "code": "usage",
                "status": None,
                "exit_code": 2,
                "hint": "命令行参数错误；运行 guhang <command> --help 查看用法",
            }, ensure_ascii=False))
            raise SystemExit(2)
        super().error(message)


def build_parser() -> argparse.ArgumentParser:
    ap = _CliArgumentParser(prog="guhang", description="guhang public CLI (stdlib only)")
    ap.add_argument("--version", action="version", version=f"guhang-cli {CLI_VERSION}")
    ap.add_argument("--server", default=None, help="server URL (default env GUHANG_SERVER/config)")
    ap.add_argument("--token", default=None, help="API key (default env GUHANG_TOKEN/config)")
    ap.add_argument("--no-config", action="store_true",
                    help="ignore ~/.guhang/config.json (use only --token/--server and env)")
    ap.add_argument("--json", action="store_true", help="compact JSON output")
    sub = ap.add_subparsers(dest="cmd", required=True, parser_class=_CliArgumentParser)

    p = sub.add_parser("auth", help="save/show/clear local token config (subcommands: set|status|clear)")
    asub = p.add_subparsers(dest="auth_cmd", required=True, parser_class=_CliArgumentParser)
    a = asub.add_parser("set")
    a.add_argument("--token", default=argparse.SUPPRESS)
    a.add_argument("--server", default=argparse.SUPPRESS)
    a.set_defaults(func=cmd_auth)
    asub.add_parser("status").set_defaults(func=cmd_auth)
    asub.add_parser("clear").set_defaults(func=cmd_auth)

    p = sub.add_parser("doctor", help="run selfcheck + usage")
    p.add_argument("--verbose", action="store_true",
                   help="include credential source/path and version details")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("query", help="query_market (market.* tables)")
    p.add_argument("table")
    p.add_argument("--date", default="")
    p.add_argument("--code", default="")
    p.add_argument("--codes", default="")
    p.add_argument("--start-date", default="")
    p.add_argument("--end-date", default="")
    p.add_argument("--filter", default="")
    p.add_argument("--fields", default="")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--cursor", default="")
    p.set_defaults(func=cmd_query)

    p = sub.add_parser("quote", help="latest quote snapshot")
    p.add_argument("symbols", help="comma separated, e.g. 600519,000001.SZ")
    p.set_defaults(func=cmd_quote)

    p = sub.add_parser("bars", help="L1 minute bars")
    p.add_argument("symbol")
    p.add_argument("--mins", type=int, default=1)
    p.add_argument("--date", default="")
    p.add_argument("--limit", type=int, default=60)
    p.add_argument("--include-auction", action="store_true")
    p.set_defaults(func=cmd_bars)

    p = sub.add_parser("screen", help="server-side market screener (/v1/screen)")
    p.add_argument("--date", default="")
    p.add_argument("--board", default="all")
    p.add_argument("--exclude-st", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--filter", default="")
    p.add_argument("--sort", default="pct_chg")
    p.add_argument("--order", default="desc")
    p.add_argument("--limit", type=int, default=50)
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--fields", default="")
    p.set_defaults(func=cmd_screen)

    p = sub.add_parser("pack", help=("scenario pack (review/limit-ladder/stock/morning/"
                                     "theme/sector/events/micro/portfolio/intraday)"))
    p.add_argument("name")
    p.add_argument("--code", default="")
    p.add_argument("--date", default="")
    p.add_argument("--compact", action=argparse.BooleanOptionalAction, default=None,
                   help="compact view (alias: --brief)")
    p.add_argument("--brief", action=argparse.BooleanOptionalAction, default=None,
                   help="alias of --compact (REST compact/brief are normalized)")
    p.add_argument("--sections", default="")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--offset", type=int, default=None)
    p.add_argument("--codes", default="")
    p.add_argument("--symbols", default="")
    p.add_argument("-p", "--param", action="append", default=[])
    p.set_defaults(func=cmd_pack)

    p = sub.add_parser("dataset", help="download dataset ZIP")
    dsub = p.add_subparsers(dest="dataset_cmd", required=True)
    d = dsub.add_parser("eod")
    d.add_argument("--date", required=True)
    d.add_argument("--out", default="")
    d.set_defaults(func=cmd_dataset)
    d = dsub.add_parser("daily")
    d.add_argument("--date", default="")
    d.add_argument("--tables", default="")
    d.add_argument("--out", default="")
    d.set_defaults(func=cmd_dataset)
    d = dsub.add_parser("limit-daily-stats")
    d.add_argument("--start-date", default="")
    d.add_argument("--end-date", default="")
    d.add_argument("--days", type=int, default=60)
    d.add_argument("--out", default="")
    d.set_defaults(func=cmd_dataset)

    p = sub.add_parser(
        "sse",
        help=("SSE stream with ticket exchange and Last-Event-ID reconnect "
              "(quotes example: guhang sse quotes --query symbols=600519)"))
    p.add_argument("path_pos", nargs="?", default=None,
                   help="optional shorthand path: quotes|market|events|full")
    p.add_argument("--path", default="/v1/stream/events",
                   help="SSE path or shorthand: quotes|market|events|full "
                        "(on Git Bash use shorthand or MSYS_NO_PATHCONV=1)")
    p.add_argument("--query", default="",
                   help=("query string e.g. symbols=600519 (quotes: "
                         "guhang sse quotes --query symbols=600519) / "
                         "types=news,openwin (events)"))
    p.add_argument("--mode", choices=["session", "once"], default="session",
                   help="ticket mode: session=600s 可复用（默认，重连不重复换票）/ once=60s 一次性")
    p.add_argument("--oneshot", action="store_true",
                   help="等价 --mode once（每次重连重新换 60s 一次性票）")
    p.add_argument("--seconds", type=float, default=30)
    p.add_argument("--max-events", type=int, default=0)
    p.add_argument("--last-event-id", default="")
    p.add_argument("--reconnect", action="store_true")
    p.add_argument("--backoff", type=float, default=2.0)
    p.set_defaults(func=cmd_sse)

    p = sub.add_parser("skill", help="SkillHub init/validate/pack/push/pull")
    ssub = p.add_subparsers(dest="skill_cmd", required=True)
    s = ssub.add_parser("init")
    s.add_argument("path")
    s.add_argument("--name", default="my-skill")
    s.add_argument("--title", default="我的技能")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_skill)
    s = ssub.add_parser("validate")
    s.add_argument("path")
    s.set_defaults(func=cmd_skill)
    s = ssub.add_parser("pack")
    s.add_argument("path")
    s.add_argument("--out", default="")
    s.set_defaults(func=cmd_skill)
    s = ssub.add_parser("push")
    s.add_argument("path")
    s.add_argument("--visibility", choices=["private", "unlisted", "public"], default="private")
    s.add_argument("--yes", "-y", action="store_true",
                   help="confirm upload after preview")
    s.add_argument("--confirm-public", action="store_true",
                   help="explicit second confirmation for unlisted/public")
    s.add_argument("--dry-run", action="store_true", help="preview only; write nothing")
    s.set_defaults(func=cmd_skill)
    s = ssub.add_parser("pull")
    s.add_argument("slug")
    s.add_argument("--version", default="")
    s.add_argument("--dir", default="")
    s.set_defaults(func=cmd_skill)

    p = sub.add_parser("webhook", help="self-service webhook management")
    wsub = p.add_subparsers(dest="webhook_cmd", required=True)
    wsub.add_parser("list").set_defaults(func=cmd_webhook)
    w = wsub.add_parser("create")
    w.add_argument("url")
    w.add_argument("--events", default="news")
    w.add_argument("--codes", default="")
    w.add_argument("--label", default="")
    w.set_defaults(func=cmd_webhook)
    w = wsub.add_parser("update")
    w.add_argument("id", type=int)
    w.add_argument("--url", default="")
    w.add_argument("--events", default="")
    w.add_argument("--codes", default="")
    w.add_argument("--label", default=None)
    w.add_argument("--active", action=argparse.BooleanOptionalAction, default=None)
    w.set_defaults(func=cmd_webhook)
    w = wsub.add_parser("delete")
    w.add_argument("id", type=int)
    w.set_defaults(func=cmd_webhook)
    w = wsub.add_parser("test")
    w.add_argument("id", type=int)
    w.set_defaults(func=cmd_webhook)
    w = wsub.add_parser("rotate")
    w.add_argument("id", type=int)
    w.set_defaults(func=cmd_webhook)
    w = wsub.add_parser("deliveries")
    w.add_argument("id", type=int)
    w.add_argument("--limit", type=int, default=20)
    w.add_argument("--offset", type=int, default=0)
    w.set_defaults(func=cmd_webhook)

    p = sub.add_parser("snapshot", help="list/replay archived point-in-time pack snapshots")
    ssub2 = p.add_subparsers(dest="snapshot_cmd", required=True)
    s2 = ssub2.add_parser("list")
    s2.add_argument("--pack", default="")
    s2.add_argument("--limit", type=int, default=50)
    s2.add_argument("--offset", type=int, default=0)
    s2.set_defaults(func=cmd_snapshot)
    s2 = ssub2.add_parser("get")
    s2.add_argument("id")
    s2.set_defaults(func=cmd_snapshot)

    p = sub.add_parser("completion", help="print shell completion")
    p.add_argument("shell_pos", nargs="?", choices=["bash", "zsh", "powershell"], default=None)
    p.add_argument("command_pos", nargs="?", default=None,
                   help="optional subcommand to complete (e.g. quote)")
    p.add_argument("--shell", choices=["bash", "zsh", "powershell"], default="bash")
    p.set_defaults(func=cmd_completion)
    return ap


def _normalize_argv(argv: list[str]) -> list[str]:
    """Allow global flags (--json/--token/--server/--no-config) anywhere."""
    front: list[str] = []
    rest: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--json", "--no-config"):
            front.append(a)
        elif a in ("--token", "--server"):
            front.append(a)
            if i + 1 < len(argv):
                front.append(argv[i + 1])
                i += 1
        elif a.startswith("--token=") or a.startswith("--server="):
            front.append(a)
        else:
            rest.append(a)
        i += 1
    return front + rest


def _init_console() -> None:
    """Force UTF-8 output so Windows TTY/captured pipes never double-encode GBK hint text."""
    if os.name == "nt":
        try:
            import ctypes
            if sys.stdout is not None and sys.stdout.isatty():
                ctypes.windll.kernel32.SetConsoleOutputCP(65001)
                ctypes.windll.kernel32.SetConsoleCP(65001)
        except Exception:  # noqa: BLE001
            pass
    for stream in (sys.stdout, sys.stderr):
        if stream is None:
            continue
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass


def main(argv: list[str] | None = None) -> int:
    global _ARGPARSE_JSON, _NO_CONFIG
    _init_console()
    ap = build_parser()
    raw = list(sys.argv[1:] if argv is None else argv)
    _ARGPARSE_JSON = "--json" in raw
    _NO_CONFIG = "--no-config" in raw
    try:
        args = ap.parse_args(_normalize_argv(raw))
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else 2
    finally:
        _ARGPARSE_JSON = False
    try:
        return int(args.func(args))
    except CliError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"error": exc.message, "code": exc.code,
                              "status": exc.status if exc.status else None,
                              "exit_code": exc.exit_code, "hint": exc.hint},
                             ensure_ascii=False))
        else:
            msg = f"error: {exc.message}"
            if exc.hint:
                msg += f"\nhint: {exc.hint}"
            print(msg, file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
