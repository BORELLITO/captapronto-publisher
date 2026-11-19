# CAPTAPRONTO — Auditoria das fotografias no JPEG final V1

**Motor e conta exclusivos:** `captapronto-one-engine-v1` / `@metodocaptapronto`. **Política em produção: PUBLISH_HOLD**. Este código não tem permissão para publicar, assinar aprovação ou alterar estado remoto.

## Problema comprovado

O seletor de fotografias Openverse/Commons e o diagnóstico CLIP sobre a **fonte original** não demonstraram pertinência editorial confiável: imagens de galáxias, edificações históricas, portas comerciais, cadeados e estações de programação passaram em diferentes execuções. O OCR independente testou **texto nos JPEGs finais e na prévia 360px**, mas não verifica se a fotografia inserida é a correta. O MASTER V2 proíbe transformar checks de dimensões/JSON em aprovação da estética real.

## Correção implementada — sem nova API paga

`scripts/final_render_semantics.py` reabre os sete JPEGs reais `2160×2700` do smoke, verifica **SHA-256 de cada arquivo** e exige vínculo com os quatro JPEGs de fontes preservadas. Reproduz de modo determinístico a posição dos recortes conforme `post_id:layout_id` e a função aprovada do renderizador, sem confiar apenas em `geometry_passed`.

No render atual existem **4 cenas fotográficas de 7 slides**: IMAGE/single (1), CAROUSEL/cover (1), CAROUSEL/context (1), CAROUSEL/tension (1). Slides interpretation/turn/cta são apenas tipográficos, sem fotografia repetida. A ferramenta recorta os pixels realmente gravados em cada JPEG e a mesma área em uma versão **360×450**, sem refazer os arquivos publicados.

Com o par CLIP ONNX CPU já usado em `visual_pixel_probe.py`, compara embeddings da fotografia original, do recorte no JPEG final e do recorte mobile; compara também a cena visual observada com descrições de objetos coerentes ou de risco. Alerta para possíveis incompatibilidades e regiões fotográficas artificialmente planas.

Cada evidência registra SHA da imagem de origem, SHA do JPEG final, SHA dos dois recortes, coordenadas do retângulo, diferença visual e scores, com reprodução possível. Toda suspeita vira `FLAGGED_FOR_REVIEW`; ausência de alerta permanece `REVIEW_REQUIRED`. **Nunca há `APPROVED`**.

A execução é no job read-only `verify_pr` do GitHub Actions, sem segredos Cloudinary, Instagram nem chave HMAC. Os pesos ONNX são reutilizados do cache já disponível; sem GPU e sem custo de chamada a API. Os minutos do runner privado permanecem sujeitos à cota do GitHub Actions da conta.

## Limitações e riscos P0

- CLIP não é revisor humano: fonte original e foto recortada podem compartilhar erro semântico. Um score alto não comprova relevância com a frase do slide, marca, estética premium, veracidade ou direitos.
- Esta versão inspeciona as quatro **regiões com foto**; o OCR anterior inspeciona as sete artes finais. Não inspeciona integralmente cores, alinhamento óptico, logo gráfico e todos os detalhes dos slides tipográficos.
- O controle sobre metadados de licença/CC0 não prova liberação de imagem de pessoas, prédios, marcas ou registros privados.
- Este módulo **não** gera `content/visual_reviews/YYYY-MM-DD.json`, não obtém nem manipula `CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY` e não modifica `PUBLISH_HOLD`. Se faltar arquivo, fonte, checksum, modelo ou cache, o resultado deve ser `UNKNOWN`, nunca PASS.

## Testes e evidências exigidas

- Fixtures com JPEGs de 2160×2700 reais (não apenas JSON), quatro fontes e seis slides com as posições corretas.
- Falhas bloqueantes de unit test para troca de bytes após render, associação incorreta foto/slide, arquivo fora do diretório, fonte alterada, região sem detalhe, repetição de JPEG e mudanças de layout.
- Smoke real IMAGE + CAROUSEL no GitHub: report `reports/auto_live_smoke/final_semantic_probe.json`, fotos recortadas para inspeção e status `DIAGNOSTIC_ONLY_NEVER_APPROVED`. Incluir no resumo do PR os números de teste e URL do run real.
- Alternância, ledger e última publicação de 18/11 não devem avançar nos testes; sem Meta POST/DELETE nem uso de outra conta.

## Condição de retomada

Manter `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD` e `production_approval_gate=human_approved_only`. A próxima exigência continua sendo avaliação multimodal final efetivamente confiável, com comparação em conjunto rotulado de imagens aprovadas/reprovadas, revisão dos direitos e um assinador de release externo segregado do gerador. O relatório técnico deste módulo, por mais favorável, não constitui evidência suficiente para assinar aprovação.
