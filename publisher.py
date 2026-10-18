from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
QUEUE_PATH = ROOT / os.getenv("QUEUE_PATH", "content/queue.json")
STATE_PATH = ROOT / os.getenv("STATE_PATH", "state/published.json")
GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v24.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
TOKEN = os.getenv("META_ACCESS_TOKEN", "").strip()
PAGE_NAME = os.getenv("META_PAGE_NAME", "Método CaptaPronto").strip()
EXPLICIT_IG_ID = os.getenv("INSTAGRAM_USER_ID", "").strip()
EXPECTED_IG_USERNAME = os.getenv("EXPECTED_INSTAGRAM_USERNAME", "metodocaptapronto").strip().lower()
DRY_RUN = os.getenv("DRY_RUN", "false").lower() in {"1", "true", "yes"}
TIMEOUT = 30

class PublisherError(RuntimeError):
    pass

def api(method: str, path: str, **kwargs: Any) -> dict[str, Any]:
    if not TOKEN:
        raise PublisherError("META_ACCESS_TOKEN não configurado.")
    params = dict(kwargs.pop("params", {}))
    params["access_token"] = TOKEN
    url = f"{GRAPH_BASE}/{path.lstrip('/')}"
    method = method.upper()
    request_url = f"{url}?{urlencode(params)}" if method == "GET" else url
    request = Request(request_url, data=None if method == "GET" else urlencode(params).encode("utf-8"), headers={"Content-Type":"application/x-www-form-urlencoded"}, method=method)
    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            body = json.loads(response.read().decode("utf-8"))
        status_code = 200
    except HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            body = {}
        status_code = exc.code
    except (URLError, TimeoutError, OSError) as exc:
        raise PublisherError(f"Falha de rede na Meta: {exc.__class__.__name__}") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise PublisherError("Resposta inválida da Meta.") from exc
    if status_code >= 400 or "error" in body:
        error = body.get("error", {})
        message = error.get("message", "erro não identificado")
        code = error.get("code", "?")
        raise PublisherError(f"Meta API HTTP {status_code}, código {code}: {message}")
    return body

def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)

def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write(chr(10))
    temp.replace(path)

def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise PublisherError(f"publish_at precisa conter fuso horário: {value}")
    return parsed.astimezone(timezone.utc)

def resolve_instagram_user() -> tuple[str, str]:
    if EXPLICIT_IG_ID:
        data = api("GET", f"/{EXPLICIT_IG_ID}", params={"fields":"id,username"})
        return data["id"], data.get("username", "")
    accounts = api("GET", "/me/accounts", params={"fields":"id,name,instagram_business_account{id,username}", "limit":"100"}).get("data", [])
    matching = [item for item in accounts if item.get("name") == PAGE_NAME]
    for page in matching + [item for item in accounts if item not in matching]:
        instagram = page.get("instagram_business_account") or {}
        if instagram.get("id"):
            return instagram["id"], instagram.get("username", "")
    raise PublisherError("Não encontrei o Instagram vinculado à Página Método CaptaPronto. Configure INSTAGRAM_USER_ID se necessário.")

def wait_until_ready(container_id: str) -> None:
    for _ in range(12):
        data = api("GET", f"/{container_id}", params={"fields":"status_code,status"})
        status = data.get("status_code") or data.get("status") or ""
        if status in {"FINISHED", "PUBLISHED"}:
            return
        if status in {"ERROR", "EXPIRED"}:
            raise PublisherError(f"Container rejeitado pela Meta: {status}")
        time.sleep(5)
    raise PublisherError("Container não ficou pronto dentro do tempo esperado.")

def publish_post(ig_id: str, post: dict[str, Any]) -> str:
    post_id = post.get("id")
    image_url = str(post.get("image_url", "")).strip()
    caption = str(post.get("caption", "")).strip()
    if not image_url.startswith("https://"):
        raise PublisherError(f"{post_id}: image_url precisa ser HTTPS e publicamente acessível.")
    if not caption:
        raise PublisherError(f"{post_id}: caption vazia.")
    if DRY_RUN:
        print(f"DRY-RUN: pronto para publicar {post_id}")
        return "dry-run"
    container = api("POST", f"/{ig_id}/media", params={"image_url":image_url, "caption":caption})
    container_id = container.get("id")
    if not container_id:
        raise PublisherError(f"{post_id}: Meta não retornou container de mídia.")
    wait_until_ready(container_id)
    published = api("POST", f"/{ig_id}/media_publish", params={"creation_id":container_id})
    return str(published.get("id", container_id))

def main() -> int:
    queue = load_json(QUEUE_PATH, {"posts":[]})
    state = load_json(STATE_PATH, {"published":{}})
    now = datetime.now(timezone.utc)
    due = []
    for post in queue.get("posts", []):
        post_id = str(post.get("id", "")).strip()
        if not post_id or not post.get("enabled", True) or post_id in state["published"]:
            continue
        scheduled = parse_time(post.get("publish_at"))
        if scheduled is None or scheduled <= now:
            due.append(post)
    if not due:
        print("Nenhum post pendente para publicar.")
        return 0
    ig_id, username = resolve_instagram_user()
    normalized_username = username.lstrip("@").strip().lower()
    if normalized_username != EXPECTED_IG_USERNAME:
        raise PublisherError(f"Conta bloqueada: a Meta retornou @{normalized_username or 'sem-username'}, esperado @{EXPECTED_IG_USERNAME}.")
    print(f"Conta selecionada: @{normalized_username}")
    for post in sorted(due, key=lambda item: item.get("publish_at") or ""):
        post_id = str(post["id"])
        try:
            remote_id = publish_post(ig_id, post)
            state["published"][post_id] = {"remote_id":remote_id, "published_at":datetime.now(timezone.utc).isoformat(), "instagram_username":normalized_username}
            save_json(STATE_PATH, state)
            print(f"Publicado: {post_id}")
        except PublisherError as exc:
            print(f"BLOQUEADO {post_id}: {exc}", file=sys.stderr)
            return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
