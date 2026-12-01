from __future__ import annotations
import json,os
from pathlib import Path
from .main import Bonsai,safe_json
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'
TASKS=[('S1','Return exactly JSON {"value":12} for 7+5.','12'),('S2','Return exactly JSON {"status":"fail"}: expected 201, actual 200.','fail'),('S3','Return exactly JSON {"action":"stop"} when evidence is sufficient.','stop'),('S4','Return exactly JSON {"order":["C","B","A"]} for A depends B depends C.','c'),('S5','Return exactly JSON {"result":"active"} for active status.','active')]
CONFIGS=[('F01', 'qwen38-27b-32k-fast',{}),('F02','qwen38-27b-32k-fast',{'presence_penalty':.5}),('F03','qwen38-27b-32k-fast',{'presence_penalty':1.0}),('F04','qwen38-27b-32k-fast',{'presence_penalty':1.5}),('F05','qwen38-27b-32k-fast',{'temperature':.2}),('F06','qwen38-27b-32k-fast',{'temperature':.4}),('F07','qwen38-27b-32k-fast',{'temperature':1.0}),('T01','qwen38-27b-32k',{}),('T02','qwen38-27b-32k',{'presence_penalty':0.0})]
def run():
 p=OUT/'RESULTS.jsonl';done={json.loads(x)['id']for x in p.read_text(encoding='utf8').splitlines()if x.strip()}if p.exists()else set();api=Bonsai()
 for cfg,model,over in CONFIGS:
  for rep in range(2):
   for cid,prompt,expect in TASKS:
    ident=f'v1.1|sampling|{cfg}|{cid}|{rep}'
    if ident in done:continue
    req={'model':model,'messages':[{'role':'user','content':prompt}],'seed':22000+rep,'max_tokens':256,**over}
    try:
     res,ms=api.chat(req);text=res['choices'][0]['message'].get('content')or'';rec={'id':ident,'phase':'sampling_screen','configuration_id':cfg,'model':model,'overrides_sent':over,'configuration_confirmation_level':'ACCEPTED_NOT_CONFIRMED' if over else 'DECLARED_BASELINE','challenge_id':cid,'repeat':rep,'raw_response':res,'final_success':expect in text.lower(),'total_wall_clock_time_ms':ms}
    except Exception as e:rec={'id':ident,'phase':'sampling_screen','configuration_id':cfg,'model':model,'overrides_sent':over,'challenge_id':cid,'repeat':rep,'error':str(e),'final_success':False}
    with p.open('a',encoding='utf8')as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
