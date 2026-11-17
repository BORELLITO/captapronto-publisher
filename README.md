# CAPTAPRONTO PublisherPublicador oficial do Instagram **@metodocaptapronto**, separado do projeto imobiliário **@victorborelli.imoveis**. O motor transforma atenção em compreensão e compreensão em desejo pelo e-book CAPTAPRONTO.

## Motor único canônico

- Motor vigente: `captapronto-one-engine-v1`.
- Único workflow de produção: `.github/workflows/publish.yml`.
- `motor_guard.py` bloqueia arquivos legados, workflows adicionais, overrides de caminhos e contas/configurações alternativas.
- O histórico Git é preservado para auditoria, mas versões anteriores não participam da execução.
- Qualquer alteração fora do contrato canônico falha antes da geração ou publicação.## Operação vigente- Exatamente **1 publicação por dia**, no horário vigente de Brasília: **19:00**.- O GitHub Actions executa primeiro `content_engine.py` e depois `publisher.py`.- A publicação alterna obrigatoriamente entre **IMAGE** e **CAROUSEL**.- A Meta só recebe o conteúdo depois que a arte, a legenda e as travas editoriais passam pela validação.- O workflow grava fila, memória editorial, registro idempotente e arquivos de arquivamento.## Fluxo de cada publicação1. O motor escolhe um tema ligado ao e-book, com abordagem prática, curiosidade, posicionamento ou divulgação contextual.2. Gera uma arte inédita ou um carrossel inédito, preservando a identidade visual.
