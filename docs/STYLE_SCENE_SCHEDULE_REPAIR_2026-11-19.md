# CAPTAPRONTO — Correção visual e confiabilidade do agendamento (19/11/2026)

**Escopo exclusivo** `@metodocaptapronto`, motor `captapronto-one-engine-v1`. **Estado de liberação:** `PUBLISH_HOLD`.

## Fontes de verdade e diagnóstico
- O baseline **positivo real** segue sendo **um** carrossel de 18/11/2026 com seis JPEGs e uma aprovação humana. O renderer photo-first, serif, off-white e laranja já estava implementado; não inventar outro motor visual, nem rotular seis slides como seis aprovações.
- O rascunho real do GitHub Actions `44601062590`, data editorial 20/11, passou na QA geométrica, porém selecionou **"Traditional Gurung house in the lap of high hill"** (WordPress Photo Directory `https://wordpress.org/photos/photo/873632438c/`) para a mensagem **"Nem todo silêncio pede insistência"**. Isso demonstra que a foto não é adequada ao contexto urbano/profissional mesmo com full-bleed, boa tipografia e hash. Decisão: **DIAGNÓSTICO DE RISCO VISUAL, NÃO JULGAMENTO HUMANO NEM APROVAÇÃO**. JPEG exact SHA-256 `49ef4b5acbe5d1c2b3e6dbd2485c56240ebe2820ab3a1cf0d8fb6850612bab6c`. Origem mantida, adicionada à quarentena do Style Lock.
- Causa: `eligible_sources()` exigia apenas palavra genérica *house/home/residential* para quase todos os temas. Filtro profissional forte era aplicado só a `promessa-preco`.
- Correção: exigir **expressão de cena profissional específica para todos os temas**, rejeitar títulos sobre casas rurais/tradicionais, turismo, montanhas e panoramas e preservar o filtro de duplicação de mídia e o histórico de rascunhos. **Nunca ampliar falsamente uma licença.** Se as fontes realmente adequadas acabarem, o motor retorna `STYLE_SOURCE_VETO_NO_PREVIEW` e não posta.

## Incidente do job schedule
- GitHub Actions `44598476707` e `44599788640` falharam na última etapa `Salvar fila e estados`, com `git push` rejeitado por `main -> main (fetch first)`. Execuções disparadas por cron tinham feito checkout antes de commits recentes alterarem a `main`. O script anterior repetia o MESMO push três vezes sem fetch nem rebase; produzia três falhas desnecessárias.
- Correção segura: `scripts/persist_runtime_state.sh` substitui o bloco inline: (1) **se não existir nenhuma alteração de estado**, sai com sucesso e não faz push de commit antigo; (2) se existir alteração, cria commit apenas com `state/`, `content/`, `archive/`; (3) `git fetch origin main`, `git rebase origin/main`, e **push normal sem force**; (4) em conflito de arquivo, **falha fechada** sem sobrescrever o histórico remoto; (5) se ocorrer nova corrida durante push, repete fetch/rebase de forma limitada, nunca faz `--force`.
- No job de `push` de CI não há alteração de estado, então nenhum push extra deverá ocorrer. Não altera cron, permissões, chaves, Meta, publicação, registros históricos ou fila.

## QA e critérios de aceite
- Teste real negativo: mesma fonte WordPress e hash do run `44601062590`, tanto por quarentena de ID/URL quanto pelas palavras de cena.
- Testes negativos: rural, montanha, vilarejo, panorama, notebook e casas sem contexto, para diferentes temas; positivos: fachada residencial moderna, reunião profissional, escritório imobiliário.
- Testes com Git temporário **offline**: checkout obsoleto sem mudanças; commit concorrente em arquivo diferente (rebase + fast-forward conserva ambos); conflito no mesmo `state/published.json` não faz push; workflow usa o script protegido.
- `PUBLISH_HOLD`, `human_approved_only`, `auto_publication.enabled=false` são intocáveis. Nenhum novo JPEG aprovado ou publicação legítima foram fabricados.
- CI de PR verde e job de publicação ignorado. Após merge, verificar `push` real da `main` e próximo cron para confirmar correção de persistência em produção (não confundir teste de Git local com execução schedule confirmada).

## Limites
Esta é uma filtragem lexical rigorosa baseada em metadados, **não** uma medição confiável da relação semântica imagem/pauta, qualidade estética, legalidade nem prevenção universal de repetições visuais. Ela evitará os casos negativos conhecidos, mas poderá reduzir o número de fontes disponíveis; a política correta é bloquear com evidência, não forçar foto qualquer. A publicação automática permanece NO-GO até avaliação independente real, direitos e ciclo Meta autorizado.

## Checkpoint validado após merge
- PR #45 integrado na main pelo squash commit `cb411013bb381fc25cc246301622ee94bc74377c`.
- GitHub Actions PR `44605656059`: **206/206 testes concluídos com sucesso**, incluindo sete novos testes offline. Jobs `publish` e prévia manual ignorados no PR.
- Execução real `push` da main `44606285037`: `publish` job **success** (verificação operacional), nenhum erro de etapa; o editor autônomo continua `PUBLISH_HOLD`.
- **Próximo ensaio seguro:** o próprio commit desta seção inicia o job isolado `preview_manual` pelo marcador de commit `chore(creative): kickoff review candidate [no-post]`. Esse job não recebe tokens Meta e só produz material diagnóstico para 20/11; o job `publish` é explicitamente ignorado. Não significa autorização de publicação.
