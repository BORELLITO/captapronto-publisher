# CAPTAPRONTO Publisher — ESTADO ATUAL

**Atualizado em:** 19/11/2026, horário de Brasília (America/Sao_Paulo)  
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
- **19/11 [COMPROVADA]:** PR [#51](https://github.com/BORELLITO/captapronto-publisher/pull/51), branch `fix/mobile-support-footer-legibility-20261119`, melhorou contraste do texto de apoio e elevou o rodapé de 43px a 58px no master, sem tocar no publicador. CI run [`44623877511`](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44623877511): 227 testes OK, `publish` skipped. Merge squash na `main` commit `45c07723594027a55123276d91704ca0758bd100` com título de kickoff de prévia privada **no-post**. O novo artefato do kickoff pós-merge ainda não foi inspecionado/confirmado nesta auditoria.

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
| Prévia pós-merge | **NÃO VERIFICADA**; não aprovada | aguardando observação de artefato/registro real |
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

1. **Localizar o run de prévia privada da `main` após o merge `45c0772` e baixar artifact** (não usar Meta; verificar primeiro se houve execução; não presumir sucesso).
2. Validar versão real renderizada da nova arte em **360px e 2160×2700**: legibilidade do apoio/rodapé, contraste, hierarquia, foto ligada à pauta, logo, caption com pontuação correta, créditos, SHA e ausência de repetição.
3. Caso a geração falhe, corrigir a causa via branch isolada e PR pequena, com teste/artefato comprovado. Se a arte estiver tecnicamente boa, mantê-la **PENDENTE DE APROVAÇÃO ESTÉTICA E DE DIREITOS**.
4. Somente com aprovação específica de publicação e verificação da conta, estudar liberação segura de **uma publicação específica**; não remover `PUBLISH_HOLD` global automaticamente.

## 7. Regras de retomada por outro chat

- Ler **primeiro** `motor_manifest.json`, `.github/workflows/publish.yml`, `content/editorial_config.json`, `content/queue.json`, `state/published.json` e a PR #51 no repositório real. Verificar HEAD corrente, nunca assumir commit deste documento como atual para sempre.
- Ler `docs/PROMPT_MASTER_V2_ORIGINAL.txt` como protocolo operacional e PROTOCOLO MASTER V4 como protocolo de continuidade; manter escopos separados.
- Não repetir tarefas concluídas, não confundir CI com aprovação do usuário, não confiar apenas no texto de manifestos para confirmar postagem live, não inventar run/artifact.
- Preservar histórico de rejeições e aprovações com distinção explícita por **versão exata da arte**.
- **Não incluir tokens ou credenciais neste documento.**

**Classificações:** COMPROVADA = verificada em fonte técnica/conector ou binário; HISTÓRICA = recuperação de conversa/arquivo sem verificação de live atual; HIPÓTESE = questão a investigar; INDISPONÍVEL = não recuperável com ferramentas nesta auditoria.