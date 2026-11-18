# CAPTAPRONTO — fluxo premium canônico (19/11/2026+)

**Fonte única:** `BORELLITO/captapronto-publisher` · `captapronto-one-engine-v1` · `@metodocaptapronto`. Nunca atuar no perfil imobiliário pessoal.

## Objetivo e estado real

Manter **no máximo um post/dia**, intercalando `IMAGE → CAROUSEL → IMAGE` por sequência persistida. Selecionar janela do dia por evidência disponível; `19:00` é fallback, não regra fixa. Se a mídia não atender à barra premium, **pular o dia com segurança**: não reciclar antigas artes nem alegar postagem executada.

O motor cria **briefing inédito** com rotação de temas reais de captação e layout, porém **não consegue transformar briefing em arte premium, nem verificar visualmente texto rasterizado de maneira autônoma**. O aprovador humano precisa realmente visualizar o arquivo final antes de marcá-lo como `HUMAN_APPROVED`. Valores JSON preenchidos por IA ou testes unitários não constituem aprovação.

## Pipeline único

1. `scripts/editorial_brief.py` produz `reports/editorial_brief.json`, com tema diverso e layout definido por seed reprodutível. Nada é publicado aqui.
2. Direção de arte prepara uma ou 5–6 imagens **originais**, coerentes, em JPEG 2160×2700, na pasta `content/approved_media/YYYY-MM-DD/`. O gerador antigo fica restrito a dry-run.
3. `scripts/premium_preview.py` cria uma folha de contato em escala mobile de 360 px em `reports/`. Revisão real exige checar legibilidade, geometria, contraste, proporções, alinhamento, grid, tipografia e marca (pequena/transparente/sem `06/06`). O preview **não** aprova conteúdo.
4. Auditoria editorial: uma ideia por post; texto completo, natural, coerente; uma legenda complementar para a publicação inteira; nenhum número/dado factual inventado, promessa financeira ou afirmação não verificada. Função de captador distinta das atividades do corretor; respeitar privacidade e direitos de imagem.
5. Após aprovação visual explícita, registrar em `content/approved_batches/YYYY-MM-DD.json`: `date`, `post_id`, `batch_id`, `media_type`, `expected_sequence`, `caption_count=1`, `slide_files` com SHA do blob Git, `caption`, `editorial` (inclui `topic_id`, `layout_id`), `human_review`, `design_qa`, `factual_review`, `status=HUMAN_APPROVED`. A aprovação deve corresponder às **exatas artes e legenda**; modificações exigem nova revisão.
6. O único workflow GitHub em `.github/workflows/publish.yml` valida arquivos/hash/dimensão/origem, proíbe repetição de arte, tema e composição recentes, escolhe o horário, confere a Meta somente leitura, prepara as URLs Cloudinary e publica apenas no dia/conta certos.
7. `publisher.py` confirma ID e permalink remoto antes de marcar como `PUBLISHED`. Em dúvida sobre CREATE anterior, preservar estado `VERIFY_PENDING`; não repetir publicação nem apagar remoto sem reconciliação. O ledger/manifesto e o histórico são permanentes.

## Ordem de persistência e recuperação (corrigido em 18/11)

- **PREPARED NÃO é PUBLISHED:** o estágio salva mídia/fingerprint na fila, mas não avança `content/editorial_state.json`. Se o post não entrar no ar, ele não consome a alternância.
- Somente após `GET` autenticado de permalink/ID público no Instagram, o Publisher grava `state/published.json`, atualiza o manifesto para `PUBLISHED`, e então registra sequência e histórico editorial.
- Se o ledger remoto confirmado estiver à frente do histórico devido a interrupção de gravação, o cálculo de sequência recupera apenas postagens com `verified=true` e ID presente na fila; conteúdo preparado, falhado ou rejeitado não é contabilizado.
- O briefing procura até 31 datas livres, sem alterar o histórico nem criar posts duplicados; lotação gera relatório `NO_FREE_DATE`, não quebra o workflow.
- `drive_folder_id` é opcional nos lotes novos. Arquivo não sincronizado registra `NOT_CONFIGURED` ou `PENDING_VERIFICATION`; jamais presume backup no Google Drive sem prova externa.
- Os testes em pull requests usam a próxima data livre, não uma data histórica fixa. São testes **sem token Meta e sem publicação remota**.

## Checklist mínimo das novas artes

- **Área segura:** respiro lateral e inferior; toda headline/rodapé/logo afastada de bordas.
- **Hierarquia:** manchete legível, poucos blocos, sem excesso de frases ou emojis.
- **Grid e equilíbrio:** eixo visual coerente, simetria óptica, contraste e pesos tipográficos.
- **Mobile:** ler a 360 px sem dar zoom; revisar cada uma das 1/5/6 lâminas.
- **Identidade:** azul-petróleo, preto, branco/off-white, laranja apenas como acento; logo CAPTAPRONTO pequena e transparente.
- **Originalidade:** outra cena, materialidade, composição e tema; não basta trocar palavras sobre o mesmo fundo.
- **Integridade:** sem deformidades, textos falsos, direitos pendentes, dados privados ou afirmações sem evidência.

## Dicionário de aprovação para novas datas

```json
{
  "human_review": {
    "decision": "APPROVED",
    "review_reference": "referência rastreável da mensagem de aprovação",
    "reviewed_at": "2026-11-19T07:00:00-03:00"
  },
  "design_qa": {
    "mobile_360px": true,
    "text_alignment": true,
    "safe_margins": true,
    "optical_balance": true,
    "proportions_4x5": true,
    "brand_logo": true,
    "spelling": true,
    "rights_review": true
  },
  "factual_review": {
    "status": "VERIFIED",
    "unsupported_claims": false
  }
}
```

Os campos acima são um **exemplo de estrutura**, não autorização preexistente. `review_reference` não deve ser preenchida com texto fictício.

## Validações e limitações

- PR GitHub executa testes, syntax checks, preview e briefing **sem token Meta e sem publicador**.
- `push` na `main` só prepara mídia nova; publicação é evento de agenda ou execução manual expressa.
- Aprovação visual real e evidência factual continuam humanas, portanto **publicação diária autônoma não está garantida** sem integração de um criador de arte premium e revisor confiável.
- O arquivamento automatizado futuro no Google Drive ainda depende da credencial/integração autorizada; arquivos Git/Actions não equivalem a sincronização Drive confirmada.
- Never change `state/published.json`, `state/publishing.json`, IDs Meta ou mídia já publicada apenas para passar um teste.

## Próxima publicação planejada

- **19/11/2026 · IMAGE · sequência 48**, se nenhuma nova publicação alterar o estado.
- Seed atual aponta para `parceria-corretor` com composição `material-macro`.
- Tese: **“Captação e negociação não são a mesma função”**. Explorar responsabilidade de registrar e encaminhar fatos verificáveis, sem atribuir atuação de corretor ao captador.
- **Status:** somente briefing. Ainda não existem arte/legenda final aprovadas nem confirmação de publicação.
