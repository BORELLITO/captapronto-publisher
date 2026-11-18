from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from motor_guard import assert_canonical_motor
from scripts.creative_integrity import (CreativeIntegrityError, check_human_caption, check_novel_concept_source, record_for_post)

ROOT = Path(__file__).resolve().parent
assert_canonical_motor()
CONFIG_PATH = ROOT / os.getenv('EDITORIAL_CONFIG_PATH', 'content/editorial_config.json')
CYCLE_RESET_PATH = ROOT / 'content/cycle_reset.json'
QUEUE_PATH = ROOT / os.getenv('QUEUE_PATH', 'content/queue.json')
EDITORIAL_STATE_PATH = ROOT / os.getenv('EDITORIAL_STATE_PATH', 'content/editorial_state.json')
PUBLISHED_STATE_PATH = ROOT / os.getenv('PUBLISHED_STATE_PATH', 'state/published.json')
MEDIA_REGISTRY_PATH = ROOT / os.getenv('MEDIA_REGISTRY_PATH', 'content/media_registry.json')
CREATIVE_LEDGER_PATH = ROOT / 'content/creative_ledger.json'
DRY_RUN = os.getenv('CONTENT_ENGINE_DRY_RUN', 'false').lower() in {'1', 'true', 'yes'}
REGENERATE_POST_ID = os.getenv('REGENERATE_POST_ID', '').strip() or os.getenv('AUTO_REFRESH_POST_ID', '').strip()
REGENERATE_BLUEPRINT_ID = os.getenv('REGENERATE_BLUEPRINT_ID', '').strip()
REGENERATE_ASSET_ID = os.getenv('REGENERATE_ASSET_ID', '').strip()
REGENERATE_SEQUENCE = os.getenv('REGENERATE_SEQUENCE', '').strip()
REGENERATE_MEDIA_TYPE = os.getenv('REGENERATE_MEDIA_TYPE', '').strip().upper()
REFRESH_UNPUBLISHED_ONLY = (os.getenv('REFRESH_UNPUBLISHED_ONLY', 'false').lower() in {'1', 'true', 'yes'} or os.getenv('AUTO_REFRESH_REQUEST') == '1')
TIMEZONE = ZoneInfo('America/Sao_Paulo')


class EngineError(RuntimeError):
    pass


BLUEPRINTS = [
    {'id': 'method-01', 'pillar': 'metodo', 'format': 'impacto', 'stage': 'clareza', 'headline': 'MÉTODO NÃO É BUROCRACIA.', 'body': 'É o que impede cada captação de começar do zero.', 'turn': 'Quando existe um jeito claro de agir, você ganha presença — e o proprietário percebe.', 'hashtags': ['#captaçãodeimóveis', '#captadordeimóveis', '#mercadoimobiliário', '#metodocaptapronto'], 'emoji': '🧭', 'visual_family': 'tipografico'},
    {'id': 'method-02', 'pillar': 'metodo', 'format': 'contraste', 'stage': 'desejo', 'headline': 'IMPROVISO CUSTA PRESENÇA.', 'body': 'Sem uma base, cada conversa vira uma tentativa isolada.', 'turn': 'O captador que se prepara não precisa parecer insistente. Ele parece pronto.', 'hashtags': ['#captaçãodeimóveis', '#corretordeimóveis', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '📌', 'visual_family': 'editorial'},
    {'id': 'errors-01', 'pillar': 'erros', 'format': 'pergunta', 'stage': 'atenção', 'headline': 'QUANTAS OPORTUNIDADES VOCÊ NÃO PERCEBEU?', 'body': 'Nem toda perda acontece depois do não.', 'turn': 'Às vezes, ela acontece antes: quando o momento pede atenção e você chega apenas com pressa.', 'hashtags': ['#captaçãodeimóveis', '#oportunidadeimobiliária', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '👀', 'visual_family': 'tipografico'},
    {'id': 'positioning-01', 'pillar': 'posicionamento', 'format': 'reflexao', 'stage': 'desejo', 'headline': 'SER LEMBRADO TAMBÉM É CAPTAR.', 'body': 'A confiança começa muito antes da assinatura.', 'turn': 'Quem se posiciona com clareza deixa de ser só mais um contato na agenda.', 'hashtags': ['#posicionamentoprofissional', '#captaçãodeimóveis', '#mercadoimobiliário', '#metodocaptapronto'], 'emoji': '🤝', 'visual_family': 'editorial'},
    {'id': 'preparation-01', 'pillar': 'preparacao', 'format': 'reflexao', 'stage': 'ação', 'headline': 'A PRÓXIMA CAPTAÇÃO COMEÇA ANTES DO CONTATO.', 'body': 'Começa na forma como você observa, organiza e se prepara.', 'turn': 'Evoluir não é falar mais. É chegar melhor.', 'hashtags': ['#captaçãodeimóveis', '#captadordeimóveis', '#preparaçãoprofissional', '#metodocaptapronto'], 'emoji': '🔎', 'visual_family': 'tipografico'},
    {'id': 'behavior-01', 'pillar': 'comportamento', 'format': 'cena', 'stage': 'identificação', 'headline': 'ANTES DO IMÓVEL, EXISTE UM MOMENTO.', 'body': 'Uma mudança de cidade. Uma família que cresceu. Um plano que mudou.', 'turn': 'Quem enxerga só a casa perde o contexto que faz a oportunidade aparecer.', 'hashtags': ['#captaçãodeimóveis', '#captadordeimóveis', '#mercadoimobiliário', '#metodocaptapronto'], 'emoji': '🏠', 'visual_family': 'documental'},
    {'id': 'behavior-02', 'pillar': 'comportamento', 'format': 'observacao', 'stage': 'clareza', 'headline': 'A PLACA NÃO CONTA TUDO.', 'body': 'Ela mostra que existe um imóvel. Não mostra por que aquela decisão começou.', 'turn': 'A leitura certa começa quando você presta atenção no que não está escrito.', 'hashtags': ['#captaçãodeimóveis', '#observação', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '📝', 'visual_family': 'documental'},
    {'id': 'practice-01', 'pillar': 'pratica', 'format': 'observacao', 'stage': 'clareza', 'headline': 'NÃO COMECE PELA PRESSA.', 'body': 'Comece entendendo o que está acontecendo.', 'turn': 'Uma boa abordagem não atropela a conversa. Ela encontra o ponto certo para continuar.', 'hashtags': ['#captaçãodeimóveis', '#dicaprofissional', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '🎯', 'visual_family': 'documental'},
    {'id': 'street-01', 'pillar': 'rua', 'format': 'cena', 'stage': 'identificação', 'headline': 'A RUA ENTREGA SINAIS.', 'body': 'Uma fachada cuidada. Uma rotina diferente. Um imóvel que começa a mudar.', 'turn': 'Captação também é presença: olhar, registrar e saber quando uma conversa faz sentido.', 'hashtags': ['#captaçãodeimóveis', '#rotinadecaptador', '#mercadoimobiliário', '#metodocaptapronto'], 'emoji': '🚶', 'visual_family': 'documental'},
    {'id': 'street-02', 'pillar': 'rua', 'format': 'pergunta', 'stage': 'atenção', 'headline': 'VOCÊ ESTÁ PRESENTE OU SÓ PASSANDO?', 'body': 'A oportunidade raramente chega com um aviso pronto.', 'turn': 'Quem aprende a observar encontra conversas antes que elas virem anúncio.', 'hashtags': ['#captaçãodeimóveis', '#captadordeimóveis', '#rotinadecaptador', '#metodocaptapronto'], 'emoji': '📍', 'visual_family': 'documental'},
    {'id': 'practice-02', 'pillar': 'pratica', 'format': 'contraste', 'stage': 'ação', 'headline': 'ABORDAGEM BOA NÃO PARECE ROTEIRO.', 'body': 'Ela parece atenção aplicada ao momento certo.', 'turn': 'O método dá estrutura sem tirar humanidade da conversa.', 'hashtags': ['#captaçãodeimóveis', '#dicaprofissional', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '🗣️', 'visual_family': 'editorial'},
    {'id': 'errors-02', 'pillar': 'erros', 'format': 'pergunta', 'stage': 'atenção', 'headline': 'VOCÊ ESTÁ OUVINDO OU SÓ ESPERANDO SUA VEZ?', 'body': 'A pressa faz qualquer conversa parecer igual.', 'turn': 'Quem escuta melhor encontra o motivo real antes de oferecer qualquer coisa.', 'hashtags': ['#captaçãodeimóveis', '#comunicação', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '👂', 'visual_family': 'documental'},
    {'id': 'positioning-02', 'pillar': 'posicionamento', 'format': 'impacto', 'stage': 'clareza', 'headline': 'PROFISSIONALISMO É PERCEPÇÃO.', 'body': 'Não basta saber captar. A outra pessoa precisa sentir segurança.', 'turn': 'Cada detalhe da sua presença comunica antes da proposta.', 'hashtags': ['#posicionamentoprofissional', '#captaçãodeimóveis', '#corretordeimóveis', '#metodocaptapronto'], 'emoji': '◼️', 'visual_family': 'objeto'},
    {'id': 'contexto-01', 'pillar': 'comportamento', 'format': 'cena', 'stage': 'identificação', 'headline': 'O CONTATO NÃO É O COMEÇO.', 'body': 'Antes da mensagem, existe o contexto que você ainda não leu.', 'turn': 'Quem entende o momento chega à conversa com mais respeito e mais chance de ser lembrado.', 'hashtags': ['#captaçãodeimóveis', '#comunicação', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '🧩', 'visual_family': 'documental', 'caption_intro': 'Uma mensagem enviada na hora errada pode desperdiçar uma conversa que nem começou.', 'caption_development': 'Antes de abordar alguém, observe o momento e o que essa pessoa já demonstrou precisar. Informação relevante dá sentido ao contato, sem pressão.'},
    {'id': 'pergunta-03', 'pillar': 'pratica', 'format': 'pergunta', 'stage': 'atenção', 'headline': 'O QUE VOCÊ ESTÁ DEIXANDO SEM RESPOSTA?', 'body': 'Toda conversa interrompida deixa um sinal.', 'turn': 'Organizar o próximo passo evita perder confiança por falta de acompanhamento.', 'hashtags': ['#captaçãodeimóveis', '#dicaprofissional', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '💬', 'visual_family': 'editorial', 'caption_intro': 'Tem contato que não pede insistência: pede atenção ao detalhe que ficou em aberto.', 'caption_development': 'Uma dúvida, uma condição ou um prazo mencionado merecem um retorno claro. Acompanhamento não é repetir a pergunta; é mostrar que você escutou.'},
    {'id': 'street-03', 'pillar': 'rua', 'format': 'observacao', 'stage': 'clareza', 'headline': 'A OPORTUNIDADE NÃO VEM COM PLACA.', 'body': 'Ela aparece nos detalhes que quase todo mundo atravessa sem notar.', 'turn': 'O captador atento transforma observação em conversa — antes que o imóvel vire anúncio.', 'hashtags': ['#captaçãodeimóveis', '#rotinadecaptador', '#mercadoimobiliário', '#metodocaptapronto'], 'emoji': '🔍', 'visual_family': 'objeto', 'caption_intro': 'Você pode passar pela mesma rua todos os dias e continuar sem perceber o que mudou.', 'caption_development': 'Uma fachada em reforma ou uma mudança de rotina são pistas, não certezas. Registrar contexto ajuda a abordar com respeito e critério.'},
    {'id': 'ebook-01', 'pillar': 'metodo', 'format': 'impacto', 'stage': 'clareza', 'headline': 'UM MÉTODO CABE NA SUA ROTINA.', 'body': 'Você não precisa complicar para começar a captar melhor.', 'turn': 'Precisa de uma estrutura simples o bastante para usar no celular e forte o bastante para sustentar a conversa.', 'hashtags': ['#captaçãodeimóveis', '#organização', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '📱', 'visual_family': 'tipografico', 'caption_intro': 'Organização só ajuda quando você consegue aplicá-la entre uma visita e outra.', 'caption_development': 'Um registro claro do que foi observado e combinado reduz a necessidade de reconstruir cada conversa. O essencial é tornar o próximo passo mais simples.'},
    {'id': 'owner-01', 'pillar': 'posicionamento', 'format': 'reflexao', 'stage': 'desejo', 'headline': 'CONFIANÇA SE CONSTRÓI ANTES DA CHAVE.', 'body': 'O proprietário percebe quando você chega preparado.', 'turn': 'Clareza, presença e acompanhamento valem mais do que uma promessa bonita.', 'hashtags': ['#posicionamentoprofissional', '#captaçãodeimóveis', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '🔑', 'visual_family': 'editorial', 'caption_intro': 'Na primeira conversa, a outra pessoa avalia mais do que aquilo que você diz.', 'caption_development': 'Pontualidade, atenção aos detalhes e clareza sobre o próximo passo sinalizam respeito ao tempo do proprietário. Isso não garante a captação, mas fortalece a relação.'},
    {'id': 'followup-01', 'pillar': 'pratica', 'format': 'contraste', 'stage': 'ação', 'headline': 'FOLLOW-UP NÃO É COBRANÇA.', 'body': 'É cuidado com o próximo passo da conversa.', 'turn': 'Quando existe contexto, acompanhar deixa de parecer insistência e passa a transmitir profissionalismo.', 'hashtags': ['#captaçãodeimóveis', '#relacionamento', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '↩️', 'visual_family': 'documental', 'caption_intro': 'Acompanhar uma conversa não significa pressionar por resposta.', 'carousel_slides': [
        {'eyebrow': 'CONTEXTO', 'headline': 'UM RETORNO PODE SER CUIDADO.', 'body': 'A conversa continua melhor quando você lembra do que foi importante para o proprietário.'},
        {'eyebrow': 'O EQUÍVOCO', 'headline': 'COBRAR NÃO É ACOMPANHAR.', 'body': 'Uma mensagem sem contexto pode soar como pressão.'},
        {'eyebrow': 'A DIFERENÇA', 'headline': 'O CONTEXTO MUDA O TOM.', 'body': 'Retomar uma condição mencionada pelo proprietário demonstra atenção.'},
        {'eyebrow': 'A VIRADA', 'headline': 'PRESENÇA, NÃO INSISTÊNCIA.', 'body': 'Respeite o tempo do outro sem desaparecer da conversa.'},
        {'eyebrow': 'PRÓXIMO PASSO', 'headline': 'CLAREZA EM CADA CONTATO.', 'body': 'Conheça o CAPTAPRONTO. Link na bio.'},
    ]},
    {'id': 'fieldnote-01', 'pillar': 'rua', 'format': 'cena', 'stage': 'identificação', 'headline': 'OBSERVAR É UMA FORMA DE PROSPECTAR.', 'body': 'A rua não entrega apenas imóveis; ela entrega mudanças.', 'turn': 'Registre os sinais, entenda o contexto e escolha melhor quando iniciar a conversa.', 'hashtags': ['#captaçãodeimóveis', '#observação', '#rotinadecaptador', '#metodocaptapronto'], 'emoji': '📓', 'visual_family': 'objeto'},
    {'id': 'conversion-01', 'pillar': 'preparacao', 'format': 'reflexao', 'stage': 'ação', 'headline': 'A ORGANIZAÇÃO APARECE NA CONVERSA.', 'body': 'Ela aparece no que você pergunta, registra e retoma.', 'turn': 'O CAPTAPRONTO foi pensado para transformar intenção em uma rotina de captação mais clara.', 'hashtags': ['#captaçãodeimóveis', '#preparaçãoprofissional', '#captadordeimóveis', '#metodocaptapronto'], 'emoji': '✅', 'visual_family': 'editorial', 'caption_intro': 'A diferença entre lembrar e acompanhar está no que você registra.', 'caption_development': 'Quando informações importantes não se perdem, você retoma cada contato de forma mais útil e transparente. A proposta do CAPTAPRONTO é ajudar a transformar atenção em rotina.'},
]


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open('r', encoding='utf-8') as file:
            return json.load(file)
    except (OSError, ValueError) as exc:
        raise EngineError(f'Não consegui ler {path}: {exc}') from exc


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', encoding='utf-8') as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write(chr(10))
    temp.replace(path)


def load_config() -> dict[str, Any]:
    config = load_json(CONFIG_PATH, {})
    if config.get('account') != '@metodocaptapronto':
        raise EngineError('A configuração não está protegida para @metodocaptapronto.')
    if config.get('timezone') != 'America/Sao_Paulo':
        raise EngineError('O fuso editorial precisa ser America/Sao_Paulo.')
    cadence = config.get('cadence') or {}
    if cadence.get('posts_per_day') != 1:
        raise EngineError('A cadência canônica precisa ter exatamente uma publicação por dia.')
    time_policy = cadence.get('time_policy') or {}
    current_slot = str(time_policy.get('current_slot') or (cadence.get('slots') or ['']).__getitem__(0)).strip()
    if not current_slot or cadence.get('slots') != [current_slot]:
        raise EngineError('O slot vigente precisa ser único e igual ao current_slot da política adaptativa.')
    candidate_windows = [str(value).strip() for value in time_policy.get('candidate_windows', [current_slot]) if str(value).strip()]
    if current_slot not in candidate_windows:
        raise EngineError('O slot vigente precisa pertencer às janelas candidatas pesquisáveis.')
    policy = config.get('format_policy') or {}
    if str(policy.get('mode', '')).strip().lower() == 'alternate':
        sequence_formats = [str(value).strip().upper() for value in policy.get('sequence', [])]
        if sequence_formats != ['IMAGE', 'CAROUSEL']:
            raise EngineError('A política canônica precisa alternar IMAGE e CAROUSEL.')
    visual_engine = config.get('visual_engine') or {}
    if visual_engine.get('mode') != 'deterministic_generated_cover' or visual_engine.get('always_generate_cover') is not True:
        raise EngineError('O motor visual precisa gerar uma capa determinística por publicação.')
    composition_gate = config.get('visual_rules', {}).get('composition_gate') or {}
    required_gate = {'alignment_grid', 'optical_symmetry', 'proportion'}
    if not required_gate.issubset(composition_gate) or composition_gate.get('safe_area_required') is not True or composition_gate.get('reject_overflow') is not True:
        raise EngineError('A trava visual exige grid, simetria óptica, proporção, área segura e rejeição de overflow.')
    unique_gate = visual_engine.get('unique_art_gate') or {}
    if unique_gate.get('require_unique_visual_fingerprint') is not True or unique_gate.get('require_new_composition') is not True:
        raise EngineError('A trava de originalidade precisa exigir fingerprint único e composição nova.')
    archive_policy = config.get('archive_policy') or {}
    if archive_policy.get('archive_required') is not True or archive_policy.get('destination') != 'google_drive':
        raise EngineError('O arquivamento pós-publicação no Google Drive é obrigatório.')
    caption_policy = config.get('caption_rules') or {}
    if caption_policy.get('individual_post_required') is not True or caption_policy.get('unique_caption_fingerprint') is not True:
        raise EngineError('Cada publicação precisa ter contexto individual e fingerprint de legenda único.')
    return config


def load_assets() -> list[dict[str, Any]]:
    assets = load_json(ROOT / 'content/assets.json', [])
    if not isinstance(assets, list) or not assets:
        raise EngineError('A biblioteca de artes está vazia.')
    valid = []
    for asset in assets:
        try:
            width = int(asset.get('width', 0))
            height = int(asset.get('height', 0))
            quality = float(asset.get('quality_score', 0))
        except (TypeError, ValueError):
            continue
        if (asset.get('approved') is True and quality >= 8 and width >= 2160 and height >= 2700 and str(asset.get('image_url', '')).startswith('https://')):
            valid.append(asset)
    if not valid:
        raise EngineError('A biblioteca não possui peças aprovadas em 4K (mínimo 2160x2700).')
    return valid


def parse_slot(value: str) -> time:
    try:
        hour, minute = value.split(':', 1)
        return time(hour=int(hour), minute=int(minute))
    except (ValueError, TypeError) as exc:
        raise EngineError(f'Horário editorial inválido: {value}') from exc


def slot_target(now_local: datetime, slots: list[str], requested: str | None = None) -> tuple[datetime, int]:
    parsed = sorted((parse_slot(value), value) for value in slots)
    if not parsed:
        raise EngineError('Nenhum slot editorial configurado.')
    if requested:
        requested_time = parse_slot(requested)
        for index, (slot_time, _) in enumerate(parsed):
            if slot_time == requested_time:
                return now_local.replace(hour=slot_time.hour, minute=slot_time.minute, second=0, microsecond=0), index
        raise EngineError(f'O slot {requested} não existe na configuração.')
    for index, (slot_time, _) in enumerate(parsed):
        if slot_time >= now_local.timetz().replace(tzinfo=None):
            return now_local.replace(hour=slot_time.hour, minute=slot_time.minute, second=0, microsecond=0), index
    first_time = parsed[0][0]
    tomorrow = now_local + timedelta(days=1)
    return tomorrow.replace(hour=first_time.hour, minute=first_time.minute, second=0, microsecond=0), 0


def build_caption(blueprint: dict[str, Any], cta: str) -> str:
    intro = str(blueprint.get('caption_intro') or '').strip()
    development = str(blueprint.get('caption_development') or blueprint.get('turn') or '').strip()
    if not intro or not development or not intro.endswith(('.', '!', '?')) or not development.endswith(('.', '!', '?')):
        raise EngineError('Legenda sem abertura e desenvolvimento exclusivos; escrever copy humana antes da arte.')
    cta = cta.strip().rstrip('✅').strip()
    if cta and not cta.endswith(('.', '!', '?')):
        cta += '.'
    return (f"{intro}\n\n"
            f"{development}\n\n"
            f"{cta}\n\n"
            f"{' '.join(blueprint['hashtags'][:5])}")


def is_canonical_post(post: dict[str, Any]) -> bool:
    editorial = post.get('editorial') or {}
    return (
        editorial.get('generated_by') == 'deterministic-visual-engine'
        and editorial.get('sequence') is not None
        and bool(str(post.get('image_url', '')).strip())
        and bool(str(editorial.get('visual_fingerprint', '')).strip())
        and bool(str(editorial.get('caption_fingerprint', '')).strip())
    )


def load_history(state: dict[str, Any], queue: dict[str, Any]) -> list[dict[str, Any]]:
    # A memória deve ter uma entrada por post; duplicatas distorcem a rotação editorial.
    history: list[dict[str, Any]] = []
    known: set[str] = set()
    for item in state.get('history', []):
        item_id = str(item.get('id', '')).strip()
        if item_id and item_id not in known:
            history.append(item)
            known.add(item_id)
    for post in sorted(queue.get('posts', []), key=lambda item: str(item.get('publish_at', ''))):
        post_id = str(post.get('id', '')).strip()
        editorial = post.get('editorial') or {}
        if post_id and post_id not in known and editorial:
            history.append({'id': post_id, **editorial})
            known.add(post_id)
    return history[-30:]


def choose_blueprint(history: list[dict[str, Any]], sequence: int, ledger: dict | None = None) -> dict[str, Any]:
    used = {str(item.get('blueprint_id') or '') for item in history + (ledger or {}).get('records', [])}
    available = [item for item in BLUEPRINTS if item['id'] not in used and item.get('caption_intro') and item.get('caption_development')]
    if not available:
        raise CreativeIntegrityError('NEEDS_ORIGINAL_BRIEF: todas as pautas disponíveis já foram utilizadas; criar novas.')
    offset = sequence % len(available)
    return available[offset]


def choose_asset(assets: list[dict[str, Any]], blueprint: dict[str, Any], history: list[dict[str, Any]], sequence: int, config: dict[str, Any], ledger: dict | None = None) -> dict[str, Any]:
    prior = history + (ledger or {}).get('records', [])
    used = {str(item.get('base_asset_id') or item.get('asset_id') or '') for item in prior}
    eligible = [
        asset for asset in assets
        if asset.get('approved') is True
        and asset.get('premium_source') is True
        and asset.get('id') not in used
        and asset.get('source_sha256')
        and asset.get('scene_dhash')
        and (not asset.get('allowed_blueprints') or blueprint['id'] in asset['allowed_blueprints'])
    ]
    if not eligible:
        raise CreativeIntegrityError('NEEDS_FRESH_APPROVED_MEDIA: nenhuma fotografia inédita aprovada disponível; não reciclar backgrounds.')
    return eligible[sequence % len(eligible)]


def choose_objective(config: dict[str, Any], history: list[dict[str, Any]], sequence: int) -> dict[str, Any]:
    objectives = config.get('content_objectives') or [
        {'id': 'interrupt', 'label': 'Parar o scroll', 'role': 'criar tensão e identificação'},
        {'id': 'save', 'label': 'Gerar salvamento', 'role': 'entregar uma lente útil'},
        {'id': 'share', 'label': 'Gerar compartilhamento', 'role': 'nomear uma situação reconhecível'},
        {'id': 'conversion', 'label': 'Conduzir ao e-book', 'role': 'conectar a dor ao próximo passo'},
    ]
    recent = {item.get('objective') for item in history[-5:]}
    ordered = objectives[sequence % len(objectives):] + objectives[:sequence % len(objectives)]
    return next((item for item in ordered if item.get('id') not in recent), ordered[0])


def choose_series(config: dict[str, Any], history: list[dict[str, Any]], sequence: int, media_type: str) -> dict[str, Any]:
    series = config.get('series') or [{'id': 'editorial-livre', 'label': 'Editorial livre', 'mechanism': 'uma leitura prática da captação'}]
    recent = {item.get('series_id') for item in history[-6:]}
    ordered = series[sequence % len(series):] + series[:sequence % len(series)]
    compatible = [item for item in ordered if media_type.lower() in item.get('preferred_formats', [media_type.lower()])]
    pool = compatible or ordered
    return next((item for item in pool if item.get('id') not in recent), pool[0])


def choose_media_type(config: dict[str, Any], slot_index: int, sequence: int) -> str:
    policy = config.get('format_policy') or {}
    mode = str(policy.get('mode', '')).strip().lower()
    if mode == 'alternate':
        format_sequence = [str(value).strip().upper() for value in policy.get('sequence', ['IMAGE', 'CAROUSEL'])]
        if format_sequence != ['IMAGE', 'CAROUSEL']:
            raise EngineError('A alternância canônica precisa ser exatamente IMAGE, CAROUSEL.')
        return format_sequence[sequence % len(format_sequence)]
    if slot_index == 1 and policy.get('evening_carousel_preference', True) and sequence % 3 != 2:
        return 'CAROUSEL'
    return 'IMAGE'


def merge_media_registry(media_registry: dict[str, Any], entries: list[dict[str, Any]]) -> dict[str, Any]:
    items = list(media_registry.get('items', []))
    known_urls = {str(item.get('image_url', '')).strip() for item in items}
    for entry in entries:
        url = str(entry.get('image_url', '')).strip()
        if url and url not in known_urls:
            items.append(entry)
            known_urls.add(url)
    return {'items': items}


def media_registry_by_url(media_registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(item.get('image_url')): item for item in media_registry.get('items', []) if item.get('image_url')}


def validate_post(post: dict[str, Any], assets_by_url: dict[str, dict[str, Any]], config: dict[str, Any], media_registry: dict[str, Any] | None = None) -> None:
    post_id = str(post.get('id', '')).strip()
    if not post_id:
        raise EngineError('Post sem id.')
    media_type = str(post.get('media_type') or ('CAROUSEL' if post.get('media_items') else 'IMAGE')).upper()
    editorial = post.get('editorial') or {}
    policy = config.get('format_policy') or {}
    if str(policy.get('mode', '')).strip().lower() == 'alternate' and editorial.get('sequence') is not None:
        try:
            expected_media_type = choose_media_type(config, 0, int(editorial['sequence']))
        except (TypeError, ValueError) as exc:
            raise EngineError(f'{post_id}: sequência editorial inválida.') from exc
        if media_type != expected_media_type:
            raise EngineError(f'{post_id}: formato {media_type} não corresponde à sequência canônica {expected_media_type}.')
    cover_url = str(post.get('image_url', '')).strip()
    if not cover_url.startswith('https://'):
        raise EngineError(f'{post_id}: image_url precisa ser HTTPS.')
    registry = media_registry_by_url(media_registry or {})
    asset = assets_by_url.get(cover_url) or registry.get(cover_url)
    if not asset or asset.get('approved') is not True:
        raise EngineError(f'{post_id}: a arte de capa não pertence ao registro aprovado em 4K.')
    if int(asset.get('width', 0)) < 2160 or int(asset.get('height', 0)) < 2700:
        raise EngineError(f'{post_id}: a arte de capa não atende ao master 4K.')
    if media_type == 'CAROUSEL':
        items = [str(item).strip() for item in (post.get('media_items') or []) if str(item).strip()]
        if len(items) < 2 or items[0] != cover_url:
            raise EngineError(f'{post_id}: carrossel precisa ter capa e pelo menos um slide adicional.')
        for url in items[1:]:
            if DRY_RUN and url.startswith('dry-run://'):
                continue
            entry = registry.get(url)
            if not entry or entry.get('approved') is not True:
                raise EngineError(f'{post_id}: slide de carrossel não está no registro aprovado.')
            if int(entry.get('width', 0)) < 2160 or int(entry.get('height', 0)) < 2700:
                raise EngineError(f'{post_id}: slide de carrossel não atende ao master 4K.')
    elif media_type != 'IMAGE':
        raise EngineError(f'{post_id}: media_type inválido: {media_type}.')
    caption = str(post.get('caption', '')).strip()
    if not caption:
        raise EngineError(f'{post_id}: caption vazia.')
    rules = config.get('caption_rules', {})
    if rules.get('spacing_policy', {}).get('no_triple_blank_lines') and '\n\n\n' in caption:
        raise EngineError(f'{post_id}: caption contém espaçamento excessivo entre blocos.')
    paragraphs = [part.strip() for part in caption.split('\n\n') if part.strip()]
    if len(paragraphs) > int(rules.get('max_paragraphs', 5)):
        raise EngineError(f'{post_id}: caption excede o limite editorial de parágrafos.')
    if len(paragraphs) < int(rules.get('min_paragraphs', 3)):
        raise EngineError(f'{post_id}: caption precisa ter ideia, desenvolvimento e CTA separados.')
    hashtag_policy = rules.get('hashtag_policy') or {}
    hashtags = [token.strip('.,!?;:') for token in caption.split() if token.startswith('#')]
    if len(hashtags) > int(hashtag_policy.get('max', rules.get('max_hashtags', 6))):
        raise EngineError(f'{post_id}: caption excede o limite de hashtags.')
    if len(hashtags) != len(set(tag.lower() for tag in hashtags)):
        raise EngineError(f'{post_id}: caption contém hashtags repetidas.')
    if any(not re.fullmatch(r'#[\wÀ-ÿ]+', tag) for tag in hashtags):
        raise EngineError(f'{post_id}: caption contém hashtag malformada.')
    required_core = {str(tag).lower() for tag in hashtag_policy.get('required_core', [])}
    if required_core and not required_core.issubset({tag.lower() for tag in hashtags}):
        raise EngineError(f'{post_id}: caption não contém as hashtags-base aprovadas.')
    emoji_limit = int(rules.get('emoji_limit', 0) or 0)
    if emoji_limit:
        emoji_count = sum(1 for char in caption if ord(char) >= 0x1F300 or 0x2600 <= ord(char) <= 0x27BF)
        if emoji_count > emoji_limit:
            raise EngineError(f'{post_id}: caption excede o limite de emojis.')
    caption_lower = caption.lower()
    for forbidden in rules.get('forbidden', []):
        if str(forbidden).lower() in caption_lower:
            raise EngineError(f'{post_id}: caption contém termo editorial proibido: {forbidden}.')
    cta_variants = [str(value).strip().lower() for value in config.get('cta_variants', []) if str(value).strip()]
    if cta_variants and not any(cta in caption_lower for cta in cta_variants):
        raise EngineError(f'{post_id}: caption não contém um CTA aprovado.')
    unique_gate = ((config.get('visual_engine') or {}).get('unique_art_gate') or {})
    if unique_gate.get('require_unique_visual_fingerprint') is True and not str(editorial.get('visual_fingerprint', '')).strip():
        raise EngineError(f'{post_id}: arte sem fingerprint visual único.')
    normalized_caption = ' '.join(caption.lower().split())
    expected_caption_fingerprint = hashlib.sha256(normalized_caption.encode('utf-8')).hexdigest()[:16]
    if (rules.get('unique_caption_fingerprint') is True and editorial.get('caption_fingerprint') != expected_caption_fingerprint):
        raise EngineError(f'{post_id}: fingerprint da legenda ausente ou inconsistente.')


def make_post(config: dict[str, Any], queue: dict[str, Any], state: dict[str, Any], target: datetime, slot_index: int, media_registry: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    assets = load_assets()
    history = load_history(state, queue)
    ledger = load_json(CREATIVE_LEDGER_PATH, {'records': []})
    sequence = int(REGENERATE_SEQUENCE) if REGENERATE_SEQUENCE else int(state.get('sequence', 0))
    if REGENERATE_BLUEPRINT_ID:
        blueprint = next((item for item in BLUEPRINTS if item.get('id') == REGENERATE_BLUEPRINT_ID), None)
        if blueprint is None:
            raise EngineError(f'Blueprint de substituição inexistente: {REGENERATE_BLUEPRINT_ID}')
    else:
        blueprint = choose_blueprint(history, sequence, ledger)
    media_type = REGENERATE_MEDIA_TYPE or choose_media_type(config, slot_index, sequence)
    if media_type not in {'IMAGE', 'CAROUSEL'}:
        raise EngineError(f'Formato de substituição inválido: {media_type}')
    objective = choose_objective(config, history, sequence)
    series = choose_series(config, history, sequence, media_type)
    if REGENERATE_ASSET_ID:
        asset = next((item for item in assets if item.get('id') == REGENERATE_ASSET_ID), None)
        if asset is None:
            raise EngineError(f'Arte de substituição inexistente: {REGENERATE_ASSET_ID}')
    else:
        asset = choose_asset(assets, blueprint, history, sequence, config, ledger)
    ctas = config.get('cta_variants') or []
    if not ctas:
        raise EngineError('Nenhum CTA configurado.')
    cta = ctas[sequence % len(ctas)]
    caption = build_caption(blueprint, cta)
    art_phrases = [blueprint['headline'], blueprint['body']]
    for slide in blueprint.get('carousel_slides', []):
        art_phrases.extend([str(slide.get('headline') or ''), str(slide.get('body') or '')])
    prior_captions = [str(item.get('caption') or '') for item in queue.get('posts', []) if item.get('id') != REGENERATE_POST_ID]
    prior_captions.extend(str(item.get('caption') or '') for item in ledger.get('records', []) if item.get('post_id') != REGENERATE_POST_ID)
    check_human_caption(caption, art_phrases, [p for p in prior_captions if p], emoji_limit=1)
    check_novel_concept_source(blueprint['id'], asset, history, ledger, excluding_post_id=REGENERATE_POST_ID or None)
    caption_fingerprint = hashlib.sha256(' '.join(caption.lower().split()).encode('utf-8')).hexdigest()[:16]
    post_id = f'captapronto-{target.strftime("%Y-%m-%d")}-{slot_index + 1:03d}'
    from carousel_renderer import render_carousel, render_cover
    cover_url, cover_entry = render_cover(post_id, blueprint, asset, dry_run=DRY_RUN)
    cover_asset = {**asset, 'id': f"{asset['id']}-cover-{sequence}", 'image_url': cover_url}
    if media_type == 'CAROUSEL':
        media_items, slide_entries = render_carousel(post_id, blueprint, cover_asset, cta, dry_run=DRY_RUN)
    else:
        media_items, slide_entries = [cover_url], []
    registry_entries = ([cover_entry] if cover_entry else []) + slide_entries
    slide_roles = (config.get('carousel_rules') or {}).get('roles', ['cover', 'context', 'tension', 'interpretation', 'turn', 'cta']) if media_type == 'CAROUSEL' else ['single']
    visual_variant = cover_entry.get('visual_variant') if cover_entry else 'library-fallback-dry-run'
    renderer_hash = hashlib.sha256((ROOT / 'carousel_renderer.py').read_bytes()).hexdigest()[:12]
    raw_visual_identity = f"{asset['source_sha256']}:{asset['scene_dhash']}:{blueprint['id']}:{visual_variant}:{renderer_hash}"
    visual_fingerprint = hashlib.sha256(raw_visual_identity.encode('utf-8')).hexdigest()[:24]
    editorial = {
        'brand': 'CAPTAPRONTO', 'account': '@metodocaptapronto', 'sequence': sequence, 'blueprint_id': blueprint['id'],
        'pillar': blueprint['pillar'], 'format': blueprint['format'], 'content_format': media_type.lower(), 'stage': blueprint['stage'],
        'objective': objective.get('id'), 'objective_label': objective.get('label'), 'series_id': series.get('id'), 'series_label': series.get('label'),
        'visual_mechanism': series.get('mechanism'), 'slide_roles': slide_roles, 'revelation_level': 'teaser',
        'visual_family': asset.get('visual_family', blueprint['visual_family']), 'quality_score': 9,
        'asset_id': asset['id'], 'base_asset_id': asset['id'], 'asset_width': 2160, 'asset_height': 2700,
        'master_size': '2160x2700', 'cta': cta, 'visual_variant': visual_variant, 'visual_fingerprint': visual_fingerprint,
        'caption_fingerprint': caption_fingerprint, 'headline': blueprint['headline'],
        'source_sha256': asset['source_sha256'], 'scene_dhash': asset['scene_dhash'],
        'premium_integrity_v2': True,
        'generated_by': 'deterministic-visual-engine',
    }
    post = {'id': post_id, 'enabled': True, 'publish_at': target.isoformat(), 'media_type': media_type, 'image_url': cover_url, 'media_items': media_items, 'caption': caption, 'editorial': editorial}
    known_fingerprints = {str(item.get('visual_fingerprint', '')).strip() for item in history if str(item.get('visual_fingerprint', '')).strip()}
    if ((config.get('visual_engine') or {}).get('unique_art_gate') or {}).get('require_unique_visual_fingerprint') is True and editorial['visual_fingerprint'] in known_fingerprints:
        raise EngineError(f'{post_id}: fingerprint visual repetido na memória editorial.')
    known_caption_fingerprints = {str(item.get('caption_fingerprint', '')).strip() for item in history if str(item.get('caption_fingerprint', '')).strip()}
    if (config.get('caption_rules') or {}).get('unique_caption_fingerprint') is True and caption_fingerprint in known_caption_fingerprints:
        raise EngineError(f'{post_id}: fingerprint da legenda repetido na memória editorial.')
    validation_registry = merge_media_registry(media_registry, registry_entries)
    validate_post(post, {item['image_url']: item for item in assets}, config, validation_registry)
    return post, registry_entries


def main() -> int:
    try:
        config = load_config()
        queue = load_json(QUEUE_PATH, {'posts': []})
        state = load_json(EDITORIAL_STATE_PATH, {'sequence': 0, 'history': []})
        published = load_json(PUBLISHED_STATE_PATH, {'published': {}})
        if REGENERATE_POST_ID and not DRY_RUN:
            if not REFRESH_UNPUBLISHED_ONLY or os.getenv('REFRESH_PREFLIGHT_OK') != '1':
                raise EngineError('Substituição destrutiva bloqueada. Apenas refresh de arte ainda não publicada com preflight Meta aprovado.')
            if REGENERATE_POST_ID in published.get('published', {}):
                raise EngineError('Refresh bloqueado: post já consta como publicado.')
            previous_cycle = load_json(CYCLE_RESET_PATH, {})
            old_id = str(((previous_cycle.get('publisher_state') or {}).get('last_published') or {}).get('post_id') or '')
            if REGENERATE_POST_ID == old_id:
                raise EngineError('Refresh bloqueado: ID consta no histórico do ciclo como publicado.')
            queued = next((item for item in queue.get('posts', []) if item.get('id') == REGENERATE_POST_ID), None)
            now_local = datetime.now(timezone.utc).astimezone(TIMEZONE)
            scheduled = str((queued or {}).get('publish_at') or '')
            try:
                target_time = datetime.fromisoformat(scheduled)
            except (TypeError, ValueError):
                raise EngineError('Refresh exige uma publicação existente com horário válido.')
            if not queued or not queued.get('enabled', True) or target_time.tzinfo is None:
                raise EngineError('Refresh exige item canônico pendente e habilitado.')
            if target_time.astimezone(TIMEZONE).date() != now_local.date() or now_local >= target_time.astimezone(TIMEZONE):
                raise EngineError('Refresh só é permitido antes do horário do post do dia atual.')
            if not is_canonical_post(queued):
                raise EngineError('Refresh só é permitido em item canônico da fila.')
            if os.getenv('REPLACE_REMOTE_ID'):
                raise EngineError('Refresh de arte nunca pode excluir publicação remota.')
        if REGENERATE_POST_ID:
            replacement = next((item for item in queue.get('posts', []) if str(item.get('id', '')).strip() == REGENERATE_POST_ID), None)
            if replacement is None:
                raise EngineError(f'Post de substituição não encontrado na fila: {REGENERATE_POST_ID}')
            old_sequence = int((replacement.get('editorial') or {}).get('sequence', state.get('sequence', 0)))
            queue['posts'] = [item for item in queue.get('posts', []) if str(item.get('id', '')).strip() != REGENERATE_POST_ID]
            state['history'] = [item for item in state.get('history', []) if str(item.get('id', '')).strip() != REGENERATE_POST_ID]
            state['sequence'] = old_sequence
            # Nunca apagar o ledger de publicação durante preparação criativa.
            # Um post remoto pode continuar visível mesmo após falha de substituição.
            print(f'Substituição controlada preparada: {REGENERATE_POST_ID}')
        published_ids = {str(post_id) for post_id in published.get('published', {})}
        legacy_pending = [post for post in queue.get('posts', []) if post.get('enabled', True) and str(post.get('id', '')).strip() not in published_ids and not is_canonical_post(post)]
        if legacy_pending:
            legacy_ids = {str(post.get('id', '')).strip() for post in legacy_pending}
            queue['posts'] = [post for post in queue.get('posts', []) if str(post.get('id', '')).strip() not in legacy_ids]
            print(f'Removidos {len(legacy_pending)} registros legados da fila pendente.')
        media_registry = load_json(MEDIA_REGISTRY_PATH, {'items': []})
        assets = load_assets()
        assets_by_url = {str(item.get('image_url')): item for item in assets}
        for queued in queue.get('posts', []):
            queued_id = str(queued.get('id', '')).strip()
            if queued.get('enabled', True) and queued_id not in published_ids:
                if is_canonical_post(queued):
                    validate_post(queued, assets_by_url, config, media_registry)
                else:
                    print(f'Legado pendente ignorado e aguardando regeneração: {queued_id}')
        now_local = datetime.now(timezone.utc).astimezone(TIMEZONE)
        target, slot_index = slot_target(now_local, config['cadence']['slots'], os.getenv('EDITORIAL_SLOT') or None)
        post_id = f"captapronto-{target.strftime('%Y-%m-%d')}-{slot_index + 1:03d}"
        existing_post = next((post for post in queue.get('posts', []) if str(post.get('id', '')).strip() == post_id), None)
        if post_id in published.get('published', {}):
            print(f'{post_id} já está publicado; nada novo foi criado.')
            return 0
        if existing_post is not None and is_canonical_post(existing_post):
            print(f'Já existe conteúdo canônico válido para {post_id}; nada novo foi criado.')
            return 0
        if existing_post is not None:
            queue['posts'] = [post for post in queue.get('posts', []) if str(post.get('id', '')).strip() != post_id]
            print(f'Legado detectado para {post_id}; regenerando antes da publicação.')
        post, registry_entries = make_post(config, queue, state, target, slot_index, media_registry)
        if REFRESH_UNPUBLISHED_ONLY and REGENERATE_POST_ID and not DRY_RUN:
            prior_urls = list(replacement.get('media_items') or [replacement.get('image_url')])
            new_urls = list(post.get('media_items') or [post.get('image_url')])
            if post.get('media_type') != replacement.get('media_type'):
                raise EngineError('Refresh alterou o tipo de mídia aprovado; abortando.')
            if new_urls == prior_urls or post.get('image_url') == replacement.get('image_url'):
                raise EngineError('Refresh não produziu novos arquivos: recusar fingerprint sem mídia nova.')
            if post.get('media_type') == 'CAROUSEL' and len(new_urls) != 6:
                raise EngineError('Refresh de carrossel precisa entregar seis slides distintos.')
        if DRY_RUN:
            print(json.dumps(post, ensure_ascii=False, indent=2))
            return 0
        if registry_entries:
            media_registry = merge_media_registry(media_registry, registry_entries)
            media_registry['items'] = media_registry['items'][-500:]
            save_json(MEDIA_REGISTRY_PATH, media_registry)
        queue.setdefault('posts', []).append(post)
        queue['posts'] = sorted(queue['posts'], key=lambda item: str(item.get('publish_at', '')))
        state['sequence'] = int(state.get('sequence', 0)) + 1
        history = [item for item in load_history(state, queue) if str(item.get('id', '')).strip() != post['id']]
        history.append({'id': post['id'], **post['editorial']})
        state['history'] = history[-30:]
        archive_root = ROOT / 'archive' / target.strftime('%Y') / target.strftime('%m') / post['id']
        save_json(archive_root / 'manifest.json', {
            'post_id': post['id'],
            'scheduled_for': post['publish_at'],
            'status': 'PREPARED',
            'media_type': post['media_type'],
            'caption': post['caption'],
            'image_urls': post.get('media_items') or [post.get('image_url')],
            'visual_fingerprint': post['editorial'].get('visual_fingerprint'),
            'caption_fingerprint': post['editorial'].get('caption_fingerprint'),
            'archive_destination': (config.get('archive_policy') or {}).get('destination'),
        })
        save_json(QUEUE_PATH, queue)
        save_json(EDITORIAL_STATE_PATH, state)
        ledger = load_json(CREATIVE_LEDGER_PATH, {'schema_version': 1, 'records': []})
        ledger.setdefault('records', []).append(record_for_post(post, next(asset for asset in assets if asset['id'] == post['editorial']['base_asset_id'])))
        save_json(CREATIVE_LEDGER_PATH, ledger)
        if REFRESH_UNPUBLISHED_ONLY and REGENERATE_POST_ID:
            request_path = ROOT / 'content' / 'refresh_request.json'
            refresh = load_json(request_path, {})
            if refresh.get('post_id') == REGENERATE_POST_ID and refresh.get('status') == 'PENDING':
                refresh['status'] = 'COMPLETED'
                refresh['completed_at'] = datetime.now(TIMEZONE).isoformat()
                refresh['new_visual_fingerprint'] = post['editorial']['visual_fingerprint']
                save_json(request_path, refresh)
        print(f"Criado: {post['id']} | {post['editorial']['pillar']} | {post['editorial']['format']} | deterministic-visual-engine")
        return 0
    except CreativeIntegrityError as exc:
        print(f'CREATIVE_SUPPLY_GATE: {exc} | Nenhum post repetido será criado.', file=sys.stderr)
        return 0
    except (EngineError, KeyError, TypeError, ValueError) as exc:
        print(f'MOTOR BLOQUEADO: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
