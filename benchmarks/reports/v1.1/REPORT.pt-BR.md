# Local Model Benchmark V1.1 — consolidated experimental report

Records: 550

- corrected_revalidation: 15/18
- professional_baseline: 79/88
- tool_loop: 23/32
- truncation_probe: 0/24
- escalation: 17/18
- genuine_self_correction: 21/30
- sampling_screen: 90/90
- context_capacity: 16/16
- context_pressure: 8/8
- confirmation: 60/60
- expansion_long_context: 40/40
- expansion_kv_runtime: 120/126

## Limitações e pendências metodológicas
- Overrides de amostragem aceitos pela API não são considerados efetivos sem evidência direta do servidor.
- MTP-off foi pulado por decisão do usuário após smoke test malsucedido.
- A comparação de quantização do Qwen 3.8 27B não foi executada: só existe um GGUF local identificado para essa família/revisão (o arquivo atualmente usado).
- Há PTQ1_0 e PQ2_0 locais para Bonsai 2.5 27B, mas eles não são equivalentes ao Qwen 3.8. Compará-los responderia uma pergunta diferente e seus resultados não foram misturados ao benchmark Qwen.
- Não houve download de modelos nem alteração permanente de models.ini.
