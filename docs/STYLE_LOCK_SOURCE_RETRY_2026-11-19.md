# CAPTAPRONTO — Refinamento da descoberta sob STYLE LOCK (19/11/2026)

## Evidência de produção
- PR #36 integrou o estilo fotográfico aprovado com 182 testes no CI.
- Run real de push na main 44587614399: job privado COMPLETED SUCCESS, publisher SKIPPED, mas resultado SOURCE_UNAVAILABLE_NO_PREVIEW para 20/11 (0 arquivos), demonstrando necessidade de melhorar a busca antes de qualquer aprovação.
- A foto do notebook expressamente rejeitada permanece na lista de fontes bloqueadas.

## Correção
- Busca limitada a três famílias: editorial original, arquitetura/residências, e profissionais/rua. Não reutilizar uma fonte repetida nem diminuir o filtro de licenças ou fonte.
- Executar descoberta de fallback apenas se fontes anteriores não passarem pelo filtro de estilo; não baixar imagem rejeitada.
- Bloquear título de mesa genérica sem contexto profissional; exigir office desk/work desk, casa, residencial, fachada, escritório, reunião, rua ou arquitetura.
- Diferenciar SOURCE_UNAVAILABLE_NO_PREVIEW (fontes externas não retornam nenhuma opção) de STYLE_SOURCE_VETO_NO_PREVIEW (fontes retornaram algo, mas não havia cenas adequadas). Ambos nunca publicam.
- Dois novos testes cobrem fallback sem publicação e falha fechada por cena genérica.

## Limites
- Nenhum provedor garante cenário premium ou fotos suficientes em cada dia, mesmo após fallback. Esta correção melhora recuperação, não certifica fotografia ou direitos.
- Nenhuma mudança no CRON, token, publicação, ledger ou PUBLISH_HOLD.
- Próxima prova: novo push seguro no main com commit kickoff, baixar JPEGs originais gerados e examinar de verdade; não confiar só no status do job.