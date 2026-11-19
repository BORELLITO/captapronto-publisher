# CAPTAPRONTO — o assunto deve determinar o tipo de fotografia (19/11/2026)

## Evidência da regressão real
O Style Lock V1, embora tenha vetado casas rurais, gerou em `run 44606638682` uma arte de 20/11 com **Wemindji, residential street 2.jpg**, de autoria Ptaff no Wikimedia Commons, para a pauta `caderno-desorganizado` e headline **"Anotar não basta"**. O JPEG 2160×2700 original tem SHA-256 `3d557410520a430571e2bb160ed49d7ac15545c5b3a159b6ccece80790307fce`. O pacote de prévia era válido e não aprovado, mas a cena era genérica e sem contexto de organização de dados.

**Falha de raiz:** o filtro `eligible_sources` estava verificando somente se a imagem parecia vinculada a *alguma* atividade imobiliária. Uma rua residencial pode servir a uma postagem sobre observação de bairro, mas não a uma dica de registrar informações.

## Correção incremental no motor canônico
- Quarentena por **ID, URL e hash real** da imagem do run `44606638682` em `content/creative_style_lock_v1.json`, como `ASSISTANT_VISUAL_DIAGNOSTIC_ONLY` (não é rejeição ou aprovação humana).
- `TOPIC_SCENE_REQUIREMENTS` no mesmo `creative_style_lock.py`: temas de organização/documentação exigem sala de trabalho/mesa/reunião profissional; silêncio pede conversa/contato profissional; preço exige contexto de avaliação imobiliária, fachadas ou escritório; parceria exige interação profissional.
- Outras pautas continuam sob gate geral + memória antirrepetição; **não alegar validação semântica universal** ou detecção completa baseada apenas em texto da fonte.
- Cenário lexical insuficiente ou fontes licenciadas escassas => `STYLE_SOURCE_VETO_NO_PREVIEW`. Nunca rebaixar a qualidade por quota diária e nunca promover rascunho automaticamente.
- Acrescenta 3 testes: reprodução do URL negativo exato, incompatibilidade notas/rua e correspondência entre preço/reunião.

## Condições de publicação
`auto_publication.enabled=false`, `PUBLISH_HOLD`, `human_approved_only` e conta exclusiva `@metodocaptapronto` permanecem. Somente revisão independente real de cada peça final, checagem de direitos e confirmação de fatos podem avançar para release. A integridade de CI e as próprias regras de cena não constituem aprovação humana.

## Critério de saída
GitHub Actions PR verde, job `publish` ignorado, diff restrito e zero regressões nos sete testes anteriores de persistência. Não iniciar novo processo de publicação só para testar um filtro de metadados.
