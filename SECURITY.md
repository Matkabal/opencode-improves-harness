# Segurança

## Escopo de publicação

Somente código-fonte, configurações sanitizadas, documentação, manifestos e resultados agregados foram versionados. A fonte instalada foi consultada em modo somente leitura.

## Exclusões obrigatórias

Não publicar credenciais, tokens, cookies, chaves privadas, `.env` reais, bancos/sessões do OpenCode, ledgers ativos, telemetria bruta, logs de shell, modelos GGUF, binários, caches, `node_modules`, backups não sanitizados ou projetos de homologação.

## Auditoria

Execute `python scripts/audit/verify_repository.py` antes de cada commit. O verificador procura extensões proibidas, caminhos de estado e padrões de segredo. Uma ocorrência requer revisão humana; nenhum detector automático prova ausência completa de segredos.

## Operação

Use configurações de exemplo e variáveis de ambiente. Os valores `${REDACTED_REQUIRED}`, `${OPENCODE_HOME}`, `${WINDOWS_USER_HOME}` e `${MODEL_FILE_PATH}` são placeholders deliberados.
