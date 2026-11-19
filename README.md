# CAPTAPRONTO Publisher

Publicador oficial e exclusivo do Instagram **@metodocaptapronto**. O motor transforma atenção em compreensão e compreensão em desejo pelo e-book CAPTAPRONTO. Outros perfis e projetos estão fora de seu escopo.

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

## Publicação autônoma diária e proteção editorial

- **PUBLISH_HOLD automático em 18/11/2026:** `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD` e `production_approval_gate=human_approved_only`. O agendador continua instalado; o objetivo de um post original por dia permanece, mas novos lotes AUTO não são enviados ao Cloudinary ou Meta sem verificação independente da imagem real e PIN numérico da conta. Aprovações HUMAN_APPROVED históricas não foram anuladas.
- `scripts/editorial_brief.py` seleciona entre 24 temas reais de captação com prevenção de repetição recente. `scripts/auto_premium_narrative.py` contém progressões específicas de cada pauta.
- `scripts/auto_premium_sources.py` prioriza fotografias CC0 via Openverse/WordPress Photo Directory com filtragem de URLs, licença, resolução, cena e tags. Wikimedia Commons é fallback auditado. Fotos são ilustrativas e seus direitos precisam de revisão independente, não apenas metadados. Ver `docs/SOURCE_DISCOVERY_VISUAL_QA_V2.md`.
- `scripts/auto_premium_design.py` cria layouts JPEG 2160×2700 com logo oficial, área segura, tipografia e geometria verificadas; cada foto é usada uma única vez no carrossel. A composição não é aprovada por testes automáticos e permanece bloqueada para upload.
- `scripts/auto_premium.py` produz o lote da data `AUTO_QA_APPROVED`, explicitamente **sem alegar revisão estética humana**. Lotes `HUMAN_APPROVED` continuam aceitos separadamente. Nenhuma arte antiga rejeitada volta ao ciclo.
- O `publisher.py` usa o mesmo gate de hash de mídia, direitos, sequência, idempotência, segurança de conta e permalink. Se a Meta não confirmar a publicação, não registra `PUBLISHED` nem executa novo CREATE arriscado.
- O PR roda testes e uma **simulação com imagens reais** de um IMAGE e um CAROUSEL sem Cloudinary/Meta POST. Artefatos de preview disponíveis no GitHub Actions. Isso verifica código e geometria, não equivale à garantia de excelência estética.
- A execução automática depende da disponibilidade do Wikimedia Commons, Cloudinary, credenciais Meta e GitHub Actions. **Não há garantia técnica de postagem em todos os dias** quando essas dependências falham; a política correta é abortar com segurança, sem publicar dados ou artes inadequados.
- Protocolo integral vigente: `docs/PROMPT_MASTER_V2_ORIGINAL.txt`; auditoria: `docs/MASTER_V2_AUDIT_2026-11-18.md`; guia operacional: `docs/PREMIUM_DAILY_RUNBOOK.md`.
- **Diagnóstico visual independente em CI:** `scripts/visual_pixel_probe.py` testa pixels de fotografias reais com FastEmbed CLIP ONNX CPU e grava scores/hashes por imagem; não assina laudos nem autoriza Cloudinary/Meta. O modelo ainda precisa de calibração com fotos aprovadas/rejeitadas. Detalhes em `docs/PIXEL_QA_DIAGNOSTICS_V1.md`.
- **OCR independente da arte final:** `scripts/final_art_ocr.py` confere as palavras da manchete/corpo e a assinatura da marca diretamente no JPEG 2160×2700 e na prévia 360px usando Tesseract `por+eng`. Flags não liberam publicação; veja `docs/FINAL_ART_OCR_RUNBOOK_V1.md`.
- **Semântica da fotografia após o render:** `scripts/final_render_semantics.py` examina 4 recortes de fotografias diretamente nos 7 JPEGs finais e em 360px, relacionando SHA da foto original/slide/crop; reusa CLIP ONNX em modo diagnóstico, não produz aprovação. Veja `docs/FINAL_RENDER_SEMANTIC_QA_V1.md`.
- **Calibração auditável (não liberada):** `scripts/visual_qa_calibration.py` confere os seis JPEGs aprovados de **uma** publicação e quatro cenas rejeitadas de arquivo histórico. Limite de alerta CLIP ajustado para `0.04` sobre os quatro scores reais, sem taxa de falso positivo medida. Resultado é `INSUFFICIENT_GROUND_TRUTH_FOR_INDEPENDENT_APPROVAL`; veja `docs/VISUAL_QA_CALIBRATION_V1.md`.

## Lote premium aprovado e travas de produção

- **Último lote publicado:** `CAPTAPRONTO-PREMIUM-2026-11-18-V1`, seis imagens em `content/approved_media/2026-11-18/`, uma legenda em `content/approved_batches/2026-11-18.json`; preservado como histórico, nunca como lote reutilizável.
- **Backup privado no Google Drive:** pasta `PREMIUM_APROVADO_2026-11-18`, ID `1NKybEb7HLH_IuZLDhO3Ca5UZNdKjjznQ`; inclui ZIP, manifesto e as seis artes.
- `scripts/stage_approved_carousel.py` verifica cada arquivo binário usando o SHA do blob Git, dimensões, ordem e repetição. Após conferir que a conta não publicou hoje, faz upload para o Cloudinary, registra seis URLs e libera somente o post original.
- **Um só post** `captapronto-2026-11-18-001`, formato `CAROUSEL`, uma legenda; confirmado na Meta em **18/11/2026 às 15h08 BRT** (publicação antecipada excepcional autorizada). O slot 19h era planejamento anterior, não o horário efetivo. A arte rejeitada anteriormente jamais deve ser reutilizada.
- `push` na `main` pode preparar o lote aprovado, **mas não pode publicar no Instagram**. Somente execução agendada e verificada pode enviar POST à Meta.
- **Anti-repetição real:** o fingerprint visual não contém mais o post ID; o motor recusa reutilizar qualquer foto-base ou blueprint registrado. Sem item novo e aprovado, interrompe geração em vez de produzir visual ruim.
- **Estado atual:** o renderizador antigo segue bloqueado e a geração fotográfica automática pode ser testada apenas sem publicação. O pipeline `human_or_verified_automation` permanece como capacidade não liberada, dependente de laudo visual assinado por SHA, conferência de direitos e ID numérico Meta.
- Upload do arquivo aprovado ao Drive está comprovado, mas **sincronização automática contínua** de futuros arquivos GitHub → Drive ainda não foi validada.
- Arquivos ampliados para 2160×2700 são reamostragens dos originais 1122×1402, sem alegar detalhes 4K nativos.

## Fluxo de cada publicação

1. O motor pesquisa o horário do dia e seleciona uma janela com evidência disponível.
2. Escolhe um tema ligado ao e-book, com abordagem prática, curiosidade, posicionamento ou divulgação contextual.
3. Gera uma arte inédita ou um carrossel inédito, preservando a identidade visual.
4. Revisa composição, simetria, proporção, área segura, legenda, espaçamento e hashtags.
5. Publica somente em **@metodocaptapronto** e registra o resultado para impedir duplicação.
