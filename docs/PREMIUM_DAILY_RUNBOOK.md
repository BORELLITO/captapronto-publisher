# CAPTAPRONTO — fluxo premium canônico (19/11/2026+)

**Fonte única:** `BORELLITO/captapronto-publisher` · `captapronto-one-engine-v1` · `@metodocaptapronto`. Nunca atuar no perfil imobiliário pessoal.

## Objetivo e estado real

Manter **no máximo um post/dia**, intercalando `IMAGE → CAROUSEL → IMAGE` por sequência persistida. Selecionar janela do dia por evidência disponível; `19:00` é fallback, não regra fixa. Se a mídia não atender à barra premium, **pular o dia com segurança**: não reciclar antigas artes nem alegar postagem executada.

A partir de 18/11, foi implementado um produtor de **conteúdo e JPEGs inéditos** a partir de fotografias reais com licenças em metadados, progressão editorial de 24 temas e verificações geométricas. **Estado operacional em 18/11/2026: PUBLISH_HOLD para novos lotes automáticos.** A origem/adequação da cena, direitos de personalidade, legibilidade subjetiva e simetria óptica ainda exigem revisão independente. AUTO_QA_APPROVED **não é** HUMAN_APPROVED nem liberação final.

## Pipeline único — modo autônomo

1. O GitHub Actions seleciona um horário candidato e chama `scripts/editorial_brief.py`. O tema usa histórico confirmado e rotação segura de 24 pautas.
2. `scripts/auto_premium.py` consulta Wikimedia Commons e seleciona fotos novas de domínio público/CC0 ou CC BY com atribuição e permissão de adaptação comercial; consulta fonte/autor/licença e evita mídias reutilizadas. Não afirma que a imagem ilustra um imóvel anunciado.
3. `scripts/auto_premium_design.py` compõe um IMAGE ou seis slides CAROUSEL em JPEG 2160×2700. `scripts/auto_premium_narrative.py` oferece texto original específico por tema; logo oficial, área segura, tipografia, hierarquia e cores são verificadas por regras de geometria.
4. Gera-se manifesto datado com SHA Git de cada mídia, direitos, fonte, legenda complementar única e `status=AUTO_QA_APPROVED`. Esse status significa **QA automático verificável**, sem fingir aprovação humana. Lotes `HUMAN_APPROVED` continuam válidos na via alternativa.
5. `scripts/stage_approved_carousel.py` confere formato, integridade, hash, sequência e direitos declarados; para AUTO também exige laudo em `content/visual_reviews/YYYY-MM-DD.json` vinculado ao SHA da arte e legenda, assinado por revisor independente, liberação VERIFY e ID Meta numérico configurado. **Sem esses gates, não faz upload ao Cloudinary.**
6. `publisher.py` revalida os mesmos gates, a conta @metodocaptapronto e seu ID numérico, a ausência de outro post no dia e o horário. Só confirma após receber ID e permalink público. Em CREATE incerto mantém VERIFY_PENDING sem segunda postagem automática.
7. Se Wikimedia, licença, JPEG, Cloudinary, Meta ou GitHub falharem, o motor **não publica** nem recupera templates rejeitados. A programação diária existe, mas o sucesso remoto depende das plataformas externas.

## Testes e aprovação

- Pull requests: testes unitários sem Meta POST, com JPEGs reais simulados e smoke tests de imagens reais abertas no Commons, um IMAGE e um CAROUSEL; artefatos de revisão no GitHub Actions.
- `AUTO_QA_APPROVED`: produto do QA técnico do gerador, **não é** laudo visual independente nem autorização suficiente para Meta POST. O consentimento geral à automação não revoga reprovações de materiais específicos. A emissão do laudo externo deve ser real e assinada por segredo fora do repositório.
- `HUMAN_APPROVED`: só pode ser preenchido quando houver aprovação real e rastreável de fotos e legenda.
- O Drive histórico é privado. A sincronização automática GitHub→Drive ainda não está demonstrada; artefatos locais/GitHub não são backup Drive.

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
- Criador premium automático com testes objetivos está integrado, mas **qualidade estética subjetiva não pode ser inteiramente provada por testes**; failures de dependência bloqueiam o POST em vez de forçar publicação.
- O arquivamento automatizado futuro no Google Drive ainda depende da credencial/integração autorizada; arquivos Git/Actions não equivalem a sincronização Drive confirmada.
- Never change `state/published.json`, `state/publishing.json`, IDs Meta ou mídia já publicada apenas para passar um teste.

## Próxima publicação planejada

- **19/11/2026 · IMAGE · sequência 48**, se nenhuma nova publicação alterar o estado.
- Seed atual aponta para `parceria-corretor` com composição `material-macro`.
- Tese: **“Captação e negociação não são a mesma função”**. Explorar responsabilidade de registrar e encaminhar fatos verificáveis, sem atribuir atuação de corretor ao captador.
- **Status:** somente briefing. Ainda não existem arte/legenda final aprovadas nem confirmação de publicação.
