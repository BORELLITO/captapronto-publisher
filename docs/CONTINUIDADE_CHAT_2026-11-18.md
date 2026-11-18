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
