# CAPTAPRONTO Publisher

Publicador oficial do Instagram **@metodocaptapronto**, separado do projeto Corte Fino.

## Operação

- Publicação de imagens pela Instagram Graph API oficial.
- Fila explícita em content/queue.json.
- Controle contra duplicidade e registro em state/published.json.
- Duas janelas diárias de execução: **12h15** e **19h30** no horário de Brasília.
- O campo publish_at da fila define qual janela será usada; o workflow não publica posts fora do horário previsto.
- Modo manual de validação sem publicar disponível pelo GitHub Actions.
- A imagem precisa estar em HTTPS e publicamente acessível pela Meta.
- O token fica somente nos Secrets do GitHub.

## Direção editorial

A identidade do CAPTAPRONTO é fixa; a fórmula do post não é.

### O que permanece

- Estética premium, editorial, prática e imobiliária.
- Feed 4:5.
- Headline curta, forte e legível no celular.
- Azul-petróleo/preto, branco e laranja como microacento.
- Curiosidade e necessidade sem revelar o conteúdo do e-book.
- CTA com respiro e hashtags enxutas.

### O que deve variar

Alternar formatos para evitar posts com aparência de série engessada:

1. Frase de impacto: uma tese visual forte, com legenda curta.
2. Cena real: uma situação cotidiana do captador e sua consequência.
3. Contraste: improviso versus método, sem transformar o post em tutorial.
4. Pergunta/provocação: uma tensão que convida à reflexão.
5. Produto/editorial: e-book ou elemento visual como protagonista, sem spoiler.

A sequência gancho → contexto → virada → CTA é uma régua de qualidade, não um molde obrigatório. Cada post pode usar ritmo, quantidade de blocos, CTA e composição diferentes, desde que mantenha clareza, respiro e função para cada elemento.

Nunca repetir automaticamente a mesma abertura, a mesma frase de virada, o mesmo CTA ou a mesma composição visual em posts consecutivos.
