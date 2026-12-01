"""Long-context retrieval and distributed-requirements campaign."""
from __future__ import annotations
import json,os
from pathlib import Path
from .main import Bonsai,safe_json
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'
PROFILES=[('qwen38-27b-32k-fast','fast32',(2000,8000,16000,24000)),('qwen38-27b-32k','think32',(2000,8000,16000,24000)),('qwen38-27b-64k-fast','fast64',(2000,8000,16000,24000,48000,60000)),('qwen38-27b-64k','think64',(2000,8000,16000,24000,48000,60000))]
def prompt(level:int)->str:
 # One neutral token-like word per filler item; actual usage is recorded from API.
 n=max(1,level//2);a=n//3;b=n//3;c=n-a-b
 return ('REQUIREMENT_ALPHA: output must include alpha=orchid.\n'+' filler'*a+'\nFACT_MIDDLE: project code is 7319.\n'+' filler'*b+'\nREQUIREMENT_OMEGA: output must include omega=cedar and code=7319.\n'+' filler'*c+'\nReturn JSON only: {"alpha":"orchid","code":7319,"omega":"cedar"}.')
def run():
 p=OUT/'RESULTS.jsonl';done={json.loads(x)['id']for x in p.read_text(encoding='utf8').splitlines()if x.strip()}if p.exists()else set();api=Bonsai()
 for model,label,levels in PROFILES:
  for level in levels:
   text=prompt(level)
   for rep in range(2):
    ident=f'expansion|long_context|{label}|{level}|{rep}'
    if ident in done:continue
    req={'model':model,'messages':[{'role':'user','content':text}],'seed':31000+rep,'max_tokens':256}
    try:
     res,ms=api.chat(req);out=res['choices'][0]['message'].get('content')or'';u=res.get('usage',{});ok=all(x in out.lower()for x in ('orchid','7319','cedar'));rec={'id':ident,'phase':'expansion_long_context','profile':label,'model':model,'target_level':level,'repeat':rep,'prompt_tokens_observed':u.get('prompt_tokens'),'final_success':ok,'finish_reason':res['choices'][0].get('finish_reason'),'raw_response':res,'total_wall_clock_time_ms':ms}
    except Exception as e:rec={'id':ident,'phase':'expansion_long_context','profile':label,'model':model,'target_level':level,'repeat':rep,'final_success':False,'failure_class':'CONTEXT_LIMIT_OR_SERVER_ERROR','error':str(e)}
    with p.open('a',encoding='utf8')as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
