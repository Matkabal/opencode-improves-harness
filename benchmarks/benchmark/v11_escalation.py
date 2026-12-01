from __future__ import annotations
import json,os,re
from pathlib import Path
from .main import Bonsai,safe_json
from .sandbox import run_python
from .v11_revalidate import SPECS,code
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'
def run():
 p=OUT/'RESULTS.jsonl';done={json.loads(x)['id']for x in p.read_text(encoding='utf8').splitlines()if x.strip()}if p.exists()else set();api=Bonsai()
 for cid,(prompt,harness) in SPECS.items():
  for rep in range(2):
   for strategy in ('fast_only','thinking_only','fast_to_thinking'):
    ident=f'v1.1|escalation|{strategy}|{cid}|{rep}'
    if ident in done:continue
    first='qwen38-27b-32k-fast' if strategy!='thinking_only' else 'qwen38-27b-32k';r1,t1=api.chat({'model':first,'messages':[{'role':'user','content':prompt}],'seed':18000+rep,'max_tokens':2048});text=r1['choices'][0]['message'].get('content')or'';ex=run_python(code(text),harness);calls=[r1];total=t1;escalated=False
    if strategy=='fast_to_thinking' and ex.status!='PASS':
     evidence=(ex.stderr or ex.status)[:1000];msg='Original requirement:\n'+prompt+'\n\nFast candidate:\n'+text+'\n\nDeterministic validation evidence:\n'+evidence+'\nReturn corrected complete code only.';r2,t2=api.chat({'model':'qwen38-27b-32k','messages':[{'role':'user','content':msg}],'seed':18000+rep,'max_tokens':2048});text=r2['choices'][0]['message'].get('content')or'';ex=run_python(code(text),harness);calls.append(r2);total+=t2;escalated=True
    rec={'id':ident,'benchmark_version':'1.1.0','phase':'escalation','strategy':strategy,'challenge_id':cid,'repeat':rep,'first_model':first,'escalated':escalated,'model_calls':len(calls),'raw_responses':calls,'final_success':ex.status=='PASS','execution':ex.__dict__,'total_wall_clock_time_ms':total}
    with p.open('a',encoding='utf8')as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
