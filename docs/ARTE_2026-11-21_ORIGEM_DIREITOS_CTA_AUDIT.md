# CAPTAPRONTO — diligência de origem, direitos e CTA da arte 21/11 (20/11/2026)

**Conta exclusiva:** `@metodocaptapronto` • **Candidato:** `captapronto-2026-11-21-001` • **Formato:** IMAGE • **Estado:** `REVIEW_PENDING_NOT_APPROVED` • **`PUBLISH_HOLD` intacto**.

## Evidência primária conferida

| Prova | Fonte / constatação | Classificação |
| --- | --- | --- |
| Página individual de fotografia | [WordPress 2664712340](https://wordpress.org/photos/photo/2664712340/), autor publicado **soycelycruz**, texto alternativo *Copper pen lying on a notebook in focus, the rest blurry*, data **01/06/2023**, original **2160×2700** | **CONFERIDO na fonte oficial em 20/11** |
| Declaração da licença individual | A mesma página identifica a foto como **CC0** e permite utilização por qualquer finalidade, inclusive comercial | **CC0 declarado pela fonte**, não autoria independente certificada |
| Política do provedor | [WordPress Photo Directory License](https://wordpress.org/photos/license/) declara que colaboradores devem ter os direitos e que fotos são moderadas; ressalva expressamente que a verificação pode falhar e recomenda comprovar que o trabalho é realmente CC0 | **Fonte primária conferida; risco residual documentado** |
| Direitos fora do copyright | [Creative Commons CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) autoriza uso comercial, mas **não elimina marcas, privacidade ou direitos de imagem de terceiros**; ausência de garantias | **Restrição legal confirmada** |
| Bytes originais | Fonte `https://pd.w.org/2023/05/2664712340852336.00132118.jpg`, SHA-256 `a4be8281687aaac1b0e3d65d1ddb75e5875c43059cf1ac88121706bb80ed056a`, previamente auditado por GitHub Actions `44711707816` | **Byte-audit anterior revalidado por manifesto**, sem download adicional nesta diligência |
| Arte V2 exata | JPEG master 2160×2700: `145cab760d10f80e264d23c3abe7e22a1e2396b560d5d1d2ef8e7a747c075086`; mobile 360×450: `7fb713de229b0952a2fad0a22a299c0b6ee77e5028e82165caa9d13a736ac247` | **Rechecados contra ZIP oficial da execução #44721917632** |
| Legenda exata | SHA-256 `e54019c5830c07cae24d1977845e33a00b8ebd60caea9e69108a04ab7729d39b` | **Verificado contra `candidate.json`** |

## Inspeção visual da peça e do contexto

O JPEG mostra **caneta metálica sobre caderno de papel**, sem pessoa identificável, rosto, placas de endereço/veículo ou marcas obviamente legíveis **na inspeção visual do assistente**. A fotografia ilustra anotações e método, não um imóvel real anunciado. Não há indício evidente de dado pessoal exposto. **Isso é triagem observacional, não atestado jurídico ou liberação independente dos direitos da fotografia ou dos objetos representados.** 

Hierarquia e rodapé V2 estão tecnicamente verificáveis em 360×450. A decisão estética final pertence a um revisor humano e aos hashes acima; nenhuma alteração após a decisão pode reaproveitar o mesmo aceite.

## Auditoria factual da legenda

- **Compatível com o conteúdo:** “Memória não é método”; “Uma nota objetiva permite retomar o contato com contexto”; preservar finalidade e privacidade dos registros. Orientações gerais, não números ou promessas de resultado.
- **Crédito verificável:** fotógrafo `soycelycruz`, WordPress, CC0 e URL individual presentes; o crédito é voluntário na CC0, mas melhora rastreabilidade.
- **P1 NÃO RESOLVIDO:** o CTA **“Conheça o CAPTAPRONTO. Link na bio ✅”** é usado em cinco variantes da configuração sem registro canônico de URL de destino. Isso **não comprova** que o link público do perfil exista hoje, direcione a página do e-book ou esteja acessível. Não declarar o CTA factual como “verificado” apenas porque ele consta da configuração.
- **Verificação autorizada:** `scripts/meta_profile_cta_probe.py` faz exclusivamente `GET /me/accounts` e `GET /<IG_ID>?fields=id,username,website` na Meta, exige conta numérica e nome exatos e devolve apenas o domínio, **não acessa links externos nem carrega credenciais no relatório**. Uma URL preenchida na Meta **não comprova** a página do produto ou o link múltiplo da bio; por isso `caption_link_in_bio_claim_cleared=false` em todos os cenários. Campo vazio/indisponível = **desconhecido**, não “não existe link”.

## Gates vigentes

| Gate | Situação |
| --- | --- |
| Origem WordPress/declaração CC0 | **Conferida no provedor** |
| SHA original, master, mobile, legenda | **Conferidos** |
| Triagem visual contra dados pessoais e marcas óbvias | **Sem sinal evidente na foto observada**; não é liberação |
| Direito de terceiros/autoria independente | **PENDING**; CC0 não dispensa diligência adicional |
| Legibilidade e composição final por humano independente | **PENDING** |
| CTA “link na bio” e destino real do e-book | **PENDING** até prova do perfil/destino |
| Assinatura final por SHA, staging e publicação | **BLOQUEADOS**; `auto_publication.enabled=false`, `PUBLISH_HOLD` |

**Próximo passo único:** avaliar o resultado do GET do perfil; se o campo de URL for insuficiente ou não apontar ao destino correto, corrigir a legenda **em nova versão** e gerar novo hash antes de solicitar aceite humano visual/direitos. **Jamais corrigir legenda silenciosamente ou liberar a arte V2 com fato não verificado.**
