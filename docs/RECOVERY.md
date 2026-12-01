# Recuperação e rollback

Os hotfixes históricos `opencode_team_fix.py` e `opencode_team_terminal_fix.py` foram preservados em `scripts/historical/`. Eles documentam recuperação de progresso/fingerprints e o ciclo terminal idempotente dos especialistas.

Procedimento seguro: parar antes de alterar o ambiente, criar backup datado, auditar diferenças, aplicar em homologação isolada, validar contratos/evidências e manter caminho de rollback. Esta consolidação não executou nenhum instalador, rollback ou mudança em componentes ativos.
