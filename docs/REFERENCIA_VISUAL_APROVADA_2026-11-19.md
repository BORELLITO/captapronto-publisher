# CAPTAPRONTO — Referência de direção de arte aprovada (19/11/2026)

**Usuário:** "Aprovado demais", após apresentação da imagem refinada de "Observação não é confirmação".  
**Classificação:** `USER_APPROVED_ART_DIRECTION_REFERENCE_ONLY` — **aprovação estética da referência de conceito**, não assinatura de liberação, autorização de publicação ou confirmação de direitos da fotografia.  
**Conta exclusiva:** `@metodocaptapronto`.

## Identificação inequívoca da referência

- Assunto: **"Observação não é confirmação"**.
- Formato da referência gerada: PNG, **1122 × 1402** (aproximadamente 4:5), **2.352.641 bytes**.
- SHA-256 do PNG gerado e mostrado: `6318007a2eaae8929c92e83bb1bb8e6edde47e25606ef1bf9b6aaf460a2fb76b`.
- Origem: **renderização gerativa de refinamento no chat**; não é fotografia documental licenciada verificada nem JPEG do motor. Os pixels são preservados como referência na conversa. **O binário não foi incorporado ao repositório**, portanto o SHA por si só não representa ativo de mídia disponível no runtime.
- Referência histórica factual: prévia de CI 20/11, run `44635045833`, artifact `14581879137`, ainda `REVIEW_PENDING_NOT_APPROVED`; a nova imagem é um refinamento visual separado, não a mesma versão de bytes.

## DNA visual aprovado

1. **Fotografia como protagonista:** arquitetura urbana elegante, luz natural cinematográfica, textura realista e enquadramento arquitetônico forte; imagem quase integral com composição assimétrica e área de respiro, **sem painéis chapados**.
2. **Tipografia editorial:** título serifado em duas linhas, fonte grande e firme; parte inicial em off-white e palavra-chave final **"confirmação" em laranja controlado**.
3. **Leitura mobile:** área escura/azul-petróleo no alto à esquerda, contraste confortável; subtítulo em no máximo três linhas, corpo suficientemente grande; nenhuma palavra espremida na margem.
4. **Organização:** alinhamento óptico à esquerda, margens generosas, espaçamento vertical intencional, **filete laranja curto** separando o título do texto de apoio.
5. **Rodapé com presença discreta, porém legível:** `CAPTAPRONTO • E-book para captadores imobiliários` alinhado, sem alongar demais a linha ou ficar invisível em 360px. Preferir a **logo oficial** do motor sobre uma tipografia gerada pela IA.
6. **Cores:** azul-petróleo profundo, off-white, preto e laranja pontual; valorizar arquitetura e sombra natural sem saturação excessiva.
7. **Sem contador de slides** (proibido `06/06`), sem visual genérico de template, sem texto excessivo, sem reciclagem de foto ou background para pautas diferentes.
8. **Coerência por tema:** o estilo/nível de acabamento se repete; **a cena não**. Fotografia deve demonstrar um contexto justificável para cada publicação, evitando edifícios genéricos em todos os tópicos.

## Texto da referência aprovado esteticamente

**Título:** Observação não é confirmação  
**Apoio:** Separe o que viu, o que ouviu e o que realmente confirmou.  
**Assinatura:** CAPTAPRONTO • E-book para captadores imobiliários

## Travas de uso no motor

- Esta referência aprova **direção de arte**. NÃO escrever em `approved_batches`, NÃO alterar `queue.json` nem `state/published.json`, NÃO autorizar HMAC, staging ou Meta POST a partir dela.
- Continua obrigatório `PUBLISH_HOLD`, `auto_publication.enabled=false`, `human_approved_only` e vínculo exato do lote final com os bytes finais da arte e da legenda.
- **Não usar a arquitetura sintetizada como fotografia real documental verificável**. Na produção, usar imagem contextual obtida de fonte identificável, com licenciamento/autor, hash e revisão de direitos quando aplicáveis. Um cenário gerado pode existir como **ilustração assumidamente sintética** apenas se houver mudança de política aprovada explicitamente.
- Manter o lote humano de 18/11 como âncora histórica de publicação. A nova referência é **adicional e mais recente**, sem apagar aprovações ou rejeições anteriores.
- O próximo passo para aplicar este DNA ao motor é **comparar os renders de 360px e 2160×2700**, introduzir ajustes isolados em renderer com testes e obter inspeção real da nova composição. Não presumir que documentar a referência altera automaticamente a arte gerada.
