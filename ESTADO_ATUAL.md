# CAPTAPRONTO Publisher — ESTADO ATUAL

**Atualizado em:** 19/11/2026, após PR #52 e validação binária da prévia (America/Sao_Paulo)  
**Escopo:** somente `@metodocaptapronto`; **excluído:** `@victorborelli.imoveis` e todos os outros projetos.  
**Estado executivo:** motor canônico preservado; melhoria de legibilidade incorporada; **publicação automática em PUBLISH_HOLD**; novas artes sem autorização visual final.

## 1. Hierarquia das fontes e versões

- **Fonte técnica de verdade [COMPROVADA]:** repositório privado [`BORELLITO/captapronto-publisher`](https://github.com/BORELLITO/captapronto-publisher), branch `main`, commit confirmado após merge da PR #51: `45c07723594027a55123276d91704ca0758bd100`. Conferir novamente o HEAD em toda nova sessão.
- **Motor [COMPROVADA]:** `captapronto-one-engine-v1`, `motor_manifest.json` (`ACTIVE_CANONICAL`), workflow único `.github/workflows/publish.yml`.
- **Protocolo operacional do motor [COMPROVADA]:** `docs/PROMPT_MASTER_V2_ORIGINAL.txt`, versão 2.0 apontada pelo `motor_manifest.json`. Seu texto contém snapshots antigos e não substitui o estado atual do código.
- **Protocolo de continuidade [CONVERSA ATUAL]:** PROTOCOLO MASTER V4, fornecido em 19/11/2026 para recuperação, auditoria e handoff. Não é um novo engine nem autorização para publicar.
- **Fontes históricas auxiliares [HISTÓRICA]:** `CAPTAPRONTO_PUBLISHER_HANDOFF_2026-11-17.md` e `04_PROMPT_MASTER_CAPTAPRONTO_V2.txt` da biblioteca. Descrições de acesso indisponível ao GitHub em 17/11 estão **superadas**, pois o acesso foi verificado em 19/11.
- **Arquivos de estado [COMPROVADA]:** `content/editorial_config.json`, `content/editorial_state.json`, `content/queue.json`, `state/published.json`, `content/approved_batches/2026-11-18.json`, `content/creative_style_lock_v1.json`, `content/curated_photo_shortlist_v1.json`.

## 2. Objetivo, arquitetura e limites vigentes

**Objetivo:** criar conteúdo original de divulgação/educação do e-book CAPTAPRONTO para captadores imobiliários, com estética editorial premium, coerência foto–tema, legenda útil, rastreabilidade, foco em `@metodocaptapronto` e nenhuma publicação duplicada.

- **Pipeline principal [COMPROVADA]:** `motor_guard.py` → `content_engine.py` → `publisher.py`; renderizador `carousel_renderer.py`; auxiliares em `scripts/`. Não criar motores paralelos nem reativar o CAPTAPRONTO 8.0 legado.
- **Formatos/cadência [COMPROVADA]:** intenção editorial de uma publicação por dia alternando `IMAGE` e `CAROUSEL`, com **uma legenda para o post inteiro**, não seis legendas para os slides. Carrosséis exigem seis fotos distintas na biblioteca de prévias. Não forçar carrossel quando faltarem fontes adequadas.
- **Horário [COMPROVADA]:** seleção adaptativa de janelas com fallback registrado de `19:00`. A fonte de audiência em 19/11 falhou, portanto 19h **não é horário ótimo comprovado** nem obrigação imutável.
- **Visual [HISTÓRICA + configuração comprovada]:** fotografia real full-bleed, título serifado destacado, branco/off-white e laranja controlado, identidade premium sem aspecto genérico/IA; logo/assinatura discreta; sem contador `06/06`; respiro, hierarquia, revisão mobile, ortografia e variação real de ambientes. Nunca reciclar imagens/fundos/textos rejeitados.
- **Segurança [COMPROVADA]:** `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD`, `production_approval_gate=human_approved_only`. Prévia privada não autoriza staging, HMAC nem Meta POST. Autorização requer revisão visual, factual, direitos, SHA e identidade numérica da conta. Nenhuma despesa nem publicação sem autorização específica.

## 3. Reconciliação do histórico (rejeição ≠ aprovação posterior)

- **17/11 [HISTÓRICA]:** handoff reportou falhas de workflow e acesso limitado naquela ocasião. Não usar esse diagnóstico como fotografia atual.
- **18/11 manhã [HISTÓRICA]:** o usuário rejeitou a **versão anterior** do carrossel. Essa rejeição não se estende automaticamente à versão corrigida.
- **18/11 depois [HISTÓRICA]:** o usuário aprovou explicitamente as seis artes refeitas (frases como “Agora sim, aprovado, gostei” e “Sensacional! Aprovado”) e exigiu/validou **uma legenda única**. Não confundir esta aprovação com as artes anteriormente rejeitadas.
- **18/11 [COMPROVADA NO REPOSITÓRIO; validação independente live indisponível]:** `content/approved_batches/2026-11-18.json` identifica o lote `CAPTAPRONTO-PREMIUM-2026-11-18-V1` como `HUMAN_APPROVED`, seis mídias, `published=true`; `state/published.json` registra post `captapronto-2026-11-18-001` com Meta ID `18155161003555138` e permalink `https://www.instagram.com/p/Df5HVD-GpQm/`, publicado às 15h08 BRT segundo registro. Isso é evidência de ledger, **não uma nova consulta autenticada à Meta**.
- **19/11 [HISTÓRICA]:** usuário rejeitou explicitamente uma prévia de 20/11 como “HORRÍVEL” e exigiu o DNA visual da arte aprovada, sem repetir backgrounds/escopo. Não reincorporar a peça rejeitada.
- **19/11 [COMPROVADA]:** PRs #47–#50 corrigiram seleção de fotos reais, planejamento coerente, antirrepetição e copy. A prévia privada gerada pelo run `44616179505` para 20/11 com escritório verdadeiro é **outro candidato diagnóstico**, `REVIEW_PENDING_NOT_APPROVED`; fotografia curada SHA-pinned `wp-54687c82e4`, mas legenda defeituosa (`?.`) e blocos genéricos antes da correção #50. JPEG original SHA-256 `02fd0c4e27f89e30b6f3e1783c16581287328fd85174106591bcfd42440f0e51`. Não interpretar essa prévia como aprovada pelo usuário.
- **19/11 [COMPROVADA]:** PR #50 mesclada em `11c803d40904f84939d01e04a740b6543985257c`; corrigiu `?.` e usou narrativas próprias por tema. Teste CI run `44617784336`: **227/227** testes OK e `publish` skipped.
- **19/11 [COMPROVADA]:** PR [#51](https://github.com/BORELLITO/captapronto-publisher/pull/51), branch `fix/mobile-support-footer-legibility-20261119`, melhorou contraste do texto de apoio e elevou o rodapé de 43px a 58px no master, sem tocar no publicador. CI run [`44623877511`](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44623877511): 227 testes OK, `publish` skipped. Merge squash na `main` commit `45c07723594027a55123276d91704ca0758bd100` com título de kickoff de prévia privada **no-post**. O kickoff pós-PR #51 foi confirmado: run `44624515118` gerou apenas diagnóstico de memória, sem JPEG. A PR #52 corrigiu o replay privado com comprovação posterior na seção 8.

## 4. Estado verificado no momento

| Dimensão | Estado | Evidência |
|---|---|---|
| Identidade | `@metodocaptapronto` e exclusão de perfil pessoal | `motor_manifest.json`, `content/editorial_config.json` |
| Motor | `captapronto-one-engine-v1` ativo | `motor_manifest.json`, gate `motor_guard.py` |
| Publicação autônoma | **DESATIVADA**, `PUBLISH_HOLD`, só aprovação humana | `content/editorial_config.json` |
| Fila | 2 registros, ambos `enabled=false` | `content/queue.json` |
| Ledger | 47 registros de publicação, não necessariamente 47 posts live hoje | `state/published.json` |
| Sequência | 48; histórico editorial de 30 entradas | `content/editorial_state.json` |
| Lote 18/11 | `HUMAN_APPROVED`, `published=true` no repositório | `content/approved_batches/2026-11-18.json` |
| Catálogo fotográfico | 5 fontes encontradas; **2 pinadas por SHA** somente para revisão | `content/curated_photo_shortlist_v1.json` |
| Último CI testado (#51) | **227/227**, `publish` skipped | GitHub Actions `44623877511` |
| Prévia pós-PR #52 | **VERIFICADA como candidata; NÃO APROVADA** | run `44635045833`, artifact `14581879137`, JPEG SHA `dd2d1473a68b4bde270478bba65fe31c14216cfd2a87978ecfae2c128f20ce8c` |
| Live Meta atual | **NÃO VERIFICADO NESTA AUDITORIA** | falta consulta autenticada independente, não deduzir do ledger |
| Monitoramento agendado ChatGPT | **HISTÓRICO / NÃO CONFIRMADO AGORA** | memória menciona QA CAPTAPRONTO diária; leitura pelo conector retornou 404 |

## 5. Recursos, riscos e não regressões

**Fontes pinadas [COMPROVADA]:** `wp-54687c82e4` (escritório/mesa, SHA `6a8a91941a66a3526639db72a668fd5033c83e453c623bff8ef82e2b8907a416`) e `wp-75966e418e` (edifício urbano, SHA `091ce545a5f9a710b497e54d7051903f280123a30426ae1f11998d1646e95baf`). Outras três fontes seguem somente na shortlist. Declaração CC0 na página não resolve automaticamente direitos de pessoas, marcas, propriedade ou contexto factual.

**Riscos P0/P1:**
1. [P0] Nunca liberar Meta POST sem aprovação humana vinculada aos bytes finais e direitos checados.
2. [P1] A prévia de 20/11 **pré-PR #50/#51** é obsoleta; não validar a nova correção usando JPEG antigo. Exigir novo render real e inspeção no celular.
3. [P1] Testes de geometria/OCR/CLIP e smoke com fotos sintéticas ou incompatíveis são **diagnósticos**, não aprovação estética nem de relevância semântica.
4. [P1] Com só duas fontes curadas, não forçar carrosséis de seis slides nem reutilizar imagens genéricas.
5. [P1] Histórico de arquivamento em Drive de 17/11 era incompleto; situação atual não foi revalidada. Não apagar/republicar sem conferência de ID, permalink, backup e autorização.

**Rollback:** PR #51 isolou mudança em `scripts/creative_style_lock.py` e `tests/test_creative_style_lock.py`. Comparar/recuperar a versão anterior ao merge (`11c803d40904f84939d01e04a740b6543985257c`) somente se um defeito novo for confirmado; não fazer rollback arbitrário.

## 6. Próximo passo prioritário

1. **Revisar esteticamente** a candidata privada de 20/11 gerada após a PR #52, comparando-a com o carrossel humano aprovado de 18/11. A fotografia de fachada é genérica para "Observação não é confirmação", embora o contraste e o rodapé tenham sido corrigidos. **Não aprovar automaticamente**.
2. **Ampliar o acervo de fotografias realmente pertinentes**, com fontes e hashes verificados. Duas fontes pinadas são insuficientes para carrosséis de seis slides e ritmo editorial diário sustentável.
3. Validar os direitos de terceiros, coerência factual, marca oficial e parecer humano vinculado ao JPEG+legenda exatos.
4. Manter o `PUBLISH_HOLD`: sem apagar, publicar, republicar ou alterar a conta/horário sem reconciliação e autorização específica.

## 7. Regras de retomada por outro chat

- Ler **primeiro** `motor_manifest.json`, `.github/workflows/publish.yml`, `content/editorial_config.json`, `content/queue.json`, `state/published.json` e a PR #51 no repositório real. Verificar HEAD corrente, nunca assumir commit deste documento como atual para sempre.
- Ler `docs/PROMPT_MASTER_V2_ORIGINAL.txt` como protocolo operacional e PROTOCOLO MASTER V4 como protocolo de continuidade; manter escopos separados.
- Não repetir tarefas concluídas, não confundir CI com aprovação do usuário, não confiar apenas no texto de manifestos para confirmar postagem live, não inventar run/artifact.
- Preservar histórico de rejeições e aprovações com distinção explícita por **versão exata da arte**.
- **Não incluir tokens ou credenciais neste documento.**

**Classificações:** COMPROVADA = verificada em fonte técnica/conector ou binário; HISTÓRICA = recuperação de conversa/arquivo sem verificação de live atual; HIPÓTESE = questão a investigar; INDISPONÍVEL = não recuperável com ferramentas nesta auditoria.
## 8. Atualização comprovada — 19/11/2026, PR #52

- **Causa-raiz pós-PR #51:** run [44624515118](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44624515118), job de prévia SUCCESS e `publish` SKIPPED. Artifact `14578462833` (ZIP CRC válido) tinha somente diagnóstico `CURATED_LIBRARY_NO_FRESH_MATCHING_TOPIC_NO_PREVIEW` e catálogo, sem JPEG. A memória antirrepetição vetou os dois pins já usados por prévias *não aprovadas da mesma data*.
- **Correção isolada:** PR [#52](https://github.com/BORELLITO/captapronto-publisher/pull/52) permitiu refazer somente a proposta anterior do mesmo `post_id`/data, preservando tema, layout e IDs da foto SHA-pinned. Todos os vetos de outros dias continuam, bem como a proibição de foto substituta aleatória. Ativação exclusiva pelo kickoff de revisão sem Meta, em push de `main` com mensagem controlada.
- **Regressões:** primeiro CI `44634474059` falhou em um teste antigo; regressão corrigida sem alterar o fluxo normal. CI final [44634646542](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44634646542): **230 testes aprovados**, `publish` SKIPPED. Merge PR #52: `c80ca595f5d37804f31920e48380710952f452ab`.
- **Execução real:** run [44635045833](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44635045833), prévia isolada SUCCESS, `publish` SKIPPED, artifact `14581879137`, ZIP SHA-256 `e9a2f3000a38f85878ad4b6ef94ad5031f7f14613201074223c6310e8c6d8e67`, 11 membros com CRC válido. `candidate.json`: `REVIEW_PENDING_NOT_APPROVED`; conta `@metodocaptapronto`; post `captapronto-2026-11-20-001`; tema `observacao-e-fato`; source `curated-wp-75966e418e`; `can_publish=false`, `can_stage=false`, `can_sign_visual_release=false`.
- **Integridade:** master JPEG 2160×2700 SHA-256 `dd2d1473a68b4bde270478bba65fe31c14216cfd2a87978ecfae2c128f20ce8c`; mobile 360×450 SHA-256 `823fc236ee3ce323c83f9759419740c68bb4d4b3e1807dae6ae33b32463a6b23`. Hashes conferidos contra os bytes reais e o manifesto. Mesma pauta e fotografia de antes.
- **QA visual diagnóstico:** título inalterado no preview 360px; texto de apoio recebeu contorno de contraste 4px no master, assinatura aumentou de 43px para 58px com contorno 3px; sem contador `06/06`. A foto de prédio preenche a arte, mas comunica genericamente a pauta. Não declarar aprovação estética ou de direitos.
- **Legenda:** uma só legenda coerente e específica, sem defeito `?.`, com fontes declaradas e ressalva de imagem ilustrativa; verificação independente de direitos ainda pendente.
- **Estado seguro após merge:** `content/editorial_config.json` continua `auto_publication.enabled=false`, `PUBLISH_HOLD` e `human_approved_only`; `content/queue.json` possui dois registros desativados; `state/published.json` permanece com 47 registros, sem novo post. Run agendado [44627764212](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44627764212) reportou `NO_APPROVED_BATCH` e `Nenhum post pendente para publicar`. Isso não equivale a nova consulta autenticada à Meta.
- **Próxima ação:** aumentar a variedade fotográfica contextual e exigir apreciação estética e direitos antes de qualquer publicação. O replay privado está corrigido e validado; o padrão criativo não foi automaticamente liberado.

## 9. Nova decisão do usuário — direção de arte refinada aprovada

- O usuário aprovou a versão **refinada** da imagem "Observação não é confirmação" dizendo **"Aprovado demais"**. Este é o **conceito estético mais recente** aprovado para orientar o estilo visual.
- Registro canônico: [docs/REFERENCIA_VISUAL_APROVADA_2026-11-19.md](docs/REFERENCIA_VISUAL_APROVADA_2026-11-19.md), com SHA-256 do PNG gerado e características de tipografia, contraste, composição e rodapé.
- **Distinção vital:** a imagem aprovada foi gerada pelo recurso de imagem a partir da prévia; a fachada final é **sintética**, não constitui foto CC0 verificada. O arquivo binário não foi carregado no GitHub e **não é uma mídia de produção**.
- Isso é uma **aprovação estética de referência**, não autorização para publicar ou substituir arte na fila. O lote de 20/11 permanece `REVIEW_PENDING_NOT_APPROVED` e `PUBLISH_HOLD` continua ativo. Para produção, transferir os critérios ao renderer preservando fotografia real contextual, logo oficial, QA móvel e direitos.


## 10. Direção de arte aplicada e prévia privada verificada — 19/11/2026

- **Decisão estética de entrada:** conceito refinado de "Observação não é confirmação" aprovado pelo usuário como referência visual ("Aprovado demais"); contrato completo em [docs/REFERENCIA_VISUAL_APROVADA_2026-11-19.md](docs/REFERENCIA_VISUAL_APROVADA_2026-11-19.md). A imagem de exemplo é *sintética* e **não foi adicionada como fonte de produção**.
- **PR #53 [MERGED]:** [refinamento editorial real do motor](https://github.com/BORELLITO/captapronto-publisher/pull/53), commit de merge `4aa902489826d928e0521343e7b85809dc000351`. Alterou `scripts/creative_style_lock.py` e `tests/test_creative_style_lock.py`: vinheta suave azul-petróleo localizada no texto e rodapé, menos espaçamento entre título/linha/apoio, ícone CP oficial reaproveitado do `content/brand_avatar.png.b64`, assinatura legível com foto real preservada. **232 testes aprovados** no run `44638154990`, `publish` SKIPPED. Uma primeira tentativa de CI com mock de foto uniforme reprovou no veto de painel plano; a **fixture** foi tornada texturizada em `tests/test_daily_creative_preview.py` sem enfraquecer esse veto.
- **Primeira renderização real (PR #53):** run [44638492316](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44638492316), job de prévia SUCCESS, `publish` SKIPPED, ZIP `14585466961` CRC OK; arte original 2160×2700 e mobile 360×450. Inspeção identificou oportunidade de ampliar apoio e escurecer com suavidade a área do título sobre a fachada clara.
- **PR #54 [MERGED]:** [melhor legibilidade mobile](https://github.com/BORELLITO/captapronto-publisher/pull/54), commit `785840c77cf9fc68ff2b7705bd95f7891df2f749`. Fonte do apoio passou a começar por **114px** em vez de 90px no master, mantendo fallback para textos longos, e a vinheta superior cobre melhor as letras sobre fachadas claras. `tests/test_creative_style_lock.py` garante tamanho de apoio do exemplo. **232 testes OK** no run `44639003765`; `publish` SKIPPED.
- **Render final comprovado:** run [44639303789](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44639303789), prévia privada SUCCESS e `publish` SKIPPED. Artifact `14585053826` com **11 entradas e CRC válido**, ZIP SHA-256 `d97bf1417cad6d173d8feeb0f6a82e3c77f4a6b0b45601cbe6a333b7af1bdcf9`.
- **Hashes da versão exata:** `2026-11-20/slide_01.jpg`, **2160×2700**, SHA-256 `2cffd897bd11ffb0d209df035c15bcb827695dc3bed32f6805c174576b740b52`; `2026-11-20/mobile_01.jpg`, **360×450**, SHA-256 `ca68fdc2c68913f72681b8c970b2123a4c648368932d551f3705daea235a8d80`. Hashes dos bytes reais conferidos contra o `candidate.json`. O título tem 200px, duas linhas; apoio 114px, duas linhas; filete a y730; ícone oficial 76px.
- **Pauta e foto mantidas:** `observacao-e-fato`; `captapronto-2026-11-20-001`; foto real `curated-wp-75966e418e`, página [WordPress Photo Directory](https://wordpress.org/photos/photo/75966e418e/), artista declarada Sam Alderson, declaração CC0. **Conferência independente de direitos de terceiros e adequação estética específica permanece pendente**; a fotografia não é uma prova de comercialização do prédio.
- **Legenda:** uma única legenda para um post, com distinção entre observação e confirmação, sem estatísticas inventadas, descrição de fonte ilustrativa e crédito. Sua aprovação para publicação não foi presumida.
- **Segurança confirmada em main depois de #54:** `content/editorial_config.json` → conta `@metodocaptapronto`, `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD`, `human_approved_only`; `state/published.json` segue **47 entradas**; `content/queue.json` tem dois posts `enabled=false`; o run real não executou Meta POST, HMAC ou staging. `candidate.json` registra `REVIEW_PENDING_NOT_APPROVED`, `can_publish=false`, `can_stage=false`, `can_sign_visual_release=false`.
- **Avaliação criativa final:** fluxo real, composição mais limpa, apoio mais legível e marca oficial presente. **A imagem ilustrativa sintética aprovada pelo usuário é mais elaborada que a fotografia CC0 usada no render**; não declarar equivalência perfeita. Nova mídia continua em **revisão de estética, contexto, licença e direitos**. Reforçar acervo específico antes de acelerar a cadência/forçar carrossel; a conta permanece protegida.
- **Rollback:** a referência de código anterior a #53 era o HEAD `cbd9f207cb313210170f5813853333277fc123dc`; anterior ao ajuste #54 era `4aa902489826d928e0521343e7b85809dc000351`. Só reverter se houver regressão comprovada e mantendo `PUBLISH_HOLD`.

## 11. Biblioteca fotográfica com evidência real — 19/11/2026, PR #55

- **PR [#55](https://github.com/BORELLITO/captapronto-publisher/pull/55) merged**, commit `3e2c80ace45311ae4972e65c2500d33d08a5de84`. Cinco fontes do WordPress Photo Directory foram reavaliadas; **três** agora estão SHA-pinadas exclusivamente para **prévia**, sem aprovação de arte: `wp-2226a1fcdb` (escritório), `wp-54687c82e4` (mesa de trabalho) e `wp-75966e418e` (prédio).
- **Nova fonte verificada:** `wp-2226a1fcdb`, autor Rashed Hossain, [página oficial](https://wordpress.org/photos/photo/2226a1fcdb/), fotografia de escritório 1536×2048, SHA-256 do JPEG `add89b25ae47f56df16972d9483fbca6dd3a5c3805772a6fbab0ed97b96f0e5d`, dHash `1f8f8caec2d8feff`. Fonte oficial declara CC0; não há verificação independente de todos os direitos de terceiros. Destinada somente a prévias de `caderno-desorganizado` ou `processo-sem-notas`.
- **Vetos de qualidade preservados:** `wp-11168f480a` (sala em domo geodésico pouco coerente com atendimento profissional) e `wp-1986a8c7c3` (fachada sem força editorial) permanecem `SOURCE_SHORTLIST_NOT_APPROVED`, mesmo com hashes e fotos reais auditados. Classificação é **diagnóstico do assistente, não rejeição do usuário**.
- **Cobertura editorial realista:** função `inventory_topic_coverage` e CLI `python scripts/curated_photo_library.py --check`. Resultado do CI: **3 fontes** preview-only, **6 de 24 temas** com ao menos uma foto potencialmente coerente; **0 temas** com seis fotos distintas para um carrossel completo. Capacidade é teto de metadados, **não disponibilidade no dia** nem aprovação editorial.
- **Validação CI:** run [44642581200](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44642581200), **235 testes OK**, motor guard OK, `publish` SKIPPED. A execução anterior do mesmo PR identificou alteração válida da mensagem explícita de veto quando a fonte anterior foi usada em outro dia; a expectativa do teste foi corrigida sem alterar o comportamento de proteção.
- **Revalidação do download real após merge:** run [44643273608](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44643273608), prévia isolada SUCCESS, `publish` SKIPPED; artifact `14588056248`, ZIP SHA-256 `700ed9c94bd80976f7b6465677f105f0e70e22b1f0c5e515791d17e10accdd9d`, 11 arquivos e CRC íntegro. `library_scout/audit.json` revalidou os bytes exatos das cinco fontes e a terceira SHA; `candidate.json` permanece `REVIEW_PENDING_NOT_APPROVED`, `can_publish=false`. A arte regenerada continuou na pauta/visual anterior `observacao-e-fato`, sem promover nova foto à publicação.
- **Próxima prioridade:** pesquisar e auditar fontes originais que realmente representem abordagens, observação de campo, privacidade, documentação e reuniões profissionais; não forçar carrosséis com fotos repetidas ou de contexto incorreto. **PUBLISH_HOLD e aprovação humana obrigatória permanecem intactos**.


## 12. Fontes/temas: segurança semântica e pesquisa rigorosa — 19/11/2026, PR #56

- **PR [#56](https://github.com/BORELLITO/captapronto-publisher/pull/56) MERGED**, merge SHA `0a940bb6cbd8b2b365781e66f248331b1d36e728`. Alterou somente validação de catálogo, pré-filtro de cenas por tópico, fixtures/testes e documentação de pesquisa. Sem alterações de licença, workflow, motor de publicação, conta, HMAC, assets oficiais, fila ou ledger.
- **Identidade da fonte blindada:** `scripts/curated_photo_library.py` agora obriga `source_id=curated-wp-<slug>`, a página oficial `https://wordpress.org/photos/photo/<slug>/` e mídia direta `https://pd.w.org/<ano>/<mês>/<slug>...jpg/jpeg` em nome exato; URLs com outro slug, userinfo, porta, consulta, fragmento ou formato inválido falham antes de seleção. Vetados IDs e tópicos duplicados ou malformados. SHA-256 do JPEG segue obrigatório no download.
- **Coerência editorial reforçada:** `scripts/creative_style_lock.py` passa a exigir evidência descritiva contextual para seis assuntos de alto risco: `primeira-observacao`, `portao-fechado`, `rota-ineficiente`, `foto-sem-consentimento`, `sinal-sem-prova` e `placa-desatualizada`. Metadados servem só como filtro conservador, **não provam estética, licenciamento, consentimento ou venda real**.
- **Pesquisa primária de 5 novos prospects:** [docs/FOTO_GAPS_E_PROSPECTOS_2026-11-19.md](docs/FOTO_GAPS_E_PROSPECTOS_2026-11-19.md) registra fonte, autor, cena e motivos de não promover cinco fotos WordPress (duas ruas internacionais pouco específicas, conferência corporativa em amarelo/azul, escritório muito próximo de outra fonte, edifício com banner de evento artístico). São diagnósticos do assistente e **nenhum prospect entrou no catálogo pinado**.
- **CI real:** run [44658247402](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44658247402), **238 testes OK**, motor canônico validado, job `publish` SKIPPED. Dois problemas da primeira execução foram corrigidos antes do merge: slug da URL agora tem igualdade exata; fixture sintética do teste de seis slides tem metadados variados para exercitar geometria sem conflitar com o novo pré-filtro de pauta.
- **Run real posterior ao merge:** [44658550821](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44658550821), prévia privada SUCCESS, `publish` SKIPPED, artifact `14594242803`. ZIP com **11 arquivos e CRC íntegro**, SHA-256 `3478768d7690fc5ed205669f9db5c351bad220fd4b0a3497b42614e5a122e241`.
- **Arte do run confirmada, mas não aprovada:** post `captapronto-2026-11-20-001`, tópico `observacao-e-fato`, foto real `curated-wp-75966e418e`, `REVIEW_PENDING_NOT_APPROVED`, `can_publish=false`, `can_stage=false`, `can_sign_visual_release=false`. Master JPEG 2160×2700 SHA-256 `2cffd897bd11ffb0d209df035c15bcb827695dc3bed32f6805c174576b740b52` e mobile 360×450 SHA-256 `ca68fdc2c68913f72681b8c970b2123a4c648368932d551f3705daea235a8d80`; ambos recalculados dos bytes do ZIP e iguais ao manifesto.
- **Proteções reconfirmadas em main:** `@metodocaptapronto`; `auto_publication.enabled=false`; `release_state=PUBLISH_HOLD`; `production_approval_gate=human_approved_only`; `state/published.json` conserva 47 registros e `content/queue.json` tem zero posts habilitados; três fontes continuam pinadas para revisão e duas da biblioteca original seguem não pinadas.
- **Próximo passo prioritário:** buscar **cenas verificáveis de portões residenciais, observação de campo e documentação sem dados identificáveis**; conferir originalidade/licença, adequação visual, SHA-256 e diferença perceptual antes de adicionar ao motor. Não inflar cobertura nem relaxar o filtro para cumprir carrosséis.


## 13. Triagem real de fontes e veto estético — 19/11/2026 (PRs #57–#58)

**Escopo:** apenas `@metodocaptapronto`. O motor mantém 3 fotografias SHA-pinadas para prévias, 47 registros canônicos de publicação histórica e zero posts habilitados na fila. `auto_publication.enabled=false`, `human_approved_only` e `PUBLISH_HOLD` seguem inalterados. Os resultados abaixo são **pesquisa/QA privado**, não autorização de uso comercial definitivo nem publicação.

### PR #57 — módulo sustentável de pesquisa por tema

- PR [#57](https://github.com/BORELLITO/captapronto-publisher/pull/57) merged, SHA `71217a41fe427da6af41c4790587bbb68f1b16b1`; [CI #44660631515](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44660631515) com **244 testes OK**, job `publish` skipped.
- Arquivo `scripts/photo_prospect_scout.py` usa o verificador WordPress CC0/Openverse já existente, restringe consultas a 3 termos de busca e no máximo 4 pautas/rodada. Compara página e JPEG por slug, domínio HTTPS, título-contexto, tamanho/decodificação, SHA-256 e dHash perceptual. Grava `reports/daily_creative_preview/prospect_scout/report.json`, thumbnails privados 360×450 e contact sheet, **sem editar catálogo ou publicar**.
- Workflow `.github/workflows/publish.yml` invoca scout apenas em `push main` com prefixo `chore(creative): kickoff review candidate [no-post]` dentro do job isolado sem Meta. Falha de rede/provedor é diagnóstico e não liberação; `--check` sem rede integrado ao CI.

### Primeira execução real e julgamento da imagem

- Run [#44660896126](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44660896126), preview SUCCESS e `publish` SKIPPED, artifact `14595352534`, ZIP SHA-256 `f1707a50eb00ba60def07002f0d8342521687b467321a19c1dfabf8a1f6c371f`, 14 membros.
- O scout pesquisou `primeira-observacao`, `portao-fechado` e `rota-ineficiente`. **1** prospect com JPEG real foi encontrado: [WordPress Photo 1466205ba9](https://wordpress.org/photos/photo/1466205ba9/), Josh Pollock, cena do sol nascente na rua, 1536×2048, SHA-256 `2be0a7fe9ed38a9a8feb495b8799b3e870c7c1a9941827a07c905c368261f40f`, dHash `0f07078787070707`. A página afirma CC0; cadeia de direitos e privacidade não foram independentemente liberadas.
- **Diagnóstico visual do assistente:** miniatura real 360×450 mostra sol forte, céu, árvores, postes e cabos dominantes, com casas minúsculas; não transmite com qualidade premium uma primeira observação imobiliária. **NÃO promover.** O usuário não avaliou/rejeitou essa foto; o julgamento é `ASSISTANT_VISUAL_DIAGNOSTIC_ONLY`.
- A outra foto identificada pela busca (porta com sapateira) foi barrada por `SCENE_METADATA_VETO` antes de download. A foto da rua apareceu também na pauta rota e foi bloqueada por duplicação no mesmo scout.

### PR #58 — aprendizagem negativa comprovada

- PR [#58](https://github.com/BORELLITO/captapronto-publisher/pull/58) merged SHA `69d3d29c0ad0e4700c671b8ded4c40450f71ccda`; [CI #44661376140](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44661376140) **246 testes OK**, `publish` skipped.
- `content/creative_style_lock_v1.json` recebeu veto assistente do JPEG exato pela **página canônica** + SHA, não por opinião do usuário; `scripts/photo_prospect_scout.py` reporta `SOURCE_DIAGNOSTIC_QUARANTINED` antes de baixar, mesmo com foto renomeada. Dois testes novos verificam anti-reentrada e classificação correta.
- **Reexecução real** [#44661662729](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44661662729), job de prévia SUCCESS e `publish` SKIPPED; artifact `14595388405`, ZIP SHA-256 `a8090e13431db9e2a215d5cd41a25d14e0383131f4d6d07844a6c49260fb25f0`, **12 membros CRC válido**. `prospect_scout/report.json` mostra `new_source_count=0` e veto explícito `SOURCE_DIAGNOSTIC_QUARANTINED` tanto na primeira observação como na rota, com zero novas fontes promovidas.
- `2026-11-20/candidate.json` ainda é `REVIEW_PENDING_NOT_APPROVED`, `can_publish=false`, `can_stage=false`, `can_sign_visual_release=false`; conteúdo anterior `observacao-e-fato`/`curated-wp-75966e418e` mantido, sem publicar ou recriar material em fila.

### Recomendação para próxima etapa

A triagem funciona e não mente sobre o acervo, mas a busca WordPress/Openverse é restrita e trouxe **nenhuma foto nova que atingisse o padrão**. Priorizar expansão controlada de termos/fonte com **prova de bytes, estética 360px e verificação de direitos**; não confundir aumento de candidatos com aumento de fotografias de qualidade. Faltam fotos contextuais para 18 de 24 temas e todos os carrosséis completos exigem seis fontes diferentes. Antes de ampliar provedores/licenças, revisar direito de uso comercial e modelos de atribuição. Conservar `PUBLISH_HOLD` até gates de release completos e autorização da arte final exata.


## 14. Pesquisa Wikimedia CC0 complementar — 20/11/2026 (PR #60)

- **Racional, direitos e escopo:** catálogo WordPress contém 3 fontes SHA-pinadas para revisão e 18/24 pautas sem cenas. Wikimedia Commons foi acrescentado como **segundo provedor de PESQUISA PRIVADA**, via módulo `scripts/commons_cc0_scout.py`. Fontes: [Commons:Licensing](https://commons.wikimedia.org/wiki/Commons:Licensing), [MediaWiki API:Imageinfo](https://www.mediawiki.org/wiki/API:Imageinfo). Licenças no Commons têm nuances e não removem direitos de imagem, marca ou privacidade; por isso apenas **CC0 exato** é aceito na triagem e nenhuma foto passa automaticamente à biblioteca de produção. CC BY/SA/NC/ND e domínio, URL ou redirecionamento incoerente são vetados.
- **PR [#60](https://github.com/BORELLITO/captapronto-publisher/pull/60) MERGED**, commit `08e87faea7d92ed6d02219f61fb941debc3a1709`. Somente novo script de pesquisa, testes offline e invocação privada no workflow para kickoff seguro `chore(creative): kickoff review candidate [no-post]`. O publicador, Meta, HMAC, fila, ledger e acervo pinado não foram alterados.
- **CI real:** [run #44664695023](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44664695023), **253 testes OK**, `publish` SKIPPED. Testes cobrem CC0 vs CC BY, host/page, redirects, JPEG bruto, SHA-256 independente do SHA1 do API, dimensão, duplicatas perceptuais e temática, quarentena, limites de consulta e não alteração do catálogo.
- **Prova da pesquisa em produção de prévia:** [run #44665058433](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44665058433), job privado SUCCESS, `publish` SKIPPED, artifact `14597856491`, ZIP SHA-256 `795307b41542138623e1b418ec012194e1dad983108c5baaa85fd41afb90ab11`, 13 arquivos, CRC íntegro.
- **Resultado de Commons:** 3 pautas (`dados-sem-verificar`, `retorno-sem-contexto`, `rota-ineficiente`), **150 resultados de busca inspecionados nos metadados**. Zero fotos passaram o filtro estrito de licença CC0, integridade da fonte e adequação descritiva. Fotos historicamente irrelevantes (mesas de presidentes, reuniões políticas, cenas antigas de rua) foram descartadas ANTES de download. **Isso significa 0 sob estes parâmetros, não ausência universal de imagens gratuitas no Commons.** O relatório indica `new_source_count=0` e `ZERO_PROSPECTS_FAIL_CLOSED`; o scout WordPress paralelo também obteve 0.
- **Arte privada gerada separadamente:** `captapronto-2026-11-21-001`, pauta `processo-sem-notas`, fonte já existente `curated-wp-2226a1fcdb`, título "Memória não é método". Master `2026-11-21/slide_01.jpg` SHA-256 `b96dcdad7ce791e09131ed280665c1f5312142dcff3bf961ff9e5b3ac6b355c8`; versão mobile `2026-11-21/mobile_01.jpg` SHA-256 `af4516b0edbca569c89ff347130f9b92d6316c19ecb3e8af2c640e5c760093b5`, 360×450. Status `REVIEW_PENDING_NOT_APPROVED`, `can_publish=false`, `can_stage=false`, `can_sign_visual_release=false`.
- **Diagnóstico visual da nova prévia:** escritório real com mobiliário, headline legível e assinatura oficial, mas cena genérica para tema de memória e notas; assinatura discreta no mobile, texto de apoio enfrenta fundo com linhas de cadeiras e monitores. **Não alegar aprovação estética do usuário** ou reutilização autorizada da foto.
- **Estado reconfirmado em main:** conta `@metodocaptapronto`, `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD`, `production_approval_gate=human_approved_only`, 47 publicações históricas no ledger e 0 posts ativos na fila; apenas 3 fontes pinadas de revisão.
- **Decisão operacional:** não ampliar cegamente termos de busca nem converter "candidato validado tecnicamente" em fonte aprovada. A pesquisa multi-provedor agora gera evidência; a baixa taxa de resultados sugere focar próxima rodada em seleção dirigida por conteúdo visual, novas categorias de cena e verificação direta da fonte, sem relaxar direitos e sem publicação.

