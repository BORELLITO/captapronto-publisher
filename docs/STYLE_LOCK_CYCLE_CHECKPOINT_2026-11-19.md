# CAPTAPRONTO Publisher — checkpoint do ciclo STYLE LOCK | 19/11/2026

## Resultado real
- Referência positiva: **uma** publicação de 18/11 aprovada pelo usuário, 6 JPEGs hash-bound (batch CAPTAPRONTO-PREMIUM-2026-11-18-V1).
- Negativo expressamente do usuário: draft 20/11 com painel chapado e caderno, não publicado.
- PR #36: renderer de prévias full-bleed, serifas, off-white/laranja, seis fotos distintas em carrosséis, dHash e pixel veto de painel, fonte rejeitada marcada e bloqueada. CI 182 testes.
- PR #37: busca em até três famílias temáticas, sem baixar fonte vetada ou afrouxar licenças. CI 184 testes.
- PR #38: quarentena diagnóstica do panorama urbano e melhoria de área de texto. CI 185 testes.
- PR #39: pauta de preço requer contexto profissional explícito, vetando house genérico; a casa na Índia entrou como diagnóstico não atribuído ao usuário. CI 186 testes.

## Execuções remotas pós-merge
- 44587614399: sem foto que passasse no STYLE LOCK (0 preview), Meta publish SKIPPED.
- 44588677711: primeiro JPEG full-bleed, panorâmica urbana (fonte inadequada), pendente de revisão, Meta publish SKIPPED.
- 44589803597: casa de Sikkim/Índia com fiação, diagnóstico visual negativo, Meta publish SKIPPED.
- 44591007554: fachada de imóvel em Burlington/Vermont (CC BY 4.0 declarada, Artaxerxes), ainda sem direção visual/factual suficiente para aprovar. SHA do JPEG `b577af985ec378844a7c3f3434127c216eecf85d56480531f64d1c93b3a62def`. Meta publish SKIPPED.

## Backup privado
- Pacote técnico último run: `QA_STYLE_LOCK_PREVIEW_UNAPPROVED__2026-11-20__run44591007554.zip`, 2.328.597 bytes, SHA256 `9e26e775d9ebf66404c93e37823e816ca365bcd60aadfdb20f2f407f35832595`. Google Drive privado id `1zChWEoOBRXrJQQ9b65AeQ6Ty13QwguEE`, shared=false, re-download autenticado com hash idêntico e ZIP CRC PASS.
- Fonte original WordPress/Wikimedia fica como proposta a conferir; metadados não garantem direito de imagem, geolocalização ou estética.

## Leitura da causa-raiz e próximo trabalho
- BLOQUEIO DE QUALIDADE ainda vigente: as fotografias externas achadas por descrição textual não garantem correspondência com o estilo visual de fotografia profissional de captação e não garantem não repetição sem ledger persistente entre runs.
- Issue #40: implantar acervo curado e ledger antirrepetição, sem segundo motor de publicação. Não seguir criando blacklist geográfica interminável.
- Nenhuma publicação nova liberada, não houve exclusão/substituição remota. `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD`, `production_approval_gate=human_approved_only` preservados.
- Status: STYLE LOCK técnico implementado e validado por testes; **qualidade visual futura e autopublicação diária NÃO APROVADAS**.