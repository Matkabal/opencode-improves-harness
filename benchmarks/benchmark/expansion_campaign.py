"""Persistent queue for inference-expansion stages."""
from __future__ import annotations
import json,os,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results'/'v1.1-20261127';STATE=OUT/'expansion_campaign.json';HEART=OUT/'EXPANSION_HEARTBEAT.json'
STAGES=[('inventory','benchmark.expansion'),('kv_viability','benchmark.expansion_kv'),('quantization_inventory','benchmark.expansion_quantization'),('expanded_report','benchmark.expansion_report')]
def now():return datetime.now(timezone.utc).isoformat()
def put(p,x):
 q=p.with_suffix('.tmp');q.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8');os.replace(q,p)
def load():return json.loads(STATE.read_text(encoding='utf-8-sig')) if STATE.exists() else {'status':'running','created_utc':now(),'stages':[{'id':a,'module':b,'status':'pending','attempts':0}for a,b in STAGES]}
def beat(s,msg):put(HEART,{'timestamp_utc':now(),'status':s['status'],'message':msg,'stages':s['stages']})
def main():
 s=load();put(STATE,s)
 for x in s['stages']:
  if x['status']!='pending':continue
  x.update(status='running',started_utc=now(),attempts=x['attempts']+1);put(STATE,s);beat(s,'running '+x['id'])
  p=subprocess.Popen([sys.executable,'-m',x['module']],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
  while p.poll() is None:beat(s,'running '+x['id']+' pid='+str(p.pid));time.sleep(10)
  x.update(finished_utc=now(),exit_code=p.returncode,output_tail=(p.stdout.read()[-3000:] if p.stdout else ''))
  x['status']='completed' if p.returncode==0 else 'failed';put(STATE,s);beat(s,x['status']+' '+x['id'])
 s['status']='completed' if not any(x['status']=='failed' for x in s['stages']) else 'completed_with_failures';put(STATE,s);beat(s,s['status'])
if __name__=='__main__':main()
