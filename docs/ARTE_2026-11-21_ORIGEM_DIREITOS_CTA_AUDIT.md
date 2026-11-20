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

## Resultado do GET autenticado na Meta — 20/11 (após PR #69)

- **PR [#69](https://github.com/BORELLITO/captapronto-publisher/pull/69) MERGED**, commit `c0052126db6eb3e3acd8edc710a4ff7b8e4802f9`. [CI #44728560338](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44728560338): **284 testes PASS**, `publish` SKIPPED em PR.
- **Push principal autenticado:** [run #44729093817](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44729093817) SUCCESS; 284 testes, `NO_APPROVED_BATCH` e `Nenhum post pendente para publicar`. Identidade `@metodocaptapronto` ligada unicamente ao ID numérico `17841428090324231`, verificado em `GET /me/accounts`. GET histórico de 18/11 retornou `REMOTE_RECEIPT_MATCH`.
- **Consulta de perfil (GET, não POST):** `GET /17841428090324231?fields=id,username,website`, após verificação do PIN e usuário, confirmou `website_present=true` e **host `pay.kiwify.com.br`**. Status técnico exato `PROFILE_WEBSITE_PRESENT_TARGET_NOT_VERIFIED`.
- **Limites importantíssimos:** a API comprova que há campo de website definido na conta Meta, **NÃO** valida que o endereço completo abra corretamente no celular, que o produto na página seja o e-book CAPTAPRONTO nem que o link múltiplo de perfil esteja visível. `ebook_destination_verified=false`, `website_reachability_verified=false`, `caption_link_in_bio_claim_cleared=false`.
- **Prova de bytes:** artifact privado `14624653568`, arquivo `captapronto-profile-cta-readonly-44729093817`, ZIP SHA-256 `6f8bee8ca5429c310067ba04d8c6e5d1acfb5a60f3c4f6cc6c494574cad5f87d`; 1 JSON, CRC íntegro, scan básico sem token ou segredo. Relatório JSON SHA-256 `b6dc7dbcfa3ad791af855a934ad63c196429c7008f78f66f9947affef4cdfc34`.
- **Veredito específico:** o texto “Link na bio” recebeu **evidência parcial positiva** do campo website (domínio Kiwify), mas o **CTA de produto permanece PENDING** até verificação do link/destino real. Nenhuma legenda foi modificada ou aprovada e **nenhuma publicação/staging/assinatura ocorreu**.

**Decisão:** manter a arte V2 inalterada, com direitos de terceiros e aprovação estética humana pendentes. Próxima ação apenas quando houver URL completa e verificável do e-book ou revisão humana exata; é proibido inventar destino ou inferir liberação a partir do domínio.

