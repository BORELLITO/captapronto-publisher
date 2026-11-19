# CAPTAPRONTO — revisão estética cega V1 (19/11/2026)

**Escopo exclusivo:** `captapronto-one-engine-v1` / `@metodocaptapronto`. **Não é um sistema paralelo, não publica e não assina aprovações.**

## Problema e evidência
O corpus `content/final_art_evidence_v1.json` documenta **cinco publicações lógicas de referência**, mas somente **um carrossel aprovado pelo usuário**, duas simulações reprovadas em auditoria interna e duas simulações sem rótulo humano. Seus **20 JPEGs reais** existem (6 do lote aprovado e 14 de dois artefatos GitHub Actions). Um post com seis slides equivale a um único voto, não seis votos independentes. Duas simulações com o mesmo `post_id` original pertencem a execuções distintas e nunca devem ser agregadas como um único caso.

## Instrumento implementado
- `scripts/blind_visual_review.py` utiliza o registro canônico, valida os seis JPEGs aprovados via Git blob e ledger, valida cada ZIP externo pelo `scripts/final_art_evidence.verify_archive` quando fornecido e cria cinco IDs opacos diferentes, ordenados sem classificação visível.
- O arquivo `reports/blind_visual_review_v1/blind_review_packet.json` informa somente `case_id`, formato, 1 ou 6 slides, SHA-256 exato da arte final, miniaturas de 360x450 quando os pixels foram fornecidos e checklist de revisão. **Não revela qual item foi previamente aprovado, internamente reprovado ou não rotulado**.
- `unsigned_review_template.json`: 5 decisões `null`, verificações `null`, direitos `null`, campos de identidade da revisão em branco, assinatura nula; jamais concede status de publicação.
- O workflow canônico executa somente o modo metadata+seis JPEGs aprovados, pois os dois ZIPs externos são backups privados e não existem no checkout. O pacote marca `PREVIEW_DATA_INCOMPLETE_DO_NOT_SCORE` e **6/20 previews verificados**, sem fingir 20/20.
- Uma execução offline com os ZIPs reais cria **20/20 thumbnails**; a validade das miniaturas depende dos SHA-256, e os originais 2160x2700 devem ser consultados para a inspeção definitiva.

## Como executar sem publicar
```bash
python scripts/blind_visual_review.py
# Em ambiente isolado, com os dois ZIPs originalmente verificados:
python scripts/blind_visual_review.py \
  --historical-artifact /caminho/artifact_44423560182.zip \
  --recent-artifact /caminho/artifact_44506199051.zip
```

Nunca incluir URLs remotas, tokens ou dados pessoais nos templates. O checklist pede: hierarquia, leitura 360px, corte/colisão, marca, afinidade foto-pauta, plausibilidade textual, originalidade e aparência premium. **Direitos e veracidade precisam de comprovantes externos, não de juízo visual automático.**

## Restrições incontornáveis
O avaliador deve ser pessoa ou serviço de revisão **realmente independente**; quem gerou os posts ou quem montou este pacote não pode se apresentar como revisor independente. O resultado cego exige adjudicação e trilha de identidade do revisor antes de qualquer métrica ou mudança de estado. Não estimar falso positivo/negativo com apenas um positivo humano e sem negativos humanos equivalentes.

- `auto_publication.enabled=false`, `PUBLISH_HOLD`, `human_approved_only` continuam obrigatórios.
- Nenhuma execução deste código pode chamar Meta, Cloudinary ou emitir `release_signature_sha256`.
- **Rollback:** revert do PR, nunca excluir post remoto, reescrever `state/published.json` ou tocar na fila.

## Critério de aceite técnico
`motor_guard.py`, `python -m unittest discover -s tests -v`, `scripts/blind_visual_review.py` e CI íntegros; job publish ignorado no PR; lista de cinco IDs únicos com 20 referências SHA e zero decisões pré-preenchidas. O instrumento é **pronto para revisão diagnóstica**, não pronto para autopublicação.

## Checkpoint executado em 19/11/2026 — pacote completo e backup privado
- PR #30 incorporado como `main@cd3ec50bc15200eb81a8f9b4057ebd1280100e3f`.
- GitHub Actions PR `44514986794`: **149/149 testes** aprovados, job de publicação ignorado, pacote canônico em modo metadata-only com 5 casos e 6 miniaturas de arte humana. Nenhuma aprovação visual fabricada.
- Os **20 JPEGs reais** foram reunidos fora do CI em um pacote cego de 5 casos: 6 JPGs previamente aprovados pelo usuário vindos do Drive e verificados contra os seis Git blobs; mais 14 JPGs finais de simulações vindos dos dois ZIPs, todos conferidos por SHA-256 e formato 2160×2700.
- O pacote entregue contém 20 miniaturas reais 360×450, 5 cartões de navegação, `blind_review_packet.json` e `unsigned_review_template.json` com **5 vereditos null** e assinatura null; nenhum rótulo canônico de aprovação/reprovação foi incluído na versão para avaliador.
- Arquivo `CAPTAPRONTO_QA_REVISAO_CEGA_SEM_APROVACAO_5_CASOS_20_JPEGS_20261119.zip` enviado para a pasta privada CAPTAPRONTO Publisher no Google Drive: **ID `13ip1rNDHyPURAIPJRMegWUgq3wzVah9s`**, tamanho `2.189.951` bytes, `shared=false` no retorno de metadados.
- **Backup validado por re-download**: SHA-256 `ba9d806e75666a179e75ea94e53ab32f59176ca1884ed15c56d3e1f97fb0c24e` idêntico à origem, conteúdo ZIP byte a byte idêntico e `zipfile.testzip()` sem erro (29 membros).
- Uma revisão humana/independente externa das cinco candidatas **NÃO** foi realizada; as decisões de estética, fatos e direitos continuam em branco. O dataset ainda não suporta taxas de erro nem desbloqueio automático.
- Estado revalidado após merge: `@metodocaptapronto`, `auto_publication.enabled=false`, `PUBLISH_HOLD`, `human_approved_only`; fila sem itens ativos e ledger com 47 registros; nenhum registro novo de 19/11.
