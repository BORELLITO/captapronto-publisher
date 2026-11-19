# CAPTAPRONTO — Diagnóstico local de pixels CLIP V1

**Escopo:** captapronto-one-engine-v1, @metodocaptapronto. Nenhuma outra conta, motor ou credencial.

## Decisão e custo

- A API GitHub Models foi encerrada em 30/07/2026 e não deve integrar novos workflows. Fonte: https://docs.github.com/en/github-models
- Preferida análise local sem API comercial: FastEmbed 0.9.1 + ONNX CPU, par de modelos Qdrant/clip-ViT-B-32-vision e Qdrant/clip-ViT-B-32-text, usando pesos de licença aberta. Referência: https://qdrant.tech/documentation/edge/edge-fastembed-embeddings/
- Dependência fica isolada em requirements-visual-qa.txt e **não** é instalada na execução do publisher. A CI PR consulta fotografias reais, salva JPEGs de origem e compara suas características visuais com cenas pertinentes/riscos. Cache opcional dos modelos via actions/cache@v4.
- O algoritmo opera somente sobre pixels decodificados da fotografia de origem; os slides renderizados, sua tipografia e marcas ainda requerem auditoria separada. Nenhuma fonte de direitos de personalidade é inferida de CLIP.

## Relatório real inicial (GitHub Actions PR #21, run 44423560182)

Modelo CLIP carregou em GitHub-hosted CPU, sem chave paga, e inspecionou quatro fotografias. Em todos os quatro casos, a similaridade com a cena-alvo superou os riscos genéricos, portanto **flagged=0 não indicou qualidade**. As quatro fotos foram abertas/inspecionadas separadamente:

- imagem de post único: escritório de programação com telas, incompatível com uso editorial pretendido;
- primeiro slide fotográfico do carrossel: placa em madeira com "Welcome";
- segundo: porta monumental em Lisboa (Portugal);
- terceiro: cadeado em porta de celeiro.

IDs/links de origem constam do JSON reports/auto_live_smoke/visual_pixel_probe.json no artefato de CI, junto com SHA-256 das imagens. O diagnóstico sempre registra **DIAGNOSTIC_ONLY_NEVER_AUTO_APPROVED**, can_publish=false, can_sign_visual_release=false. Isso não é prova de identidade, direitos ou estética aprovada.

## Correções e regressões

- Adicionados prompts de risco explícitos (estação de programação, placa Welcome, fachada histórica e cadeado de celeiro).
- Adicionada inspeção secundária **independente do pixel** por título: casos historicamente rejeitados são sinalizados por metadados, mesmo quando CLIP tem baixa sensibilidade. Essa inspeção não pode conferir os pixels nem conceder aprovação.
- O seletor Openverse bloqueia títulos contendo Welcome, barn, lock, Lisbon/Portugal e estação de programação. Em caso de acervo insuficiente, **não** se publica nada.
- Testes sintéticos cobrem a comparação vetorial, SHA de arquivos reais, travessia de diretório, categoria desconhecida, relatório sem assinatura ou autoliberação e casos de regressão. **Testes sintéticos não equivalem à prova de qualidade dos embeddings reais.**

## Próximos gates

1. Calibrar o classificador usando conjunto real de JPEGs aprovados e reprovados, com classes e limiares validados; os dados disponíveis ainda não demonstram taxa aceitável de falsos positivos/negativos.
2. Inspecionar **imagem final renderizada**, inclusive ortografia, texto visível em 360 px, logos, marcas, pessoas e direitos de personalidade com provas verificáveis. O CLIP nesta implementação não faz OCR nem inspeção jurídica.
3. Disponibilizar a revisão em um agente independente com credencial/assinatura separada e testes adversariais; só então considerar mudança de release_state. Até lá, manter auto_publication.enabled=false, release_state=PUBLISH_HOLD, production_approval_gate=human_approved_only.
4. Preservar última postagem confirmada de 18/11, sequence 48, o ledger e a identidade numérica Meta já fixada.

## Evidência após calibração de risco e seleção positiva

- Run #44424439546: 95 testes; CLIP CPU no runner com 4 fotos reais; marcou 2 de 4, incluindo uma estação de programação e porta de elevador. O modelo deixou passar foto de porta comercial com PUSH; a fonte foi bloqueada pelo seletor de metadados.
- Run #44425199674: 95 testes; nova amostra trouxe caderno/escrita, porta residencial, entrada vista do interior e vista aérea de casa com piscina. CLIP marcou 2 de 4; faltou comprovar o alinhamento final e inspecionar texto/marcas nos slides.
- O seletor agora exige pistas positivas da cena (ex.: front door ou residential door para categoria porta; notebook/paper/pen para categoria escritório). Isso reduz casos turísticos, mas pode esgotar o acervo. Se o acervo faltar, bloquear a publicação, nunca contornar a revisão.
- **Não existe critério de aprovação automática validado**: mesmo quando as similaridades parecem favoráveis, o status fica REVIEW_REQUIRED. Resultados não demonstram sensibilidade/precisão suficientes para aprovar produção diária.

## Segurança do workflow

O novo código executa exclusivamente na verificação de PR, sem acesso à chave CAPTAPRONTO_VISUAL_RELEASE_HMAC_KEY, sem token Meta ou Cloudinary e sem acesso a recursos de publicação. Falha de modelo/rede é **UNKNOWN**, nunca PASS. O relatório não contém nem simula aprovação externa. Nenhum novo POST foi autorizado por este módulo.
