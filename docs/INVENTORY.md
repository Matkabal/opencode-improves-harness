# Inventário e status

O inventário com hash e origem sanitizada está em `manifests/source-inventory.json`.

| Componente | Situação | Destino |
|---|---|---|
| Agentes e regras compartilhadas | cópia ativa | `agents/`, `config/opencode/` |
| Skills e templates | cópia ativa | `skills/`, `instructions/` |
| Tool/Progress/Context/Completion Guard | cópia ativa | `plugins/opencode-*-guard/` |
| Engineering Toolkit | cópia ativa | `plugins/opencode-engineering-toolkit/` |
| Harness Evidence/Final | cópia ativa | `plugins/opencode-harness-*/` |
| Research Guard | cópia ativa + fonte local | `plugins/opencode-research-guard/`, `plugins/research-guard-source/` |
| V11/H1–H17/hotfixes | histórico recuperado | `scripts/historical/` |
| Bonsai | configuração sanitizada | `config/bonsai/` |
| Local Model Benchmark | código e relatórios agregados | `benchmarks/` |

H1–H17 são classificados como histórico recuperado até que uma auditoria de instalação prove integração ativa. A homologação atual e seus ledgers permanecem excluídos.

## Evolução H1–H17 recuperada

| Faixa | Evidência recuperada | Classificação |
|---|---|---|
| H1–H2 | `opencode_h1_h2.py` | script histórico; não assumido ativo |
| H3–H5 | `opencode_h3_h5.py` | script histórico; não assumido ativo |
| H6–H11 | `opencode_harness_next.py` | script histórico; nível individual requer auditoria de código antes de reinstalação |
| H12–H17 | `opencode_harness_final.py` | script histórico; nível individual requer auditoria de código antes de reinstalação |
| Recuperação de progresso | `opencode_team_fix.py` | hotfix histórico preservado |
| Encerramento terminal | `opencode_team_terminal_fix.py` | hotfix histórico preservado |

Esta classificação evita declarar como ativa uma funcionalidade apenas porque um instalador histórico foi localizado.
