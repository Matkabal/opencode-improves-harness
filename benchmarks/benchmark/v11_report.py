from __future__ import annotations
import json,csv,zipfile,hashlib
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results'/'v1.1-20261127'
def main():
 rows=[json.loads(x)for x in (OUT/'RESULTS.jsonl').read_text(encoding='utf-8-sig').splitlines()if x.strip()]; by={}
 for r in rows:
  p=r.get('phase','unknown');by.setdefault(p,[]).append(r)
 summary={'records':len(rows),'phases':{p:{'n':len(v),'success':sum(bool(x.get('final_success') or x.get('implementation_correct'))for x in v)}for p,v in by.items()}}
 (OUT/'SUMMARY.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
 lines=['# Local Model Benchmark V1.1 — consolidated experimental report','',f'Records: {len(rows)}','']+[f'- {p}: {x["success"]}/{x["n"]}'for p,x in summary['phases'].items()]
 lines+=['','## Limitações e pendências metodológicas','- Overrides de amostragem aceitos pela API não são considerados efetivos sem evidência direta do servidor.','- MTP-off foi pulado por decisão do usuário após smoke test malsucedido.','- A comparação de quantização do Qwen 3.8 27B não foi executada: só existe um GGUF local identificado para essa família/revisão (o arquivo atualmente usado).','- Há PTQ1_0 e PQ2_0 locais para Bonsai 2.5 27B, mas eles não são equivalentes ao Qwen 3.8. Compará-los responderia uma pergunta diferente e seus resultados não foram misturados ao benchmark Qwen.','- Não houve download de modelos nem alteração permanente de models.ini.']
 (OUT/'REPORT.pt-BR.md').write_text('\n'.join(lines)+'\n',encoding='utf8');(OUT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
 (OUT/'PENDING_EXPERIMENTS.md').write_text('# Experimentos pendentes\n\n## Quantização Qwen 3.8 27B\n\nNão executado. O inventário local identificou apenas um GGUF explicitamente associado ao Qwen 3.8 27B avaliado. Sem uma segunda quantização do mesmo modelo, revisão, tokenizer e suporte MTP, uma comparação seria metodologicamente inválida.\n\nOs arquivos PTQ1_0 e PQ2_0 disponíveis pertencem à família Bonsai 2.5 27B; eles foram preservados como candidatos a uma futura campanha independente, mas não foram executados nem usados como proxy do Qwen.\n',encoding='utf8')
 with zipfile.ZipFile(OUT/'local-model-benchmark-v1.1-expanded-report.zip','w',zipfile.ZIP_DEFLATED)as z:
  for p in ROOT.rglob('*'):
   if p.is_file() and '.git' not in p.parts and '__pycache__' not in p.parts and p.suffix.lower() != '.zip':z.write(p,p.relative_to(ROOT))
 target=OUT/'local-model-benchmark-v1.1-expanded-report.zip'
 h=hashlib.sha256(target.read_bytes()).hexdigest();(OUT/'MANIFEST.sha256').write_text(h+'  '+target.name+'\n',encoding='utf8')
if __name__=='__main__':main()
