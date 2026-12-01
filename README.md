# OpenCode Engineering Harness

Baseline consolidada, sanitizada e versionada da arquitetura de engenharia com OpenCode, Planner online, especialistas locais e controles determinísticos de execução.

Esta baseline foi extraída em modo somente leitura de uma instalação Windows + WSL2 durante uma homologação ativa. Não contém sessões, ledgers, bancos, logs brutos, pesos, credenciais ou configurações de autenticação.

## Componentes

- **Planner online**: orquestração, comunicação com o usuário em pt-BR e decisão de delegação.
- **Especialistas locais**: developer 32K/64K, reviewer, debugger, researcher, tester, test engineer, runtime engineer, explorer, documenter, database e planner local.
- **Guards e harness**: proteção de ferramentas, progresso, contexto, conclusão, pesquisa, evidências e ciclo terminal dos especialistas.
- **Ferramentas determinísticas**: indexação, leitura de logs, validação estrutural, planejamento, evidências e recuperação, conforme implementadas nos plugins preservados.
- **Bonsai/llama.cpp**: preset sanitizado, sem pesos nem caminhos particulares, em `config/bonsai/`.
- **Benchmark local**: código, testes, metodologia e relatórios consolidados sem respostas brutas.

## Estrutura

- `agents/`, `skills/`, `instructions/`: material ativo preservado da instalação.
- `plugins/`: fontes dos plugins instalados e Research Guard.
- `config/`: configurações sanitizadas.
- `scripts/historical/`: instaladores, upgrades e hotfixes históricos; não são a referência operacional.
- `benchmarks/`: suíte Local Model Benchmark e relatórios consolidados.
- `manifests/`: origem sanitizada, hashes e exclusões.
- `docs/`: arquitetura, instalação, operação, recuperação, validação, inventário e decisões.

## Segurança e reprodução

Leia [SECURITY.md](SECURITY.md) antes de usar qualquer artefato e [docs/INSTALLATION.md](docs/INSTALLATION.md) antes de instalar. A reprodução requer revisão humana dos caminhos, modelos, provedores e permissões; nenhum instalador deste repositório deve ser executado diretamente sobre uma instalação ativa.

## Estado

Versão candidata: `v1.0.0-rc.1`. A homologação real estava em andamento na coleta; portanto, esta não é uma declaração de estabilidade final. Veja [docs/VALIDATION.md](docs/VALIDATION.md).
