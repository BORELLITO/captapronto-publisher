# CAPTAPRONTO • Evidências de calibração visual V1 (sem aprovação)

**Escopo exclusivo:** `captapronto-one-engine-v1` e `@metodocaptapronto`. Protocolo canônico: `docs/PROMPT_MASTER_V2_ORIGINAL.txt`.

## Evidências observadas (18/11/2026)

**Positivos históricos:** `content/approved_batches/2026-11-18.json` declara `HUMAN_APPROVED` e publicação remota confirmada `captapronto-2026-11-18-001`. São **seis JPEGs de um único carrossel**, não seis aprovações independentes. O novo `scripts/visual_qa_calibration.py` confirma conteúdo binário exato com Git blob SHA-1, dimensões 2160×2700, ordem, conta, status humano, ledger e recibo remoto. Esses JPEGs estabelecem referência positiva para aquela arte específica, **não** prova genérica de pertinência de fotografias futuras.

**Negativos históricos:** quatro fotografias reprovadas por auditoria visual do pipeline de teste no run GitHub `44423560182`, artefato `14482349208` (`captapronto-pr-design-review`). São fotos de mesa com monitores, placa Welcome, porta monumental de Lisboa e cadeado de celeiro. Guardamos títulos, SHA-256 originais, pontuações CLIP e evidência da execução em `content/visual_qa_calibration_v1.json`. A classificação é **REJECTED_SCENE_CONTEXT por auditoria interna**, não uma decisão humana recém-fornecida. Os bytes negativos estão em artefato temporário GitHub, **não persistidos no repositório**; os escores históricos não substituem nova inferência nos pixels.

| Foto rejeitada | Alvo CLIP | Maior risco | Diferença alvo − risco |
| --- | ---: | ---: | ---: |
| Mesa de programação | 0,23158 | 0,20039 | 0,03119 |
| Placa Welcome | 0,24896 | 0,23689 | 0,01207 |
| Porta histórica em Lisboa | 0,29612 | 0,25887 | 0,03725 |
| Cadeado em celeiro | 0,26726 | 0,23181 | 0,03545 |

O limite anterior de `0,012` sinalizaria **0/4** das imagens rejeitadas segundo esses scores reais arquivados. Um limite **diagnóstico** de `0,040` sinalizaria **4/4**. O novo limite foi aplicado somente em `scripts/visual_pixel_probe.py` como aumento de sensibilidade para **alertas**. **Não** há medição de falsos positivos; a amostra foi usada para escolher esse limite e não serve como validação independente dele. É proibido anunciar sensibilidade/precisão de produção ou usar 4/4 como prova de qualidade editorial.

## Regras e testes bloqueantes

- `scripts/visual_qa_calibration.py` executa no job `verify_pr`, com arquivos do GitHub já presentes no checkout. Se uma imagem aprovada mudar um byte, perder o recibo Meta ou o status humano, o passo falha.
- Testes cobrem hash Git real, conta, sequência de slides, prova de recibo remoto, duplicidade, adulteração de rótulo negativo, margem absurda, ausência de scores finitos e proibição de assinatura/liberação.
- Saída `reports/visual_qa_calibration_report.json` sempre declara `INSUFFICIENT_GROUND_TRUTH_FOR_INDEPENDENT_APPROVAL`, `can_publish=false` e `can_sign_visual_release=false`.
- O relatório é anexado aos artefatos do job; não cria `content/visual_reviews/*.json` nem recebe `CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY`. Nenhum dado de acesso Meta aparece no benchmark.

## Lacunas que impedem autonomia

- **Só um carrossel humano aprovado**, sem exemplo de post único aprovado para o mesmo padrão visual.
- Positivos são **artes finais**; negativos são **fotos-fonte**. Coortes de naturezas diferentes não permitem calcular acurácia de um único modelo binário, nem FPR.
- Negativos provêm de uma mesma execução e de fonte temporária; não são conjunto representativo nem teste cego.
- Faltam revisão visual multimodal sobre os JPEGs finais, direitos de marcas/imagem/personalidade e assinador independente vinculado aos hashes.
- Sem revisor independente comprovado, `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD` e `production_approval_gate=human_approved_only` permanecem obrigatórios.

**Próximo passo seguro:** reunir uma coleção mais diversa e durável de exemplos reais rotulados por revisão humana verificável (post único e carrossel), separados por origem/tema, fazer avaliação cega de fotos e artes finais e medir falsos negativos e falsos positivos antes de calibrar um gatilho de liberação. Até lá, usar CLIP, OCR e layout exclusivamente para triagem e impedir qualquer assinatura automática.

**Rollback:** reverter este PR de forma versionada caso a nova margem gere alertas excessivos; não alterar histórico, ledger, queue ou posts externos.
