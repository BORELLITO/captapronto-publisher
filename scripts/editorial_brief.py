"""Reproducible editorial research brief. Does not create, approve, or publish media."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo("America/Sao_Paulo")

# Qualitative, grounded field situations. No statistics or implied client data.
ANGLES = [
    ("primeira-observacao", "rua", "antes-da-placa", "O detalhe que aparece antes da placa", "Uma mudança na rotina de uma rua pode merecer observação, não uma conclusão", "fachada-documental"),
    ("portao-fechado", "comportamento", "o-proprietario-percebe", "Portão fechado não é convite", "Um limite claro também informa como agir com respeito", "objeto-silencioso"),
    ("pergunta-invasiva", "erros", "erro-que-parece-detalhe", "Uma pergunta no momento errado", "Conhecer o contexto pode ser mais útil do que insistir em informações pessoais", "tipografia-respiro"),
    ("rota-ineficiente", "preparacao", "caderno-de-campo", "A rota é parte do trabalho", "Uma visita bem planejada reduz deslocamentos desnecessários", "caderno-mapa"),
    ("promessa-preco", "posicionamento", "duas-leituras", "A diferença entre hipótese e preço", "Valor estimado não deve ser apresentado como avaliação comprovada", "papel-e-caneta"),
    ("silencio-proprietario", "comportamento", "captacao-sem-pressa", "Nem todo silêncio pede insistência", "Registrar o contato e respeitar o tempo do proprietário pode preservar a relação", "porta-luz-natural"),
    ("caderno-desorganizado", "metodo", "caderno-de-campo", "Anotar não basta", "Informação útil precisa ser localizável e atualizada", "mesa-documental"),
    ("dados-sem-verificar", "erros", "erro-que-parece-detalhe", "Um dado errado muda a conversa", "Não divulgar metragem ou condição sem confirmar a fonte", "documento-macro"),
    ("retorno-sem-contexto", "pratica", "o-proprietario-percebe", "O próximo contato começa no anterior", "Um registro objetivo evita repetir perguntas que já foram respondidas", "celular-em-mesa"),
    ("risco-exposicao", "posicionamento", "captacao-sem-pressa", "Discrição também é profissionalismo", "Endereços e contatos de terceiros exigem cuidado ao compartilhar", "caderno-fechado"),
    ("recusa-clara", "comportamento", "captacao-sem-pressa", "Saber recuar faz parte", "Uma negativa explícita precisa ser respeitada", "silhueta-sem-pessoa"),
    ("parceria-corretor", "posicionamento", "duas-leituras", "Captação e negociação não são a mesma função", "Informações verificadas ajudam o corretor responsável no atendimento", "ficha-sobria"),
    ("foto-sem-consentimento", "erros", "erro-que-parece-detalhe", "Nem toda foto deve ser feita", "Respeite privacidade e autorização ao registrar imóveis de terceiros", "camera-pousada"),
    ("sinal-sem-prova", "rua", "sinais-da-rua", "Um sinal ainda não é um imóvel disponível", "Uma fachada vazia não confirma intenção de venda", "fachada-vazia"),
    ("placa-desatualizada", "pratica", "antes-da-placa", "A placa pode estar atrasada", "A disponibilidade precisa ser confirmada antes de indicar oportunidade", "placa-detalhe"),
    ("checklist-extenso", "metodo", "caderno-de-campo", "Anotações demais, clareza de menos", "Priorize dados essenciais sem transformar a abordagem em interrogatório", "lista-minimalista"),
    ("horario-abordagem", "preparacao", "captacao-sem-pressa", "A hora também comunica", "Escolha momentos adequados para contato, sem presumir disponibilidade", "relogio-sombra"),
    ("lead-nao-qualificado", "pratica", "duas-leituras", "Não confunda curiosidade com intenção", "Pergunte com tato e registre apenas o que foi informado", "cartao-anotacao"),
    ("preparo-documental", "metodo", "o-proprietario-percebe", "O que você sabe antes de perguntar?", "Preparação reduz perguntas repetidas e afirmações precipitadas", "documento-em-mesa"),
    ("observacao-e-fato", "rua", "sinais-da-rua", "Observação não é confirmação", "Separe o que viu, o que ouviu e o que realmente confirmou", "caderno-tres-colunas"),
    ("descricao-generalista", "pratica", "erro-que-parece-detalhe", "O anúncio genérico começa na captação", "Uma descrição específica precisa refletir características verificadas", "detalhe-arquitetonico"),
    ("processo-sem-notas", "metodo", "caderno-de-campo", "Memória não é método", "Uma nota objetiva permite retomar o contato com contexto", "bloco-notas"),
    ("expectativa-irreal", "posicionamento", "o-proprietario-percebe", "Confiança não nasce de promessas", "Transparência sobre o que depende de confirmação evita expectativas indevidas", "luz-parede"),
    ("reabordagem", "comportamento", "captacao-sem-pressa", "O intervalo importa", "Só retome quando houver contexto legítimo e respeitoso para conversar", "agenda-fechada"),
]

LAYOUTS = [
    ("documental-close", "fotografia documental em detalhe real com headline no vazio"),
    ("editorial-split", "painel editorial assimétrico com fotografia recortada e amplo respiro"),
    ("typographic-hero", "headline curta em tipografia dominante, objeto real discreto"),
    ("paper-notes", "registro de campo em papel real, composição óptica equilibrada"),
    ("architecture-shadow", "plano arquitetônico real com luz lateral e texto hierarquizado"),
    ("material-macro", "textura e objeto único, contraste claro, CTA sutil"),
]


def load_json(path: Path, default: dict) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def make_brief(day: date, state: dict, queue: dict, published: dict, config: dict,
               *, excluded_topic_ids: set[str] | None = None) -> dict:
    post_id = f"captapronto-{day.isoformat()}-001"
    if post_id in (published.get("published") or {}):
        raise ValueError("Data já publicada, não preparar novo post com ID repetido.")
    if any(item.get("id") == post_id for item in queue.get("posts", [])):
        raise ValueError("Já existe conteúdo em fila para a data; não criar briefing concorrente.")
    sequence = state.get("sequence")
    if type(sequence) is not int or sequence < 0:
        raise ValueError("Sequência editorial ausente ou inválida.")
    history = state.get("history") or []
    if not isinstance(history, list):
        raise ValueError("Histórico editorial inválido.")
    recent_topics = {h.get("topic_id") for h in history[-12:]} | set(excluded_topic_ids or ())
    recent_series = {h.get("series_id") for h in history[-4:]}
    recent_layouts = {h.get("layout_id") for h in history[-4:]}
    counts = {a[0]: sum(h.get("topic_id") == a[0] for h in history) for a in ANGLES}
    seed = int.from_bytes(hashlib.sha256(
        f"captapronto-one-engine-v1:{day.isoformat()}:{sequence}".encode("utf-8")
    ).digest()[:8], "big")
    rng = random.Random(seed)
    pool = [a for a in ANGLES if a[0] not in recent_topics]
    if not pool:
        raise ValueError("Sem tema inédito no horizonte anti-repetição: ampliar acervo antes de continuar.")
    rng.shuffle(pool)
    # Least used theme wins; prefer a nonrecent series, then seeded variety.
    pool.sort(key=lambda a: (counts[a[0]], a[2] in recent_series))
    theme = pool[0]
    layouts = list(LAYOUTS)
    rng.shuffle(layouts)
    layout = next((item for item in layouts if item[0] not in recent_layouts), layouts[0])
    media_type = "IMAGE" if sequence % 2 == 0 else "CAROUSEL"
    slides = ["single"] if media_type == "IMAGE" else [
        "cover", "context", "tension", "interpretation", "turn", "cta"
    ]
    if (config.get("format_policy") or {}).get("sequence") != ["IMAGE", "CAROUSEL"]:
        raise ValueError("Configuração de alternância divergente do contrato.")
    return {
        "schema_version": 1,
        "status": "BRIEF_ONLY_NOT_APPROVED",
        "post_id": post_id,
        "date": day.isoformat(),
        "account": "@metodocaptapronto",
        "expected_sequence": sequence,
        "media_type": media_type,
        "topic_id": theme[0],
        "topic_pillar": theme[1],
        "series_id": theme[2],
        "hook_draft": theme[3],
        "factual_boundary": theme[4],
        "visual": {
            "layout_id": layout[0], "layout_direction": layout[1],
            "reference_scene": theme[5], "master_px": [2160, 2700],
            "ratio": "4:5", "safe_margin_min_px": 140,
            "mobile_qa_width_px": 360, "optical_balance": True,
            "text_rule": "1 assunto/slide; hierarquia e ortografia revisadas; sem contador de slides",
            "brand_rule": "logo oficial pequena, sem fundo, rodapé em área segura",
            "colors": ["azul-petróleo", "preto", "off-white", "branco", "laranja contido"],
            "slides_roles": slides,
        },
        "writing_direction": {
            "caption_count": 1, "caption_relation": "complementa o conjunto, não transcreve slides",
            "voice": "natural, específica e profissional, sem frases de efeito vazias",
            "cta": "Conheça o CAPTAPRONTO. Link na bio ✅",
            "verified_claims_only": True, "avoid": ["estatísticas sem fonte", "garantias", "invasão de privacidade", "atribuições exclusivas do corretor"],
        },
        "gates": {
            "editorial_fact_check": "PENDING",
            "mobile_design_qa": "PENDING",
            "rights_clearance": "PENDING",
            "human_visual_approval": "PENDING",
            "ready_to_publish": False,
        },
        "notes": "Plano gerado, não imagem ou publicação; só lote premium validado poderá ser enviado à Meta.",
    }


def effective_editorial_state(state: dict, queue: dict, ledger: dict) -> dict:
    """Rebuild missing editorial progress from *verified* remote publications only.

    No filesystem writes here. This repairs an interrupted ledger-first publish
    without ever treating staged or rejected material as published.
    """
    effective = dict(state)
    history = list(effective.get("history") or [])
    known = {str(item.get("id")) for item in history}
    sequence = effective.get("sequence")
    if type(sequence) is not int or sequence < 0:
        raise ValueError("Sequência editorial inválida.")
    verified = {
        str(post_id) for post_id, data in (ledger.get("published") or {}).items()
        if isinstance(data, dict) and data.get("verified") is True
    }
    matches = []
    for post in queue.get("posts", []):
        if not isinstance(post, dict) or str(post.get("id")) not in verified:
            continue
        editorial = post.get("editorial") or {}
        number = editorial.get("sequence")
        if type(number) is int and number >= 0:
            matches.append((number, str(post["id"]), editorial))
    for number, post_id, editorial in sorted(matches):
        sequence = max(sequence, number + 1)
        if post_id not in known:
            history.append({"id": post_id, **editorial})
            known.add(post_id)
    effective["sequence"] = sequence
    effective["history"] = history
    return effective


def next_available_day(today: date, queue: dict, published: dict, horizon_days: int = 31) -> date | None:
    """Choose a free calendar date without consuming a publication sequence."""
    occupied = {
        str(item.get("id") or "") for item in queue.get("posts", [])
    } | set((published.get("published") or {}).keys())
    for offset in range(horizon_days):
        candidate = today + timedelta(days=offset)
        if f"captapronto-{candidate.isoformat()}-001" not in occupied:
            return candidate
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="YYYY-MM-DD local; padrão: hoje ou amanhã se já publicado")
    parser.add_argument("--output", default="reports/editorial_brief.json")
    args = parser.parse_args()
    state = load_json(ROOT / "content/editorial_state.json", {})
    queue = load_json(ROOT / "content/queue.json", {"posts": []})
    published = load_json(ROOT / "state/published.json", {"published": {}})
    state = effective_editorial_state(state, queue, published)
    config = load_json(ROOT / "content/editorial_config.json", {})
    today = datetime.now(TZ).date()
    if args.date:
        day = date.fromisoformat(args.date)
        brief = make_brief(day, state, queue, published, config)
    else:
        # Buscar a primeira data sem conteúdo, preservando a sequência
        # até que a Meta confirme a publicação remota.
        day = next_available_day(today, queue, published)
        if day is not None:
            brief = make_brief(day, state, queue, published, config)
        else:
            brief = {
                "schema_version": 1, "status": "NO_FREE_DATE",
                "account": "@metodocaptapronto", "searched_days": 31,
                "ready_to_publish": False,
                "notes": "Sem data livre para briefing; nenhum post foi gerado ou aprovado.",
            }
    output = ROOT / args.output
    if not output.resolve().is_relative_to((ROOT / "reports").resolve()):
        raise ValueError("Briefing só pode ser gravado em reports/.")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if brief.get("status") == "BRIEF_ONLY_NOT_APPROVED":
        print(f"EDITORIAL_BRIEF_ONLY: {brief['post_id']} {brief['media_type']} {brief['topic_id']} / {brief['visual']['layout_id']}")
    else:
        print("EDITORIAL_BRIEF_SKIPPED: sem data livre; preservando fila e ledger.")


if __name__ == "__main__":
    main()
