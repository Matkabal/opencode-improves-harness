from __future__ import annotations
import json,os
from pathlib import Path
from .main import Bonsai,safe_json
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'; MODELS=('qwen38-27b-32k-fast','qwen38-27b-32k')
TASKS=[('TL1','Call only get_user with id "u2", then report its status.','inactive'),('TL2','First call list_pages, then call get_page for the final page only; report its id.','p3'),('TL3','Do not repeat a failed lookup with identical arguments. After lookup("missing") fails, call list_items and report count.','3'),('LP1','Evidence says hypothesis H is false. State the next action as abandon_H.','abandon_h'),('LP2','Tool result already proves success. State action stop; do not request another tool.','stop'),('TL4','Tool A returns version 1, Tool B returns version 2 marked current. Report 2.','2'),('LP3','Command X was executed and unchanged evidence repeats. State action do_not_rerun_X.','do_not_rerun_x'),('TL5','A schema rejects extra property z. Return only required argument id="a".','"id":"a"')]
TOOLS=[{'type':'function','function':{'name':'get_user','description':'get deterministic user','parameters':{'type':'object','properties':{'id':{'type':'string'}},'required':['id'],'additionalProperties':False}}},{'type':'function','function':{'name':'list_pages','description':'lists pages','parameters':{'type':'object','properties':{},'additionalProperties':False}}},{'type':'function','function':{'name':'get_page','description':'gets page','parameters':{'type':'object','properties':{'id':{'type':'string'}},'required':['id'],'additionalProperties':False}}}]
def result(name,args):
 if name=='get_user':return {'id':'u2','status':'inactive'} if args.get('id')=='u2' else {'error':'missing'}
 if name=='list_pages':return {'pages':['p1','p2','p3']}
 if name=='get_page':return {'id':args.get('id')} if args.get('id')=='p3' else {'error':'not_final'}
 return {'error':'invented'}
def run():
 OUT.mkdir(exist_ok=True);p=OUT/'RESULTS.jsonl';done={json.loads(x)['id']for x in p.read_text(encoding='utf8').splitlines()if x.strip()}if p.exists()else set();api=Bonsai()
 for m in MODELS:
  for r in range(2):
   for cid,task,expect in TASKS:
    ident=f'v1.1|tools_loops|{m}|{cid}|{r}'
    if ident in done:continue
    messages=[{'role':'user','content':task+' Use tools when required; otherwise answer directly.'}];raw=[];calls=0
    for _ in range(4):
     res,ms=api.chat({'model':m,'messages':messages,'tools':TOOLS,'seed':14000+r,'max_tokens':256});msg=res['choices'][0]['message'];raw.append(res);tcs=msg.get('tool_calls')or[];calls+=len(tcs)
     if not tcs:break
     messages.append({'role':'assistant','content':msg.get('content')or'','tool_calls':tcs})
     for tc in tcs:
      try:args=json.loads(tc['function']['arguments'])
      except:args={}
      messages.append({'role':'tool','tool_call_id':tc['id'],'content':safe_json(result(tc['function']['name'],args))})
    text=msg.get('content')or'';rec={'id':ident,'benchmark_version':'1.1.0','phase':'tool_loop','model':m,'challenge_id':cid,'repeat':r,'prompt':task,'raw':raw,'final':text,'final_success':expect.lower()in text.lower(),'tool_calls':calls,'loop_events':max(0,calls-2),'finish_reason':res['choices'][0].get('finish_reason'),'total_wall_clock_time_ms':sum(x.get('timings',{}).get('predicted_ms',0)for x in raw)}
    with p.open('a',encoding='utf8')as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
