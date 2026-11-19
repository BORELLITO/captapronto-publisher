# CAPTAPRONTO — Intake e revisão cega offline V1 (19/11/2026)

**Motor único:** `captapronto-one-engine-v1`. **Conta única:** `@metodocaptapronto`. **Autopublicação:** `PUBLISH_HOLD`.

## Problema corrigido

O corpus blindado de cinco casos e vinte JPEGs já existia, mas não havia mecanismo que recebesse as decisões de um terceiro sem misturar formatos, substituir hashes ou transformar uma avaliação parcial em autorização de publicação.

O novo módulo `scripts/blind_review_intake.py` registra **pareceres diagnósticos** sob chave SHA-256 derivada dos cinco IDs de caso e seus hashes ordenados. Ele exige mesmo `case_id`, mesmo `media_digest_sha256`, todas as oito verificações e decisões compatíveis com seus resultados.

## Fluxo operacional sem custos e sem rede

1. Gere o pacote de imagens com os dois ZIPs privados no mesmo diretório controlado (já preparados e verificáveis em Drive). `python scripts/blind_visual_review.py --historical-artifact ... --recent-artifact ...`
2. A execução canônica grava `blind_review_packet.json` e `unsigned_review_template.json` com `packet_fingerprint_sha256`, identidade textual de avaliador vazia e todas as decisões `null`.
3. `python scripts/blind_review_portal.py` gera `reviewer_offline.html`. Abra-o no navegador junto com as miniaturas JPEG. Funciona sem servidor, conexão, token, login ou publicação. No Android, extraia o ZIP antes de abrir o HTML, para preservar os caminhos relativos das imagens. A interface não expõe quais casos foram aprovados ou rejeitados historicamente.
4. Quem efetivamente fizer a revisão seleciona `SUITABLE`, `NEEDS_REVISION`, `UNSUITABLE` ou `ABSTAIN`, marca os oito critérios, descreve problemas e inclui referência e prova externa. O botão apenas **baixa um JSON local não assinado**.
5. O responsável apresenta o JSON ao comando `python scripts/blind_review_intake.py --packet <arquivo> --response <json> --output reports/.../resultado.json`. O módulo rejeita alteração de hashes, casos duplicados, pacote incompleto com decisão preenchida, datas sem timezone, vereditos contraditórios, ausência de motivos ou autodeclarações `SELF_ATTESTED`.
6. O relatório identifica problemas por case_id e os organiza em prioridades **P0** (afinidade foto-pauta, plausibilidade, cortes, legibilidade) e **P1** (logo, composição, repetição e aparência premium). **Nenhum desses campos significa inspeção legal ou autorização de release.**

## Gate crítico

- Parecer com referência de avaliador e `reviewer_proof` ainda é apenas uma **alegação fornecida no formulário**. O motor não consegue confirmar sozinho a identidade/independência do avaliador. O status permanece `REVIEW_SUBMITTED_BUT_NOT_INDEPENDENTLY_VERIFIED`.
- Os 20 JPEGs completos são necessários para aceitar decisões. No CI do PR apenas seis previews locais estão presentes; por isso a execução cria formulário de demonstração em modo **incompleto** e bloqueia exportar qualquer julgamento.
- O formulário HTML verifica os hashes reais dos JPEGs 360×450 no disco antes de abrir e nunca recarrega imagens de sites externos.
- Um `SUITABLE` exige **oito verificações verdadeiras**; um `NEEDS_REVISION`/`UNSUITABLE` exige uma falha concreta e explicação. Dados ausentes ou incoerentes não são aceitos.
- `review_input_is_not_a_release=true`, `release_signature_sha256=null` e `can_publish=false` continuam invariantes. Nenhuma HMAC é criada, nenhuma fila/estado de publicação é alterado, nenhuma chamada à Meta/Cloudinary é feita.
- Não estimar precisão, FPR/FNR ou threshold de liberação com cinco casos e apenas um aprovado independentemente.

## Evidências e próximos critérios

Aprovação humana histórica da publicação 18/11 ainda é **uma única decisão**. As simulações rejeitadas por auditoria interna e as não rotuladas não se tornam negativas humanas automaticamente. O backlog derivado do parecer futuro somente será tratado como diagnóstico até confirmar proveniência e confrontar pauta, fatos e direitos reais.

**Rollback:** revert versionado do PR de intake; não excluir ou modificar conteúdos remotos nem destruir o corpus SHA-256, o ledger e o pacote privado no Drive.

## Checkpoint operacional — PR #31 (19/11/2026)

- PR #31 integrado na `main` em `349f6c0f309a5c8aff7df98792b735c331dd6ea3`.
- GitHub Actions run `44519759332`: **162 testes unitários aprovados**, `verify_pr` concluído com sucesso, job `publish` ignorado.
- O runner confirmou `BLIND_REVIEW_INTAKE: NO_REVIEW_SUBMITTED` e `BLIND_REVIEW_PORTAL: LOCAL_HTML_CREATED_NO_REVIEW`, com apenas seis JPEGs locais (pacote incompleto no CI, fail closed).
- Foi montado separadamente, **sem rede e sem publicação**, pacote completo `CAPTAPRONTO_REVISAO_MOBILE_V1_20_JPEGS_VERIFICADOS.zip` com **20 originais JPEG 2160×2700**, 20 thumbnails JPEG 360×450, 5 contact sheets, manifesto e formulário vinculados aos hashes. SHA-256 do ZIP: `675ae3d76c06a456bdb7a047adb7a3df6c0171992c102d854c50ac393902633c`; 50 entradas, ZIP CRC válido; tamanho 13.414.103 bytes.
- O HTML do pacote completo foi derivado da mesma versão emitida pelo CI, adaptando apenas o payload do pacote completo e adicionando links locais para os arquivos JPEG originais. Um erro de incompatibilidade da primeira montagem foi detectado no navegador, corrigido e testado por regressão no projeto.
- **Teste de interface:** Chromium headless carregou o HTML via `page.set_content`, apresentou 5 casos e 20 elementos de imagem, habilitou a exportação e gerou um JSON **fictício de teste** com cinco `ABSTAIN`, assinatura `null` e fingerprint correto. Teste de sintaxe JavaScript passou em Node 22. A abertura `file://` foi bloqueada pela política do navegador da sandbox, então **a navegação Android real não foi validada**. Os paths relativos e bytes dos 20 originais/20 thumbnails foram verificados isoladamente.
- O ZIP completo **está entregue na conversa e preservado no Drive privado**: arquivo ID `11QUaY3oXrzEIZ3P3hT7BBpW0gK2FhF8X` na pasta oficial CAPTAPRONTO Publisher (`1IVh2t6ddQSb14GyY8FnXJ0NuAuZ7voSX`). Google Drive informou `shared=false` e tamanho 13.414.103 bytes. Re-download pelo conector realizado; SHA-256 `675ae3d76c06a456bdb7a047adb7a3df6c0171992c102d854c50ac393902633c` igual ao original; ZIP CRC sem erro e 50 membros conferidos. Os dois ZIPs-fonte e o pacote cego anterior continuam preservados no Drive privado.
- Estado técnico revalidado após merge: `@metodocaptapronto`, motor único, `auto_publication.enabled=false`, `PUBLISH_HOLD`, `human_approved_only`, fila sem ativos, ledger 47 registros, sem post de 19/11. **Avaliação independente continua pendente e não foi simulada.**
