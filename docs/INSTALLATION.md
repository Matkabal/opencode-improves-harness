# Instalação e reprodução

1. Use Windows 11 com WSL2 Ubuntu, Git, Python 3 e Bun/Node compatíveis com os manifestos preservados.
2. Clone este repositório em um diretório novo; não aplique sobre `~/.config/opencode` existente.
3. Revise `config/opencode/opencode.sanitized.json`, preencha provedores e permissões localmente e substitua somente os placeholders necessários.
4. Instale dependências de cada plugin a partir de seu `package.json`/lockfile em ambiente isolado.
5. Configure Bonsai e os pesos localmente; use `config/bonsai/models.sanitized.ini` como referência, substituindo `${MODEL_FILE_PATH}`.
6. Execute primeiro os validadores estáticos e testes dos plugins. Faça backup e use um ambiente de homologação separado antes de qualquer instalação.

Este repositório não contém credenciais, pesos ou um instalador automático validado. Scripts em `scripts/historical/` servem para auditoria e não devem ser executados sem revisão.
