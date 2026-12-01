# Configuração

`config/opencode/opencode.sanitized.json` é uma cópia sanitizada da configuração ativa. Ela expõe somente a estrutura de agentes, provedores, permissões, MCP e plugins; valores associados a credenciais são redigidos.

`config/bonsai/models.sanitized.ini` preserva perfis e parâmetros sem caminhos de pesos. Os perfis Qwen 3.8 27B de 32K/64K Fast e Thinking estão presentes conforme a configuração coletada. Não é evidência de que todos os overrides por requisição sejam efetivos; o benchmark registra essa limitação.
