# MASTER V2 — auditoria incremental P0/P1 (19/11/2026)

## Identidade e baseline observado
- Fonte: protocolo do usuário `04_PROMPT_MASTER_CAPTAPRONTO_V2.txt`, mesmo texto de `docs/PROMPT_MASTER_V2_ORIGINAL.txt` (o arquivo do GitHub não inclui apenas a quebra de linha final presente no anexo).
- Repositório privado: `BORELLITO/captapronto-publisher`.
- Baseline antes da correção: `main@3beed3e4cc2009834092df8f1133aaca36006e82`.
- Alvo exclusivo: `@metodocaptapronto`, PIN declarado em workflow. A conta pessoal segue expressamente excluída.
- Conteúdo publicado histórico: `captapronto-2026-11-18-001`, carrossel de seis slides e UMA legenda, remoto no ledger `18155161003555138`. Identidade do recibo remoto não foi reconfirmada por um GET autenticado durante esta auditoria.
- Fila: 17/11 `CANCELED_NOT_PUBLISHED`; 18/11 `PUBLISHED`; nenhuma nova publicação em 19/11 no ledger consultado. Sequência seguinte: `48 / IMAGE`.
- `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD`, `production_approval_gate=human_approved_only`. **Não liberar** em decorrência de CI verde.

## Revisão por camadas — evidência e limites

| Camada | Observação/risco | Situação |
| --- | --- | --- |
| Escopo/identidade | Manifesto, guard canônico, PIN Meta no workflow | Travas de código; vínculo remoto atual não revalidado |
| Cérebro editorial | `editorial_brief.py`: 24 temas, seed, histórico e 6 layouts | Implementado; pertinência humana não certificada |
| Pesquisa/fatos | `auto_premium_sources.py`, licença em metadados, legendas qualitativas | Sem laudo independente de fatos/direitos |
| Criatividade/render | `auto_premium_design.py`, JPEG 4:5, mobile 360px | QA geométrico; estética ainda UNKNOWN |
| Validação | `final_art_ocr.py`, `visual_pixel_probe.py`, `final_render_semantics.py`, calibração | Diagnóstico sem assinatura nem permissão de POST |
| GitHub Actions | Um workflow, PR sem publicação, cron UTC, workflow_dispatch e concorrência | Execução observável em CI; cron não garante horário |
| Meta e publicação | `publisher.py`: ID numérico, GET do feed, readback permalink, ledger | P0 de retry ambíguo corrigido nesta branch; crash do runner ainda risco residual |
| Memória e recuperação | `state/publishing.json`, `state/published.json`, `content/editorial_state.json`, queue | Recovery de permalink confirmado; checkpoints de POST não são duráveis sob interrupção abrupta do runner |
| Segurança/backup | Guard, HMAC de revisão visual, hashes exatos para mídias aprovadas | HMAC visual não configurado/confirmado; backup Drive futuro não verificado |

## Matriz de achados

| ID/prioridade | Evidência | Causa-raiz | Risco | Correção mínima | Regressão | Estado |
| --- | --- | --- | --- | --- | --- | --- |
| CP-P0-11 | `publisher.publish_post` e `publish_carousel` aceitavam checkpoints parciais anteriores a `publishing`; `VERIFY_PENDING` sem `remote_id` podia chegar à criação | Retomada excessivamente permissiva ao interpretar checkpoint local como prova de que a Meta não publicou | POST duplicado em recuperação ambígua | `require_clear_inflight_before_post` veta qualquer checkpoint remanescente antes de POST; `VERIFY_PENDING` com ID continua permitindo somente GET de readback | `tests/test_inflight_failclosed.py`, modos IMAGE/CAROUSEL, estados parciais e novo post limpo | MERGED e testado: PR #26, CI 121 testes; sem Meta POST |
| CP-P0-12 | Estado `inflight` antes só era gravado localmente no runner até o fim | Persistência não transacional com `media_publish` | Crash pós-POST podia perder marcador | Commit SHA na `main`, push e readback remoto **antes** de media_publish; qualquer falha bloqueia POST | CI testa Git bare local + falhas de push/identidade + ordem de chamadas | MITIGADO POR CÓDIGO, produção ainda não testada; HOLD visual permanece |
| CP-P1-13 | Laudo CLIP calibrado com 4 cenas de reprovação interna e um carrossel humano | Amostra insuficiente, sem negativos persistidos nem avaliação cega | Falso PASS estético | Coletar referências rotuladas e reinspecionar JPEGs reais no mobile | FPR/FNR por conjunto separado | PENDENTE |
| CP-P1-14 | Licenças de imagem não provam autorização de pessoas, marcas e contexto | Proveniência de copyright não cobre adequação contextual | Publicação inadequada/ilícita | Revisão independente documentada por SHA, direito e contexto | Casos reais negados e aprovados | HOLD |
| CP-P2-15 | Slot 19:00 registrado como `fallback_sem_dados` após erro na pesquisa | Insights indisponíveis | Horário não otimizado | Não chamar fallback de melhor horário; monitorar janela sem publicação incorreta | Teste de dados ausentes | DOCUMENTADO |

## Política e rollback
- Sem alterar `main` até CI; testar em PR com `python motor_guard.py`, `python -m unittest discover -s tests -v` e smoke de arte sem Meta POST.
- Esta mudança não altera fila, mídia publicada, credenciais, agendamento ou autorização de publicação.
- A recuperação de `VERIFY_PENDING` com ID existente permanece **somente GET → confirmar permalink → ledger**.
- Se a Meta retornar estado desconhecido, manter HOLD, investigar remoto, não repetir POST.
- Rollback por revert de commit via PR; jamais reescrever ledger remoto ou apagar post.

## Próxima ação prioritária
Validar em ambiente autorizado a durabilidade do marcador antes de POST e o cenário de runner interrompido; jamais publicar apenas para testar. Em seguida ampliar conjunto de QA visual; PUBLISH_HOLD continua vigente.
\n## Aditivo: persistência durável antes do POST (PR subsequente)\n- `publisher.persist_publish_claim()` exige ambiente Actions `schedule/workflow_dispatch`, repositório exato, `main`, checkpoint local `publishing` íntegro.\n- Commita exclusivamente `state/publishing.json`, faz push do marcador ao Git remoto e consulta SHA de `refs/heads/main`. **Só depois** a Meta pode receber `/media_publish`.\n- Falha de Git, ref, credenciais, timeout, SHA ou ambiente: segura publicação. Sem criar workflow paralelo ou segredo novo.\n- Sem claim remoto não há garantia contra crash do runner; fix técnico não significa liberação estética nem direito de publicação.\n
## Checkpoint consolidado após integração — 19/11/2026

- Fonte de código verificada antes deste checkpoint documental: `main@6bf022cd76685c9a3a292baa39af49e4da933bfb`.
- PR #26 (recuperação fail-closed): `d6bdf9b472a0d806364c9dbda256eb2d3c1c45dd`, workflow `44504784256`, **121 testes PASS**, job `publish` SKIPPED.
- PR #27 (claim remoto durável): `6bf022cd76685c9a3a292baa39af49e4da933bfb`, workflow `44506199051`, **128 testes PASS**, incluindo push real em Git bare local, SHA remoto e prioridade do claim antes de `media_publish`. Job `publish` SKIPPED.
- Estado observado na `main`: `auto_publication.enabled=false`, `PUBLISH_HOLD`, `human_approved_only`. A fila não tem post habilitado; 17/11 cancelado, 18/11 registrado publicado; `state/published.json` contém 47 IDs e nenhum post confirmado de 19/11.
- Nenhum POST/DELETE remoto feito nesta auditoria. O PIN numérico da Meta consta no workflow, mas a ligação via token atual não foi consultada diretamente nesta sessão.
- **Limitação residual:** teste local do Git não comprova sobrevivência a crash real do runner/Meta, nem qualidade criativa, licença, direitos de personalidade ou aprovação futura. Não liberar publicações automáticas com base nesses testes.
- **Próxima prioridade:** formar amostragem representativa de JPEGs finais aprovados e rejeitados, aferir visão + legibilidade e revisão de direitos com evidência independente. Manter `PUBLISH_HOLD` até obter laudos vinculados aos hashes e identidade remota.

## Checkpoint QA visual — PR #28, 19/11/2026

- Baseline verificado após merge: `main@ab94d81909b18033d0c12ed3cce06fb945c61997`.
- PR #28 incorporado: memória visual de quatro rejeições históricas (run `44423560182`, artifact `14482349208`) e três fotografias suspeitas em **quarentena diagnóstica**, não rejeições humanas (run `44506199051`, artifact `14519332518`). Páginas originais, hashes observados e proveniência registrados sem copiar imagens de terceiros para o repositório.
- A geração agora veta essas fontes tanto na pesquisa quanto antes do download e na validação de manifesto. Identidade/estrutura da memória também verificadas por `motor_guard.py`.
- CI do PR: run `44508499082`; **135 testes unitários aprovados**, job `publish` skipped, 7 JPEGs novos analisados em smoke apenas diagnóstico (OCR 0 flags, CLIP semântico 3 flags). Isso não valida estética nem direitos.
- Estado pós-merge observado: `@metodocaptapronto` exclusivo, `auto_publication.enabled=false`, `PUBLISH_HOLD`, `human_approved_only`; fila 17/11 cancelada e 18/11 publicada, ambos desabilitados; `state/published.json` mantém 47 IDs registrados, nenhum 19/11.
- Próxima ação prioritária: coletar **artes finais positivas/negativas comparáveis**, inspeção estética independente e direitos por SHA. **Não liberar** assinatura visual, Cloudinary/Meta ou imagens antes do gate humano/external.

Detalhes e plano de rollback: `docs/VISUAL_SOURCE_QUARANTINE_2026-11-19.md`.

## Checkpoint corpus de JPEGs finais — PR #29 (19/11/2026)

- Fonte inicial `main@3f141ff409ea48afe0ae3d04979bc20f2a1aca89`; PR #29 incorporado como commit `0cc568bd1f9bb893fd13ff373c94cad7fcf040db`.
- CI GitHub Actions run `44511430514`: **142 testes unitários aprovados**, revisão técnica em PR sucesso e job `publish` ignorado.
- Corpus `content/final_art_evidence_v1.json`: **seis JPEGs de uma publicação humana aprovada**, **sete JPEGs de dois posts de smoke reprovados na auditoria interna**, **sete JPEGs sem veredito estético humano**. Quatro posts de simulação, mas apenas três IDs textuais de post exclusivos (um ID reutilizado em outra execução); a identidade de evidência é composta por `(evidence_id, post_id)`.
- Os 14 JPEGs externos foram realmente reabertos neste ciclo a partir de ZIPs do Actions, com geometria JPEG 2160×2700 e SHA-256 calculados. Relatório local `CAPTAPRONTO_EVIDENCIA_JPEG_REAL_2026-11-19.json` entregue ao usuário. O relatório do **CI** é explicitamente `ARCHIVE_NOT_SUPPLIED` para esses 14 JPEGs, pois os ZIPs não fazem parte do repositório; os seis blobs humanos são verificados em CI.
- Os dois ZIPs originais foram preservados no Google Drive privado `CAPTAPRONTO Publisher` (IDs `1s1RP94Pi88Os3vDe0wgE3AvbUFvHp2Qj` e `1PeRUU3rNGfytI7BWky5AzfpdzcUFYkRA`). Metadados e ausência de compartilhamento público confirmados; **SHA-256 pós-upload VERIFICADO por re-download de ambos ZIPs**, comparação com os originais e teste ZIP CRC válido. Evidência local `CAPTAPRONTO_DRIVE_BACKUP_SHA_VERIFICADO_20261119.json`. Nenhuma revisão estética nova.
- Padrão vigente: somente `@metodocaptapronto`; `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD`, `human_approved_only`. **Sem publicação externa nesta execução.**
- Limites: cinco unidades editoriais de referência, somente uma aprovação humana independente; não há base para taxa de falsos positivos/negativos ou para decisão estética automática. Checagens visuais e de direitos ainda não habilitam release.
- Próxima prioridade: aumentar o acervo de **posts únicos humanos aprovados** e pares comparáveis de JPEGs rejeitados/aprovados com decisão ligada a SHA e revisão de direitos; então executar validação cega. Não promover smoke a `APPROVED` nem desbloquear Instagram.

Documento detalhado: `docs/FINAL_ART_EVIDENCE_V1.md`.

## Checkpoint intake cego e portal mobile — PR #31 (19/11/2026)

- Após o PR #30, a `main` estava em `2921b5cde7e33c9d285b331a75075d57a21e8239`.
- PR #31: intake de avaliações vinculadas a SHA e formulário HTML offline móvel, tudo no motor canônico, sem publicar, sem emitir release e sem reclassificar exemplos antigos.
- Merge `349f6c0f309a5c8aff7df98792b735c331dd6ea3` após GitHub Actions `44519759332`: 162/162 testes aprovados, `publish` skipped.
- Entrega externa: ZIP `CAPTAPRONTO_REVISAO_MOBILE_V1_20_JPEGS_VERIFICADOS.zip` (13.414.103 bytes), SHA-256 `675ae3d76c06a456bdb7a047adb7a3df6c0171992c102d854c50ac393902633c`: 20 JPEGs originais, 20 thumbs mobile, 5 contact sheets, 5 casos, formulário e checklist; 50 membros verificados. Arquivo entregue na conversa e **armazenado no Google Drive privado** sob ID `11QUaY3oXrzEIZ3P3hT7BBpW0gK2FhF8X` na pasta `1IVh2t6ddQSb14GyY8FnXJ0NuAuZ7voSX`. Metadados sem compartilhamento público, tamanho verificado; re-download confirmou SHA-256 exato `675ae3d76c06a456bdb7a047adb7a3df6c0171992c102d854c50ac393902633c` e ZIP CRC íntegro.
- Browser/sintaxe validados para renderização de cinco casos e exportação JSON sem assinatura, mas o teste de navegação `file://` no sandbox foi bloqueado pelo ambiente; operação real no Android permanece não testada.
- Estado de release: **nenhum parecer independente recebido**, `PUBLISH_HOLD` inalterado, fila sem post ativo, 47 registros históricos, nenhum novo POST. O novo intake responde a pareceres preenchidos como `REVIEW_SUBMITTED_BUT_NOT_INDEPENDENTLY_VERIFIED`, sem HMAC e sem autorização.
- Próxima ação realmente dependente: submeter o conjunto cego para revisão externa autenticável, depois avaliar as críticas por SHA e corrigir os problemas editoriais mais frequentes. Sem esse parecer, não declarar acurácia nem aprovar automaticamente.

Documentação: `docs/BLIND_REVIEW_INTAKE_V1.md`.
