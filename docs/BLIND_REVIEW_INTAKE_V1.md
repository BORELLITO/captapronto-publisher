# CAPTAPRONTO — Intake e revisão cega offline V1 (19/11/2026)

**Motor único:** \`captapronto-one-engine-v1\`. **Conta única:** \`@metodocaptapronto\`. **Autopublicação:** \`PUBLISH_HOLD\`.

## Problema corrigido

O corpus blindado de cinco casos e vinte JPEGs já existia, mas não havia mecanismo que recebesse as decisões de um terceiro sem misturar formatos, substituir hashes ou transformar uma avaliação parcial em autorização de publicação.

O novo módulo \`scripts/blind_review_intake.py\` registra **pareceres diagnósticos** sob chave SHA-256 derivada dos cinco IDs de caso e seus hashes ordenados. Ele exige mesmo \`case_id\`, mesmo \`media_digest_sha256\`, todas as oito verificações e decisões compatíveis com seus resultados.

## Fluxo operacional sem custos e sem rede

1. Gere o pacote de imagens com os dois ZIPs privados no mesmo diretório controlado (já preparados e verificáveis em Drive). \`python scripts/blind_visual_review.py --historical-artifact ... --recent-artifact ...\`
2. A execução canônica grava \`blind_review_packet.json\` e \`unsigned_review_template.json\` com \`packet_fingerprint_sha256\`, identidade textual de avaliador vazia e todas as decisões \`null\`.
3. \`python scripts/blind_review_portal.py\` gera \`reviewer_offline.html\`. Abra-o no navegador junto com as miniaturas JPEG. Funciona sem servidor, conexão, token, login ou publicação. No Android, extraia o ZIP antes de abrir o HTML, para preservar os caminhos relativos das imagens. A interface não expõe quais casos foram aprovados ou rejeitados historicamente.
4. Quem efetivamente fizer a revisão seleciona \`SUITABLE\`, \`NEEDS_REVISION\`, \`UNSUITABLE\` ou \`ABSTAIN\`, marca os oito critérios, descreve problemas e inclui referência e prova externa. O botão apenas **baixa um JSON local não assinado**.
5. O responsável apresenta o JSON ao comando \`python scripts/blind_review_intake.py --packet <arquivo> --response <json> --output reports/.../resultado.json\`. O módulo rejeita alteração de hashes, casos duplicados, pacote incompleto com decisão preenchida, datas sem timezone, vereditos contraditórios, ausência de motivos ou autodeclarações \`SELF_ATTESTED\`.
6. O relatório identifica problemas por case_id e os organiza em prioridades **P0** (afinidade foto-pauta, plausibilidade, cortes, legibilidade) e **P1** (logo, composição, repetição e aparência premium). **Nenhum desses campos significa inspeção legal ou autorização de release.**

## Gate crítico

- Parecer com referência de avaliador e \`reviewer_proof\` ainda é apenas uma **alegação fornecida no formulário**. O motor não consegue confirmar sozinho a identidade/independência do avaliador. O status permanece \`REVIEW_SUBMITTED_BUT_NOT_INDEPENDENTLY_VERIFIED\`.
- Os 20 JPEGs completos são necessários para aceitar decisões. No CI do PR apenas seis previews locais estão presentes; por isso a execução cria formulário de demonstração em modo **incompleto** e bloqueia exportar qualquer julgamento.
- O formulário HTML verifica os hashes reais dos JPEGs 360×450 no disco antes de abrir e nunca recarrega imagens de sites externos.
- Um \`SUITABLE\` exige **oito verificações verdadeiras**; um \`NEEDS_REVISION\`/\`UNSUITABLE\` exige uma falha concreta e explicação. Dados ausentes ou incoerentes não são aceitos.
- \`review_input_is_not_a_release=true\`, \`release_signature_sha256=null\` e \`can_publish=false\` continuam invariantes. Nenhuma HMAC é criada, nenhuma fila/estado de publicação é alterado, nenhuma chamada à Meta/Cloudinary é feita.
- Não estimar precisão, FPR/FNR ou threshold de liberação com cinco casos e apenas um aprovado independentemente.

## Evidências e próximos critérios

Aprovação humana histórica da publicação 18/11 ainda é **uma única decisão**. As simulações rejeitadas por auditoria interna e as não rotuladas não se tornam negativas humanas automaticamente. O backlog derivado do parecer futuro somente será tratado como diagnóstico até confirmar proveniência e confrontar pauta, fatos e direitos reais.

**Rollback:** revert versionado do PR de intake; não excluir ou modificar conteúdos remotos nem destruir o corpus SHA-256, o ledger e o pacote privado no Drive.
