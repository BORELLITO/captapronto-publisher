# ATUALIZAÇÃO OPERACIONAL — 18/11/2026, APÓS PUBLICAÇÃO (PRIORIDADE)
Esta seção **substitui o estado temporal** do handoff abaixo; preserve a trilha de auditoria histórica, mas **não** reaplique bloqueios que eram válidos antes da publicação.

## Publicação comprovada
- Instagram exclusivo: `@metodocaptapronto`.
- Carrossel premium de 6 slides e uma legenda: `captapronto-2026-11-18-001`, lote `CAPTAPRONTO-PREMIUM-2026-11-18-V1`.
- **PUBLISHED_REMOTE_CONFIRMED:** 18/11/2026 às **15h08 BRT**, ID `18155161003555138`, link https://www.instagram.com/p/Df5HVD-GpQm/.
- Fonte primária: `state/published.json` e `archive/2026/11/captapronto-2026-11-18-001/manifest.json`.
- GitHub Actions publicação real: https://github.com/BORELLITO/captapronto-publisher/actions/runs/44366316212, publisher/arquivo/estado: sucesso; log `PUBLISHED_CONFIRMED`. Não republicar o mesmo ID.
- O gatilho temporário de publicação imediata por push foi removido após uso. Push normal apenas prepara/testa; agenda ou dispatch autorizado executam publisher. Nenhum DELETE de post remoto foi feito.

## Regra de horário corrigida
- Válido: um post/dia, alternância IMAGE/CAROUSEL, horário selecionado por evidências diárias, jamais 19h fixo por preferência arbitrária; autorização expressa de POST NOW prevalece para a data corrente.
- `content/editorial_config.json`: janelas 08h30, 11h30, 14h30, 18h30, 19h e 20h30 (São Paulo), 19h **apenas fallback documentado**, não resultado comprovadamente ótimo.
- Workflow com pesquisa matinal e despachos nas janelas; `online_followers` agora é interpretado como mapa horário, com conversão de fuso **provisória/baixa confiança**. Se API não retornar dados válidos, documentar o fallback; não alegar otimalidade demonstrada.
- `scripts/stage_approved_carousel.py` passou a herdar `current_slot` da pesquisa quando válido para a data; sem dados válidos, aplica fallback. Sem novo lote aprovado, não gerar arte antiga automaticamente.

## Validação técnica após mudança
- Execução segura (sem publisher remoto) https://github.com/BORELLITO/captapronto-publisher/actions/runs/44368845950: **46/46 testes PASS**, validação de sintaxe, verificação de mídia e trilha editorial PASS. Publisher remoto `skipped`.
- Ledger relido após testes mantém `verified: true` com mesmo ID/link; nenhuma segunda publicação.
- Melhorias do agendamento **testadas por unidade e inspeção de configuração, mas ainda não testadas ao vivo numa execução agendada com dados de audiência úteis.**

## Pendência crítica para autonomia duradoura
- Motor atual exige mídia nova premium aprovada; o renderizador determinístico não satisfaz o padrão visual aceito. O estágio premium usado é específico do lote 18/11. **Não afirmar que existe fluxo diário autônomo de arte premium, nem anunciar postagem futura garantida** até existir geração/autorização de lote novo com QA verificável.
- Não adulterar o ledger/manifesto remoto, não reciclar arte rejeitada, não usar outro perfil, não desabilitar bloqueios para ganhar frequência.
- Próximo trabalho recomendado: motor de insumos premium por data, QA estético verificável, política explícita de aprovação e testes ponta a ponta com entrada inédita. Preservar motor único.

---

# CAPTAPRONTO — Continuidade fora do Work (18/11/2026)

> Documento de passagem de contexto; **não substitui** `motor_manifest.json`, configuração, fila, código, testes nem o estado remoto da Meta. Data de auditoria: 18/11/2026 (America/Sao_Paulo).

## Escopo e fonte única
- Projeto exclusivo **CAPTAPRONTO Publisher**, Instagram **@metodocaptapronto**; NÃO executar em **@victorborelli.imoveis** (projeto distinto).
- Repositório `BORELLITO/captapronto-publisher`, branch `main`, motor `captapronto-one-engine-v1`.
- Workflow único de produção `.github/workflows/publish.yml`; principais arquivos: `content_engine.py`, `carousel_renderer.py`, `publisher.py`, `motor_guard.py`.
- Contrato original: ciclo de um post por dia, alternância IMAGE/CAROUSEL, pesquisa de janela e fallback 19:00 quando dados de audiência não forem utilizáveis; sem duplicação e sem trocar de perfil.

## Último feedback humano — prioridade máxima
- Em 18/11, o usuário **rejeitou visualmente o carrossel de seis artes do dia**, embora o CI e verificações técnicas tivessem sido aprovados.
- Exigência para redesenho: direção de arte premium, clean, sem aparência genérica/de IA; hierarquia visual, textos, respiro, alinhamento, simetria óptica, proporções, leitura no celular e marca CAPTAPRONTO discretamente integrados; sem contadores de páginas decorativos.
- Não confundir `QA técnico PASS`, `refresh_request=COMPLETED` e `aprovado visualmente pelo usuário`: são estados diferentes. O campo `status=COMPLETED` em `content/refresh_request.json` indica a geração técnica anterior, **não aprovação atual das artes**.
- Não publicar, excluir, republicar nem reativar a arte rejeitada sem reconstrução e verificação do fluxo.

## Estado verificado no GitHub
- Commit técnico anterior `0a4e2d1ca9ecd2e5586e2a7143f24943a5ba139f` (verificação readback da Meta; sem publicação nessa implantação).
- GitHub Actions run `44299441623`: job `publish` = success; testes técnicos executados; etapa `Executar publisher` = **skipped**. Logo não há prova de publicação real nesse run.
- `content/queue.json` tinha `captapronto-2026-11-18-001` com `enabled=true`, `media_type=CAROUSEL`, seis URLs, horário 19:00 BRT; havia risco de publicar arte rejeitada.
- Correção de segurança executada no commit `9adcd9dcb97f9bc5550948b4964a2d65afe37f9e`: somente item de 18/11 passou a `enabled=false`, `status=REJECTED_VISUAL_NOT_PUBLISHED`, `visual_approval=REJECTED_BY_USER`; outras entradas preservadas.
- Leitura posterior de `content/queue.json` confirmou bloqueio. `publisher.py` filtra publicações elegíveis por `enabled=true`; `content_engine.py` reconhece item canônico existente, sem regerar automaticamente a mesma entrada.
- `state/published.json` consultado não traz registro de 18/11; isso **não** substitui consulta autenticada de estado atual da Meta.
- `content/editorial_config.json` escolheu 19:00 por `fallback_sem_dados` após HTTPError no Insights; não chamar o horário de otimizado por evidência.
- A rejeição chegou depois da última alteração de arte anterior; não há evidência de redesign aprovado após esse feedback.

## Próxima etapa segura
1. Preservar bloqueio de 18/11 enquanto as artes estiverem rejeitadas. Não reativar o item pelo simples fato de um CI passar.
2. Redesenhar as seis artes sem mudar arbitrariamente o tema do carrossel (`followup-01`) e seu objetivo editorial; usar julgamento de design sênior e revisão de legibilidade a 360 px, margens, layout e logo.
3. Separar `PREPARED`, `QA_TECNICO_PASS`, `VISUAL_APPROVED` e `PUBLISHED_REMOTE_CONFIRMED`; divergências devem bloquear publicação. Proteções devem ser testadas sem ações destrutivas na Meta.
4. Só após validação do novo material, atualizar mídia/fingerprint, estados, arquivo e fila de forma idempotente. Antes de publicar, reconciliar a conta correta e eventuais publicações remotas existentes.
5. Confirmar execução/resultado diretamente no GitHub e Meta/Instagram; `dry-run` não prova publicação.

## Limites desta passagem
- O link compartilhado `https://chatgpt.com/share/6afd9da4-d60c-83ea-a0d7-29a907c2c291` não foi aberto integralmente pelos leitores externos; contexto recente recuperado do histórico e evidências GitHub, sem alegar leitura completa do chat Work.
- Nenhuma publicação, exclusão remota ou cobrança adicional foi realizada nesta auditoria.
