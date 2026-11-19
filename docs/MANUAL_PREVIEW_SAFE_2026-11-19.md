# CAPTAPRONTO — Execução manual segura de prévia (19/11/2026)

**Somente @metodocaptapronto.** Este controle **não publica**.

## Uma ação no celular ou no PC
1. Abrir [CAPTAPRONTO Publisher — Actions](https://github.com/BORELLITO/captapronto-publisher/actions/workflows/publish.yml).
2. Selecionar **Run workflow** (Executar fluxo de trabalho), branch **main**.
3. Marcar **Gerar somente a prévia privada de amanhã (NUNCA publica)**.
4. Deixar **Validar a fila sem publicar** no padrão `true`; clicar em **Run workflow**.
5. Ao terminar, abrir a nova execução, ir a **Artifacts**, baixar `captapronto-preview-privada-<run_id>` e verificar `latest_status.json`.

Se o pacote contiver `YYYY-MM-DD/candidate.json`, os JPGs `slide_*` e `mobile_*`, existe um rascunho para revisar. **Não publicar nem aprovar o pacote só porque o job ficou verde.** Se o status indicar `SOURCE_UNAVAILABLE_NO_PREVIEW`, falta fonte fotográfica, não é conteúdo aprovado.

## Segurança comprovável
O novo job `preview_manual` usa somente `contents: read`, instala Pillow, executa `motor_guard.py` e o gerador existente. Não recebe `META_ACCESS_TOKEN`, nem Cloudinary, nem chave de revisão, e não executa `publisher.py`. O job `publish` é explicitamente ignorado para esse comando, **mesmo que alguém altere o campo `dry_run`**. A agenda matinal antiga de preparação continua ativa.

O arquivo de prévia contém imagens e legenda provisórias, fontes e hashes, com `can_publish=false`, `can_stage=false`, `can_sign_visual_release=false`. A aprovação humana visual, coerência de cena, direitos e factualidade continuam pendentes.

A produção remota real da nova proposta **só se comprova após um workflow manual terminar e o artefato ser inspecionado**. CI do PR só comprova isolamento e código; não indica arte produzida. Sem custo de API de imagem, apenas limites de GitHub Actions e fontes de licença livre.

## Próximo portão
Revisar o **primeiro** IMAGE real. Só depois planejar a reserva de sete posts (o motor ainda não atualiza a sequência editorial com rascunhos não publicados; gerar sete hoje repetiria o formato). Não relaxar PUBLISH_HOLD.
