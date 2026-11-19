# CAPTAPRONTO • memória conservadora de fontes inadequadas (19/11/2026)

**Escopo:** motor único `captapronto-one-engine-v1`, conta única `@metodocaptapronto`. **A publicação automática continua bloqueada**: `PUBLISH_HOLD`, `human_approved_only`.

## Evidências reais (sem inventar aprovações)
- Execução antiga: GitHub Actions `44423560182`, artefato `14482349208`. Quatro fotografias-fonte com JPEGs reais e hashes confirmados: mesa de programação, placa WELCOME, porta histórica portuguesa e cadeado de celeiro. Auditoria anterior rotulou `REJECTED_SCENE_CONTEXT`. Referências históricas preservadas em `content/visual_qa_calibration_v1.json` e ampliadas com seus links exatos de origem.
- Execução recente: GitHub Actions `44506199051`, artefato `14519332518`, `visual_pixel_probe.json`. Quatro fotografias reais no smoke de IMAGE e CAROUSEL; **três** sinalizadas pelo CLIP como `FLAGGED_FOR_REVIEW` (possível entrada comercial e casa sem pertinência). Essas três são somente `QUARANTINED_VISUAL_RISK` — **não são declaradas recusas humanas**.
- Os hashes SHA-256 documentam os JPEGs exatos do smoke, não equivalem a certificado de autoria, licença, personalidade nem a hash de todas as versões externas.
- OCR de sete JPEGs da execução recente não sinalizou palavras omitidas; isso **não** implica aprovação estética, adequação da fotografia ou ausência de marcas.
- Referência de direitos: WordPress Photo Directory declara que suas fotografias são submetidas sob CC0, mas reconhece possibilidade de erro e recomenda verificação adicional. Consultar `https://wordpress.org/photos/faq/` e `https://wordpress.org/photos/license/`. Licença CC0 **não** valida automaticamente adequação editorial, privacidade ou direitos de imagem.

## Mudança executável
- `scripts/visual_source_memory.py` combina quatro rejeições históricas e três fontes sob quarentena, usando `source_page` exata, SHA de JPEG do smoke e IDs de artefatos.
- A seleção `scripts/auto_premium_sources.py` não devolve essas fontes, tentando o fallback já existente se preciso. `load_usable_photographs` aplica o mesmo veto antes de download, evitando bypass por chamador.
- `scripts/auto_premium.py` veta também o manifesto automático manipulado com qualquer fonte da memória.
- `motor_guard.py` não permite execução do motor com memória ausente/corrompida; `motor_manifest.json` declara os arquivos como canônicos.
- Testes sintéticos de segurança e assertivas sobre evidência real cobrem duplicação, corrupção, URL adulterada, caso permitido, fallback, bypass de download e manifesto. São **testes de bloqueio**, não treino de revisor estético.

## Critérios de qualidade pendentes
1. Referências de **artes finais** aprovadas e rejeitadas de tipos comparáveis, com avaliação humana rastreável por SHA.
2. Revisão dos JPEGs efetivos em 360px, coerência entre imagem e tópico, faces/marcas e direitos independentes.
3. Estimativa de falsos positivos/negativos em amostra separada, sem declarar precisão com as quatro fontes negativas existentes.
4. Revisor independente que não seja o gerador e registro assinado de decisão da arte e legenda.

**Rollback:** revert do PR em branch; não alterar `state/published.json`, fila, mídia aprovada, cron, tokens ou post remoto. Se a quarentena impedir reunir fontes suficientes, o resultado esperado é pular o conteúdo, não reutilizar fotos rejeitadas.
