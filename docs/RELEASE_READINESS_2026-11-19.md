# CAPTAPRONTO Publisher — Parecer de prontidão para publicação diária (NO-GO)
**Data:** 19/11/2026. **Motor:** `captapronto-one-engine-v1`. **Conta exclusiva:** `@metodocaptapronto`.

## Veredito
**NÃO ESTÁ APTO A AUTOPUBLICAR DIARIAMENTE.** Não alterar os bloqueios neste ponto. A infraestrutura de CI foi recuperada, mas a produção diária não tem autorização de arte, fila pronta nem prova ponta a ponta. `PUBLISH_HOLD` continua por desenho.

## Fontes verificadas na main
- `motor_manifest.json`: `daily_autonomy.enabled=false`, `release_status=PUBLISH_HOLD`.
- `content/editorial_config.json`: `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD`, `production_approval_gate=human_approved_only`. A autorização genérica histórica escrita na config não substitui a aprovação final de uma arte.
- `content/queue.json`: apenas 17/11 cancelado e 18/11 publicado; ambos `enabled=false`. Zero post futuro pronto.
- `state/published.json`: 47 IDs históricos, nenhum 19/11 após a auditoria.
- `content/editorial_state.json`: sequência editorial seguinte 48, formato esperado IMAGE.
- `.github/workflows/publish.yml`: sete crons de janelas candidatas. Não são sete posts; cron do GitHub não garante execução exata em minuto nem entrega.
- `scripts/auto_premium.py`: retorna `DISABLED` quando `auto_publication.enabled=false`.
- `scripts/stage_approved_carousel.py`: sem lote datado aprovado, retorna `NO_APPROVED_BATCH`.
- `content_engine.py`: o gerador determinístico antigo para sem produzir conteúdo em produção com gate premium.
- `scripts/release_guard.py`: lotes automáticos requerem laudo independente, hash exato da arte/legenda, direitos, todas as verificações e assinatura HMAC; não existe veredito independente comprovado para novas artes.
- `publisher.py`: bloqueia fonte sem aprovação, verifica vínculo numérico do Instagram e tem travas contra duplicação/estado inflight. Uma simulação de laboratório não equivale a POST remoto bem-sucedido.

## Incidente de produção corrigido
Os três últimos `push` de main ANTES da correção falharam (`44511861632`, `44515428363`, `44520084156`) logo em `motor_guard.py` com `ModuleNotFoundError: No module named 'PIL'`: arquivo `scripts/final_art_evidence.py` importava Pillow antes de `pip install`.

**Correção mínima no PR #32**: import tardio em `verify_archive()`, mantendo guard pré-instalação e todo o workflow. PR CI `44521647269` **163/163 unitários PASS**, job de publicação ignorado; novo teste `python -S motor_guard.py` PASS. Squash commit na main `9c84578e8103469ee814e0c73b0fcd0b4ac7c096`.

**Prova de correção no executor real:** run de `push` `44522205994` da própria main concluiu **success**, incluiu guard PASS e 163/163 testes, `meta_preflight.py` em modo apenas leitura confirmou @metodocaptapronto e ID numérico canônico `17841428090324231`. `publisher` foi SKIPPED (push jamais publica), nenhuma escrita remota Meta foi executada nessa rodada. **Erro de inicialização do workflow real: RESOLVIDO COM EVIDÊNCIA.** Autopublicação: NÃO HABILITADA.

## Matriz de critérios e bloqueios
| Critério | Evidência / estado |
|---|---|
| CI do PR | PASS, 163 testes |
| Pipeline push de main | PASS, run `44522205994` |
| Conta Meta e ID numérico com token presente | CONFIRMADO por GET autenticado no job push, sem POST |
| Agenda técnica | CONFIGURADA, sem garantia de relógio e sem comprovar geração/publicação diária em run atual |
| Gerador criativo automático | DESABILITADO pela política |
| Fila do próximo dia | VAZIA |
| Aprovação humana do futuro conteúdo | INEXISTENTE |
| Revisão visual independente, fatos e direitos | PENDENTE |
| Assinatura externa por imagem/legenda SHA, autenticação do revisor | NÃO DEMONSTRADA para lote futuro |
| Teste de publicação real com validação remota e recuperação | NÃO REALIZADO após essas correções |
| Release diário desassistido | **NO-GO** |

## Plano de saída, em ordem
1. Reunir avaliações visuais **reais, independentes e verificáveis** de posts IMAGE e CAROUSEL, corrigindo fotos/contexto, hierarquia, simetria, leitura mobile, direitos e afirmações não comprovadas.
2. Fechar integração de laudos e assinatura HMAC segura por **arte/legenda exatas**, com separação entre gerador e revisor. Não promover relatório CI/CLIP/OCR ao status de aprovação.
3. Validar agendamento + geração + media/legenda + staging inteiramente em dry-run ou ambiente isolado, incluindo falha de rede/limites, expiração de token, direito e duplicação.
4. Publicar **um** post canário explicitamente aprovado no @metodocaptapronto em execução autorizada; comprovar ID remoto, permalink, 1 post/dia, registro Git durável, reconciliação e rollback seguro.
5. Só então considerar `auto_publication.enabled=true` e `release_state=VERIFIED`, condicionado a revisão independente operacional contínua, monitoramento e fallback a HOLD. Não ativar apenas para satisfazer calendário.

**Nenhuma mudança de agenda, credenciais, fila, conteúdo remoto, mídia aprovada, Meta ou Cloudinary realizada na auditoria.**
