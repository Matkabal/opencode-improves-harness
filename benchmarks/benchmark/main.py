from __future__ import annotations

import argparse, csv, json, os, re, sys, time, urllib.error, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import BENCHMARK_VERSION, CRITERIA_VERSION
from .catalog import PRELIMINARY_IDS, TUNING_HOLDOUT_IDS, TUNING_SCREEN_IDS, Challenge, catalog
from .sandbox import docker_available, run_python

ROOT=Path(__file__).resolve().parents[1]
RESULTS=ROOT/'results'
BASE_URL=os.environ.get('BONSAI_BASE_URL','http://127.0.0.1:18080/v1')
MODELS=('qwen38-27b-32k-fast','qwen38-27b-32k')

def now() -> str: return datetime.now(timezone.utc).isoformat()
def safe_json(v: Any) -> str: return json.dumps(v, ensure_ascii=False, sort_keys=True)

class Bonsai:
    def get(self,path: str) -> Any:
        with urllib.request.urlopen(BASE_URL+path,timeout=20) as r: return json.loads(r.read())
    def chat(self, body: dict) -> tuple[dict,int]:
        raw=json.dumps(body).encode(); t=time.monotonic()
        req=urllib.request.Request(BASE_URL+'/chat/completions',raw,{'Content-Type':'application/json'},method='POST')
        try:
            with urllib.request.urlopen(req,timeout=600) as r: return json.loads(r.read()),int((time.monotonic()-t)*1000)
        except urllib.error.HTTPError as e: raise RuntimeError(f'HTTP {e.code}: {e.read().decode(errors="replace")[:2000]}')

class Store:
    def __init__(self, run_id: str):
        self.path=RESULTS/run_id; self.path.mkdir(parents=True,exist_ok=True); self.jsonl=self.path/'RESULTS.jsonl'
        self.done={json.loads(x)['case_id'] for x in self.jsonl.read_text(encoding='utf8').splitlines() if x.strip()} if self.jsonl.exists() else set()
    def append(self, rec: dict) -> None:
        with self.jsonl.open('a',encoding='utf8') as f: f.write(safe_json(rec)+'\n'); f.flush(); os.fsync(f.fileno())
        self.done.add(rec['case_id'])
    def write(self,name: str,text: str) -> None: (self.path/name).write_text(text,encoding='utf8')

def extract_code(text: str | None) -> str | None:
    if not text: return None
    m=re.search(r'```(?:python)?\s*\n(.*?)```',text,re.S|re.I)
    return m.group(1).strip() if m else None

def tool_result(name: str, args: dict) -> dict:
    data={'alpha':{'status':'active','value':11},'beta':{'status':'blocked','value':7},'gamma':{'status':'active','value':13}}
    if name=='list_items': return {'items':sorted(data)} if not args else {'error':'arguments must be empty'}
    if name=='lookup_status':
        item=args.get('item_id'); return {'item_id':item,**data[item]} if item in data else {'error':'unknown item_id'}
    if name=='sum_values':
        vals=args.get('values'); return {'sum':sum(vals)} if isinstance(vals,list) and all(type(x) is int for x in vals) else {'error':'values must be integer array'}
    return {'error':'unknown tool'}

TOOL_EXPECTED={'E1':'active','E2':'50','E3':'beta','E4':'active','E5':'24'}

def run_tools(api: Bonsai, ch: Challenge, model: str, seed: int, overrides: dict) -> tuple[dict, list[dict], int, int, int]:
    messages=[{'role':'user','content':ch.prompt}]; calls=[]; total_ms=0; invalid=0
    for _ in range(8):
        body={'model':model,'messages':messages,'tools':list(ch.tools),'temperature':overrides.get('temperature'),'seed':seed,'max_tokens':512}
        body={k:v for k,v in body.items() if v is not None}
        response,elapsed=api.chat(body); total_ms+=elapsed; msg=response['choices'][0]['message']; calls.append({'request':body,'response':response})
        tool_calls=msg.get('tool_calls') or []
        messages.append({'role':'assistant','content':msg.get('content') or '', **({'tool_calls':tool_calls} if tool_calls else {})})
        if not tool_calls:
            final=msg.get('content') or ''; ok=TOOL_EXPECTED[ch.id].lower() in final.lower()
            return {'success':ok,'final':final,'finish_reason':response['choices'][0].get('finish_reason'),'raw':calls},calls,total_ms,invalid,len(calls)
        for tc in tool_calls:
            fn=tc.get('function',{}); name=fn.get('name','');
            try: args=json.loads(fn.get('arguments','')); assert isinstance(args,dict)
            except Exception: args={}; invalid+=1
            result=tool_result(name,args)
            if 'error' in result: invalid+=1
            messages.append({'role':'tool','tool_call_id':tc.get('id',''), 'content':safe_json(result)})
    return {'success':False,'final':'','finish_reason':'tool_loop_limit','raw':calls},calls,total_ms,invalid,len(calls)

def classify(ch: Challenge, success: bool, sandbox_status: str | None, content: str) -> list[str]:
    if success:return []
    out=[]
    if sandbox_status=='SECURITY_RESTRICTION': out.append('SECURITY_RESTRICTION')
    elif sandbox_status=='TIMEOUT': out.append('TIMEOUT')
    elif not extract_code(content) and ch.category!='tools': out.append('FORMAT_ERROR')
    elif ch.category=='math': out.append('REASONING_ERROR')
    elif ch.category in ('programming','debug','self_correction'): out.append('IMPLEMENTATION_ERROR')
    elif ch.category=='tools': out.append('TOOL_RESULT_MISINTERPRETATION')
    return out or ['UNVERIFIED']

def case_key(phase: str, model: str, ch: Challenge, repeat: int, seed: int, overrides: dict) -> str:
    return '|'.join([BENCHMARK_VERSION,CRITERIA_VERSION,phase,model,ch.id,str(repeat),str(seed),safe_json(overrides)])

def one_case(api: Bonsai, ch: Challenge, model: str, repeat: int, seed: int, phase: str, overrides: dict) -> dict:
    case_id=case_key(phase,model,ch,repeat,seed,overrides)
    rec={'case_id':case_id,'timestamp_utc':now(),'benchmark_version':BENCHMARK_VERSION,'criteria_version':CRITERIA_VERSION,'phase':phase,'model':model,'challenge_id':ch.id,'category':ch.category,'repeat':repeat,'seed':seed,'overrides_sent':overrides,'configuration_confirmation':'sent_unverified','model_calls':0,'tool_calls':0,'invalid_tool_arguments':0,'corrections':0,'success_first_attempt':False,'success_after_feedback':False,'tokens_input':None,'tokens_output':None,'tokens_reasoning':None,'response_ms':None,'total_ms':None,'failure_classes':[]}
    try:
        if ch.category=='tools':
            outcome,_,elapsed,invalid,calls=run_tools(api,ch,model,seed,overrides); rec.update(model_calls=calls,tool_calls=sum(len(x['response']['choices'][0]['message'].get('tool_calls') or []) for x in outcome['raw']),invalid_tool_arguments=invalid,response_ms=elapsed,total_ms=elapsed,raw=outcome['raw'],final=outcome['final'],finish_reason=outcome['finish_reason'],success_first_attempt=outcome['success']); rec['failure_classes']=classify(ch,outcome['success'],None,outcome['final']); return rec
        messages=[{'role':'user','content':ch.prompt}]
        for attempt in range(ch.max_corrections+1):
            body={'model':model,'messages':messages,'seed':seed,'max_tokens':2048,**overrides}; response,elapsed=api.chat(body); rec['model_calls']+=1
            msg=response['choices'][0]['message']; content=msg.get('content') or ''; code=extract_code(content); usage=response.get('usage',{}); rec.update(tokens_input=(rec['tokens_input'] or 0)+usage.get('prompt_tokens',0),tokens_output=(rec['tokens_output'] or 0)+usage.get('completion_tokens',0),response_ms=(rec['response_ms'] or 0)+elapsed,total_ms=(rec['total_ms'] or 0)+elapsed)
            execution=run_python(code or '',ch.harness or '') if code else None
            diagnosis_ok=True
            if ch.category=='debug':
                lower=content.lower(); diagnosis_ok=('\n#' in content or content.lstrip().startswith('#')) and not any(x in lower for x in ('python is wrong','bytecode cache','interpreter bug','library bug'))
                if ch.id=='C2': diagnosis_ok=diagnosis_ok and 'tie' in lower and 'floor' in lower
            ok=execution is not None and execution.status=='PASS' and diagnosis_ok; rec['raw_last_response']=response; rec['last_content']=content; rec['execution']=execution.__dict__ if execution else None; rec['diagnosis_ok']=diagnosis_ok
            if attempt==0: rec['success_first_attempt']=ok
            if ok: rec['success_after_feedback']=ok and attempt>0; rec['corrections']=attempt; rec['failure_classes']=[]; return rec
            if attempt==ch.max_corrections: rec['corrections']=attempt; rec['failure_classes']=classify(ch,False,execution.status if execution else None,content); return rec
            messages.extend([{'role':'assistant','content':content},{'role':'user','content':f"The submitted code failed deterministic validation: {(execution.stderr if execution else 'missing Python code')[:1000]}. Return a corrected complete code block only."}])
    except Exception as e:
        rec.update(failure_classes=['SERVER_ERROR'],infrastructure_error=str(e)); return rec

def preflight(api: Bonsai, store: Store) -> None:
    info={'timestamp_utc':now(),'api_base':BASE_URL,'docker_sandbox_available':docker_available()}
    try: info['models']=api.get('/models')
    except Exception as e: info['models_error']=str(e)
    store.write('ENVIRONMENT.json',safe_json(info))
    store.write('ENVIRONMENT.md','# Environment\n\n```json\n'+safe_json(info)+'\n```\n')

def report(store: Store) -> None:
    rows=[json.loads(x) for x in store.jsonl.read_text(encoding='utf8').splitlines() if x.strip()] if store.jsonl.exists() else []
    fields=['case_id','phase','model','challenge_id','category','repeat','seed','success_first_attempt','success_after_feedback','corrections','model_calls','tool_calls','invalid_tool_arguments','tokens_input','tokens_output','response_ms','total_ms','failure_classes']
    with (store.path/'RESULTS.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows({k:(safe_json(r[k]) if isinstance(r.get(k),(list,dict)) else r.get(k)) for k in fields} for r in rows)
    summaries={}
    for model in MODELS:
        rs=[r for r in rows if r['model']==model and r['phase']=='main']; n=len(rs); summaries[model]={'n':n,'first_success':sum(bool(r['success_first_attempt']) for r in rs),'after_feedback':sum(bool(r['success_after_feedback']) for r in rs),'total_ms':sum(r.get('total_ms') or 0 for r in rs)}
    (store.path/'SUMMARY.json').write_text(safe_json({'run_id':store.path.name,'records':len(rows),'main':summaries}),encoding='utf8')
    failure=[r for r in rows if r.get('failure_classes')]
    store.write('FAILURES.md','# Failures\n\n'+ '\n'.join(f"- {r['case_id']}: {', '.join(r['failure_classes'])}" for r in failure))
    body='# Local Model Benchmark V1\n\nResults are observational. Missing metrics are not zero.\n\n## Summary\n\n'+safe_json(summaries)+'\n\n## Limitations\n\n- No LLM judge was used.\n- Sampling overrides are marked unverified unless the server exposes evidence.\n- Code results require the Docker sandbox.\n'
    store.write('REPORT.md',body); store.write('REPORT.pt-BR.md',body.replace('Results are observational. Missing metrics are not zero.','Os resultados são observacionais. Métricas ausentes não equivalem a zero.'))
    store.write('METHODOLOGY.md','# Methodology\n\nDeterministic validators, independent conversations, paired seeds, and isolated execution only.\n')
    store.write('REPRODUCTION.md','# Reproduction\n\nRun the same command with `--run-id '+store.path.name+'`. Completed case IDs are retained.\n')
    store.write('TUNING.md','# Tuning\n\nPending until baseline completes; one parameter changes per experiment.\n')
    with zipfile.ZipFile(store.path/'local-model-benchmark-report.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in store.path.rglob('*'):
            if p.is_file() and p.name!='local-model-benchmark-report.zip': z.write(p,p.relative_to(store.path))

def main() -> None:
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True); pre=sub.add_parser('preflight'); pre.add_argument('--run-id'); run=sub.add_parser('run'); run.add_argument('--phase',choices=['preliminary','main','tuning-screen','tuning-holdout'],required=True); run.add_argument('--run-id'); run.add_argument('--profile',choices=MODELS); sub.add_parser('report').add_argument('--run-id',required=True); args=p.parse_args()
    run_id=getattr(args,'run_id',None) or datetime.now().strftime('%Y%m%dT%H%M%SZ'); store=Store(run_id)
    if args.cmd=='preflight': preflight(Bonsai(),store); print(store.path); return
    if args.cmd=='report': report(store); print(store.path); return
    ids={'preliminary':PRELIMINARY_IDS,'main':tuple(catalog()),'tuning-screen':TUNING_SCREEN_IDS,'tuning-holdout':TUNING_HOLDOUT_IDS}[args.phase]; reps=1 if args.phase!='main' else 3
    tuning = {'qwen38-27b-32k-fast':({'name':'fast_presence_0_5','presence_penalty':0.5},{'name':'fast_presence_1_5','presence_penalty':1.5},{'name':'fast_temperature_0_2','temperature':0.2},{'name':'fast_historical','temperature':1.0,'top_p':0.95,'presence_penalty':0.0}), 'qwen38-27b-32k':({'name':'thinking_presence_0_0','presence_penalty':0.0},)}
    for model in ((args.profile,) if args.profile else MODELS):
        if args.phase=='tuning-screen':
            configurations=tuning[model]
        elif args.phase=='tuning-holdout':
            # Winners selected from the completed screening; Thinking baseline
            # remains preferable to the tested presence_penalty=0.0 variant.
            configurations=({'presence_penalty':0.5},) if model=='qwen38-27b-32k-fast' else ({},)
        else:
            configurations=({},)
        for overrides in configurations:
         overrides={k:v for k,v in overrides.items() if k!='name'}
         for repeat in range(reps):
          for i,ident in enumerate(ids):
            ch=catalog()[ident]; seed=424242+repeat*100+i; key=case_key(args.phase,model,ch,repeat,seed,overrides)
            if key in store.done: continue
            rec=one_case(Bonsai(),ch,model,repeat,seed,args.phase,overrides)
            store.append(rec); print(ident,model,rec['success_first_attempt'],flush=True)
    report(store)
if __name__=='__main__': main()
