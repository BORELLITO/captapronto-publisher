# CAPTAPRONTO — STYLE LOCK V1 (19/11/2026)

Projeto exclusivo @metodocaptapronto; motor captapronto-one-engine-v1; produção em PUBLISH_HOLD.

## Evidências e distinções
- Positivo: UMA unidade humana aprovada e publicada em 18/11/2026, carrossel de 6 JPEGs, lote CAPTAPRONTO-PREMIUM-2026-11-18-V1, verificação por seis hashes Git em content/approved_batches/2026-11-18.json. Seis slides NÃO são seis votos humanos independentes.
- Negativo: post experimental de 20/11/2026 NÃO publicado, run 44539565341, expressamente rejeitado pelo usuário por painel petrol, tipografia sans e foto aleatória de caderno (WordPress photo 632620a981). SHA da arte original consta no arquivo de baseline.
- A referência positiva usa fotografias full-bleed, serifas grandes, off-white/laranja, clima fotográfico escuro, headline forte e rodapé discreto; sem 06/06.

## Implementação do motor
- content/creative_style_lock_v1.json prende por SHA a decisão humana, os seis arquivos aprovados e o usuário rejeitou. Negativos não podem virar referências positivas.
- scripts/creative_style_lock.py produz novo renderizador exclusivo de prévias: fotografia de canto a canto, sombra em gradiente, tipografia serifada, palavra de ênfase laranja e assinatura discreta.
- O renderer bloqueia painel chapado pela leitura dos pixels JPEG, recusa títulos genéricos de fotografias aleatórias, a fonte explicitamente rejeitada por URL e ID, e fotos visualmente duplicadas por dHash.
- CAROUSEL agora pede 6 fontes/fotos distintas para 6 slides e CTA específica de tema; IMAGE pede 1. A seleção dos assuntos e narrativa continuam do motor atual.
- scripts/daily_creative_preview.py salva métricas do novo estilo, sempre não aprovado e não publicável. Config e manifesto só registram o novo estilo.

## Limites importantes
- O verificador de pixels é apenas um veto técnico calibrado conservadoramente pela região plana do JPEG rejeitado e pelos seis JPEGs aprovados; não equivale a revisão humana nem prova direitos.
- A comparação de fontes repetidas dentro do lote e histórico publicado tem cobertura; artefatos diários de CI ainda NÃO formam catálogo persistente de similaridade cruzada entre todos os dias. Não afirmar antirrepetição absoluta.
- Falta de 6 fotos distintas e coerentes no carrossel deve bloquear a produção, nunca forçar foto genérica.
- PUBLISH_HOLD, auto_publication.enabled=false e human_approved_only continuam. Nenhum token, cron, fila, lote aprovado, ledger ou post remoto é modificado.

## Aceite
- 182 testes esperados (173 anteriores + 9), PR CI e main pós-merge aprovados, publish SKIPPED no PR.
- Só declarar qualidade visual da próxima proposta após inspecionar os JPEGs finais reais em 360px e 2160x2700, com proveniência e direitos revistos.
- Rollback simples pelo PR, preservando integralmente mídia histórica.