# Arquitetura

O Planner online é a fronteira de autoridade externa: recebe o pedido, comunica-se em português brasileiro, decide delegação e aceita/rejeita entregas. Especialistas locais executam tarefas isoladas sob contrato, com no máximo um filho ativo de acordo com `agents/AGENTS.installed.md`.

```text
Usuário → Planner online → contrato/handoff → especialista local
                                      ↓                 ↓
                               Team Control       plugins/guards
                                      ↓                 ↓
                              evidência/validação ← ferramentas determinísticas
```

Os guards aplicam políticas de ferramentas, progresso, contexto, conclusão e pesquisa. Team Control e Harness Final preservam contratos, fingerprints, tentativas, handoffs, estados terminais e evidências. O benchmark é uma suíte externa: não integra OpenCode e não avalia a homologação ativa.

Não há alegação de que todos os mecanismos sejam integração nativa do OpenCode: parte é plugin, parte é ferramenta auxiliar e parte é script histórico. Consulte `docs/INVENTORY.md`.
