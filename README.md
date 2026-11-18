# CAPTAPRONTO Publisher

Publicador oficial do Instagram **@metodocaptapronto**, separado do projeto imobiliário **@victorborrelli.imoveis**. O motor transforma atenção em compreensão e compreensão em desejo pelo e-book CAPTAPRONTO.

## Motor único canônico

- Motor vigente: `captapronto-one-engine-v1`.
- Único workflow de produção: `.github/workflows/publish.yml`.
- `motor_guard.py` bloqueia arquivos legados, workflows adicionais, overrides de caminhos e contas/configurações alternativas.
- O histórico Git é preservado para auditoria, mas versões anteriores não participam da execução.
- Qualquer alteração fora do contrato canônico falha antes da geração ou publicação.

## Operação vigente

- **No máximo 1 publicação por dia**; na ausência de mídia premium realmente aprovada, o dia é ignorado sem publicar artes inferiores.
- A pesquisa prioriza Insights da própria conta, histórico editorial e benchmarks regionais.
- O horário é registrado com data, fonte, confiança e evidência antes da geração do post.
- 19:00 é somente o fallback quando não houver dados utilizáveis; não é horário fixo.
- O workflow executa o dispatcher nas janelas candidatas e publica apenas quando o slot selecionado estiver devido.
- A publicação alterna obrigatoriamente entre IMAGE e CAROUSEL.
- A Meta só recebe conteúdo depois que arte, legenda e travas editoriais passam pela validação.
- O workflow grava fila, memória editorial, registro idempotente e arquivos de arquivamento.

## Contrato obrigatório CONTEXT_FIRST

**Uma publicação é a unidade editorial; um slide não é uma publicação.**

Antes de redigir, responder ou executar o Publisher, reler a configuração vigente, a fila, o histórico editorial, o registro de publicações e os assets aprovados. A informação mais recente e as decisões humanas aprovadas prevalecem sobre exemplos antigos. Nunca presumir que seis artes são seis posts sem verificar o `media_type`.

- `IMAGE`: 1 arte, 1 publicação, 1 legenda complementar.
- `CAROUSEL`: 5–6 slides conectados por um único assunto, **1 publicação e exatamente 1 legenda** que complementa o conjunto inteiro, não uma legenda para cada slide.
- Conteúdo aprovado: preservar conceito, direção de arte, formato e identidade visual. Regressões para estética antiga, fundos repetidos ou textos desconectados devem reprovar o QA.
- Legendas: conteúdo humano, pontuação revisada, parágrafos separados com exatamente uma linha em branco, emojis discretos, hashtags relevantes e CTA contextual. Não repetir integralmente o texto da arte.
- Anti-repetição: consultar histórico, fila e banco antes de escolher tema, composição, imagem ou legenda. O fingerprint é uma barreira adicional, não prova suficiente de originalidade estética.
- Se formato, aprovação ou estado estiverem ambíguos, não fragmentar a publicação. Registrar bloqueio e não efetuar POST remoto até reconciliar.

Essa política está em `content/editorial_config.json > context_first_contract` e é fiscalizada por `motor_guard.py`, `content_engine.py` e `publisher.py`. As validações são exercitadas em `tests/test_publisher_safety.py`. Essa regra **não** cria um motor paralelo, um novo scheduler nem altera posts já publicados.

## Ciclo premium reutilizável e proteção de conteúdo

- O briefing editorial de cada dia é gerado por `scripts/editorial_brief.py`: seleção diversificada e reprodutível de 24 situações plausíveis, com prevenção de repetição recente de tema/composição. É apenas um **plano**, não arte nem publicação.
- `scripts/premium_preview.py` cria uma folha de contato com as artes a **360 px** para revisão humana de tipografia, respiro, alinhamento, equilíbrio, proporções, identidade e legibilidade. O preview não equivale a aprovação estética.
- A partir de 19/11, cada lote novo possui `content/approved_batches/YYYY-MM-DD.json` e mídias em `content/approved_media/YYYY-MM-DD/`, seja 1 IMAGE ou 5–6 slides CAROUSEL; a sequência publicada define o próximo formato.
- Antes de staging/publicação: aprovação visual humana rastreável, checklist visual, direitos, auditoria factual, SHA Git de cada arquivo, prevenção de reutilização e consistência tema/pilar/série. A Meta recebe apenas links cujo hash registrado corresponde à arte e à posição aprovadas.
- O GitHub verifica PRs sem token Meta e sem executar `publisher.py`. Um push comum não publica. A ausência de lote premium aprovado é uma pausa segura, não um erro que justifique arte legada.
- Guia canônico: `docs/PREMIUM_DAILY_RUNBOOK.md`. **Não existe** geração criativa premium independente com aprovação automática atualmente; esta peça continua pendente de uma integração de imagem sustentável e auditoria visual real.

## Lote premium aprovado e travas de produção

- **Último lote publicado:** `CAPTAPRONTO-PREMIUM-2026-11-18-V1`, seis imagens em `content/approved_media/2026-11-18/`, uma legenda em `content/approved_batches/2026-11-18.json`; preservado como histórico, nunca como lote reutilizável.
- **Backup privado no Google Drive:** pasta `PREMIUM_APROVADO_2026-11-18`, ID `1NKybEb7HLH_IuZLDhO3Ca5UZNdKjjznQ`; inclui ZIP, manifesto e as seis artes.
- `scripts/stage_approved_carousel.py` verifica cada arquivo binário usando o SHA do blob Git, dimensões, ordem e repetição. Após conferir que a conta não publicou hoje, faz upload para o Cloudinary, registra seis URLs e libera somente o post original.
- **Um só post** `captapronto-2026-11-18-001`, formato `CAROUSEL`, uma legenda; confirmado na Meta em **18/11/2026 às 15h08 BRT** (publicação antecipada excepcional autorizada). O slot 19h era planejamento anterior, não o horário efetivo. A arte rejeitada anteriormente jamais deve ser reutilizada.
- `push` na `main` pode preparar o lote aprovado, **mas não pode publicar no Instagram**. Somente execução agendada e verificada pode enviar POST à Meta.
- **Anti-repetição real:** o fingerprint visual não contém mais o post ID; o motor recusa reutilizar qualquer foto-base ou blueprint registrado. Sem item novo e aprovado, interrompe geração em vez de produzir visual ruim.
- **Limitação conhecida:** o renderizador determinístico ainda não produz autonomamente imagens premium confiáveis. O novo briefing cobre apenas a pauta; arte original, direitos e QA visual ainda exigem origem e revisão verificáveis. `production_approval_gate=human_approved_only` permanece obrigatório.
- Upload do arquivo aprovado ao Drive está comprovado, mas **sincronização automática contínua** de futuros arquivos GitHub → Drive ainda não foi validada.
- Arquivos ampliados para 2160×2700 são reamostragens dos originais 1122×1402, sem alegar detalhes 4K nativos.

## Fluxo de cada publicação

1. O motor pesquisa o horário do dia e seleciona uma janela com evidência disponível.
2. Escolhe um tema ligado ao e-book, com abordagem prática, curiosidade, posicionamento ou divulgação contextual.
3. Gera uma arte inédita ou um carrossel inédito, preservando a identidade visual.
4. Revisa composição, simetria, proporção, área segura, legenda, espaçamento e hashtags.
5. Publica somente em **@metodocaptapronto** e registra o resultado para impedir duplicação.
