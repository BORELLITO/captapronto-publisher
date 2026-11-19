# CAPTAPRONTO — primeiro candidato real gerado sem intervenção (19/11/2026)

**Conta:** @metodocaptapronto · **motor:** captapronto-one-engine-v1 · **data da proposta:** 20/11/2026 · **post:** captapronto-2026-11-20-001.

## Evidência operacional
- PR #35 integrado: https://github.com/BORELLITO/captapronto-publisher/pull/35
- Squash commit exato da main: `49c07ecbe616203f55357bcd05353619ced70caf`, assunto `chore(creative): kickoff review candidate [no-post]`.
- Job do GitHub Actions **real**: run `44539565341`, `Gerar prévia privada sem Meta=success`, `publish=SKIPPED`, `verify_pr=SKIPPED`. O job não possuía tokens Meta/Cloudinary nem privilégios para publicar.
- Saída do gerador: `REVIEW_PENDING_NOT_APPROVED` em `captapronto-2026-11-20-001`, formato IMAGE, um JPEG final 2160×2700 + thumbnail 360×450, legenda complementar e `candidate.json` com hashes SHA-256.
- GitHub Actions artifact id `14537872055`, nome `captapronto-preview-privada-44539565341`, 616.139 bytes ZIP bruto após download; CRC sem erros.
- SHA-256 do ZIP `127576e0493781b7a893959482fafc96789afa68d7fb419e4681f0259c124e85`.
- SHA-256 do JPEG original `0780c1d9fa42373a880e633a5ee638704cddda92c29d220b19568daee5af20db`.
- SHA-256 da miniatura mobile `c56ed08740fd746e3453afa0bb4d1b6b9f0252b0a1d9c82b3733d47e326001d0`.
- SHA-256 da legenda exata `72df175db2467e033405f8802b41a06b5e3fc4a11975121f47a192b47be7165a`.
- Arquivo preservado em Drive PRIVADO (shared=false; owner only) no diretório existente CAPTAPRONTO Publisher: ID `1h_ekF6RkkgVswvMNqjrsUnUWsMRUf89R`, `QA_DRAFT_NOT_APPROVED__2026-11-20__github_run44539565341.zip`, com re-download e **SHA-256 byte a byte idêntico** ao ZIP original.

## Fonte fotográfica — evidência distinta de revisão
- A proposta usou a página oficial WordPress Photo Directory: https://wordpress.org/photos/photo/632620a981/ , descrita como `writing text, random text, text, paper, notebook, pen`, por David Chandra Purnama.
- A página declara **CC0** (atribuição não obrigatória); exibe 4624×2604 de origem e recomenda conferir direitos e legislação local. **Isso comprova a declaração do provedor, não titularidade, direitos de personalidade ou veracidade da cena.**
- Diagnóstico visual da arte final: texto português e identidade `CP CAPTAPRONTO` legíveis em 360px, sem corte evidente. Lado esquerdo mostra **anotações manuscritas genéricas em inglês**, apenas analogia a estimativas; **adequação foto-pauta ao assunto preço de imóvel é fraca/indireta**. Pode parecer material genérico, exigindo validação criativa real antes de publicação.
- Os dados `caption_draft` não afirmam estatísticas, preço, cliente ou imóvel específico, mas a chamada `Link na bio` e qualquer adequação factual contextual ainda não foram verificados remotamente.
- Este é um **diagnóstico do assistente**, não uma avaliação independente e não se converte em rótulo positivo/negativo para a matriz de calibração.

## Garantias
`can_publish=false`, `can_stage=false`, `can_sign_visual_release=false`; `PUBLISH_HOLD` preservado. Sem post remoto, sem alteração da fila de produção ou do ledger. Não alterar a identidade visual canônica do post de 18/11.

## Acompanhamento autônomo
Task ChatGPT independente criada: `CAPTAPRONTO • QA diária`, ID `Automation_9a3291a466088191bc3838f0f83ec560`, verificação às 10h30 BRT (início 20/11). A tarefa monitora o GitHub e reporta apenas anomalias, não assina avaliações nem publica. O disparo das 08h10 continua no próprio GitHub Actions, sujeito às limitações de agendamento.

## Próximas dependências
1. Refinar a seleção de fotografias por **vínculo semântico específico com a pauta**. Nomes/títulos de fonte e resolução não constituem prova de adequação. Validar candidatos reais com amostras humanas rotuladas, não CLIP sozinho.
2. Auditar direitos, originalidade, tipografia, pauta e legenda de um conjunto representativo IMAGE+CAROUSEL com hashes fixos.
3. Somente liberar um pipeline de publicação autônoma após critérios independentes verificáveis e ensaio de post real aprovado. Não converter sucesso do gerador em autorização de postagem.
