# CAPTAPRONTO — produção antecipada diária de rascunhos (P1, 19/11/2026)

**Conta única:** `@metodocaptapronto` · **Motor:** `captapronto-one-engine-v1`.

## Objetivo
Começar a executar a produção de **uma proposta editorial com arte JPEG e legenda para o dia seguinte**, sem esperar que a aprovação da publicação autônoma esteja pronta. Isto é preparação antecipada; **não é publicação diária** e não modifica a fila.

## Gatilho
A agenda já existente de GitHub Actions `.github/workflows/publish.yml` inclui `10 11 * * *` (08h10 em São Paulo). **Somente essa ocorrência** executa `python scripts/daily_creative_preview.py` no job canônico, depois da instalação de Pillow. As demais seis janelas de agendamento não geram mais rascunhos, evitando sete cópias por dia.

Em caso de execução normal, é gerado rascunho para **amanhã** em `reports/daily_creative_preview/YYYY-MM-DD/`. O artifact privado `captapronto-candidate-<run_id>` disponibiliza os arquivos durante 30 dias, sujeito a atrasos, limites e indisponibilidade do Actions.

## Conteúdo do pacote
- 1 JPEG real de 2160×2700 (IMAGE) ou 6 JPEGs originais (CAROUSEL), e as respectivas versões mobile 360×450.
- `candidate.json` com formato/tema, legenda proposta, fontes/links de licença fornecidos pelo provedor, hashes reais SHA-256 de cada arte e prévia, brief, sequência **de consulta**, e campos de revisão pendentes.
- `latest_status.json` indica se a proposta foi produzida, se faltaram fontes ou se a data já estava ocupada.

**Sem garantia de qualidade das fotografias.** Licença descrita em metadados não prova uso adequado, ausência de pessoas, direito de personalidade ou relação entre cena e pauta.

## Travas e garantias
- A função **só roda** enquanto `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD`, `production_approval_gate=human_approved_only`, conta `@metodocaptapronto`.
- Busca fotos com as mesmas fontes, veto e direitos mínimos já usados por `scripts/auto_premium.py`, mas não considera o resultado aprovado.
- Reusa o briefing e renderizador canônicos, sem motor extra de Instagram.
- **Nunca escreve** `content/approved_media/`, `content/approved_batches/`, `content/queue.json`, `content/editorial_state.json`, `state/published.json` nem registros Meta/Cloudinary.
- Falta de fontes produz `SOURCE_UNAVAILABLE_NO_PREVIEW` e warning, não inventa imagens. Sem render ou sem arte, **não publica**.
- Se já houver post na fila, ledger ou lote aprovado da data, não gera candidato concorrente. Nunca sobrescreve um rascunho existente.
- A sequência editorial só avança com publicação remota confirmada: enquanto não houver novos posts, rascunhos de dias consecutivos podem conservar o mesmo formato IMAGE; não vender isso como alternância diária já executada.
- STATUS `REVIEW_PENDING_NOT_APPROVED`, `can_publish=false`, `can_stage=false`, `can_sign_visual_release=false`. Mesmo que todos os limites geométricos passem, **não assinar, promover, agendar nem publicar**.

## Testes e saída do projeto
O teste automático produz JPEG 2160×2700 real e miniatura 360×450 usando apenas cenas simuladas, confere hashes, legendas, não alteração dos arquivos críticos, geração idempotente, impossibilidade de bypass da conta/gate, data ocupada, falha de fonte e recusa de datas fora da semana.

Próximas dependências para autopublicação: **revisão externa verificável por SHA para cada futura arte/legenda**, fact-check/licenças, correções reais de cena/hierarquia/legibilidade, fila com lotes aprovados, ensaio de publicação autorizada e contingências. Até lá, a publicação diária continua **NO-GO**.

## Rollback
Reverter as alterações de `scripts/daily_creative_preview.py`, `motor_manifest.json`, testes e o pequeno bloco de workflow. Manter toda a fila, ledger e as artes humanas aprovadas.

## Validação de integração na main — PR #33
- Merge do <https://github.com/BORELLITO/captapronto-publisher/pull/33> para `main@46916c38f038bd4f6f3ebfb287de19b0b1b3a04d`.
- GitHub Actions PR `44524967452`: **169/169 testes aprovados** (incluindo JPEGs IMAGE e CAROUSEL reais criados em sandbox/mocks), job `publish` ignorado.
- GitHub Actions `push` da main `44525542078`: **sucesso com 169/169 testes**, `motor_guard` ativo, conferência autenticada somente leitura `@metodocaptapronto` ↔ ID `17841428090324231`, step `Executar publisher` **SKIPPED** e nenhum POST remoto.
- A primeira geração de candidato com **fontes externas reais** no novo agendamento ainda **não ocorreu** neste checkpoint; depende da próxima execução do cron matinal e disponibilidade das fontes. Não afirmar que já existe arte premium real para amanhã.
- Estado do lançamento: `review_candidate_pipeline.enabled=true` apenas para artifacts de revisão; `daily_autonomy.enabled=false`, `auto_publication.enabled=false`, `PUBLISH_HOLD` e `human_approved_only` permanecem.
