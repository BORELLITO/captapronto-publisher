# Stack modular de agentes e ferramentas — 2026-11-29

## Estado verificável
- Superpowers: plugin oficial declarado em .claude/settings.json para Claude Code. Só instala/carrega no ambiente de execução compatível após as regras de confiança do host; NÃO verificamos uma sessão Claude ativa. No Codex, a instalação do plugin é independente.
- Anthropic Skills: marketplace oficial e coleção example-skills declarados. Cada habilidade tem seus próprios termos/licença; não foi copiado código de terceiros.
- Skill local safe-repo-change: disponível em .agents/skills e .claude/skills, com o mesmo conteúdo. AGENTS.md e CLAUDE.md apontam as regras canônicas.
- Playwright: checagem de presença e smoke OFFLINE explícito em integrations/agent_stack_probe.py. Não é instalado na produção por este PR.
- Browser Use: checagem de presença; execução requer ambiente separado, navegador e provedor/modelo autorizado. Não foi configurado ou pago um modelo.
- n8n: verificador de saúde mediante N8N_BASE_URL e --n8n-health. Não cria workflows, não requer API key e não inicia um servidor.
- Todo componente de publicação/Runflow e os gates do projeto permanecem inalterados.

## Verificação sem custos e sem internet
python integrations/agent_stack_probe.py
python -m unittest discover -s tests -p 'test_agent_stack_probe.py' -v

## Smoke local opcional do navegador, apenas em ambiente isolado
python -m venv .venv-agent-stack
# Ativar o ambiente conforme seu sistema operacional.
python -m pip install "playwright>=1.56,<2"
python -m playwright install chromium
python integrations/agent_stack_probe.py --playwright-smoke

## Browser Use opcional
Instalar em AMBIENTE SEPARADO após revisão de requisitos:
python -m pip install "browser-use==1.0.5"
O preflight apenas verifica o pacote; Browser Use NÃO está conectado a websites, credenciais ou modelos por padrão.
Nenhum acesso a sites protegidos, logins, pagamentos ou publicação sem autorização e regras de uso.

## n8n opcional
Provisionar n8n Community em infraestrutura autorizada e compatível com a Sustainable Use License.
Definir N8N_BASE_URL com HTTPS (ou http://localhost:5678 para desenvolvimento local).
python integrations/agent_stack_probe.py --n8n-health
Isso é somente GET /healthz; não prova credenciais, workflows ou integração de dados.

## Limites e rollback
Nada neste PR instala servidores, altera workflows existentes do GitHub, produz conteúdo, ativa agentes autônomos, conecta contas ou libera publicações.
O plugin pode baixar código atualizado do marketplace no futuro; revisar confiança e supply chain antes de habilitar em ambientes sensíveis.
Não copiar scripts externos de terceiros sem verificar sua licença individual.
Para rollback, fechar o PR antes do merge ou reverter seu único commit após aprovação.
Fontes: github.com/obra/superpowers, github.com/anthropics/skills, github.com/microsoft/playwright-python, github.com/browser-use/browser-use, github.com/n8n-io/n8n.
