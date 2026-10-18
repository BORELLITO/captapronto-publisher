from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
from datetime import datetime, time, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / os.getenv("EDITORIAL_CONFIG_PATH", "content/editorial_config.json")
QUEUE_PATH = ROOT / os.getenv("QUEUE_PATH", "content/queue.json")
EDITORIAL_STATE_PATH = ROOT / os.getenv("EDITORIAL_STATE_PATH", "content/editorial_state.json")
PUBLISHED_STATE_PATH = ROOT / os.getenv("PUBLISHED_STATE_PATH", "state/published.json")
ENGINE_MODE = os.getenv("CONTENT_ENGINE_MODE", "library").strip().lower()
DRY_RUN = os.getenv("CONTENT_ENGINE_DRY_RUN", "false").lower() in {"1", "true", "yes"}
TIMEOUT = 45

class EngineError(RuntimeError):
    pass

DEFAULT_ASSETS = [
    {"id":"enquanto-voce-pensa-v2","image_url":"https://res.cloudinary.com/ka94rkzi/image/upload/v1792347682/nesvwyu6sg33ifzxfuky.png","visual_family":"tipografico","allowed_blueprints":["method-01","method-02","errors-01","positioning-01","preparation-01"]},
    {"id":"antes-do-imovel-v1","image_url":"https://res.cloudinary.com/ka94rkzi/image/upload/v1792348257/g3mm56wfq4zikiw35mpv.png","visual_family":"documental","allowed_blueprints":["behavior-01","behavior-02","practice-01","street-01","street-02"]},
]

BLUEPRINTS = [
    {"id":"method-01","pillar":"metodo","format":"impacto","stage":"clareza","headline":"MÉTODO NÃO É BUROCRACIA.","body":"É o que impede cada captação de começar do zero.","turn":"Quando existe um jeito claro de agir, você ganha presença — e o proprietário percebe.","hashtags":["#captaçãodeimóveis","#captadordeimóveis","#mercadoimobiliário","#metodocaptapronto"],"emoji":"🧭","visual_family":"tipografico"},
    {"id":"method-02","pillar":"metodo","format":"contraste","stage":"desejo","headline":"IMPROVISO CUSTA PRESENÇA.","body":"Sem uma base, cada conversa vira uma tentativa isolada.","turn":"O captador que se prepara não precisa parecer insistente. Ele parece pronto.","hashtags":["#captaçãodeimóveis","#corretordeimóveis","#captadordeimóveis","#metodocaptapronto"],"emoji":"📌","visual_family":"editorial"},
    {"id":"errors-01","pillar":"erros","format":"pergunta","stage":"atenção","headline":"QUANTAS OPORTUNIDADES VOCÊ NÃO PERCEBEU?","body":"Nem toda perda acontece depois do não.","turn":"Às vezes, ela acontece antes: quando o momento pede atenção e você chega apenas com pressa.","hashtags":["#captaçãodeimóveis","#oportunidadeimobiliária","#captadordeimóveis","#metodocaptapronto"],"emoji":"👀","visual_family":"tipografico"},
    {"id":"positioning-01","pillar":"posicionamento","format":"reflexao","stage":"desejo","headline":"SER LEMBRADO TAMBÉM É CAPTAR.","body":"A confiança começa muito antes da assinatura.","turn":"Quem se posiciona com clareza deixa de ser só mais um contato na agenda.","hashtags":["#posicionamentoprofissional","#captaçãodeimóveis","#mercadoimobiliário","#metodocaptapronto"],"emoji":"🤝","visual_family":"editorial"},
    {"id":"preparation-01","pillar":"preparacao","format":"reflexao","stage":"ação","headline":"A PRÓXIMA CAPTAÇÃO COMEÇA ANTES DO CONTATO.","body":"Começa na forma como você observa, organiza e se prepara.","turn":"Evoluir não é falar mais. É chegar melhor.","hashtags":["#captaçãodeimóveis","#captadordeimóveis","#preparaçãoprofissional","#metodocaptapronto"],"emoji":"🔎","visual_family":"tipografico"},
    {"id":"behavior-01","pillar":"comportamento","format":"cena","stage":"identificação","headline":"ANTES DO IMÓVEL, EXISTE UM MOMENTO.","body":"Uma mudança de cidade. Uma família que cresceu. Um plano que mudou.","turn":"Quem enxerga só a casa perde o contexto que faz a oportunidade aparecer.","hashtags":["#captaçãodeimóveis","#captadordeimóveis","#mercadoimobiliário","#metodocaptapronto"],"emoji":"🏠","visual_family":"documental"},
    {"id":"behavior-02","pillar":"comportamento","format":"observacao","stage":"clareza","headline":"A PLACA NÃO CONTA TUDO.","body":"Ela mostra que existe um imóvel. Não mostra por que aquela decisão começou.","turn":"A leitura certa começa quando você presta atenção no que não está escrito.","hashtags":["#captaçãodeimóveis","#observação","#captadordeimóveis","#metodocaptapronto"],"emoji":"📝","visual_family":"documental"},
    {"id":"practice-01","pillar":"pratica","format":"observacao","stage":"clareza","headline":"NÃO COMECE PELA PRESSA.","body":"Comece entendendo o que está acontecendo.","turn":"Uma boa abordagem não atropela a conversa. Ela encontra o ponto certo para continuar.","hashtags":["#captaçãodeimóveis","#dicaprofissional","#captadordeimóveis","#metodocaptapronto"],"emoji":"🎯","visual_family":"documental"},
    {"id":"street-01","pillar":"rua","format":"cena","stage":"identificação","headline":"A RUA ENTREGA SINAIS.","body":"Uma fachada cuidada. Uma rotina diferente. Um imóvel que começa a mudar.","turn":"Captação também é presença: olhar, registrar e saber quando uma conversa faz sentido.","hashtags":["#captaçãodeimóveis","#rotinadecaptador","#mercadoimobiliário","#metodocaptapronto"],"emoji":"🚶","visual_family":"documental"},
    {"id":"street-02","pillar":"rua","format":"pergunta","stage":"atenção","headline":"VOCÊ ESTÁ PRESENTE OU SÓ PASSANDO?","body":"A oportunidade raramente chega com um aviso pronto.","turn":"Quem aprende a observar encontra conversas antes que elas virem anúncio.","hashtags":["#captaçãodeimóveis","#captadordeimóveis","#rotinadecaptador","#metodocaptapronto"],"emoji":"📍","visual_family":"documental"},
]

def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError) as exc:
        raise EngineError(f"Não consegui ler {path}: {exc}") from exc

def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write(chr(10))
    temp.replace(path)

def load_config() -> dict[str, Any]:
    config = load_json(CONFIG_PATH, {})
    if config.get("account") != "@metodocaptapronto":
        raise EngineError("A configuração não está protegida para @metodocaptapronto.")
    if config.get("timezone") != "America/Sao_Paulo":
        raise EngineError("O fuso editorial precisa ser America/Sao_Paulo.")
    return config

def load_assets() -> list[dict[str, Any]]:
    assets = load_json(ROOT / "content/assets.json", DEFAULT_ASSETS)
    if not isinstance(assets, list) or not assets:
        raise EngineError("A biblioteca de artes está vazia.")
    valid = []
    for asset in assets:
        try:
            width = int(asset.get("width", 0))
            height = int(asset.get("height", 0))
            quality = float(asset.get("quality_score", 0))
        except (TypeError, ValueError):
            continue
        if (
            asset.get("approved", True) is True
            and quality >= 8
            and width >= 2160
            and height >= 2700
            and str(asset.get("image_url", "")).startswith("https://")
        ):
            valid.append(asset)
    if not valid:
        raise EngineError("A biblioteca de artes não possui peças aprovadas em 4K (mínimo 2160x2700).")
    return valid

def parse_slot(value: str) -> time:
    try:
        hour, minute = value.split(":", 1)
        return time(hour=int(hour), minute=int(minute))
    except (ValueError, TypeError) as exc:
        raise EngineError(f"Horário editorial inválido: {value}") from exc

def slot_target(now_local: datetime, slots: list[str], requested: str | None = None) -> tuple[datetime, int]:
    parsed = sorted((parse_slot(value), value) for value in slots)
    if requested:
        requested_time = parse_slot(requested)
        for index, (slot_time, _) in enumerate(parsed):
            if slot_time == requested_time:
                return now_local.replace(hour=slot_time.hour, minute=slot_time.minute, second=0, microsecond=0), index
        raise EngineError(f"O slot {requested} não existe na configuração.")
    eligible = [(index, slot_time) for index, (slot_time, _) in enumerate(parsed) if slot_time <= now_local.timetz().replace(tzinfo=None)]
    if not eligible:
        return now_local.replace(hour=parsed[0][0].hour, minute=parsed[0][0].minute, second=0, microsecond=0), 0
    index, slot_time = eligible[-1]
    return now_local.replace(hour=slot_time.hour, minute=slot_time.minute, second=0, microsecond=0), index

def build_caption(blueprint: dict[str, Any], cta: str) -> str:
    separator = chr(10) * 2
    return separator.join([f"{blueprint['headline']} {blueprint['emoji']}", blueprint["body"], blueprint["turn"], cta, " ".join(blueprint["hashtags"])])

def load_history(state: dict[str, Any], queue: dict[str, Any]) -> list[dict[str, Any]]:
    history = list(state.get("history", []))
    known = {str(item.get("id")) for item in history}
    for post in sorted(queue.get("posts", []), key=lambda item: str(item.get("publish_at", ""))):
        editorial = post.get("editorial") or {}
        if post.get("id") and post.get("id") not in known and editorial:
            history.append({"id": post.get("id"), **editorial})
            known.add(str(post.get("id")))
    return history[-20:]

def choose_blueprint(history: list[dict[str, Any]], sequence: int) -> dict[str, Any]:
    recent_ids = {item.get("blueprint_id") for item in history[-6:]}
    recent_pillars = {item.get("pillar") for item in history[-3:]}
    recent_formats = {item.get("format") for item in history[-3:]}
    offset = sequence % len(BLUEPRINTS)
    ordered = BLUEPRINTS[offset:] + BLUEPRINTS[:offset]
    def score(item: dict[str, Any]) -> int:
        return (100 if item["id"] not in recent_ids else 0) + (20 if item["pillar"] not in recent_pillars else 0) + (10 if item["format"] not in recent_formats else 0)
    return max(enumerate(ordered), key=lambda pair: (score(pair[1]), -pair[0]))[1]

def choose_asset(assets: list[dict[str, Any]], blueprint: dict[str, Any], history: list[dict[str, Any]], sequence: int) -> dict[str, Any]:
    recent_assets = [item.get("asset_id") for item in history[-3:]]
    recent_families = [item.get("visual_family") for item in history[-2:]]
    compatible = [asset for asset in assets if blueprint["id"] in asset.get("allowed_blueprints", [])]
    pool = compatible or assets
    fresh = [asset for asset in pool if asset.get("id") not in recent_assets]
    varied = [asset for asset in fresh if asset.get("visual_family") not in recent_families]
    if varied:
        pool = varied
    elif fresh:
        pool = fresh
    return pool[sequence % len(pool)]

def image_prompt(config: dict[str, Any], blueprint: dict[str, Any]) -> str:
    family = next((item for item in config.get("visual_families", []) if item.get("id") == blueprint.get("visual_family")), {})
    rules = config.get("visual_rules", {})
    gate = config.get("senior_design_gate", {})
    quality_bar = "; ".join(gate.get("quality_bar", []))
    rejects = "; ".join(gate.get("reject", []))
    return ("Atue como diretor de arte e designer gráfico sênior. Crie uma peça autoral de marca para o Instagram do CAPTAPRONTO, "
        "com acabamento humano, editorial e profissional — nunca como um template, stock genérico ou imagem de IA. "
        "Formato vertical 4:5, master 4K 2160x2700, respeitando área segura. "
        f"Tema: {blueprint['headline']}. Ideia: {blueprint['body']} {blueprint['turn']} "
        f"Família visual: {family.get('label', blueprint.get('visual_family'))}. Direção: {family.get('direction', '')}. "
        f"Paleta: {', '.join(rules.get('palette', []))}. Use somente a headline exata, com ortografia perfeita. "
        f"Régua de qualidade: {quality_bar}. Rejeite: {rejects}. "
        "Faça escolhas intencionais de grid, kerning, escala, contraste, luz, textura e espaço negativo. "
        "Não adicionar logo, selo, rodapé, ícones ou frases extras sem função.")

def api_request(method: str, url: str, *, headers: dict[str, str] | None = None, body: bytes | None = None) -> dict[str, Any]:
    request = Request(url, data=body, headers=headers or {}, method=method.upper())
    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise EngineError(f"API de geração retornou HTTP {exc.code}: {detail[:400]}") from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise EngineError(f"Falha na API de geração: {exc}") from exc

def make_multipart(fields: dict[str, str], filename: str, content: bytes, content_type: str) -> tuple[bytes, str]:
    boundary = "----CaptaprontoBoundary" + hashlib.sha256(content[:64]).hexdigest()[:16]
    crlf = bytes((13, 10))
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.extend([f"--{boundary}".encode(), crlf, f'Content-Disposition: form-data; name="{key}"'.encode(), crlf, crlf, value.encode(), crlf])
    chunks.extend([f"--{boundary}".encode(), crlf, f'Content-Disposition: form-data; name="file"; filename="{filename}"'.encode(), crlf, f"Content-Type: {content_type}".encode(), crlf, crlf, content, crlf, f"--{boundary}--".encode(), crlf])
    return b"".join(chunks), boundary

def generate_api_asset(config: dict[str, Any], blueprint: dict[str, Any]) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise EngineError("CONTENT_ENGINE_MODE=api exige o segredo OPENAI_API_KEY.")
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "ka94rkzi").strip()
    upload_preset = os.getenv("CLOUDINARY_UPLOAD_PRESET", "captapronto_auto").strip()
    if not cloud_name or not upload_preset:
        raise EngineError("Modo api exige CLOUDINARY_CLOUD_NAME e CLOUDINARY_UPLOAD_PRESET.")
    payload = json.dumps({"model":os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1"), "prompt":image_prompt(config, blueprint), "size":"1024x1536", "quality":os.getenv("OPENAI_IMAGE_QUALITY", "medium"), "output_format":"png"}).encode("utf-8")
    response = api_request("POST", "https://api.openai.com/v1/images/generations", headers={"Authorization":f"Bearer {api_key}", "Content-Type":"application/json"}, body=payload)
    item = (response.get("data") or [{}])[0]
    if item.get("b64_json"):
        image_bytes = base64.b64decode(item["b64_json"])
        body, boundary = make_multipart({"upload_preset":upload_preset, "folder":"captapronto"}, "captapronto.png", image_bytes, "image/png")
        upload = api_request("POST", f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload", headers={"Content-Type":f"multipart/form-data; boundary={boundary}"}, body=body)
        url = str(upload.get("secure_url", ""))
    else:
        url = str(item.get("url", ""))
    if not url.startswith("https://"):
        raise EngineError("A geração de arte não retornou uma URL pública HTTPS.")
    return url

def make_post(config: dict[str, Any], queue: dict[str, Any], state: dict[str, Any], target: datetime, slot_index: int) -> dict[str, Any]:
    history = load_history(state, queue)
    blueprint = choose_blueprint(history, int(state.get("sequence", 0)))
    asset = choose_asset(load_assets(), blueprint, history, int(state.get("sequence", 0)))
    if ENGINE_MODE == "api":
        image_url = generate_api_asset(config, blueprint)
        asset_id = f"generated-{blueprint['id']}-{target.strftime('%Y%m%d%H%M')}"
        generated_by = "api"
    elif ENGINE_MODE == "library":
        image_url = asset["image_url"]
        asset_id = asset["id"]
        generated_by = "approved-library"
    else:
        raise EngineError(f"CONTENT_ENGINE_MODE desconhecido: {ENGINE_MODE}")
    ctas = config.get("cta_variants") or []
    if not ctas:
        raise EngineError("Nenhum CTA configurado.")
    cta = ctas[int(state.get("sequence", 0)) % len(ctas)]
    post_id = f"captapronto-{target.strftime('%Y-%m-%d')}-{slot_index + 1:03d}"
    editorial = {"brand":"CAPTAPRONTO","account":"@metodocaptapronto","blueprint_id":blueprint["id"],"pillar":blueprint["pillar"],"format":blueprint["format"],"stage":blueprint["stage"],"visual_family":asset.get("visual_family", blueprint["visual_family"]),"quality_score":asset.get("quality_score", 9),"asset_id":asset_id,"cta":cta,"generated_by":generated_by,"image_prompt":image_prompt(config, blueprint) if ENGINE_MODE == "api" else None}
    return {"id":post_id,"enabled":True,"publish_at":target.isoformat(),"image_url":image_url,"caption":build_caption(blueprint, cta),"editorial":editorial}

def main() -> int:
    try:
        config = load_config()
        queue = load_json(QUEUE_PATH, {"posts":[]})
        state = load_json(EDITORIAL_STATE_PATH, {"sequence":0,"history":[]})
        published = load_json(PUBLISHED_STATE_PATH, {"published":{}})
        now_local = datetime.now(timezone.utc).astimezone(ZoneInfo(config["timezone"]))
        target, slot_index = slot_target(now_local, config["cadence"]["slots"], os.getenv("EDITORIAL_SLOT") or None)
        post_id = f"captapronto-{target.strftime('%Y-%m-%d')}-{slot_index + 1:03d}"
        existing_ids = {str(post.get("id")) for post in queue.get("posts", [])}
        if post_id in existing_ids or post_id in published.get("published", {}):
            print(f"Já existe conteúdo para {post_id}; nada novo foi criado.")
            return 0
        if DRY_RUN:
            print(json.dumps(make_post(config, queue, dict(state), target, slot_index), ensure_ascii=False, indent=2))
            return 0
        post = make_post(config, queue, state, target, slot_index)
        queue.setdefault("posts", []).append(post)
        queue["posts"] = sorted(queue["posts"], key=lambda item: str(item.get("publish_at", "")))
        history = load_history(state, queue)
        history.append({"id":post["id"], **post["editorial"]})
        state["sequence"] = int(state.get("sequence", 0)) + 1
        state["history"] = history[-20:]
        save_json(QUEUE_PATH, queue)
        save_json(EDITORIAL_STATE_PATH, state)
        print(f"Criado: {post['id']} | {post['editorial']['pillar']} | {post['editorial']['format']} | {ENGINE_MODE}")
        return 0
    except EngineError as exc:
        print(f"MOTOR BLOQUEADO: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
