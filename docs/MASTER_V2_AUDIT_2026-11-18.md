# Auditoria sênior MASTER V2 — CAPTAPRONTO PUBLISHER

**Escopo exclusivo:** CAPTAPRONTO_ONE_ENGINE_EXCLUSIVO · @metodocaptapronto · repo privado BORELLITO/captapronto-publisher.
**Protocolo:** docs/PROMPT_MASTER_V2_ORIGINAL.txt é cópia textual integral e idêntica do anexo do usuário. Este relatório não substitui o arquivo original.

## Baseline e estado reais observados em 18/11/2026 (America/Sao_Paulo)

- MAIN antes da contenção: 6ce39fc426cdfa6f480263210fe59ae3e51bf962, com PR #16 MERGED; o motor automático estava habilitado. Commit emergencial de HOLD na MAIN: eab10697d7ae5bd127a4515fe1181a420ab5d9b2.
- Motor único: captapronto-one-engine-v1, motor_manifest.json, workflow único .github/workflows/publish.yml.
- Publicação histórica: state/published.json contém captapronto-2026-11-18-001, Meta ID 18155161003555138, URL https://www.instagram.com/p/Df5HVD-GpQm/, verified=true, horário 2026-11-18T18:08:48+00:00. O ledger e o manifesto coincidem. **Nesta auditoria, não houve novo GET autenticado ao endpoint de mídia da Meta**.
- Lote histórico: CAPTAPRONTO-PREMIUM-2026-11-18-V1, HUMAN_APPROVED, seis JPEGs e uma legenda, marcado como publicado. Arte anterior rejeitada com contador 06/06 não pode ser ressuscitada.
- Memória atual: editorial_state sequence=48 após carrossel de sequência 47; próximo formato IMAGE, se arte aprovada. Queue: 18/11 PUBLISHED, enabled=false. Inflight: vazio.
- PR #16 provou render de JPEG e testes sintéticos, mas não inspecionou artisticamente cada imagem nem provou liberação de direitos de personalidade ou aderência visual ao tema.
- Não tocar em contas de outros projetos. Nenhum POST, DELETE ou novo arquivo de Instagram foi enviado neste ciclo.

## Revisão por camadas

| Camada | Evidência observada | Veredito |
| --- | --- | --- |
| Escopo / identidade | manifesto, workflow, publisher.py | P0: @ conferido, PIN numérico ausente |
| Histórico / aprovação | batch 18/11, queue e ledger | PASS histórico; arte automática não aprovada |
| Editorial brain | editorial_brief.py, 24 temas, estado | PASS técnico; sem avaliação semântica independente |
| Fatos / pesquisa | banco de frases e Wikimedia Commons | P1: claims e contexto precisam verificação independente |
| Direitos / privacidade | license metadata, origem das imagens | P1: copyright não cobre todas as restrições |
| Direção de arte / render | auto_premium_design.py, JPEG 2160x2700 | PASS geométrico; julgamento óptico UNKNOWN |
| QA externo | testes e artefatos Actions PR #16 | FAIL para liberação estética; sem parecer independente |
| GitHub Actions / cron | 7 janelas UTC+3, concurrency serial | PARCIAL; horário real depende de runner e Insights |
| Meta / idempotência | publisher.py, publishing e VERIFY_PENDING | PARCIAL; pin numérico não configurado |
| Estado / recuperação | queue, editorial_state, published, inflight | PASS parcial; falha pós-POST mantém estado incerto |
| Segurança GitHub | branch protection 403, rulesets 403 | P1: proteção obrigatória não verificável no plano |
| Governança | MASTER V2 copiado sem alteração | PASS documental; operação automática em HOLD |

**Não foram executados subagentes externos independentes.** Estes pareceres resultam de revisões sequenciais por papéis técnicos; validar geometria não é validar estética.

## Matriz P0/P1/P2 — ID | evidência | causa/risco | correção/teste | estado

| ID | Evidência / causa-raiz e risco | Correção / evidência de teste | Estado |
| --- | --- | --- | --- |
| CP-P0-01 | AUTO_QA_APPROVED tinha flags de estética verdadeiras sem imagem revisada | HOLD em MAIN; release_guard exige laudo separado, SHA imagem e legenda, HMAC e evidência | CONTIDO; serviço independente ainda não conectado |
| CP-P0-02 | publisher verificava username sem ID numérico fixado | check de ID numérico em staging e publisher; teste para divergência | IMPLEMENTADO em PR; secret real ausente |
| CP-P0-03 | JSON poderia autoatribuir aprovação a imagens novas | laudo com assinatura independente HMAC e campos por SHA; testes de adulteração | IMPLEMENTADO em PR; nenhuma revisão real emitida |
| CP-P1-04 | licença Wikimedia não garante imagem de pessoa, marca, privacidade, contexto | veto rights/personality e media real review; não publicar em UNKNOWN | BLOQUEADO |
| CP-P1-05 | cálculo online_followers usa fuso Pacific provisório, confiança low | tratar 19h apenas como fallback documentado, sem alegar ideal | DOCUMENTADO |
| CP-P1-06 | registry rotulava arte automática como human-approved e qualidade 9 | classificar proveniência verdadeira, sem nota estética inventada | CORRIGIDO em PR |
| CP-P1-07 | GitHub branch protection retorna 403; rulesets privados bloqueados pelo plano | exigir verificação observável em PR; não declarar branch protegida | LIMITAÇÃO EXTERNA |
| CP-P1-08 | cron+dispatch, locks e writes podem sofrer falhas ou ambiguidades | GitHub concurrency e inflight preservados; testes adicionais de crash permanecem | PARCIAL |
| CP-P2-09 | fotos escolhidas por título e layouts repetitivos podem ser esteticamente inadequados | originais e previews existentes, inspeção real independente obrigatória | BLOQUEADO |
| CP-P2-10 | manifesto alegava autonomia ativa após HOLD emergencial | reconciliar config, motor_manifest, runbook e checkpoint | CORRIGIDO em PR |

## Gates antes de qualquer liberação automática

ONE_ENGINE_ONLY = PASS; PROJECT_SCOPE_MATCH = PASS; FORMAT_ALTERNATION_PASS = PASS unitário; RENDER_LAYOUT_PASS = PASS técnico; NON_REPEAT_PASS = PASS parcial; VISUAL_REVIEW_PASS = UNKNOWN; RIGHTS_PRIVACY_OK = UNKNOWN; TARGET_IG_ID_MATCH = UNKNOWN; APPROVAL_BY_SHA = PASS só histórico; SCHEDULE_LOCK = PARCIAL; NO_DUPLICATE = PARCIAL; META_REMOTE_RECONCILED = PASS no ledger histórico, sem novo GET; PUBLICATION_AUTHORIZED = HOLD apenas para imagens automáticas.

**Contrato executável:** AUTO_QA_APPROVED sozinho jamais libera Cloudinary/Meta. Exigir laudo de content/visual_reviews/YYYY-MM-DD.json, hashes SHA-256 das imagens e legenda, revisão independente com referência, assinatura HMAC válida, release_state VERIFIED e PIN numérico da conta Meta. Todos esses itens faltantes implicam HOLD. Nenhuma chave HMAC ou token pode ser gravada no GitHub.

## Rollback e continuidade

- Baseline pré-autonomia: 6251287892bc70b3f0bdd22ba22f1dab224ee462. HOLD de emergência em MAIN: eab10697d7ae5bd127a4515fe1181a420ab5d9b2. Reversão de código por PR, nunca force-push ou reescrita de ledgers.
- Se a Meta apresentar retorno desconhecido, manter publishing/VERIFY_PENDING e não repetir CREATE sem reconciliação remota.
- Um teste verde não comprova publicação remota nem aprovação artística. O identificador da Meta usado nos testes é sintético; nunca constitui pin real da conta.
- Próxima ação prioritária: identificar IG User ID por GET autenticado do token real e integrar revisor de imagem independente, mantendo HOLD até validação externa.


## Reprovação visual real — smoke do gerador automático (P0)

**Artefato efetivamente aberto:** GitHub Actions #44410660661, ZIP de preview id 14476158668 (sete JPEGs 2160x2700). Foi criado painel de análise local, não publicado.

- Carrossel sinal-sem-prova: slide 3 e slide 5 exibiram **Milky Way IR Spitzer** (Via Láctea), sem relação com captação de imóveis. Slide 2/4 exibiram **Entrée Institut de France** (fachada institucional francesa). A capa usava quarteirão residencial estrangeiro. Licença e resolução não impediram cenas incoerentes.
- Post único parceria-corretor: fotografia Office with orchid, cuja planta domina a imagem e não sustenta o conteúdo editorial.
- Corpo das legendas internas do renderizador: tamanhos 45–63 px no master de 2160 px tornam-se 7,5–10,5 px em largura de 360 px. Não alcançavam leitura mobile confortável. Etiquetas também tinham contraste insuficiente em alguns fundos; laranja #E56A35 / off-white #F5F1E9 ~2,89:1.
- **Veredito VISUAL_QA_INDEPENDENT: FAIL para as sete imagens smoke**. Nem estas imagens nem os templates visuais rejeitados anteriores estão autorizados a publicar.
- Correção implementada: lista de exclusão de termos sem pertinência, filtro lexical conservador por título, teste dos três arquivos reprovados e tamanho de corpo mínimo 72 px (12 px mobile), com etiqueta maior e cores de contraste >5:1. Filtro lexical **não constitui** garantia de seleção adequada: nenhuma arte nova pode ser liberada sem inspeção independente da imagem real.
- Ao tornar a busca conservadora, a sonda Wikimedia Commons passou a retornar acervo insuficiente. A produção continua **PUBLISH_HOLD**. Testes de lógica/segurança bloqueiam PR; disponibilidade externa é registrada como falha de integração, sem liberar produção ou impedir correções P0.
- A próxima mudança de design deve resultar em preview real de post único e carrossel com fotos diretamente pertinentes à captação, sem textos abaixo do mínimo de leitura. Caso a fonte não forneça fotos adequadas, nenhuma postagem é gerada.

**Novos achados:** CP-P0-04 (coerência fotografia-tema demonstradamente falhou em arte real); CP-P0-05 (legibilidade mobile inadequada). Estado: CONTIDOS por HOLD, regressões de fonte/tamanho adicionadas, reaprovação estética PENDENTE.
