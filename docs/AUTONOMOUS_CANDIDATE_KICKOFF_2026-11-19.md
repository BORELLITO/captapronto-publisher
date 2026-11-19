# CAPTAPRONTO — início autônomo sem cliques (19/11/2026)

**Escopo:** motor canônico `captapronto-one-engine-v1` · conta exclusiva `@metodocaptapronto`.

## O que foi autorizado pelo usuário
O usuário pediu que toda a operação fosse executada pelo assistente, sem transferir para ele os cliques do GitHub. A geração da proposta visual precisa ser executada já e continuar diária sem ações manuais. **Não equivale à aprovação final nem à liberação de posts automáticos**.

## Gatilho único e seguro
O job existente `preview_manual`, sem secrets Meta/Cloudinary/HMAC e com `permissions: contents: read`, passa a aceitar além do comando manual um **único gatilho pela mensagem do commit de merge na main**:

`chore(creative): kickoff review candidate [no-post]`

Não adiciona nenhum webhook, app paralelo ou workflow. O GitHub Actions dispara seu `push` existente ao integrar o PR; somente o job isolado de preview reconhece o marcador. O `publish` job em `push` mantém a trava `publisher.py` ignorado, mesmo se o cron e os parâmetros forem diferentes.

## Produção de referência
Executar `scripts/daily_creative_preview.py --days-ahead 1`: busca fotografias com proveniência indicada, prepara uma proposta de arte e legenda para amanhã e produz originais 2160×2700 e versões mobile 360×450, sob `reports/daily_creative_preview/`. O artifact tem retenção 30 dias, e nenhum conteúdo é levado à fila oficial.

O agendamento matinal (08h10 Brasil, best effort do GitHub) já gerava propostas de amanhã e continua intocado. Esta alteração é só para **acionar imediatamente o mesmo processo** e verificar com dados reais, sem depender de nenhuma intervenção humana.

## Gates
- A política `PUBLISH_HOLD`, `auto_publication.enabled=false`, `human_approved_only` e `daily_autonomy.enabled=false` não é alterada.
- Veredito automático de geometria, CLIP ou OCR **não substitui** revisão de conteúdo, originalidade, cena, direitos e estética; não é assinatura de liberação.
- Nunca chamar `publisher.py`, `carousel_renderer._upload`, Meta POST ou Cloudinary a partir de `preview_manual`.
- O status `SOURCE_UNAVAILABLE_NO_PREVIEW` é resultado possível; não fabricar mídia quando fontes estiverem indisponíveis.
- O job agendado não garante envio no minuto exato. A prova depende da execução no Actions, logs e conteúdo real do artifact.

## Validação requerida
Rever CI do PR, inclusive testes novos de `push` sem Meta, fundir com *squash title* exato, verificar na execução `push` da main a segurança e o resultado do job `preview_manual`. Conferir os bytes do pacote real se existir, sem chamar de conteúdo aprovado.
