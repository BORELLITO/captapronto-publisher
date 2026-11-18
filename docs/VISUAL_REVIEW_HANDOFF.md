# CAPTAPRONTO — Handoff visual independente (sem publicação)

O novo `scripts/visual_review_dossier.py` prepara evidência de um lote automático real, sem afirmar que o aprovou.

## Procedimento

1. O gerador cria um lote datado e os JPEGs originais em `content/approved_media/YYYY-MM-DD/`. Em produção, `PUBLISH_HOLD` permanece ativo.
2. Executar `python scripts/visual_review_dossier.py --date YYYY-MM-DD` em checkout confiável com os arquivos originais.
3. A ferramenta reutiliza o validador de integridade do publicador e grava em `reports/visual_review_request/` um contact sheet em 360px e `review_request.json` com SHA-256 por slide, hash agregado e hash da legenda. Nenhum arquivo de `content/` ou `state/` é alterado.
4. O responsável independente **precisa inspecionar os JPEGs em resolução total**, ler o texto e conferir licenças, direitos de imagem, marcas, pertinência semântica, espaçamento e aparência natural. O contact sheet **não substitui** essa inspeção.
5. Apenas um revisor externo real e autorizado pode produzir `content/visual_reviews/YYYY-MM-DD.json` com evidências e assinatura HMAC válida. **Não existe integração de revisor externo nem chave HMAC configurada** neste checkpoint. Não criar assinaturas de teste em produção.
6. O publicador valida novamente os hashes, o PIN Meta e a assinatura, além de exigir `auto_publication.enabled=true` e `release_state=VERIFIED`. Esses flags **não devem ser alterados** até existir prova de revisão real.

## Reprovações e critérios de aceite

As cenas anteriores com Via Láctea, Institut de France e orquídea não têm pertinência comprovada e continuam reprovadas. Licença aberta, título do arquivo, JPEG correto, `design_qa=true` e testes verdes não comprovam qualidade visual nem direitos de terceiros. Falta de imagem adequada implica **não gerar/publicar**.

**Status:** ferramenta de preparo de evidências implementada; revisor visual independente e acervo fotográfico coerente ainda **BLOQUEADOS**. Sem publicação nem promessa de autonomia concluída.
