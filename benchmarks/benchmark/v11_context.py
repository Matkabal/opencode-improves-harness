from __future__ import annotations
import json,os
from pathlib import Path
from .main import Bonsai,safe_json
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'
P=[('qwen38-27b-32k-fast','fast32'),('qwen38-27b-64k-fast','fast64'),('qwen38-27b-32k','think32'),('qwen38-27b-64k','think64')]
T=[('CTX1','Fact ALPHA=731 appears first. Filler: '+('x '*1500)+' Return ALPHA value only.','731'),('CTX2','Requirement A: output JSON. Requirement B: status must be active. '+('irrelevant '*1200)+' Return the required JSON.','active')]
def run():
 p=OUT/'RESULTS.jsonl';d={json.loads(x)['id']for x in p.read_text(encoding='utf8').splitlines()if x.strip()}if p.exists()else set();a=Bonsai()
 for m,c in P:
  for r in range(2):
   for cid,prompt,e in T:
    i=f'v1.1|context|{c}|{cid}|{r}'
    if i in d:continue
    try:
     x,ms=a.chat({'model':m,'messages':[{'role':'user','content':prompt}],'seed':24000+r,'max_tokens':256});z=x['choices'][0]['message'].get('content')or'';rec={'id':i,'phase':'context_capacity','configuration_id':c,'model':m,'challenge_id':cid,'repeat':r,'final_success':e in z.lower(),'raw_response':x,'total_wall_clock_time_ms':ms}
    except Exception as ex:rec={'id':i,'phase':'context_capacity','configuration_id':c,'model':m,'challenge_id':cid,'repeat':r,'final_success':False,'error':str(ex)}
    with p.open('a',encoding='utf8')as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
