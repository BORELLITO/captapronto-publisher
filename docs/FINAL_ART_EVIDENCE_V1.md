# CAPTAPRONTO — registro comparável de JPEGs finais V1 (19/11/2026)

**Escopo:** `captapronto-one-engine-v1`, conta exclusiva `@metodocaptapronto`. Sem novas publicações e sem aprovação estética implícita.

## Fontes verificáveis
O registro `content/final_art_evidence_v1.json` foi montado a partir da leitura dos dois ZIPs **reais** do GitHub Actions, dos `report.json` originais e de todos os 14 JPEGs finais de smoke, com SHA-256 calculado para cada arquivo e dimensões JPEG 2160×2700.

| Fonte | Evidência | Veredito | Arte(s) | Publicação lógica |
| --- | --- | --- | ---: | ---: |
| `content/approved_batches/2026-11-18.json` | 6 Git blobs reais, `HUMAN_APPROVED`, ledger Meta `18155161003555138` | Aprovação humana histórica (um carrossel) | 6 | 1 |
| GitHub Actions run `44423560182`, artifact `14482349208` | ZIP com `report.json`; um IMAGE + seis CAROUSEL | **Dois posts de smoke internamente reprovados**, conforme `docs/MASTER_V2_AUDIT_2026-11-18.md` | 7 | 2 |
| GitHub Actions run `44506199051`, artifact `14519332518` | ZIP com `report.json`, OCR e CLIP; um IMAGE + seis CAROUSEL | **Sem veredito humano de artes finais**; três fotografias-fonte sinalizadas (não três slides rejeitados) | 7 | 2 |

**Importante:** os slides não formam 20 avaliações independentes. O dataset tem cinco *publicações de referência*, e somente UMA publicação humana aprovada; faltam casos positivos de IMAGE e casos negativos **rotulados por humano**. Não calcular acurácia, precisão, falso positivo, falso negativo nem calibrar threshold de release a partir desses exemplos.

## Falha de rastreabilidade corrigida
Duas gerações de smoke reutilizaram o mesmo `post_id` `captapronto-2026-11-20-001` com **conteúdos e formatos diferentes**. A chave de evidência agora é o par `(evidence_id, post_id)` para evitar colisão de casos de teste. Isso **não** justifica reutilização de ID na fila de produção.

## Execução independente
- `scripts/final_art_evidence.py` confere o lote humano real por Git blob hash e ledger; valida estritamente corpus, conta, proveniência, coortes, hashes de 14 JPEGs e as decisões documentadas.
- Por padrão o CI executa **modo metadata-only**: verifica o corpus e os seis JPEGs locais aprovados; retorna `ARCHIVE_NOT_SUPPLIED` para as amostras externas e **zero JPEGs externos efetivamente reabertos nesta execução**. Isso é intencional e não é mascarado como `PASS` de pixels.
- Na auditoria independente com os ZIPs originais: executar `python scripts/final_art_evidence.py --historical-artifact /caminho/artifact_antigo.zip --recent-artifact /caminho/artifact_recente.zip`. Com isso a rotina verifica os 14 JPEGs reais, as dimensões, os SHA-256 e `report.json` por execução.
- O workflow canônico armazena `reports/final_art_evidence_report.json` como diagnóstico em PR. Nenhum resultado autoriza HMAC, `auto_publication`, staging ou Meta.
- Testes adicionais exercitam PDFs? Não. Apenas ZIP/JPEG/JSON, origem, conta, ausência de consentimento humano e bloqueio de corrupção; nenhum novo motor paralelo.

## Limitação de preservação
Os ZIPs históricos são artefatos temporários do GitHub; expiravam originalmente em fevereiro de 2027. Os SHA-256 persistem no repositório, **mas o conteúdo dos 14 JPEGs externos não foi incluído no Git** e não estará disponível após expiração se não houver backup. Uma referência por SHA não substitui acesso aos pixels. Em fluxo futuro, fazer backup privado dos arquivos originais com verificação por hash, sem misturar o material com `content/approved_media` ou ativar publicação.

## Critério de saída
Só reconsiderar automação quando houver representatividade por formato e tema, pares positivos/negativos de imagens finais, aprovação humana rastreável por SHA, consistência de cena com pauta, direitos/personalidade, qualidade mobile/contraste e ensaio independente cego. **PUBLISH_HOLD permanece**; a métrica atual de acurácia é `null`.

## Rollback
Reverter o PR de corpus em branch privada, sem alterar `state/published.json`, `content/queue.json`, mídias humanas aprovadas, Meta/Cloudinary ou automações de outros projetos.

## Backup privado de pixels (verificado por metadados do Drive em 19/11/2026)
A fim de não depender apenas dos ZIPs expiráveis do GitHub Actions, os arquivos originais foram enviados à pasta **CAPTAPRONTO Publisher**, ID `1IVh2t6ddQSb14GyY8FnXJ0NuAuZ7voSX`, privada e reportada pelo Google Drive como `shared=false`.

| Run | Drive file ID | Tamanho confirmado | SHA-256 do original previamente verificado |
| --- | --- | ---: | --- |
| `44423560182` (histórico internamente reprovado) | `1s1RP94Pi88Os3vDe0wgE3AvbUFvHp2Qj` | 5.119.409 bytes | `da2e051750c7679aea339f7bd951a2ec2f7eedbd59b2d38dec3a9d87ed0124f4` |
| `44506199051` (recente não rotulado) | `1PeRUU3rNGfytI7BWky5AzfpdzcUFYkRA` | 6.430.906 bytes | `89982c96e2fc2365e8da77164c615b7c3a49d488b048abf24d994efdd1d3a6d6` |

Verificado: upload aceito, arquivo não compartilhado, pasta/ID, tamanho e propriedade reportados pelo Drive; ambos correspondem ao tamanho dos arquivos de origem. **Backup verificado posteriormente por re-download:** os dois ZIPs foram baixados novamente pelo conector Google Drive, comparados byte a byte por SHA-256 com as origens (ambos MATCH) e passaram em `zipfile.testzip()` (CRC PASS). Relatório de evidência: `CAPTAPRONTO_DRIVE_BACKUP_SHA_VERIFICADO_20261119.json`, entregue na sessão de auditoria. Isso prova integridade dos arquivos arquivados, não aprovação estética ou direitos. Não confundir backup com aprovação das fotografias.
