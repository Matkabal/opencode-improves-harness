# Decisões de consolidação

## D1 — Instalação ativa é somente leitura

Nenhum processo, plugin, agente, configuração, modelo ou sessão foi alterado. A homologação em andamento não é parte do repositório.

## D2 — Baseline instalada prevalece sobre scripts históricos

Configuração, agentes, plugins, skills e templates instalados foram preservados como baseline. V10/V11/H1–H17 e hotfixes encontrados em Downloads foram preservados separadamente como históricos; sua mera presença não é evidência de ativação.

## D3 — Resultados agregados, não telemetria bruta

O benchmark é representado por código, testes, metodologia e relatórios consolidados. JSONL de respostas, logs, ZIPs e dados de execução foram excluídos para minimizar exposição de dados e duplicação.

## D4 — Não comparar quantizações não equivalentes

Há arquivos locais Bonsai 2.5, mas não uma alternativa de quantização equivalente do Qwen 3.8 27B. Eles não foram comparados nem usados como proxy.
