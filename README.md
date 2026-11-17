# CAPTAPRONTO Publisher

Publicador oficial do Instagram **@metodocaptapronto**, separado do projeto imobiliário **@victorborelli.imoveis**. O motor transforma atenção em compreensão e compreensão em desejo pelo e-book CAPTAPRONTO.

## Operação vigente

- Exatamente **1 publicação por dia**, no horário vigente de Brasília: **19:00**.
- O GitHub Actions executa primeiro `content_engine.py` e depois `publisher.py`.
- A publicação alterna obrigatoriamente entre **IMAGE** e **CAROUSEL**.
- A Meta só recebe o conteúdo depois que a arte, a legenda e as travas editoriais passam pela validação.
- O workflow grava fila, memória editorial, registro idempotente e arquivos de arquivamento.

## Fluxo de cada publicação

1. O motor escolhe um tema ligado ao e-book, com abordagem prática, curiosidade, posicionamento ou divulgação contextual.
2. Gera uma arte inédita ou um carrossel inédito, preservando a identidade visual.
3. Revisa composição, simetria óptica, grid, proporção 4:5, área segura, legibilidade e acabamento.
4. Monta e revisa uma legenda individual, arejada, complementar à arte, com hashtags coerentes e emojis controlados.
5. Publica somente no perfil protegido **@metodocaptapronto** e registra o pacote do post.

## Cérebro editorial

- `content/editorial_config.json`: pilares, formatos, famílias visuais, CTAs, paleta, horários e regras de conversão.
- `content_engine.py`: escolhe tema, formato, CTA e arte; gera o conteúdo; aplica validações e registra a memória.
- `content/editorial_state.json`: memória editorial e fingerprints usados para impedir repetição.
- `content/queue.json`: fila operacional do próximo ciclo.
- `state/published.json`: registro idempotente de publicações já processadas.
- `content/cycle_reset.json`: marco de sincronização entre o Instagram e o publisher.

A rotação usa sete pilares: método, dica prática, erros/oportunidades, comportamento, posicionamento, rua e preparação. A identidade visual permanece consistente, enquanto composição, materialidade, ambiente, protagonista, abertura, CTA e formato variam.

## Artes e originalidade

O modo oficial é `deterministic_generated_cover`: master em **2160x2700 px**, proporção **4:5**, visual premium/editorial, azul-petróleo e preto com branco/off-white e laranja controlado. Cada peça recebe fingerprint visual e é bloqueada quando repete composição ou não atende às travas de 4K, grid, simetria óptica, proporção, área segura e overflow.

Carrosséis preservam a identidade do perfil, mas recebem sequência visual própria. O motor usa a biblioteca aprovada como matéria-prima e gera novas variações determinísticas quando uma peça não estiver disponível; não reutiliza a fila removida do Instagram.

## Legendas

Cada publicação tem legenda individual e complementar à arte, com 3–5 blocos, espaçamento correto, até 6 hashtags, hashtags-base de captação e CAPTAPRONTO, no máximo 2 emojis intencionais e fingerprint exclusivo. O motor bloqueia duplicidade, excesso de hashtags, espaçamento quebrado, CTA ausente e termos editoriais proibidos.

## Proteções e arquivamento

- Conta esperada fixada em **@metodocaptapronto**.
- Qualquer outro username retornado pela Meta bloqueia o ciclo.
- O projeto imobiliário **@victorborelli.imoveis** nunca faz parte deste fluxo.
- O reset de 17/11/2026 preserva 4 posts no Instagram e descarta a fila antiga de 46 posts removidos, sem apagar o histórico técnico do repositório.
- O destino operacional de arquivamento é o Google Drive: **CAPTAPRONTO / POSTS PUBLICADOS**.
- Falha de geração, arte inválida, legenda inválida ou erro da Meta interrompe o ciclo sem marcar publicação como concluída.

## Manutenção

Toda alteração relevante deve atualizar a fonte canônica, manter compatibilidade com a alternância IMAGE/CAROUSEL, registrar a decisão no Git e passar por sintaxe, regressão, validação visual/editorial e auditoria anti-repetição antes de entrar em produção.
