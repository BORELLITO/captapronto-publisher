# CAPTAPRONTO — Regressão real de copy na prévia de 20/11/2026

## Evidência observada
- GitHub Actions `44616179505` do merge PR #49 gerou **uma imagem IMAGE real** para 20/11/2026, com pauta `preparo-documental`, fonte de escritório CC0 pinada por SHA `wp-54687c82e4` e status `REVIEW_PENDING_NOT_APPROVED`.
- ZIP artifact `14573999163`, 11 membros, CRC íntegro, SHA-256 `ad5bafa89a33e2bbe8cadfa5860528621ad82f0317ece9bf2160788270f970ac`. Hash original JPEG `02fd0c4e27f89e30b6f3e1783c16581287328fd85174106591bcfd42440f0e51`. Preview de 360px com o mesmo estilo geral da referência.
- Conta Meta **não foi tocada**, job `publish` SKIPPED. Público e direitos continuam sem revisão independente.
- Inspeção humana do assistente em JPEG e legenda (diagnóstico, **não aprovação**) encontrou defeito textual `O que você sabe antes de perguntar?.` e blocos de legenda reciclados em todos os temas. A assinatura do rodapé é discreta, porém pequena em 360px. Esta arte anterior não foi publicada e continua sem aprovação.

## Correção
- `scripts/auto_premium.py`: normaliza pontuação de frase terminal `?`/`!`/`.`, evita `?.`, e reutiliza a biblioteca editorial `scripts/auto_premium_narrative.py` já existente para fazer **segundo e terceiro parágrafos específicos do tema**, sem reintroduzir a mesma copy genérica em cada postagem.
- Mantém CTA da marca, fonte, autor, licença declarada, ressalva de fotos ilustrativas, até cinco parágrafos, comprimento limitado e apenas um caption.
- Se tema desconhecido ou microtexto inconsistente, falha em vez de inventar informação.
- Três testes novos verificam o caso real da pergunta, diversidade de todos os 24 temas e recusa de tema não previsto.

## QA e bloqueios
CI do PR e execução real de push da main após merge devem passar. Uma prévia já existente em artifact não é alterada por um patch de código, nem é publicada. Na próxima execução sem postagem, o novo texto deve aparecer no novo pacote. Todos os bloqueios de release persistem: `PUBLISH_HOLD`, `human_approved_only`, `auto_publication.enabled=false`, fila desativada e sem alterações no histórico publicado.
