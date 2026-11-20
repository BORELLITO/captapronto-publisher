from __future__ import annotations

import fcntl
import json
import os
import subprocess
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from motor_guard import assert_canonical_motor, validate_content_unit
from scripts.release_guard import (
    ReleaseHold, check_automated_release, load_visual_review, assert_ig_numeric_binding,
)

ROOT = Path(__file__).resolve().parent
assert_canonical_motor()
QUEUE_PATH = ROOT / os.getenv('QUEUE_PATH', 'content/queue.json')
STATE_PATH = ROOT / os.getenv('STATE_PATH', 'state/published.json')
EDITORIAL_STATE_PATH = ROOT / 'content/editorial_state.json'
INFLIGHT_PATH = ROOT / os.getenv('INFLIGHT_PATH', 'state/publishing.json')
ASSETS_PATH = ROOT / 'content/assets.json'
MEDIA_REGISTRY_PATH = ROOT / 'content/media_registry.json'
CONFIG_PATH = ROOT / 'content/editorial_config.json'
LOCK_PATH = Path('/tmp/captapronto-publisher.lock')
GRAPH_VERSION = os.getenv('META_GRAPH_VERSION', 'v27.0')
GRAPH_BASE = f'https://graph.facebook.com/{GRAPH_VERSION}'
TOKEN = os.getenv('META_ACCESS_TOKEN', '').strip()
PAGE_NAME = os.getenv('META_PAGE_NAME', 'Método CaptaPronto').strip()
EXPLICIT_IG_ID = os.getenv('INSTAGRAM_USER_ID', '').strip()
EXPECTED_IG_USERNAME = os.getenv('EXPECTED_INSTAGRAM_USERNAME', 'metodocaptapronto').strip().lower()
DRY_RUN = os.getenv('DRY_RUN', 'false').lower() in {'1', 'true', 'yes'}
PUBLISH_NOW = os.getenv('PUBLISH_NOW', 'false').lower() in {'1', 'true', 'yes'}
REPLACE_REMOTE_ID = os.getenv('REPLACE_REMOTE_ID', '').strip()
REGENERATE_POST_ID = os.getenv('REGENERATE_POST_ID', '').strip()
TIMEOUT = 30


class PublisherError(RuntimeError):
    pass


def assert_authoritative_state_present() -> None:
    """No Meta write if a fresh runner silently lost the authoritative ledger.

    An empty valid inflight file is different from a missing file. A crash
    after media_publish must not become a blank default on another executor.
    """
    for path, code in (
        (STATE_PATH, "PUBLISHED_LEDGER_MISSING"),
        (INFLIGHT_PATH, "INFLIGHT_RECOVERY_MISSING"),
    ):
        if not path.is_file():
            raise PublisherError("PUBLISH_HOLD: " + code)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open('r', encoding='utf-8') as file:
            return json.load(file)
    except (OSError, ValueError) as exc:
        raise PublisherError(f'Não consegui ler {path}: {exc}') from exc


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', encoding='utf-8') as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write(chr(10))
    temp.replace(path)


def api(method: str, path: str, **kwargs: Any) -> dict[str, Any]:
    if not TOKEN:
        raise PublisherError('META_ACCESS_TOKEN não configurado.')
    params = dict(kwargs.pop('params', {}))
    params['access_token'] = TOKEN
    url = f'{GRAPH_BASE}/{path.lstrip("/")}'
    method = method.upper()
    # GET é seguro para retry; POST pode ter sido aceito pela Meta antes de a resposta se perder.
    max_attempts = 4 if method == 'GET' else 1
    for attempt in range(max_attempts):
        request_url = f'{url}?{urlencode(params)}' if method == 'GET' else url
        request = Request(request_url, data=None if method == 'GET' else urlencode(params).encode('utf-8'), headers={'Content-Type': 'application/x-www-form-urlencoded'}, method=method)
        try:
            with urlopen(request, timeout=TIMEOUT) as response:
                body = json.loads(response.read().decode('utf-8'))
            if 'error' in body:
                error = body.get('error', {})
                raise PublisherError(f"Meta API código {error.get('code', '?')}: {error.get('message', 'erro não identificado')}")
            return body
        except HTTPError as exc:
            try:
                body = json.loads(exc.read().decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                body = {}
            if method == 'GET' and exc.code in {408, 425, 429, 500, 502, 503, 504} and attempt < max_attempts - 1:
                time.sleep(2 ** attempt)
                continue
            error = body.get('error', {})
            raise PublisherError(f"Meta API HTTP {exc.code}, código {error.get('code', '?')}: {error.get('message', 'erro não identificado')}") from exc
        except (URLError, TimeoutError, OSError) as exc:
            if method == 'GET' and attempt < max_attempts - 1:
                time.sleep(2 ** attempt)
                continue
            if method != 'GET':
                raise PublisherError(f'Falha de rede na Meta durante POST; operação não repetida para evitar duplicidade. Estado inflight preservado.') from exc
            raise PublisherError(f'Falha de rede na Meta: {exc.__class__.__name__}') from exc
        except (ValueError, UnicodeDecodeError) as exc:
            raise PublisherError('Resposta inválida da Meta.') from exc
    raise PublisherError('Meta não respondeu após as tentativas de retry.')


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
    except ValueError as exc:
        raise PublisherError(f'publish_at inválido: {value}') from exc
    if parsed.tzinfo is None:
        raise PublisherError(f'publish_at precisa conter fuso horário: {value}')
    return parsed.astimezone(timezone.utc)


def due_window_status(post: dict[str, Any], now: datetime, local_today, publish_now: bool = False) -> str:
    """Return 'DUE', 'FUTURE', 'OVERDUE' or 'OTHER_DAY' for one approved queue entry."""
    when = parse_time(post.get('publish_at'))
    if when is None:
        return 'OTHER_DAY'
    if when.astimezone(ZoneInfo('America/Sao_Paulo')).date() != local_today:
        return 'OTHER_DAY'
    if publish_now:
        return 'DUE'
    if when > now:
        return 'FUTURE'
    # Github scheduled jobs are best effort, but late morning content must not
    # appear silently in the evening as if the selected window were respected.
    if now - when > timedelta(minutes=60):
        return 'OVERDUE'
    return 'DUE'


def approved_assets() -> dict[str, dict[str, Any]]:
    assets = load_json(ASSETS_PATH, [])
    if not isinstance(assets, list) or not assets:
        raise PublisherError('Biblioteca de artes ausente ou vazia.')
    result = {}
    for asset in assets:
        try:
            valid = asset.get('approved') is True and float(asset.get('quality_score', 0)) >= 8 and int(asset.get('width', 0)) >= 2160 and int(asset.get('height', 0)) >= 2700 and str(asset.get('image_url', '')).startswith('https://')
        except (TypeError, ValueError):
            valid = False
        if valid:
            result[str(asset['image_url'])] = asset
    if not result:
        raise PublisherError('Nenhuma arte aprovada em 4K disponível.')
    return result


def approved_media_registry() -> dict[str, dict[str, Any]]:
    registry = load_json(MEDIA_REGISTRY_PATH, {'items': []})
    result: dict[str, dict[str, Any]] = {}
    for item in registry.get('items', []):
        try:
            valid = item.get('approved') is True and int(item.get('width', 0)) >= 2160 and int(item.get('height', 0)) >= 2700 and str(item.get('image_url', '')).startswith('https://')
        except (TypeError, ValueError):
            valid = False
        if valid:
            result[str(item['image_url'])] = item
    return result


def validate_queue(queue: dict[str, Any], assets: dict[str, dict[str, Any]], media_registry: dict[str, dict[str, Any]], published_ids: set[str] | None = None) -> None:
    config = load_json(CONFIG_PATH, {})
    max_paragraphs = int(config.get('caption_rules', {}).get('max_paragraphs', 5))
    max_hashtags = int(config.get('caption_rules', {}).get('max_hashtags', 6))
    format_policy = config.get('format_policy') or {}
    sequence_formats = [str(value).strip().upper() for value in format_policy.get('sequence', [])]
    alternate_mode = str(format_policy.get('mode', '')).strip().lower() == 'alternate'
    if alternate_mode and sequence_formats != ['IMAGE', 'CAROUSEL']:
        raise PublisherError('Política de formato inválida: esperado IMAGE, CAROUSEL.')
    seen = set()
    published_ids = published_ids or set()
    for post in queue.get('posts', []):
        if not post.get('enabled', True):
            continue
        post_id = str(post.get('id', '')).strip()
        if post_id in published_ids:
            continue
        if not post_id:
            raise PublisherError('Fila contém post sem id.')
        if post_id in seen:
            raise PublisherError(f'{post_id}: id duplicado na fila.')
        seen.add(post_id)
        parse_time(post.get('publish_at'))
        image_url = str(post.get('image_url', '')).strip()
        asset = assets.get(image_url) or media_registry.get(image_url)
        if not asset or asset.get('approved') is not True:
            raise PublisherError(f'{post_id}: arte de capa fora do registro aprovado em 4K.')
        if int(asset.get('width', 0)) < 2160 or int(asset.get('height', 0)) < 2700:
            raise PublisherError(f'{post_id}: arte abaixo de 2160x2700.')
        media_type = str(post.get('media_type') or ('CAROUSEL' if post.get('media_items') else 'IMAGE')).upper()
        try:
            validate_content_unit(post, config)
        except ValueError as exc:
            raise PublisherError(f'{post_id}: unidade editorial inválida: {exc}') from exc
        editorial = post.get('editorial') or {}
        if not DRY_RUN:
            source = editorial.get('generated_by')
            if source not in {'deterministic-visual-engine', 'human_approved_batch', 'automated_premium_batch'}:
                raise PublisherError(f'{post_id}: origem visual desconhecida.')
            if config.get('visual_engine', {}).get('production_approval_gate') in {'human_approved_only', 'human_or_verified_automation'}:
                provenance = {
                    'human_approved_batch': ('APPROVED_BY_USER', 'HUMAN_APPROVED'),
                    'automated_premium_batch': ('APPROVED_BY_AUTOMATED_QA', 'AUTO_QA_APPROVED'),
                }
                actual = provenance.get(source)
                if actual is None or post.get('visual_approval') != actual[0]:
                    raise PublisherError(f'{post_id}: origem/qualidade visual sem aprovação correspondente.')
                if (config.get('visual_engine', {}).get('production_approval_gate') == 'human_approved_only'
                        and source != 'human_approved_batch'):
                    raise PublisherError(f'{post_id}: modo humano proíbe aprovação automática.')
                batch_id = str(editorial.get('approved_batch_id') or '')
                match = re.fullmatch(r'captapronto-(\d{4}-\d{2}-\d{2})-001', post_id)
                if not match:
                    raise PublisherError(f'{post_id}: identificador de lote premium inválido.')
                # Audit the actual committed binaries, not a mutable label or test result.
                from scripts.stage_approved_carousel import batch_path_for_date, validate_batch
                batch = load_json(batch_path_for_date(match.group(1)), {})
                if (batch_id != batch.get('batch_id') or batch.get('status') != actual[1]
                        or batch.get('account') != '@metodocaptapronto'):
                    raise PublisherError(f'{post_id}: manifesto de aprovação inexistente ou divergente.')
                if (post.get('id') != batch.get('post_id')
                        or post.get('caption') != batch.get('caption')
                        or post.get('media_type') != batch.get('media_type')
                        or editorial.get('sequence') != batch.get('expected_sequence')):
                    raise PublisherError(f'{post_id}: conteúdo, formato ou sequência divergente do lote aprovado.')
                try:
                    verified_files = validate_batch(batch)
                    if source == 'automated_premium_batch':
                        check_automated_release(
                            config, batch, verified_files,
                            load_visual_review(ROOT, match.group(1)),
                        )
                except (ReleaseHold, OSError, ValueError, KeyError) as exc:
                    raise PublisherError(f'{post_id}: PUBLISH_HOLD por QA/arte/manifesto: {exc}') from exc
                urls = post.get('media_items') or [post.get('image_url')]
                if len(verified_files) != len(urls):
                    raise PublisherError(f'{post_id}: quantidade de mídias não confere com lote aprovado.')
                for (original_path, digest), url in zip(verified_files, urls):
                    registered = media_registry.get(url) or {}
                    if (registered.get('approved_sha256') != digest
                            or registered.get('post_id') != post_id
                            or registered.get('approval_id') != batch_id):
                        raise PublisherError(
                            f'{post_id}: vínculo mídia/hash/lote divergente para {original_path.name}.'
                        )
            if not str(editorial.get('visual_fingerprint', '')).strip():
                raise PublisherError(f'{post_id}: fingerprint visual ausente.')
        if alternate_mode and editorial.get('sequence') is not None:
            try:
                expected_media_type = sequence_formats[int(editorial['sequence']) % len(sequence_formats)]
            except (TypeError, ValueError) as exc:
                raise PublisherError(f'{post_id}: sequência editorial inválida.') from exc
            if media_type != expected_media_type:
                raise PublisherError(f'{post_id}: formato {media_type} não corresponde à sequência canônica {expected_media_type}.')
        if media_type == 'CAROUSEL':
            items = [str(item).strip() for item in (post.get('media_items') or []) if str(item).strip()]
            if len(items) < 2 or items[0] != image_url:
                raise PublisherError(f'{post_id}: carrossel precisa ter capa e pelo menos um slide adicional.')
            for slide_url in items[1:]:
                if DRY_RUN and slide_url.startswith('dry-run://'):
                    continue
                slide = media_registry.get(slide_url)
                if not slide or slide.get('approved') is not True:
                    raise PublisherError(f'{post_id}: slide fora do registro aprovado.')
                if int(slide.get('width', 0)) < 2160 or int(slide.get('height', 0)) < 2700:
                    raise PublisherError(f'{post_id}: slide abaixo de 2160x2700.')
        elif media_type != 'IMAGE':
            raise PublisherError(f'{post_id}: media_type inválido: {media_type}.')
        caption = str(post.get('caption', '')).strip()
        if not caption:
            raise PublisherError(f'{post_id}: caption vazia.')
        paragraphs = [part for part in caption.split('\n\n') if part.strip()]
        if len(paragraphs) > max_paragraphs:
            raise PublisherError(f'{post_id}: caption com {len(paragraphs)} blocos; limite {max_paragraphs}.')
        if caption.count('#') > max_hashtags:
            raise PublisherError(f'{post_id}: caption acima do limite de hashtags.')


def resolve_instagram_user() -> tuple[str, str]:
    if EXPLICIT_IG_ID:
        data = api('GET', f'/{EXPLICIT_IG_ID}', params={'fields': 'id,username'})
        return data['id'], data.get('username', '')
    accounts = api('GET', '/me/accounts', params={'fields': 'id,name,instagram_business_account{id,username}', 'limit': '100'}).get('data', [])
    matching = [item for item in accounts if item.get('name') == PAGE_NAME]
    for page in matching + [item for item in accounts if item not in matching]:
        instagram = page.get('instagram_business_account') or {}
        if instagram.get('id'):
            return instagram['id'], instagram.get('username', '')
    raise PublisherError('Não encontrei o Instagram vinculado à Página Método CaptaPronto.')


def wait_until_ready(container_id: str) -> None:
    for _ in range(18):
        data = api('GET', f'/{container_id}', params={'fields': 'status_code,status'})
        status = data.get('status_code') or data.get('status') or ''
        if status in {'FINISHED', 'PUBLISHED'}:
            return
        if status in {'ERROR', 'EXPIRED'}:
            raise PublisherError(f'Container rejeitado pela Meta: {status}')
        time.sleep(5)
    raise PublisherError('Container não ficou pronto dentro de 90 segundos.')


def delete_replaced_media(remote_id: str) -> None:
    if not remote_id:
        return
    result = api('DELETE', f'/{remote_id}')
    if result.get('success') is not True:
        raise PublisherError(f'Não foi possível remover a publicação antiga {remote_id}.')
    print(f'Publicação antiga removida: {remote_id}')


def persist_publish_claim(post_id: str, inflight: dict[str, Any]) -> None:
    """Durably commit a PUBLISHING marker to the private main branch before Meta POST.

    Never trust only a local runner file: a crash after Meta accepts media_publish
    can discard it. Failure to push or verify the marker means NO media_publish.
    """
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("GITHUB_REPOSITORY") != "BORELLITO/captapronto-publisher"
            or os.getenv("GITHUB_REF") != "refs/heads/main"
            or os.getenv("GITHUB_EVENT_NAME") not in {"schedule", "workflow_dispatch"}):
        raise PublisherError("PUBLISH_CLAIM_NOT_DURABLE: executor GitHub canônico não verificado.")
    if not re.fullmatch(r"captapronto-\d{4}-\d{2}-\d{2}-001", post_id):
        raise PublisherError("PUBLISH_CLAIM_NOT_DURABLE: post ID inválido.")
    record = inflight.get(post_id)
    persisted = load_json(INFLIGHT_PATH, {"inflight": {}})
    if (not isinstance(record, dict) or record.get("status") != "publishing"
            or not isinstance(persisted, dict)
            or (persisted.get("inflight") or {}).get(post_id) != record
            or not INFLIGHT_PATH.is_file()):
        raise PublisherError("PUBLISH_CLAIM_NOT_DURABLE: checkpoint local não confere.")
    # No secrets in commands, paths or log messages.
    root = str(ROOT)
    try:
        subprocess.run(
            ["git", "-C", root, "-c", "user.name=captapronto-publisher[bot]",
             "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
             "commit", "--only", "-m", "chore(state): persist pre-Meta publishing claim",
             "--", "state/publishing.json"],
            check=True, capture_output=True, text=True, timeout=30,
        )
        local_sha = subprocess.run(
            ["git", "-C", root, "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, timeout=15,
        ).stdout.strip()
        subprocess.run(
            ["git", "-C", root, "push", "origin", "HEAD:refs/heads/main"],
            check=True, capture_output=True, text=True, timeout=45,
        )
        remote = subprocess.run(
            ["git", "-C", root, "ls-remote", "--heads", "origin", "refs/heads/main"],
            check=True, capture_output=True, text=True, timeout=20,
        ).stdout.split()
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise PublisherError(
            "PUBLISH_CLAIM_NOT_DURABLE: Git remoto não confirmou marcador; Meta POST bloqueado."
        ) from exc
    if not re.fullmatch(r"[0-9a-f]{40}", local_sha) or not remote or remote[0] != local_sha:
        raise PublisherError("PUBLISH_CLAIM_NOT_DURABLE: SHA do marcador remoto divergente.")
    print(f"PRE_PUBLISH_CLAIM_CONFIRMED: {post_id} | commit {local_sha[:12]}")


def require_clear_inflight_before_post(post_id: str, inflight: dict[str, Any]) -> None:
    """Fail closed on ANY unfinished attempt; only verified readback may recover it.

    A GitHub runner can stop between remote POST and state persistence. Even a
    recorded pre-publish container might be stale after a crash. Never assume a
    missing remote_id, or a partial child/parent checkpoint, is retry-safe.
    """
    if post_id in inflight:
        raise PublisherError(
            f"{post_id}: UNKNOWN_REMOTE_STATE: tentativa anterior registrada; "
            "não repetir Meta POST sem reconciliação remota independente."
        )


def publish_carousel(ig_id: str, post: dict[str, Any], inflight: dict[str, Any]) -> str:
    post_id = str(post.get('id'))
    require_clear_inflight_before_post(post_id, inflight)
    current = {}
    media_items = [str(item).strip() for item in post.get('media_items', []) if str(item).strip()]
    child_ids = [str(item) for item in current.get('child_ids', [])]
    if len(child_ids) > len(media_items):
        raise PublisherError(f'{post_id}: estado inflight contém mais filhos do que o carrossel atual.')
    for index, image_url in enumerate(media_items[len(child_ids):], start=len(child_ids)):
        child = api('POST', f'/{ig_id}/media', params={'image_url': image_url, 'is_carousel_item': 'true'})
        child_id = child.get('id')
        if not child_id:
            raise PublisherError(f'{post_id}: Meta não retornou container do slide {index + 1}.')
        child_ids.append(str(child_id))
        inflight[post_id] = {'status': 'children_created', 'child_ids': child_ids, 'updated_at': datetime.now(timezone.utc).isoformat()}
        save_json(INFLIGHT_PATH, {'inflight': inflight, 'updated_at': datetime.now(timezone.utc).isoformat()})
    for child_id in child_ids:
        wait_until_ready(child_id)
    parent_id = current.get('parent_container_id')
    if not parent_id:
        parent = api('POST', f'/{ig_id}/media', params={'media_type': 'CAROUSEL', 'children': ','.join(child_ids), 'caption': post['caption']})
        parent_id = parent.get('id')
        if not parent_id:
            raise PublisherError(f'{post_id}: Meta não retornou container pai do carrossel.')
        inflight[post_id] = {'status': 'parent_created', 'child_ids': child_ids, 'parent_container_id': str(parent_id), 'updated_at': datetime.now(timezone.utc).isoformat()}
        save_json(INFLIGHT_PATH, {'inflight': inflight, 'updated_at': datetime.now(timezone.utc).isoformat()})
    wait_until_ready(str(parent_id))
    inflight[post_id] = {'status': 'publishing', 'child_ids': child_ids, 'parent_container_id': str(parent_id), 'updated_at': datetime.now(timezone.utc).isoformat()}
    save_json(INFLIGHT_PATH, {'inflight': inflight, 'updated_at': datetime.now(timezone.utc).isoformat()})
    persist_publish_claim(post_id, inflight)
    published = api('POST', f'/{ig_id}/media_publish', params={'creation_id': parent_id})
    if not published.get('id'):
        raise PublisherError(f'{post_id}: Meta não confirmou ID de publicação do carrossel; manter inflight para reconciliação.')
    return str(published['id'])


def publish_post(ig_id: str, post: dict[str, Any], inflight: dict[str, Any]) -> str:
    post_id = str(post.get('id'))
    if DRY_RUN:
        media_type = str(post.get('media_type') or 'IMAGE').upper()
        print(f'DRY-RUN: fila validada para {post_id} ({media_type})')
        return 'dry-run'
    media_type = str(post.get('media_type') or ('CAROUSEL' if post.get('media_items') else 'IMAGE')).upper()
    if media_type == 'CAROUSEL':
        return publish_carousel(ig_id, post, inflight)
    require_clear_inflight_before_post(post_id, inflight)
    current = {}
    container_id = current.get('container_id')
    if not container_id:
        container = api('POST', f'/{ig_id}/media', params={'image_url': post['image_url'], 'caption': post['caption']})
        container_id = container.get('id')
        if not container_id:
            raise PublisherError(f'{post_id}: Meta não retornou container de mídia.')
        inflight[post_id] = {'status': 'container_created', 'container_id': str(container_id), 'updated_at': datetime.now(timezone.utc).isoformat()}
        save_json(INFLIGHT_PATH, {'inflight': inflight, 'updated_at': datetime.now(timezone.utc).isoformat()})
    wait_until_ready(str(container_id))
    inflight[post_id] = {'status': 'publishing', 'container_id': str(container_id), 'updated_at': datetime.now(timezone.utc).isoformat()}
    save_json(INFLIGHT_PATH, {'inflight': inflight, 'updated_at': datetime.now(timezone.utc).isoformat()})
    persist_publish_claim(post_id, inflight)
    published = api('POST', f'/{ig_id}/media_publish', params={'creation_id': container_id})
    if not published.get('id'):
        raise PublisherError(f'{post_id}: Meta não confirmou ID de publicação; manter inflight para reconciliação.')
    return str(published['id'])


def acquire_lock():
    try:
        handle = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise PublisherError('Já existe outra execução do publicador; esta execução foi bloqueada.') from exc
    os.write(handle, str(os.getpid()).encode('ascii'))
    return handle


def release_lock(handle: int) -> None:
    os.close(handle)
    try:
        LOCK_PATH.unlink()
    except FileNotFoundError:
        pass


def assert_no_existing_publication_today(ig_id: str, local_today, ledger: dict[str, Any]) -> None:
    """Fail closed if another post is already published locally or at Instagram."""
    for entry in ledger.values():
        stamp = parse_time(str(entry.get("published_at") or ""))
        if stamp and stamp.astimezone(ZoneInfo("America/Sao_Paulo")).date() == local_today:
            raise PublisherError("Ledger já contém publicação na data local; bloquear segundo post.")

    response = api("GET", f"/{ig_id}/media", params={
        "fields": "id,timestamp,permalink", "limit": "50",
    })
    rows = response.get("data")
    if not isinstance(rows, list):
        raise PublisherError("Não foi possível verificar mídias reais do Instagram; CREATE bloqueado.")
    for item in rows:
        stamp = parse_time(str(item.get("timestamp") or ""))
        if stamp is None:
            raise PublisherError("Meta retornou mídia sem timestamp; CREATE bloqueado.")
        if stamp.astimezone(ZoneInfo("America/Sao_Paulo")).date() == local_today:
            raise PublisherError("Já existe publicação no Instagram nesta data local; não criar duplicata.")


def verify_public_permalink(remote_id: str, username: str) -> dict[str, Any]:
    """GET/readback only: do not equate a container or POST response with a public post."""
    remote_id = str(remote_id).strip()
    if not remote_id:
        raise PublisherError('Não há ID remoto para validar publicação.')
    last_problem = 'Meta ainda não disponibilizou permalink público.'
    for attempt in range(4):
        try:
            data = api('GET', f'/{remote_id}', params={
                'fields': 'id,permalink,username,timestamp,media_type',
            })
            public_url = str(data.get('permalink') or '').strip()
            provider_id = str(data.get('id') or '').strip()
            provider_user = str(data.get('username') or '').lstrip('@').strip().lower()
            if provider_id != remote_id:
                raise PublisherError('Readback retornou mídia diferente do ID publicado.')
            if provider_user != str(username).lstrip('@').strip().lower():
                raise PublisherError('Readback sem username exato da conta vinculada; publicação não confirmada.')
            if parse_time(str(data.get('timestamp') or '')) is None:
                raise PublisherError('Readback sem timestamp remoto verificável; publicação não confirmada.')
            if not (public_url.startswith('https://www.instagram.com/p/')
                    or public_url.startswith('https://www.instagram.com/reel/')
                    or public_url.startswith('https://www.instagram.com/tv/')):
                raise PublisherError('Meta não retornou link público válido da publicação.')
            return data
        except PublisherError as exc:
            last_problem = str(exc)
            if attempt < 3:
                time.sleep(2 * (attempt + 1))
    raise PublisherError('VERIFY_PENDING: ' + last_problem)


def finalize_verified_publication(
    post: dict[str, Any], data: dict[str, Any], state: dict[str, Any],
    inflight: dict[str, Any], username: str, elapsed: float = 0.0,
) -> None:
    """Commit ledger first to prevent duplicate CREATE, then archive and outcome."""
    post_id = str(post['id'])
    remote_id = str(data['id'])
    public_url = str(data['permalink'])
    published_at = str(data.get('timestamp') or '')
    if (str(data.get('username') or '').lstrip('@').strip().lower()
            != str(username).lstrip('@').strip().lower()
            or parse_time(published_at) is None):
        raise PublisherError('REMOTE_RECEIPT_INCOMPLETE: não gravar recibo sem username e timestamp Meta.')
    if (not remote_id or str(data.get('permalink') or '') != public_url
            or not public_url.startswith(('https://www.instagram.com/p/',
                                          'https://www.instagram.com/reel/',
                                          'https://www.instagram.com/tv/'))):
        raise PublisherError('REMOTE_RECEIPT_INVALID: mídia sem permalink público rastreável.')
    state['published'][post_id] = {
        'remote_id': remote_id,
        'published_at': published_at,
        'instagram_username': username,
        'public_url': public_url,
        'verified': True,
        'latency_seconds': round(elapsed, 2),
        'asset_id': post.get('editorial', {}).get('asset_id'),
    }
    save_json(STATE_PATH, state)
    scheduled = parse_time(post.get('publish_at'))
    if scheduled is None:
        raise PublisherError('Horário canônico ausente no post confirmado.')
    local_scheduled = scheduled.astimezone(ZoneInfo('America/Sao_Paulo'))
    archive_path = ROOT / 'archive' / local_scheduled.strftime('%Y') / local_scheduled.strftime('%m') / post_id / 'manifest.json'
    archive = load_json(archive_path, {})
    if archive.get('post_id') != post_id:
        raise PublisherError('Publicação confirmada mas manifesto canônico ausente; ledger preservado.')
    archive.update({
        'status': 'PUBLISHED', 'remote_id': remote_id,
        'published_at': published_at, 'public_url': public_url,
    })
    save_json(archive_path, archive)
    # Só uma confirmação pública da Meta consome a posição na alternância.
    # Ledger/manifesto são persistidos antes de atualizar o histórico editorial.
    editorial = post.get('editorial') or {}
    sequence = editorial.get('sequence')
    if type(sequence) is int and sequence >= 0:
        from scripts.editorial_brief import effective_editorial_state
        editorial_state = effective_editorial_state(
            load_json(EDITORIAL_STATE_PATH, {'sequence': 0, 'history': []}),
            load_json(QUEUE_PATH, {'posts': []}),
            state,
        )
        history = editorial_state.get('history') or []
        if not isinstance(history, list):
            raise PublisherError('Histórico editorial inválido após publicação confirmada.')
        old = [item for item in history if item.get('id') == post_id]
        if old and any(item.get('visual_fingerprint') not in {None, editorial.get('visual_fingerprint')}
                       for item in old):
            raise PublisherError('Conflito no histórico do ID confirmado; ledger preservado.')
        editorial_state['history'] = [item for item in history if item.get('id') != post_id]
        editorial_state['history'].append({'id': post_id, **editorial})
        editorial_state['sequence'] = max(int(editorial_state.get('sequence') or 0), sequence + 1)
        save_json(EDITORIAL_STATE_PATH, editorial_state)
    inflight.pop(post_id, None)
    save_json(INFLIGHT_PATH, {'inflight': inflight, 'updated_at': datetime.now(timezone.utc).isoformat()})
    outcome_path = os.getenv('GITHUB_OUTPUT')
    if outcome_path:
        with open(outcome_path, 'a', encoding='utf-8') as file:
            file.write('published=true\n')
            file.write(f'public_url={public_url}\n')
    print(f'PUBLISHED_CONFIRMED: {post_id} | {public_url}')


def main() -> int:
    lock = None
    try:
        if os.getenv('AUTO_REFRESH_REQUEST') == '1':
            print('REFRESH_ONLY: publicação remota deliberadamente desativada nesta execução.')
            return 0
        lock = acquire_lock()
        if not DRY_RUN:
            assert_authoritative_state_present()
        queue = load_json(QUEUE_PATH, {'posts': []})
        state = load_json(STATE_PATH, {'published': {}})
        state.setdefault('published', {})
        inflight_state = load_json(INFLIGHT_PATH, {'inflight': {}})
        if not isinstance(inflight_state, dict) or not isinstance(inflight_state.get('inflight'), dict):
            raise PublisherError('PUBLISH_HOLD: INFLIGHT_SCHEMA_INVALID — nunca assumir ausência de POST.')
        if not isinstance(state, dict) or not isinstance(state.get('published'), dict):
            raise PublisherError('PUBLISH_HOLD: LEDGER_SCHEMA_INVALID.')
        inflight = inflight_state['inflight']
        assets = approved_assets()
        media_registry = approved_media_registry()
        validate_queue(queue, assets, media_registry, set(state.get('published', {})))
        if REPLACE_REMOTE_ID and not DRY_RUN:
            raise PublisherError(
                'Exclusão de post antigo via Meta Graph API bloqueada: operação não confirmada/autorizada '
                'pela conta. Não apagar publicação antiga antes de comprovar a substituição; reconciliar manualmente.'
            )
        now = datetime.now(timezone.utc)
        local_today = now.astimezone(ZoneInfo('America/Sao_Paulo')).date()
        due = []
        overdue = []
        for post in queue.get('posts', []):
            if not post.get('enabled', True) or str(post.get('id')) in state['published']:
                continue
            eligibility = due_window_status(post, now, local_today, PUBLISH_NOW)
            if eligibility == 'DUE':
                due.append(post)
            elif eligibility == 'OVERDUE':
                overdue.append(str(post.get('id')))
        if overdue:
            print(f"SCHEDULE_WINDOW_MISSED: {', '.join(overdue)}; sem POST automático fora da janela.")
        if len(due) > 1:
            raise PublisherError('Mais de uma publicação elegível no dia: bloquear CREATE para evitar duplicidade.')
        prior_cycle = load_json(ROOT / 'content/cycle_reset.json', {})
        prior_post_id = str(((prior_cycle.get('publisher_state') or {}).get('last_published') or {}).get('post_id') or '')
        if not DRY_RUN and any(str(post.get('id')) == prior_post_id for post in due):
            raise PublisherError('Mesmo ID consta como publicado no manifesto de reset; reconciliar remoto antes de novo CREATE.')
        if due and not DRY_RUN:
            refresh = load_json(ROOT / 'content/refresh_request.json', {})
            for post in due:
                if (refresh.get('post_id') == post.get('id')
                        and refresh.get('target_date') == local_today.isoformat()):
                    if refresh.get('status') != 'COMPLETED':
                        raise PublisherError('Arte em revisão ainda não concluída: publicação antiga bloqueada.')
                    recorded = str(refresh.get('new_visual_fingerprint') or '')
                    current = str((post.get('editorial') or {}).get('visual_fingerprint') or '')
                    if not recorded or current != recorded:
                        raise PublisherError('Refresh não confere com fingerprint da fila; publicação bloqueada.')
        if not due:
            print('Nenhum post pendente para publicar.')
            return 0
        if DRY_RUN:
            for post in sorted(due, key=lambda item: item.get('publish_at') or ''):
                publish_post('', post, inflight)
            return 0
        ig_id, username = resolve_instagram_user()
        normalized_username = username.lstrip('@').strip().lower()
        if normalized_username != EXPECTED_IG_USERNAME:
            raise PublisherError(f'Conta bloqueada: a Meta retornou @{normalized_username or "sem-username"}, esperado @{EXPECTED_IG_USERNAME}.')
        try:
            assert_ig_numeric_binding(str(ig_id), os.getenv("CAPTAPRONTO_EXPECTED_IG_ID"))
        except ReleaseHold as exc:
            raise PublisherError(str(exc)) from exc
        print(f'Conta numericamente confirmada: @{normalized_username}')
        for post in sorted(due, key=lambda item: item.get('publish_at') or ''):
            post_id = str(post['id'])
            pending = inflight.get(post_id) or {}
            if pending.get('status') == 'VERIFY_PENDING' and pending.get('remote_id'):
                # A Meta já aceitou o CREATE: jamais executar outro POST.
                proof = verify_public_permalink(str(pending['remote_id']), normalized_username)
                finalize_verified_publication(post, proof, state, inflight, normalized_username)
                return 0
            # Any other checkpoint may hide an already-accepted remote POST.
            require_clear_inflight_before_post(post_id, inflight)
        assert_no_existing_publication_today(ig_id, local_today, state['published'])
        # Exclusão automática deliberadamente desativada.
        for post in sorted(due, key=lambda item: item.get('publish_at') or ''):
            post_id = str(post['id'])
            started = time.monotonic()
            remote_id = publish_post(ig_id, post, inflight)
            inflight[post_id] = {
                **(inflight.get(post_id) or {}),
                'status': 'VERIFY_PENDING',
                'remote_id': remote_id,
                'updated_at': datetime.now(timezone.utc).isoformat(),
            }
            save_json(INFLIGHT_PATH, {'inflight': inflight, 'updated_at': datetime.now(timezone.utc).isoformat()})
            proof = verify_public_permalink(remote_id, normalized_username)
            finalize_verified_publication(
                post, proof, state, inflight, normalized_username,
                elapsed=time.monotonic() - started,
            )
        return 0
    except PublisherError as exc:
        print(f'BLOQUEADO: {exc}', file=sys.stderr)
        return 1
    finally:
        if lock is not None:
            release_lock(lock)


if __name__ == '__main__':
    raise SystemExit(main())
