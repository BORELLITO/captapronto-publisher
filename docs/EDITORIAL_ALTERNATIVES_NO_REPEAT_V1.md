# CAPTAPRONTO — seleção editorial alternativa após bloqueio de repetição (19/11/2026)

**Origem dos fatos:** execução `44599861851` da main, com revisão de artifacts GitHub autenticada, retornou `REPEATED_EDITORIAL_NO_PREVIEW` para `captapronto-2026-11-20-001`. Isso **comprovou a memória anti-repetição**, mas mostrou que o gerador encerrava a produção sem tentar outra pauta.

## Correção de processo
- `scripts/candidate_memory.py` registra também o `topic_id`, `series_id` e `layout_id` dos rascunhos anteriores, não apenas hash/fonte/headline.
- `scripts/editorial_brief.py` recebe uma lista **opcional** de tópicos excluídos. Seu cálculo de sequência publicada, tipo IMAGE/CAROUSEL, quantidade de imagens, pautas e fonte canônica não muda. A assinatura anterior continua compatível com os outros chamadores.
- `scripts/daily_creative_preview.py` alimenta o planejador com histórico publicado + histórico privado **somente leitura** e tenta outra pauta quando `repeat_findings` identifica headline igual/parecida.
- Quando 24 pautas disponíveis estiverem esgotadas, retorna `REPEATED_EDITORIAL_NO_PREVIEW` e não procura foto, não assina nem publica. Não inventa pauta, não avança sequência editorial e não utiliza conteúdo antigo.
- Nenhuma ação fora da conta `@metodocaptapronto`. O `PUBLISH_HOLD` permanece.
- Testes verificam que a pauta rejeitada muda automaticamente e o formato/sequence 48 IMAGE é preservado, e que esgotamento de tópicos não vira repetição.

## Resultado esperado
Na próxima execução de prévia, o motor deve **selecionar tema diferente de `promessa-preco`** quando o tema do antigo rascunho ainda está registrado, e procurar fotografias reais apenas para esse novo tema. Mesmo com novo tema, sem fotografias licenciadas adequadas, QA independente, permissão de imagem e verificação de fatos, a proposta permanece exclusivamente `REVIEW_PENDING_NOT_APPROVED`.

A execução real ainda precisa ser observada; os testes de ambiente sintético não garantem boa fotografia ou postagem.
