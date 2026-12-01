from __future__ import annotations
import csv, json, shutil, zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; SRC=ROOT/'results'; OUT=SRC/'final-20261127'
RUNS=('preliminary-20261127','main-20261127','tuning-screen-20261127','tuning-holdout-20261127')
def load(name):
 p=SRC/name/'RESULTS.jsonl'
 return [json.loads(x) for x in p.read_text(encoding='utf8').splitlines() if x.strip()]
def rate(n,d): return f'{n}/{d} ({(100*n/d if d else 0):.1f}%)'
def main():
 OUT.mkdir(exist_ok=True); rows=[r for n in RUNS for r in load(n)]
 (OUT/'RESULTS.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rows),encoding='utf8')
 fields=sorted({k for r in rows for k in r if not isinstance(r[k],(dict,list))})
 with (OUT/'RESULTS.csv').open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows({k:r.get(k) for k in fields} for r in rows)
 mainrows=[r for r in rows if r['phase']=='main']; by=defaultdict(list)
 for r in mainrows: by[r['model']].append(r)
 summary={'records_total':len(rows),'preliminary':20,'baseline':150,'tuning_screen':50,'tuning_holdout':10,'baseline':{}}
 lines=['# Local Model Benchmark V1 — Final Report','','## Observed baseline results','']
 for model,rs in by.items():
  first=sum(bool(r['success_first_attempt']) for r in rs); corrected=sum(bool(r['success_after_feedback']) for r in rs); resolved=sum(bool(r['success_first_attempt'] or r['success_after_feedback']) for r in rs); ms=sum(r.get('total_ms') or 0 for r in rs)
  summary['baseline'][model]={'n':len(rs),'first_success':first,'after_feedback':corrected,'resolved':resolved,'total_ms':ms,'solutions_per_minute':round(resolved/(ms/60000),3) if ms else None}
  lines += [f'### {model}',f'- First attempt: {rate(first,len(rs))}',f'- Resolved after feedback: {rate(resolved,len(rs))}; corrections that rescued a failure: {corrected}',f'- Total observed generation time: {ms/1000:.1f}s; resolved solutions/minute: {summary["baseline"][model]["solutions_per_minute"]}','']
 failures=Counter(x for r in rows for x in r.get('failure_classes',[]))
 lines += ['## Tuning','', '- Fast screening: presence penalty 0.5 and 1.5 each scored 8/10; temperature 0.2 and historical profile each scored 7/10.', '- The held-out confirmation uses Fast presence penalty 0.5 and Thinking baseline. Screening is small; no small difference is treated as conclusive.', '', '## Limitations','', '- Sampling overrides are sent but not echoed by Bonsai; their effective application is UNVERIFIED.', '- Reasoning token counts are unavailable separately from completion tokens.', '- No LLM judge was used; all checks are deterministic.', '- MTP/cache/quantization/context comparisons require service/configuration changes and were not run.', '', '## Failure classes','']+[f'- {k}: {v}' for k,v in sorted(failures.items())]
 (OUT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
 (OUT/'REPORT.pt-BR.md').write_text('\n'.join(lines).replace('Final Report','Relatório Final').replace('Observed baseline results','Resultados observados do baseline').replace('First attempt','Primeira tentativa').replace('Resolved after feedback','Resolvidos após feedback').replace('Limitations','Limitações').replace('Failure classes','Classificações de falha')+'\n',encoding='utf8')
 (OUT/'SUMMARY.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
 (OUT/'FAILURES.md').write_text('# Falhas\n\n'+'\n'.join(f'- {k}: {v}' for k,v in sorted(failures.items()))+'\n',encoding='utf8')
 (OUT/'TUNING.md').write_text('# Tuning\n\nFast `presence_penalty=0.5` foi selecionado para confirmação reservada; Thinking baseline foi mantido.\n',encoding='utf8')
 shutil.copy(SRC/'preflight-20261127'/'ENVIRONMENT.md',OUT/'ENVIRONMENT.md')
 (OUT/'METHODOLOGY.md').write_text('# Metodologia\n\nConversas independentes, seeds pareadas, validadores determinísticos e execução de código somente em container sem rede.\n',encoding='utf8')
 (OUT/'REPRODUCTION.md').write_text('# Reprodução\n\nDados fonte: '+', '.join(RUNS)+'.\n',encoding='utf8')
 shutil.copy(ROOT/'benchmark'/'catalog.py',OUT/'catalog.py')
 with zipfile.ZipFile(OUT/'local-model-benchmark-report.zip','w',zipfile.ZIP_DEFLATED) as z:
  for p in OUT.rglob('*'):
   if p.is_file() and p.name!='local-model-benchmark-report.zip':z.write(p,p.relative_to(OUT))
  for run in RUNS:
   raw=SRC/run/'RESULTS.jsonl'
   if raw.exists(): z.write(raw,Path('source-runs')/run/'RESULTS.jsonl')
if __name__=='__main__':main()
