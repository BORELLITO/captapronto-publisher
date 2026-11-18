# CAPTAPRONTO — seleção contextual de fotografias V2

Projeto único: captapronto-one-engine-v1; conta única: @metodocaptapronto. **PUBLISH_HOLD permanece vigente**, sem autorização de Meta POST por esta melhoria.

## Pesquisa e implementação (18/11/2026)

- Wikimedia Commons: fontes anteriores retornaram imagens de galáxia, maquetes e monumentos; o filtro posterior restringiu excessivamente o acervo.
- Openverse API com source=wordpress, license=cc0 e category=photograph: consultas reais retornaram 149 registros para house, 71 para door e 9 para desk (quantidades indexadas, não aprovadas). Consultas e downloads não usaram chave paga. Fontes oficiais: https://api.openverse.org/v1/ e https://wordpress.org/photos/
- Novo módulo scripts/openverse_cc0.py: exige fonte WordPress, CC0 exato, host HTTPS pd.w.org, página original wordpress.org/photos/photo, resolução suficiente, conteúdo não adulto, título e tags coerentes. Protege contra domínios não autorizados e URL falsa de licença.
- scripts/auto_premium_sources.py: prioriza fotos do WordPress por termos editoriais; Wikimedia continua como fallback sob verificações. As imagens continuam ilustrativas.
- scripts/auto_premium_design.py: o carrossel usa três fotos diferentes uma única vez; os demais slides são tipográficos, para maior respiro e sem repetição de fotos. Mantém JPEG 2160×2700, logo discreta e checagens de margem e fonte.
- Novos testes cobrem fontes incorretas, spoof de CC0, fotos sem contexto (neve, turista, maquete, logotipos), seleção determinística e uma foto por slide. O publicador e o motor canônico continuam inalterados.

## Resultado de inspeção visual de JPEGs reais

- Geração testada em GitHub Actions: IMAGE de sequência 48 e CAROUSEL de seis slides simulados, sem Cloudinary nem Meta POST.
- Fotos de galáxia, maquete e ilha foram excluídas; porém, a amostra final ainda apresentou mesa com marca comercial visível e portas de Portugal/celeiro sem afinidade clara com captação no Brasil.
- **VISUAL_QA_INDEPENDENT = FAIL** para essas peças; nenhuma delas é aprovada ou publicável. Os testes de dimensões e licenciamento não substituem inspeção dos pixels reais, direitos de personalidade/marca ou parecer artístico independente.
- O WordPress Photo Directory também recomenda confirmar direitos e legislação antes do uso. A licença CC0 não deve ser interpretada como release de modelo/propriedade.

## Travas e rollback

- Em produção permanecem auto_publication.enabled=false, release_state=PUBLISH_HOLD e production_approval_gate=human_approved_only.
- Lotes automáticos requerem um laudo independente assinado por HMAC de hashes da mídia e legenda, além de ID numérico remoto da Meta verificado e controle anti-duplicação.
- Manter sequência 48, histórico e ledger do post confirmado de 18/11 inalterados.
- Reverter a integração deste PR caso o serviço externo falhe; não reverter publicações remotas e não forçar push.

## Próxima exigência antes de publicar sozinho

Selecionar um revisor visual independente que examine realmente os pixels finais e seja testado contra exemplos rejeitados/aceitos. Ele deve detectar logos, foto sem afinidade, sobreposições e legibilidade. Um modelo de classificação de cenas sozinho não é prova de qualidade estética ou liberação de direitos.
