# CAPTAPRONTO Publisher

Publicador oficial do Instagram **@metodocaptapronto**, separado do projeto Corte Fino. O objetivo do motor é transformar atenção em compreensão e compreensão em desejo pelo e-book CAPTAPRONTO.

## Operação automática

- Dois ciclos diários no horário de Brasília: **12h15** e **19h30**.
- O GitHub Actions executa primeiro o arquivo content_engine.py e depois o publisher.py.
- O motor cria no máximo um post por janela, usando um ID determinístico para impedir duplicidade.
- A Meta só recebe o post depois que o planejador editorial termina.
- O workflow grava a fila e a memória editorial no próprio repositório.

## Cérebro editorial

- content/editorial_config.json: pilares, formatos, famílias visuais, CTAs, paleta e regras de conversão.
- content_engine.py: escolhe o próximo tema, estágio de conversão, formato, CTA e arte; registra o histórico e monta a legenda arejada.
- content/editorial_state.json: memória dos últimos posts, pilares, formatos, artes e CTAs usados.
- content/queue.json: fila operacional consumida pelo publicador.
- state/published.json: registro idempotente do que já foi publicado.

A rotação trabalha com sete pilares: método, dica prática, erros/oportunidades, comportamento, posicionamento, rua e preparação. A identidade fica fixa, mas a composição, a materialidade, a luz, o ambiente, o protagonista, o formato da legenda e a chamada variam.

## Artes

O modo padrão é library: utiliza um banco de artes aprovadas, hospedadas em HTTPS no Cloudinary, sem custo de geração a cada execução. O manifesto está em content/assets.json; novas artes entram ali com uma família visual e os blueprints compatíveis.

Existe também o modo api, preparado para gerar uma peça nova por ciclo e subir a arte ao Cloudinary. Ele só é ativado quando a variável de repositório CAPTAPRONTO_CONTENT_ENGINE_MODE estiver como api e o Secret OPENAI_API_KEY existir. Essa opção pode gerar custo separado da assinatura do ChatGPT; sem a chave, o motor falha fechado e não publica.

## Proteções

- Conta esperada fixada em @metodocaptapronto.
- Se a Meta retornar outro username, o publicador bloqueia o ciclo.
- Não há publicação duplicada.
- Legendas não revelam checklist, scripts, modelos ou passo a passo interno do e-book.
- O modo manual do workflow usa dry_run=true por padrão e não publica.
- Falha de geração, arte inválida ou erro da Meta interrompe o ciclo sem marcar publicação como concluída.

## Direção editorial

Feed vertical 4:5, visual premium/minimalista/editorial, azul-petróleo e preto com branco/off-white e laranja controlado. Headlines curtas, humanas e legíveis no celular. O conteúdo deve mostrar por que um captador precisa de método, sem publicidade vazia e sem entregar o produto por inteiro na legenda.

A régua gancho → contexto → virada → CTA orienta o raciocínio, mas não é um molde obrigatório. O motor evita repetir automaticamente a mesma abertura, virada, CTA, família visual ou composição em sequência.
