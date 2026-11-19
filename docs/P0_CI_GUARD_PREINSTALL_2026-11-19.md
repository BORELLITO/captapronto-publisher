# CAPTAPRONTO — incident P0: motor_guard falhou em push para main (19/11/2026)

## Evidência do incidente
Três últimas execuções **push** no workflow canônico falharam no passo `Validar motor canônico`:
- run `44511861632`
- run `44515428363`
- run `44520084156`

Logs reais exibem `ModuleNotFoundError: No module named 'PIL'`, no encadeamento `motor_guard.py -> scripts.final_art_evidence -> from PIL import Image`. O workflow `publish.yml` executa intencionalmente `motor_guard.py` antes de configurar e instalar pacotes Python; o PR `verify_pr` instala pacotes antes de executar o guard e por isso não detectava essa regressão.

## Correção mínima
O import `from PIL import Image` foi movido para dentro de `verify_archive()`. O `load_registry()` usado pelo guard só lê JSON canônico e não depende de processamento de imagens. **A validação de JPEGs continua exigindo Pillow no momento correto** (após instalação de dependências). O workflow, seus horários, a ordem de guard pré-instalação, a lógica de publicação e os bloqueios permanecem intactos.

## Regressão e aceite
Novo teste executa `python -S motor_guard.py` e `python -S -c "from scripts.final_art_evidence import load_registry; ..."`, reproduzindo um Python sem `site-packages`. O PR deve passar com **163 testes** e job `publish` skipped. Após merge, verificar o job real `push` na `main` sem acionar publicação. Se falhar novamente, analisar a causa em vez de declarar correção integral.

## Estado de release
`@metodocaptapronto` exclusivo, `PUBLISH_HOLD`, `auto_publication.enabled=false` e `human_approved_only` preservados. Sem nova arte, sem publicação Meta, sem modificação de fila, estado, credenciais ou cron. Esta correção elimina apenas o import precoce; não libera autonomia diária.