# CAPTAPRONTO — Pesquisa de cenas fotográficas e prevenção de fontes irrelevantes

**Data da pesquisa:** 19/11/2026 • **Conta:** `@metodocaptapronto` • **Estado:** `REVIEW_RESEARCH_ONLY_NO_RELEASE`.

## Diagnóstico comprovado

No CI de PR #55, `python scripts/curated_photo_library.py --check` retornou 3 fontes SHA-pinadas para prévias privadas, 6 dos 24 tópicos com ao menos uma fonte potencial e **nenhum tópico com as 6 cenas distintas** necessárias ao carrossel. A lista contempla os metadados, não aprovação estética ou direitos. Não existe autorização para completar quantidade com foto genérica.

## Nova pesquisa documental de fontes — apenas hipóteses, sem pin

| ID / fonte oficial | Observação visual e editorial | Decisão |
|---|---|---|
| [8276710f1f](https://wordpress.org/photos/photo/8276710f1f/) — Sam Alderson, rua residencial arborizada britânica | Rua sombreada com árvores dominando o enquadramento; não mostra ação concreta de captação e tem contexto regional que não pode ser apresentado como exemplo local | Não incluir no catálogo aprovado; pesquisa diagnóstica |
| [80868c2f01](https://wordpress.org/photos/photo/80868c2f01/) — Manjil Aryal, rua residencial ao entardecer | Fachada rosa, moto e estrada ao entardecer; contexto geográfico não identificado para o público, composição pouco focada no assunto da captação | Não pinada |
| [2206a200df](https://wordpress.org/photos/photo/2206a200df/) — Rashed Hossain, sala corporativa | Cadeiras amarelas e parede azul muito chamativas; sala de conferência coletiva, não conversa de captação 1:1; imagem horizontal recorta-se mal para arte 4:5 | Não pinada |
| [4166a1eae0](https://wordpress.org/photos/photo/4166a1eae0/) — Rashed Hossain, escritório vazio | Escritório amplo com monitores, muito semelhante em tema e ambiente à foto já catalogada `wp-2226a1fcdb`; **proximidade perceptual não medida**, portanto não afirmar duplicata | Não pinada; baixa variedade temática |
| [956725924d](https://wordpress.org/photos/photo/956725924d/) — Louie Sonugan, entrada de edifício circular | Na imagem observa-se sinalização de um evento artístico; edifício institucional/comercial, não documentação de oferta residencial; risco de contexto falso | Não pinada |

**Fontes e direitos:** as páginas oficiais declaram CC0 e identificam fotógrafos, mas a própria [política de licença](https://wordpress.org/photos/license/) recomenda verificar origem e direitos aplicáveis. Nenhuma foto acima foi transferida ao motor, nem possui SHA-pin de conteúdo aprovado neste processo. As classificações são **diagnósticos do assistente, não rejeições estéticas feitas pelo usuário**.

## Prioridade dos 18 tópicos ainda sem cena rastreada

| Família | Tópicos sem cobertura | Evidência visual desejada sem alegações enganosas |
|---|---|---|
| Campo e acesso | `primeira-observacao`, `portao-fechado`, `rota-ineficiente`, `sinal-sem-prova`, `placa-desatualizada`, `horario-abordagem` | Fachada urbana contextual, portão real fechado, via residencial com dados privados ausentes, relógio/agenda com contexto; não supor que imóvel está à venda só pela foto |
| Conversas e cuidado com pessoas | `pergunta-invasiva`, `silencio-proprietario`, `risco-exposicao`, `recusa-clara`, `parceria-corretor`, `foto-sem-consentimento`, `lead-nao-qualificado`, `expectativa-irreal`, `reabordagem`, `retorno-sem-contexto` | Sala pequena neutra, telefone/caderno sem dados pessoais, câmera junto de imóvel; pessoas identificáveis somente com consentimento/uso autorizado; não representar como conversa real |
| Dados e processo | `dados-sem-verificar`, `checklist-extenso` | Documentação **genérica sem informações reais**, ficha em mesa e contexto real de trabalho; jamais fabricar documentos com dados legíveis |

## Aceitação obrigatória para cada nova imagem

1. Fonte oficial individual, autoria e licença factual conferidas e salvas; não confundir indicação CC0 com cadeia de direitos independente.
2. Baixar JPEG real com URL imutável, dimensões, SHA-256 e dHash verificados. Sem fallback se a origem ou os bytes mudarem.
3. A foto precisa combinar **com o tópico exato**. A aprovação de metadados é somente pré-filtro; revisão visual em 360px e 2160×2700 continua.
4. Vetar exposições de endereço, placas de veículos, contatos, marcas, pessoas ou alegação contextual não comprovada. Considerar direitos patrimoniais, personalidade e privacidade.
5. Nenhuma reutilização entre dias ou slides. Carrossel exige seis fotografias distintas e apropriadas, não seis fotos vagamente ligadas a imóveis.
6. **Não alterar** `queue.json`, `state/published.json`, `approved_batches`, HMAC ou configuração de publicação enquanto houver `PUBLISH_HOLD`.

**Próximo trabalho recomendado:** pesquisar primeiro portões/entradas residenciais e cenas de notas/documentos sem dados, priorizando origens rastreáveis. Manter teto de 3 fontes pinadas até haver nova prova de bytes + QA estética.
