# CAPTAPRONTO — Biblioteca fotográfica curada, fase 1 (19/11/2026)

**Conta:** `@metodocaptapronto` · **Motor:** `captapronto-one-engine-v1`.

## Objetivo da intervenção
Substituir a dependência exclusiva de buscas aleatórias por uma **biblioteca pequena e verificável de cenas**, começando com fotografias reais cujas páginas foram pesquisadas no WordPress Photo Directory. Cada foto é vinculada a assuntos plausíveis, ambiente distinto e autoria. O catálogo é **uma lista de fontes candidatas, não uma biblioteca de artes liberadas**.

## Seleção editorial pesquisada (fonte declarada CC0)
- `wp-2226a1fcdb` — escritório com estações de trabalho e luz de janela, Rashed Hossain, https://wordpress.org/photos/photo/2226a1fcdb/
- `wp-54687c82e4` — mesa longa de madeira e monitores em escritório, Manjil Aryal, https://wordpress.org/photos/photo/54687c82e4/
- `wp-11168f480a` — sala de reunião envidraçada com cadeiras vermelhas, Nazmun Sakib, https://wordpress.org/photos/photo/11168f480a/
- `wp-75966e418e` — edifício moderno com sacadas de ripas de madeira, Sam Alderson, https://wordpress.org/photos/photo/75966e418e/
- `wp-1986a8c7c3` — fachada de condomínio com sacadas envidraçadas, Iker Santos Insua, https://wordpress.org/photos/photo/1986a8c7c3/

A página oficial WordPress afirma CC0, mas **orienta verificar direitos e leis aplicáveis**. Não afirmar licença independente, ausência de direitos de personalidade, autorização de marca, ou propriedade real localizada no Brasil a partir de um site/arquivo. Nenhuma foto é vinculada a endereço ou imóvel verdadeiro.

## Implementação
- `content/curated_photo_shortlist_v1.json`: cinco itens, títulos e fotógrafos da fonte original, URLs exatas para versões JPEG, dimensões anunciadas, nove tópicos e `scene_variation` diferentes. Status inicial `SOURCE_SHORTLIST_NOT_APPROVED`, hash de download `null`.
- `scripts/curated_photo_library.py`: valida identidade/URLs HTTPS e domínio `pd.w.org`, páginas canônicas por ID, licença declarada CC0, unicidade, tópicos, dimensões, ausência de approval. Auditoria baixa cada JPEG com limites e checagem de formato/dimensões/host final, calcula SHA-256 real e dHash, sinaliza duplicatas, grava miniaturas e contato visual e `audit.json`.
- `select_pinned` só devolve fotos **depois** de preencher SHA-256 exato e status `PINNED_SOURCE_FOR_REVIEW_ONLY` e somente se passarem pelo mesmo `eligible_sources` antirrepetição/quarentena do motor canônico.
- `download_pinned` confere SHA dos bytes baixados antes de devolver imagem. Divergência bloqueia uso; nunca substitui arquivo diferente automaticamente.
- `preview_manual` no fluxo único, **sem credenciais Meta**, só faz a auditoria de fotos quando acionado com marcador `chore(creative): kickoff review candidate [no-post]`. Artifacts privados por 30 dias. PR só checa a estrutura offline.
- Os cinco itens só passam de **pesquisa** para **candidatos utilizáveis em prévias** após análise de bytes *e* imagem da auditoria. Nenhuma alteração em `publisher.py`, filas, ledger, aprovados, agendamento diário, tokens ou Meta.

## Critérios de QA
1. Catálogo fail-closed: outra conta, outro domínio, outras licenças, tópicos inválidos, IDs repetidos e status forjado bloqueados.
2. Auditoria com JPEG simulado de verdade confirma hash, formato e miniatura; redirecionamento suspeito negado.
3. Pin de SHA passa em bytes idênticos e falha quando o conteúdo muda.
4. Testes nunca comunicam aprovação estética nem execução remota.
5. O **único conjunto historicamente aprovado** continua sendo o carrossel de 18/11, sem inferir seis aprovações independentes.

## Próxima fase (não liberar por antecipação)
- Rodar auditoria de bytes real em GitHub Actions sem publicar e examinar as miniaturas.
- Marcar apenas fontes comprovadas como `PINNED_SOURCE_FOR_REVIEW_ONLY` com SHA exato; ligar prioridade da biblioteca no gerador **sem pular memória, licença, compatibilidade temática ou revisão visual final**.
- Expandir o acervo gradualmente para carrosséis de seis cenas diferentes. Se menos de seis fotos coerentes, **não gerar carrossel**.
- Meta/postagens só após verificação independente e release válido. `PUBLISH_HOLD` preservado.

## Evidência real e promoção restrita de duas fontes (19/11)

- GitHub Actions push **`44613051753`** gerou artifact privado `14571564419`, com `library_scout/audit.json`, contato e thumbnails. O ZIP foi baixado e conferido por CRC: 11 entradas sem erros.
- Os **cinco** downloads foram JPEG reais, com dimensões de acordo com a página. A auditoria calculou SHA-256 e dHash individuais, sem duplicatas próximas.
- Inspeção visual do contato: o escritório com mesa de madeira foi retido como candidato a pautas de método/anotações; o edifício com sacadas de madeira como candidato a pautas de arquitetura/imóvel. Escritório amplo genérico, sala futurista de reunião e fachada bege mais comum **não foram promovidos**; continuam em catálogo com pin nulo. Essa triagem é diagnóstico de fonte do assistente, **não revisão estética independente nem aprovação da arte final**.
- Dois pins exatos por byte: `wp-54687c82e4` SHA-256 `6a8a91941a66a3526639db72a668fd5033c83e453c623bff8ef82e2b8907a416`, `wp-75966e418e` SHA-256 `091ce545a5f9a710b497e54d7051903f280123a30426ae1f11998d1646e95baf`.
- `scripts/daily_creative_preview.py` agora tenta primeiro **fonte curada por tópico** e confere SHA no download. Se houver uma fonte elegível para IMAGE, usa ela sem pesquisa genérica; se faltar fonte curada para seis slides, **bloqueia** em vez de misturar com cinco cenas aleatórias. Se houver inconsistência, falha fechada sem fallback.
- Para assuntos ainda não cobertos por fontes pinadas, a descoberta externa original pode continuar gerando **apenas prévias não aprovadas**, sob Style Lock, memória, direitos pendentes e bloqueio de publicação. Nunca confundir essa descoberta com biblioteca curada.
- Toda prévia registra `source_selection`, e o resultado conserva `can_publish=false`, `can_stage=false`, `can_sign_visual_release=false` e critérios externos pendentes.

**Validação exigida:** CI de PR, testes de seleção/corrompimento/quantidade/carimbo de conta, run `push` real. A eventual arte renderizada com imagens pinadas **não é automaticamente aprovada** e precisa de inspeção própria.

## Falha real e ajuste de planejamento

- Run GitHub Actions 44614797579: auditou 5/5 JPEGs, encontrou 2 pins, mas terminou em STYLE_SOURCE_VETO_NO_PREVIEW porque a pauta foi escolhida antes de examinar as fotos disponíveis. O publicador ficou ignorado.
- Para IMAGE com fontes pinadas, procurar primeiro tema inédito com fotografia comprovada, relevante e ainda não utilizada. Não alterar a sequência publicada.
- Se não houver nenhum tema com fonte ainda não usada, devolver CURATED_LIBRARY_NO_FRESH_MATCHING_TOPIC_NO_PREVIEW. Nunca repetir a foto ou recorrer silenciosamente a arquivo genérico.
- CAROUSEL continua exigindo 6 cenas distintas; não forçar alternância com fontes insuficientes.
- Testes adicionais cobrem troca de tema e esgotamento da biblioteca, sem nenhuma aprovação estética automática.
