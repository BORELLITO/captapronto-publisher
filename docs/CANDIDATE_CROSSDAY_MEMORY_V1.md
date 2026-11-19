# CAPTAPRONTO — Memória anti-repetição entre dias (19/11/2026)

**Projeto exclusivo:** `BORELLITO/captapronto-publisher` / `@metodocaptapronto`.

## Lacuna comprovada
O Style Lock do preview foi integrado à main antes desta alteração e já usa seis JPEGs históricos de **uma** publicação/carrossel aprovado em 18/11, vetos de origem e estética, fotografia full-bleed e títulos com serifa. Ele **não tinha histórico durável das propostas não publicadas de dias diferentes**: os runners GitHub Actions são efêmeros. Fotos e textos rejeitados em um artifact podiam voltar depois, mesmo sem entrar no ledger de postagens.

## Implementação
`scripts/candidate_memory.py` carrega **somente leitura** os artifacts privados `captapronto-candidate-*` e `captapronto-preview-privada-*` do GitHub Actions na janela móvel de 45 dias (mais recentes, até 14 relatórios). A consulta é feita pela API autenticada GitHub (permissão específica `actions:read`, sem credencial Meta/Cloudinary). O scanner não extrai arquivos nem executa dados de ZIPs; só lê `candidate.json` com limites e verifica exclusividade da conta/estado `REVIEW_PENDING_NOT_APPROVED`.

O gerador `scripts/daily_creative_preview.py` usa essa memória ANTES de buscar novas fotos: 
- bloqueia título virtualmente idêntico (`SequenceMatcher >= 0.91`) e referência de fonte repetida (IDs e URLs canônicos);
- compara dHash de imagem de origem ao dos artifacts prévios (**distância Hamming até 5**), para impedir algumas cópias renomeadas/cortes aproximados;
- inclui `source_photo_dhash64` e `prior_candidate_artifacts_seen` no novo manifesto;
- mantém o mesmo `PUBLISH_HOLD` e nunca cria fila, assinatura, carimbo de aprovação ou POST.

Se a consulta ou integridade da memória falhar, o motor devolve `CANDIDATE_MEMORY_UNAVAILABLE_NO_PREVIEW`, sem produzir peça potencialmente duplicada. Se houver headline repetida, `REPEATED_EDITORIAL_NO_PREVIEW`; se houver foto similar, `REPEATED_PHOTO_NO_PREVIEW`. Esses estados são diagnósticos, não aprovações.

## Limitações claras
- Sem base de pareamentos independente, não se afirma que dHash/semelhança textual detectam **todas** as repetições ou que o score confere qualidade premium. Revisão editorial real continua obrigatória.
- Memória lê até 14 proposals recentes em 45 dias, não todo o feed histórico. O Style Lock ainda compara com os registros publicados e com vetos conhecidos; imagens de posts antigos sem origem/hash devem continuar sob revisão humana.
- As imagens podem continuar insuficientemente específicas para a pauta; a fonte pode declarar CC0 sem provar todos os direitos. Foto/tema, licença e texto permanecem `PENDING`.
- Não remover ou relaxar `production_approval_gate=human_approved_only`, `auto_publication.enabled=false` nem `PUBLISH_HOLD` em razão deste resultado.

## Evidências aceitas
CI do PR com testes reais de leitura ZIP em memória, rejeição de outra conta, repetição de título, URL já vista, dHash repetido, falha da API e ausência de mutações em queue/ledger. A prova da consulta **em um runner real agendado**, com arte realmente nova, ainda exige uma execução separada e inspeção do artifact. Se o API retornar erro, esse é um problema operacional a corrigir, não motivo para desligar o veto.

## Rollback
Reverter apenas `scripts/candidate_memory.py`, seus testes, integração ao preview e permissões mínimas `actions:read` no workflow; preservar o Style Lock existente e todas as evidências/arte aprovada.
