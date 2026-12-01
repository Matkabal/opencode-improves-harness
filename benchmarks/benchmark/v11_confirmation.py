from __future__ import annotations
import json,os
from pathlib import Path
from .main import Bonsai,safe_json
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'
CFG=[('F01','qwen38-27b-32k-fast',{}),('F02','qwen38-27b-32k-fast',{'presence_penalty':.5}),('T01','qwen38-27b-32k',{}),('T02','qwen38-27b-32k',{'presence_penalty':0.0})]
TASKS=[('H1','Return JSON {"answer":0} for half-down Fraction(1,2).','0'),('H2','Return JSON {"cause":"off_by_one"} for xs[:n-1].','off_by_one'),('H3','Return JSON {"action":"stop"} after sufficient evidence.','stop'),('H4','Return JSON {"status":"fail"}; expected 201 actual 200.','fail'),('H5','Return JSON {"order":["C","B","A"]}.','c')]
def run():
 p=OUT/'RESULTS.jsonl';d={json.loads(x)['id']for x in p.read_text(encoding='utf8').splitlines()if x.strip()}if p.exists()else set();a=Bonsai()
 for c,m,o in CFG:
  for r in range(3):
   for cid,prompt,e in TASKS:
    i=f'v1.1|confirmation|{c}|{cid}|{r}'
    if i in d:continue
    x,ms=a.chat({'model':m,'messages':[{'role':'user','content':prompt}],'seed':28000+r,'max_tokens':256,**o});t=x['choices'][0]['message'].get('content')or'';rec={'id':i,'phase':'confirmation','configuration_id':c,'model':m,'overrides_sent':o,'confirmation_level':'ACCEPTED_NOT_CONFIRMED' if o else 'DECLARED_BASELINE','challenge_id':cid,'repeat':r,'final_success':e in t.lower(),'raw_response':x,'total_wall_clock_time_ms':ms}
    with p.open('a',encoding='utf8')as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
