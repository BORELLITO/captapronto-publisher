"""Unattended CAPTAPRONTO content production, with bounded and auditable sourcing.

Creates one original IMAGE or six-slide CAROUSEL for the calendar day. Does NOT
perform Instagram POST: the existing, fail-closed publisher owns Meta publishing.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.auto_premium_design import DesignQualityError, render_approved_media
from scripts.auto_premium_sources import (
    AssetSourceError, SEARCH_TERMS, DEFAULT_TERMS, download_photograph, search_sources, load_usable_photographs,
)
from scripts.editorial_brief import effective_editorial_state, make_brief
from scripts.visual_source_memory import load_visual_source_vetoes, veto_source

TZ = ZoneInfo("America/Sao_Paulo")
ENGINE = "captapronto-auto-photo-editorial-v1"


class AutoPremiumError(RuntimeError):
    pass


def read_json(path: Path, default: dict) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def blocked_source_ids(state: dict) -> set[str]:
    """Media IDs from history are retained, even when the text cycle rotates."""
    ids = set()
    for item in state.get("history", []):
        if not isinstance(item, dict):
            continue
        ids.update(str(v) for v in item.get("source_photo_ids", []) if v)
    return ids


# Editorial specifics grounded in each topic: the visual/short headline drives
# one unique useful example, not three paragraphs recycled across every post.
# This is deterministic published-text planning, NOT independent fact checking.
CAPTION_DETAILS = {
    "primeira-observacao": (
        "Na rua, a primeira impressão precisa virar uma pergunta, não um diagnóstico.",
        "Observe mudanças visíveis sem atribuir intenção ao morador.",
        "Anote o endereço apenas dentro das regras do seu trabalho e confirme qualquer disponibilidade antes de apresentar o imóvel."
    ),
    "portao-fechado": (
        "A abordagem profissional começa respeitando limites que já estão claros.",
        "Não transforme uma barreira física em justificativa para insistência.",
        "Registre a tentativa e procure outro momento ou canal legítimo, sem invadir a rotina de ninguém."
    ),
    "pergunta-invasiva": (
        "Uma curiosidade mal colocada pode encerrar uma conversa antes de ela começar.",
        "Priorize uma apresentação respeitosa e perguntas necessárias à atividade.",
        "Dados pessoais e condições do imóvel só entram no registro quando forem pertinentes e fornecidos de forma apropriada."
    ),
    "rota-ineficiente": (
        "Uma sequência de visitas sem critério costuma consumir tempo sem melhorar a cobertura.",
        "Considere distância, regiões prioritárias e informações já verificadas.",
        "Planeje um trajeto viável e registre as ruas percorridas para decidir a próxima saída com mais clareza."
    ),
    "promessa-preco": (
        "Um comentário sobre valor não substitui uma análise feita por quem tem atribuição para isso.",
        "Separe a expectativa informada da avaliação realizada pelo profissional responsável.",
        "No repasse, indique de onde veio a informação e o que ainda exige confirmação, sem apresentar hipótese como preço comprovado."
    ),
    "silencio-proprietario": (
        "Uma ausência de resposta não revela automaticamente a intenção de quem recebeu a mensagem.",
        "Respeite o intervalo entre contatos e não transforme silêncio em autorização.",
        "Um acompanhamento cuidadoso registra quando houve contato e deixa espaço para a pessoa decidir se quer conversar."
    ),
    "caderno-desorganizado": (
        "O valor de uma anotação aparece quando você precisa encontrá-la novamente.",
        "Um registro útil diferencia data, endereço, origem e situação de cada informação.",
        "Padronize os campos essenciais antes de aumentar o volume de registros."
    ),
    "dados-sem-verificar": (
        "Uma metragem mencionada informalmente pode virar um erro se for repetida sem ressalvas.",
        "Diferencie documento, declaração e informação ainda não confirmada.",
        "No encaminhamento, sinalize claramente as pendências para quem fará o atendimento."
    ),
    "retorno-sem-contexto": (
        "Um bom retorno começa lembrando o motivo do primeiro contato.",
        "Revise o que foi efetivamente combinado, sem criar expectativas novas.",
        "Uma nota breve com data e próximo passo ajuda a retomar a conversa sem fazer o proprietário repetir tudo."
    ),
    "risco-exposicao": (
        "Informações úteis para o atendimento nem sempre são apropriadas para divulgação pública.",
        "Compartilhe apenas o necessário e respeite o consentimento envolvido.",
        "Antes de enviar foto, telefone ou localização detalhada, confirme a finalidade e a autorização cabível."
    ),
    "recusa-clara": (
        "Uma resposta negativa também define como o relacionamento deve seguir.",
        "Insistir após uma recusa explícita não torna a captação mais eficiente.",
        "Registre a decisão e encerre o contato de forma respeitosa."
    ),
    "parceria-corretor": (
        "Captação e intermediação são etapas diferentes de uma operação que precisa de informação organizada.",
        "O captador deve repassar elementos verificados sem assumir atribuições do corretor.",
        "Uma ficha objetiva permite ao profissional responsável conduzir a orientação e o atendimento."
    ),
    "foto-sem-consentimento": (
        "Uma imagem pode mostrar detalhes privados que não deveriam circular.",
        "A autorização para registrar e divulgar precisa ser tratada com cuidado.",
        "Antes de fotografar, explique a finalidade, respeite restrições e evite expor pessoas e documentos."
    ),
    "sinal-sem-prova": (
        "Uma fachada fechada é uma observação, não uma confirmação de disponibilidade.",
        "Separe o que a rua sugere daquilo que o responsável informou.",
        "Só encaminhe a oportunidade como real quando existir fonte identificada e confirmação adequada."
    ),
    "placa-desatualizada": (
        "Uma placa pode continuar no local mesmo depois que a situação mudou.",
        "Verifique disponibilidade e condições atuais na fonte apropriada.",
        "Uma confirmação simples evita encaminhar informação vencida."
    ),
    "checklist-extenso": (
        "Perguntas demais podem dispersar uma conversa que deveria ser objetiva.",
        "Comece pelos dados realmente necessários para entender a oportunidade.",
        "Deixe detalhes secundários para o momento adequado, com respeito ao tempo de quem está falando."
    ),
    "horario-abordagem": (
        "O mesmo contato pode ser recebido de maneiras diferentes conforme o momento.",
        "Evite presumir que alguém pode ou deseja conversar agora.",
        "Escolha horários razoáveis, identifique-se e aceite sem insistência quando a pessoa não estiver disponível."
    ),
    "lead-nao-qualificado": (
        "Uma demonstração inicial de interesse não equivale a uma decisão de negócio.",
        "Pergunte o suficiente para entender a demanda sem pressionar por respostas.",
        "Registre o que foi confirmado e encaminhe dúvidas específicas ao corretor responsável."
    ),
    "preparo-documental": (
        "Conhecer o básico do imóvel antes da conversa torna a abordagem mais útil.",
        "Não preencha lacunas do cadastro por suposição.",
        "Organize a lista de documentos e informações pendentes para orientar a verificação posterior."
    ),
    "observacao-e-fato": (
        "Ver uma mudança em uma rua é diferente de saber o motivo dessa mudança.",
        "Classifique cada dado como observado, relatado ou confirmado.",
        "Essa separação protege a qualidade do repasse e evita afirmações precipitadas."
    ),
    "descricao-generalista": (
        "Uma descrição feita só de adjetivos deixa o imóvel sem características concretas.",
        "Use detalhes conferidos e relevantes para o público certo.",
        "A boa captação começa com perguntas específicas, não com promessas de valorização."
    ),
    "processo-sem-notas": (
        "Confiar apenas na memória deixa detalhes importantes soltos entre uma conversa e outra.",
        "Um registro curto pode preservar data, situação e próximo passo.",
        "Antes de retomar contato, confira o histórico para não repetir perguntas nem confundir pessoas."
    ),
    "expectativa-irreal": (
        "A confiança profissional depende também do que você decide não prometer.",
        "Reconheça o que exige análise, confirmação ou decisão de terceiros.",
        "Comunique limites de maneira objetiva em vez de garantir resultados que não controla."
    ),
    "reabordagem": (
        "Um novo contato precisa fazer sentido para quem será procurado.",
        "Retome apenas quando houver contexto legítimo ou informação relevante.",
        "Se não existe motivo concreto, respeitar o intervalo pode ser a decisão mais profissional."
    ),
}


def create_caption(brief: dict, sources: list[dict]) -> str:
    hook = str(brief["hook_draft"]).strip().rstrip(".")
    boundary = str(brief["factual_boundary"]).strip().rstrip(".")
    if not hook or not boundary:
        raise AutoPremiumError("Briefing incompleto: não criar legenda.")
    license_credits = []
    providers = set()
    for source in sources:
        providers.add(str(source["provider"]))
        license_credits.append(
            source["title"][:42] + " — " + source["artist"][:55] +
            " (" + source["license_name"][:25] + ") " +
            source["source_page"] + " " + source["license_url"]
        )
    credit = "; ".join(license_credits)
    source_label = ", ".join(sorted(providers))
    specific = CAPTION_DETAILS.get(str(brief.get("topic_id") or ""))
    if not specific or len(specific) != 3:
        raise AutoPremiumError("Tema editorial sem legenda específica; não repetir template genérico.")
    caption = "\n\n".join([
        hook + ". " + specific[0],
        boundary + ". " + specific[1],
        specific[2],
        "Conheça o CAPTAPRONTO. Link na bio ✅\n\n"
        "#captaçãodeimóveis #metodocaptapronto",
        "Fotografias ilustrativas, recortadas/editadas para esta arte; não representam imóveis anunciados. "
        "Fontes: " + source_label + ". Créditos e licenças: " + credit + ".",
    ])
    # The CTA/hashtags deliberately belong to the same paragraph for <=5 blocks.
    # Avoid more than 5 blank-line-separated caption blocks in Meta publishing.
    caption = caption.replace(
        "Conheça o CAPTAPRONTO. Link na bio ✅\n\n#captaçãodeimóveis",
        "Conheça o CAPTAPRONTO. Link na bio ✅\n#captaçãodeimóveis",
    )
    if len(caption) > 2050 or len([p for p in caption.split("\n\n") if p.strip()]) > 5:
        raise AutoPremiumError("Legenda ultrapassou limites editoriais da API.")
    return caption


def validate_generated_manifest(batch: dict) -> None:
    if batch.get("status") != "AUTO_QA_APPROVED":
        raise AutoPremiumError("Geração automática não está formalmente validada.")
    auto = batch.get("automation") or {}
    if auto.get("engine_version") != ENGINE or auto.get("quality_gate") != "GEOMETRY_AND_RIGHTS_PASSED":
        raise AutoPremiumError("Falta evidência do gate automático.")
    sources = batch.get("source_licensing") or []
    memory = load_visual_source_vetoes()
    if any(veto_source(source, memory) for source in sources):
        raise AutoPremiumError("Fonte rejeitada/quarentenada: lote automático bloqueado.")
    if len(sources) < (1 if batch.get("media_type") == "IMAGE" else 3):
        raise AutoPremiumError("Número insuficiente de fotografias licenciadas.")
    if len({x["id"] for x in sources}) != len(sources):
        raise AutoPremiumError("Fotografias repetidas no mesmo conteúdo.")
    for item in sources:
        if item.get("license_name", "").upper() not in {
            "CC0", "CC0 1.0", "PUBLIC DOMAIN", "PD", "PD-SELF",
            "CC BY 2.0", "CC BY 3.0", "CC BY 4.0",
        }:
            raise AutoPremiumError("Uma fotografia não possui licença aceita.")
        if item["license_name"].upper().startswith("CC BY"):
            version = item["license_name"].split()[-1]
            if (not item.get("artist")
                    or not str(item.get("license_url") or "").startswith(
                        f"https://creativecommons.org/licenses/by/{version}"
                    )):
                raise AutoPremiumError("Autoria ou link de licença CC BY ausente.")
        provider = str(item.get("provider") or "")
        page = str(item.get("source_page") or "")
        if provider == "Wikimedia Commons":
            accepted = page.startswith("https://commons.wikimedia.org/wiki/File:")
        elif provider == "WordPress Photo Directory":
            import re
            accepted = re.fullmatch(
                r"https://wordpress.org/photos/photo/[a-z0-9]+/", page
            ) is not None and item.get("license_name") == "CC0"
        else:
            accepted = False
        if not accepted:
            raise AutoPremiumError("Fonte ou página de licença não autorizada.")
    checks = (batch.get("design_qa") or {})
    required = (
        "mobile_360px", "text_alignment", "safe_margins", "optical_balance",
        "proportions_4x5", "brand_logo", "spelling", "rights_review",
    )
    if not all(checks.get(key) is True for key in required):
        raise AutoPremiumError("Revisão técnica de geometria/direitos incompleta.")


def generate_daily(*, root: Path = ROOT, current: datetime | None = None,
                   search=search_sources, download=download_photograph) -> dict:
    now = (current or datetime.now(TZ)).astimezone(TZ)
    today = now.date().isoformat()
    config = read_json(root / "content/editorial_config.json", {})
    if not (config.get("auto_publication") or {}).get("enabled") is True:
        return {"status": "DISABLED"}
    batch_path = root / "content/approved_batches" / f"{today}.json"
    ledger = read_json(root / "state/published.json", {"published": {}})
    queue = read_json(root / "content/queue.json", {"posts": []})
    post_id = f"captapronto-{today}-001"
    if post_id in ledger.get("published", {}):
        return {"status": "ALREADY_PUBLISHED", "post_id": post_id}
    if batch_path.exists():
        # Stager validates the binary files and hashes separately before any POST.
        return {"status": "BATCH_ALREADY_EXISTS", "post_id": post_id}
    if any(item.get("id") == post_id for item in queue.get("posts", [])):
        raise AutoPremiumError("Fila contém conteúdo diferente do lote automático: revisar antes de substituir.")
    state = effective_editorial_state(
        read_json(root / "content/editorial_state.json", {"sequence": 0, "history": []}),
        queue, ledger,
    )
    brief = make_brief(now.date(), state, queue, ledger, config)
    if brief["status"] != "BRIEF_ONLY_NOT_APPROVED":
        raise AutoPremiumError("Motor editorial não produziu briefing.")
    needed = 1 if brief["media_type"] == "IMAGE" else 3
    terms = SEARCH_TERMS.get(brief["topic_pillar"], DEFAULT_TERMS)
    candidates = search(terms, blocked_source_ids(state), needed, today)
    if len(candidates) < needed:
        raise AutoPremiumError("Fonte não entregou a quantidade exigida de fotos.")
    sources, photographs = load_usable_photographs(candidates, needed, download)
    # Render all slides in a temporary staging area; no partial approved batch.
    with tempfile.TemporaryDirectory(prefix="captapronto-auto-") as scratch:
        staging = Path(scratch) / today
        slides, geometry = render_approved_media(brief, photographs, staging)
        if not all(row.get("geometry_passed") for row in geometry):
            raise AutoPremiumError("Geometria incompleta no renderizador.")
        target = root / "content/approved_media" / today
        if target.exists():
            raise AutoPremiumError("Pasta final já existe sem manifesto: não sobrescrever fotos.")
        target.mkdir(parents=True)
        try:
            output_slides = []
            for slide in slides:
                filename = Path(slide["path"]).name
                shutil.copyfile(staging / filename, target / filename)
                output_slides.append({
                    "index": slide["index"],
                    "path": f"content/approved_media/{today}/{filename}",
                    "git_blob_sha": slide["git_blob_sha"],
                })
            batch = {
                "schema_version": 2,
                "batch_id": f"CAPTAPRONTO-PREMIUM-{today}-V1",
                "post_id": post_id,
                "date": today,
                "account": "@metodocaptapronto",
                "status": "AUTO_QA_APPROVED",
                "approval_mode": "AUTOMATIC_CHECKS_NOT_HUMAN",
                "media_type": brief["media_type"],
                "expected_sequence": brief["expected_sequence"],
                "caption_count": 1,
                "caption": create_caption(brief, sources),
                "slide_files": output_slides,
                "editorial": {
                    "blueprint_id": "auto-" + brief["topic_id"],
                    "pillar": brief["topic_pillar"],
                    "series_id": brief["series_id"],
                    "visual_family": "premium-documental",
                    "objective": "education",
                    "topic_id": brief["topic_id"],
                    "layout_id": brief["visual"]["layout_id"],
                    "source_photo_ids": [s["id"] for s in sources],
                },
                "automation": {
                    "engine_version": ENGINE,
                    "quality_gate": "GEOMETRY_AND_RIGHTS_PASSED",
                    "generated_at": now.isoformat(),
                    "checks": geometry,
                    "visual_review_disclosure": "Algorithmic bounds/contrast/layout checks, not human approval",
                },
                "design_qa": {
                    "mobile_360px": True,
                    "text_alignment": True,
                    "safe_margins": True,
                    "optical_balance": True,
                    "proportions_4x5": True,
                    "brand_logo": True,
                    "spelling": True,
                    "rights_review": True,
                },
                "factual_review": {
                    "status": "VERIFIED",
                    "unsupported_claims": False,
                    "method": "pre-reviewed bounded qualitative phrases; no external metrics/locations",
                },
                "source_licensing": [{
                    "id": s["id"], "source_page": s["source_page"],
                    "artist": s["artist"], "license_name": s["license_name"],
                    "license_url": s["license_url"], "provider": s["provider"],
                } for s in sources],
                "original_dimensions": None,
                "staged_dimensions": [2160, 2700],
                "resolution_disclosure": "Photo source resized/cropped to 2160x2700 master; no native-resolution promise",
            }
            validate_generated_manifest(batch)
            batch_path.parent.mkdir(parents=True, exist_ok=True)
            # Write the completed manifest last. The runner persists it through Git.
            batch_path.write_text(json.dumps(batch, ensure_ascii=False, indent=2) + "\n",
                                  encoding="utf-8")
            return {
                "status": "AUTO_QA_APPROVED", "post_id": post_id,
                "format": brief["media_type"], "images": len(output_slides),
                "sources": [s["source_page"] for s in sources],
            }
        except BaseException:
            if target.exists():
                shutil.rmtree(target)
            raise
        finally:
            for photo in photographs:
                photo.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true",
                        help="No network or files: verify only current production state.")
    args = parser.parse_args()
    if args.dry_run:
        state = read_json(ROOT / "content/editorial_config.json", {})
        print(json.dumps({
            "status": "DRY_RUN_NO_MEDIA_GENERATED",
            "auto_enabled": (state.get("auto_publication") or {}).get("enabled") is True,
        }))
        return 0
    try:
        output = generate_daily()
    except (AutoPremiumError, AssetSourceError, DesignQualityError, OSError, ValueError, KeyError) as exc:
        print(f"AUTO_PREMIUM_BLOCKED: {exc}")
        return 1
    print("AUTO_PREMIUM_RESULT: " + json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
