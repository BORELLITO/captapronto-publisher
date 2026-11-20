# CAPTAPRONTO — recibo remoto histórico autenticado (20/11/2026)

## Escopo e decisão
- Motor: `captapronto-one-engine-v1`; destino exclusivo `@metodocaptapronto`; nenhum perfil paralelo, mídia nova, alteração de legenda, exclusão ou retomada de publicação.
- Origem histórica: `state/published.json` + `content/approved_batches/2026-11-18.json` + `state/publishing.json`, recuperados da `main` e comparados aos dados GET atuais. O lote histórico é `HUMAN_APPROVED`, 6 slides, UMA legenda; fontes de aprovação de versões rejeitadas anteriores não são equivalentes.
- Política na auditoria: `auto_publication.enabled=false`, `release_state=PUBLISH_HOLD`, `production_approval_gate=human_approved_only`, fila sem post habilitado.

## Implementação, testes e fontes de verdade
- [PR #62](https://github.com/BORELLITO/captapronto-publisher/pull/62) incorporada como commit **`1c10c6682271868c2bd50b1df82835670b53af62`**.
- Arquivos introduzidos: `scripts/meta_remote_receipt_reconcile.py` (GET exato, somente leitura), `tests/test_meta_remote_receipt_reconcile.py` (casos positivos e negativos sem rede), passo read-only e artifact dentro do workflow existente `.github/workflows/publish.yml` — nenhuma rotina Meta POST foi alterada.
- [CI da PR #44669841131](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44669841131): **267 testes OK**, `publish` SKIPPED em pull request.
- [Execução real da main #44670091694](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44670091694): job concluído SUCCESS, **267 testes OK**, verificação numérica do Instagram via `GET /me/accounts`, mais `GET /18155161003555138` autenticado com token do projeto. Publisher real: `NO_APPROVED_BATCH` e `Nenhum post pendente para publicar`. Mensagens `PUBLISHED_CONFIRMED: ... /mock/` dentro de logs de testes são apenas fixtures.

## Prova do GET real (não é mock)

| Campo | Valor retornado e comparado |
| --- | --- |
| `status` | `REMOTE_RECEIPT_MATCH` |
| `post_id` | `captapronto-2026-11-18-001` |
| IG numérico do token | `17841428090324231` (match único, conta exata) |
| media ID | `18155161003555138` |
| username | `metodocaptapronto` |
| permalink | `https://www.instagram.com/p/Df5HVD-GpQm/` |
| media type | `CAROUSEL_ALBUM` |
| timestamp UTC | `2026-11-18T18:08:48+00:00` |
| checkpoint | `2026-11-20T03:48:10.087786+00:00` |
| status de lançamento | **`PUBLISH_HOLD`**; `can_publish=false`; `can_stage=false` |

- Artefato privado [`captapronto-meta-receipt-readonly-44670091694`](https://github.com/BORELLITO/captapronto-publisher/actions/runs/44670091694), artifact ID **`14599473490`**, ZIP **678 bytes**; SHA-256 do ZIP **`6fbc554c78f29a0f1898186f3ef54106d6e7fb244deb534620fcb8e7e89d4a9f`**. Conteúdo único `meta_remote_receipt_2026-11-18.json`, CRC ZIP integral; nenhum token, `access_token`, `META_ACCESS_TOKEN`, `Bearer` ou prefixo `ghp_` no relatório.
- O script grava apenas `reports/meta_remote_receipt_2026-11-18.json` como evidência local da execução, arquivada privadamente. **Não** edita ledger, fila, aprovação, painel Meta nem manifesto de mídia. A consulta GET correspondeu exatamente ao recibo do lote histórico. O teste não prova que os 47 registros históricos ainda estão online.

## Efeito, risco residual e rollback

**Resultado P1 CP-P1-21: RESOLVIDO para o post de 18/11**, agora há leitura real autenticada de ID/conta/data/formato/permalink. Não é aprovação visual ou de direitos das candidatas de 20/11 e 21/11; não cria autorização de postagem. `PUBLISH_HOLD` continua obrigatório.

Limitações restantes: biblioteca possui apenas 3 fotografias pinadas para revisão, carrossel sem seis fontes adequadas, resultado de direitos de personalidade/marca pendente, laudo visual independente/HMAC por mídia futura indisponível, branch protection/rulesets privado sem enforcement obrigatório. `content/cycle_reset.json` ainda mantém snapshot legado de 17/11: não usar como último post confirmado nem como pré-aprovação. Não reescrever esse arquivo antes de reconciliação dos outros campos.

**Rollback:** revert da PR #62 por outra PR com CI, sem reescrever recibo, histórico, approvals ou mídia remota. A evidência de GET é histórica e válida apenas no instante verificado; execução futura precisa consultar Meta novamente se depender de estado vivo.

**Próximo passo único:** usar o resultado remoto reconciliado para preparar uma **nova arte IMAGE original** com fonte fotográfica identificada, licença e direitos revisados e inspeção final 2160×2700 + 360×450; somente após aprovação da versão exata considerar publicação. Nenhuma publicação foi realizada nesta etapa.
