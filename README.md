# CAPTAPRONTO Publisher

Publicador oficial do Instagram **@metodocaptapronto**, separado do projeto imobiliário **@victorborrelli.imoveis**. O motor transforma atenção em compreensão e compreensão em desejo pelo e-book CAPTAPRONTO.

## Motor único canônico

- Motor vigente: `captapronto-one-engine-v1`.
- Único workflow de produção: `.github/workflows/publish.yml`.
- `motor_guard.py` bloqueia arquivos legados, workflows adicionais, overrides de caminhos e contas/configurações alternativas.
- O histórico Git é preservado para auditoria, mas versões anteriores não participam da execução.
- Qualquer alteração fora do contrato canônico falha antes da geração ou publicação.

## Operação vigente

- Exatamente 1 publicação por dia, no melhor horário definido pela pesquisa matinal.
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

## Fluxo de cada publicação

1. O motor pesquisa o horário do dia e seleciona uma janela com evidência disponível.
2. Escolhe um tema ligado ao e-book, com abordagem prática, curiosidade, posicionamento ou divulgação contextual.
3. Gera uma arte inédita ou um carrossel inédito, preservando a identidade visual.
4. Revisa composição, simetria, proporção, área segura, legenda, espaçamento e hashtags.
5. Publica somente em **@metodocaptapronto** e registra o resultado para impedir duplicação.
