# Local Model Benchmark V1

Avaliação reproduzível de modelos locais via API OpenAI compatível. O projeto não
altera o Bonsai nem projetos do usuário. Código produzido por modelos só é
executado pelo executor Docker isolado.

## Uso

```powershell
python -m benchmark.main preflight
python -m benchmark.main run --phase preliminary
python -m benchmark.main run --phase main
python -m benchmark.main report
```

Os resultados ficam em `results/<run-id>/`. Para retomar, repita o mesmo comando
com `--run-id`; registros concluídos são preservados e ignorados.
