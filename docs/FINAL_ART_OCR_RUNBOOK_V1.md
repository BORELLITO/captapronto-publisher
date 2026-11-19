# CAPTAPRONTO — Inspeção independente de texto no JPEG final

**Escopo exclusivo:** `captapronto-one-engine-v1` / `@metodocaptapronto`. É diagnóstico em PR, **não é aprovação nem publicação**.

## Objetivo e arquitetura

O motor já verifica limites geométricos que ele próprio declara, mas isso não comprova o que foi realmente gravado no arquivo JPEG. O auditor `scripts/final_art_ocr.py` lê os **arquivos JPEG finais de 2160×2700**, gera uma amostra real de **360×450 px** e aplica reconhecimento óptico por Tesseract em português e inglês às duas versões. A comparação de palavras vem dos textos planejados para cada slide (registrados em `reports/auto_live_smoke/report.json`) e é independente dos campos `geometry_passed` do renderizador.

Tesseract OCR (Apache-2.0) e modelos `por`/`eng` estão disponíveis no Ubuntu 24.04, runner atual. Fontes: https://tesseract-ocr.github.io/tessdoc/ e https://packages.ubuntu.com/noble/tesseract-ocr-por. Não utiliza API paga, GPU ou segredo da Meta.

## Regras executáveis

- Verificar `status=SMOKE_ONLY_NO_APPROVAL_NO_PUBLICATION`, formato IMAGE (1) ou CAROUSEL (6), quantidade exata e referenciais textuais não vazios.
- Recusar path absoluto, `..`, saída fora de `reports/auto_live_smoke`, arquivo ausente, oversized, JPEG com dimensões incorretas e binários duplicados no lote.
- Calcular SHA-256 **dos bytes finais do JPEG** e SHA-256 da prévia 360px; registrar ambos em `reports/auto_live_smoke/final_art_ocr.json`.
- Comparar palavras informativas da manchete e corpo com o texto detectado, removendo diferenças de caixa e acentos. `MASTER_MIN=0.70`, `MOBILE_MIN=0.40` são **limiares iniciais apenas para sinalizar** suspeitas, NÃO limites de aprovação. O motor preserva as palavras ausentes por slide como evidência.
- Inspecionar também se a palavra `CAPTAPRONTO` aparece no OCR da prévia mobile. O logo antigo tinha 33 px no master (5,5 px quando reduzido para 360 px); a via automática agora emprega marca discreta maior, de 57 px no master (aprox. 9,5 px mobile). A detecção por OCR é indicativa, não prova que o símbolo gráfico está íntegro. O fundo sob a marca pode ser uma fotografia clara ou um painel escuro; o renderizador passou a escolher a cor do wordmark pelo brilho real da região, preservando a marca sem placa de fundo.
- JPEG mobile é redimensionado realmente antes de reconhecimento; ampliar posteriormente para o OCR **não recupera detalhes perdidos** pela redução.
- Relatório sempre declara `DIAGNOSTIC_ONLY_NEVER_AUTO_APPROVED`, `can_publish=false`, `can_sign_visual_release=false`, `rights_and_personality_review=UNKNOWN_NOT_REVIEWED`.
- A camada CLIP existente inspeciona fotografias de origem, não substitui o OCR e não demonstra visualmente a qualidade da arte final.
- Em falha de dependência externa, arte indisponível ou erro de OCR: registrar `FINAL_ART_OCR_UNAVAILABLE`, nunca marcar PASS nem autorizar POST. CI PR tem testes internos bloqueantes; as sondas de fontes externas e o OCR real são diagnósticos, sem autoliberação.

## Limitações e próximo gate

OCR de texto não valida tipografia como direção de arte, simetria óptica, contraste em todos os fundos, proporção contextual de pessoas, ortografia original, fidelidade da marca, legalidade do uso da imagem ou relevância semântica do imóvel. Falsos negativos do OCR podem ocorrer mesmo quando um humano consegue ler; falsos positivos também são possíveis. A inspeção visual independente, com revisão de direitos/identidade e assinatura HMAC por hashes **permanece obrigatória**. Não configurar chave de assinatura no PR nem liberar `PUBLISH_HOLD` por esse diagnóstico.

Rollback: reverter este PR na `main` por novo commit em caso de regressão. Não alterar queue, ledger, media_registry, capturas humanas aprovadas nem qualquer perfil fora do projeto.

**Aceitação:** testes automatizados de segurança verdes; uma execução real do OCR sobre JPEGs do projeto gerando relatório e previews 360px verificáveis. Se OCR não reconhecer o texto de forma suficientemente confiável, registrar problema e calibrar; **nunca liberar publicação por omissão**.

## Evidência adicional de regressão da marca

Na execução GitHub Actions #44427638170, após ampliar a marca, 100 testes passaram e o OCR real reconheceu a assinatura no mobile em seis dos sete slides. O post único falhou no OCR da marca por estar sobre uma fotografia clara. A causa foi corrigida com contraste dinâmico e teste de fundo claro/escuro; a eficácia da correção depende da nova execução de CI. Esse problema não altera a comprovação de leitura das manchetes e corpos, nem gera aprovação final de arte.
