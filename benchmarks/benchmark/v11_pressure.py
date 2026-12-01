from __future__ import annotations
import json,os
from pathlib import Path
from .main import Bonsai,safe_json
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127';PROFILES=('qwen38-27b-32k-fast','qwen38-27b-32k')
def run():
 p=OUT/'RESULTS.jsonl';done={json.loads(x)['id']for x in p.read_text(encoding='utf8').splitlines()if x.strip()}if p.exists()else set();a=Bonsai()
 for target,words in ((2000,1500),(8000,6000)):
  filler=' '.join(['irrelevant']*words);prompt=f'Context record: KEY_MID_42=orchid. {filler} End record: KEY_END_99=cedar. Return exactly JSON {{"mid":"orchid","end":"cedar"}}.'
  for m in PROFILES:
   for r in range(2):
    i=f'v1.1|pressure|{m}|{target}|{r}'
    if i in done:continue
    try:
     x,ms=a.chat({'model':m,'messages':[{'role':'user','content':prompt}],'seed':26000+r,'max_tokens':256});t=x['choices'][0]['message'].get('content')or'';u=x.get('usage',{});rec={'id':i,'phase':'context_pressure','model':m,'target_tokens':target,'repeat':r,'prompt_tokens_observed':u.get('prompt_tokens'),'final_success':('orchid'in t.lower()and'cedar'in t.lower()),'raw_response':x,'total_wall_clock_time_ms':ms}
    except Exception as e:rec={'id':i,'phase':'context_pressure','model':m,'target_tokens':target,'repeat':r,'final_success':False,'error':str(e)}
    with p.open('a',encoding='utf8')as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
