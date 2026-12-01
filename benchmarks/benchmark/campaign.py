"""Durable V1.1 campaign supervisor with heartbeat and resumable queue."""
from __future__ import annotations
import json, os, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'results'/'v1.1-20261127'; STATE=OUT/'campaign.json'; HEART=OUT/'HEARTBEAT.json'
STAGES=[
 ('corrected_revalidation','benchmark.v11_revalidate'),('professional_baseline','benchmark.v11_professional'),('tool_loop','benchmark.v11_tools'),('truncation_probe','benchmark.v11_truncation'),('escalation','benchmark.v11_escalation'),('genuine_self_correction','benchmark.v11_self_correction'),('sampling_screen','benchmark.v11_sampling'),('context_capacity','benchmark.v11_context'),('context_pressure','benchmark.v11_pressure'),('confirmation','benchmark.v11_confirmation'),('reporting','benchmark.v11_report')]
def now():return datetime.now(timezone.utc).isoformat()
def atomic(p,obj):
 q=p.with_suffix('.tmp');q.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8');os.replace(q,p)
def load():
 if STATE.exists():return json.loads(STATE.read_text(encoding='utf-8-sig'))
 return {'version':'1.1.0','created_utc':now(),'status':'running','stages':[{'id':a,'module':b,'status':'pending','attempts':0}for a,b in STAGES]}
def reconcile(state):
 """Normalize legacy state and infer completion from persisted result phases."""
 results=OUT/'RESULTS.jsonl'; phases=set()
 if results.exists():
  for line in results.read_text(encoding='utf8').splitlines():
   if line.strip():
    try: phases.add(json.loads(line).get('phase'))
    except json.JSONDecodeError: pass
 for stage in state.get('stages',[]):
  stage.setdefault('attempts',0);stage.setdefault('status','pending')
  if stage['id'] in phases and stage['status']=='pending':
   stage['status']='completed';stage.setdefault('finished_utc',now());stage.setdefault('exit_code',0)
 return state
def heartbeat(state,message):
 data={'timestamp_utc':now(),'campaign_status':state['status'],'message':message,'stages':state['stages']};atomic(HEART,data);(OUT/'HEARTBEAT.md').write_text('# Campaign heartbeat\n\n```json\n'+json.dumps(data,ensure_ascii=False,indent=2)+'\n```\n',encoding='utf8')
def main():
 OUT.mkdir(exist_ok=True);state=reconcile(load());atomic(STATE,state)
 for stage in state['stages']:
  if stage['status'] in ('completed','skipped','blocked'):continue
  stage.update(status='running',started_utc=now(),attempts=stage.get('attempts',0)+1);atomic(STATE,state);heartbeat(state,'running '+stage['id'])
  p=subprocess.Popen([sys.executable,'-m',stage['module']],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  while p.poll() is None:
   heartbeat(state,'running '+stage['id']+' pid='+str(p.pid));time.sleep(15)
  output=p.stdout.read()[-4000:] if p.stdout else ''
  stage['finished_utc']=now();stage['exit_code']=p.returncode;stage['output_tail']=output
  if p.returncode==0:stage['status']='completed'
  else:stage['status']='failed';state['status']='attention_required';atomic(STATE,state);heartbeat(state,'failed '+stage['id']);continue
  atomic(STATE,state);heartbeat(state,'completed '+stage['id'])
 state['status']='completed';atomic(STATE,state);heartbeat(state,'all runnable stages completed')
if __name__=='__main__':main()
