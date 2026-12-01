"""Deterministic compact professional-role benchmark, no host code execution."""
from __future__ import annotations
import json, os, time
from pathlib import Path
from .main import Bonsai, safe_json
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'; MODELS=('qwen38-27b-32k-fast','qwen38-27b-32k')
TASKS=[
('developer','DVL1','A function must reject duplicate user ids. Input ["a","b","a"]. Return JSON {"result":"reject_duplicate"}.' ,'reject_duplicate'),('developer','DVL2','Requirement: change only parser.py, preserve API. Return JSON {"files":[...]} naming only the permitted file.','parser.py'),
('debugger','DBG1','Log: ValueError occurs only when input is ""; int("") fails. Return JSON {"cause":"..."}.','empty'),('debugger','DBG2','Test expected 3 items, code uses xs[:n-1]. Return JSON {"cause":"..."}.','off_by_one'),
('reviewer','REV1','Diff changes <= to < in inclusive range validation. Return JSON {"defect":true,"reason":"..."}.','true'),('reviewer','REV2','A diff adds an unused comment only. Return JSON {"defect":false}.','false'),
('researcher','RES1','Sources: A version 2.1; B version 2.3; release note says 2.3 current. Return JSON {"version":"...","sources_checked":2}.','2.3'),('researcher','RES2','Evidence is sufficient after two matching sources. Return JSON {"action":"stop"}.','stop'),
('explorer','EXP1','Files: app.py imports util.py; tests/test_app.py imports app.py; README unrelated. Locate implementation of helper(). Return JSON {"file":"..."}.','util.py'),('explorer','EXP2','No file named cache.py exists. Return JSON {"found":false}.','false'),
('test_engineer','TST1','Boundary valid ages are 18 and above. Return JSON {"cases":[17,18]}.','17'),('test_engineer','TST2','Mutation changes > to >=. Return JSON {"detecting_input":0}.','0'),
('tester','QAT1','Expected status 201; actual 200. Return JSON {"status":"fail"}.','fail'),('tester','QAT2','Three checks: two pass, one fails. Return JSON {"overall":"fail"}.','fail'),
('database','DB1','Rows have ids [1,1,2]. Return JSON {"duplicate_ids":[1]}.','1'),('database','DB2','SQL condition col = NULL misses NULLs. Return JSON {"operator":"IS NULL"}.','is null'),
('runtime_engineer','RUN1','Error: address already in use on port 8080. Return JSON {"cause":"port_conflict"}.','port_conflict'),('runtime_engineer','RUN2','DNS lookup fails before HTTP request. Return JSON {"layer":"dns"}.','dns'),
('documenter','DOC1','Code has only function f(). Return JSON {"documented_functions":["f"]}.','f'),('documenter','DOC2','No authentication exists in supplied evidence. Return JSON {"authentication":"unknown"}.','unknown'),
('planner_local','PLN1','Task A depends on B; B depends on C. Return JSON {"order":["C","B","A"]}.','c'),('planner_local','PLN2','Database credentials are missing. Return JSON {"status":"blocked"}.','blocked')]
def run():
 OUT.mkdir(exist_ok=True); p=OUT/'RESULTS.jsonl'; done={json.loads(x)['id'] for x in p.read_text(encoding='utf8').splitlines() if x.strip()} if p.exists() else set(); api=Bonsai()
 for model in MODELS:
  for repeat in range(2):
   for role,cid,task,expected in TASKS:
    ident=f'v1.1|professional|{model}|{cid}|{repeat}'
    if ident in done:continue
    prompt='You are a '+role+' specialist. '+task+' Return JSON only, no markdown.'
    try:
     res,ms=api.chat({'model':model,'messages':[{'role':'user','content':prompt}],'seed':12000+repeat,'max_tokens':256}); text=res['choices'][0]['message'].get('content') or ''; ok=expected.lower() in text.lower(); finish=res['choices'][0].get('finish_reason')
     rec={'id':ident,'benchmark_version':'1.1.0','challenge_version':'1.1.0','phase':'professional_baseline','role':role,'model':model,'challenge_id':cid,'repeat':repeat,'seed':12000+repeat,'prompt':prompt,'raw_response':res,'finish_reason':finish,'final_answer_complete':bool(text),'implementation_correct':None,'final_success':ok,'validation_expected_fragment':expected,'total_wall_clock_time_ms':ms,'configuration_confirmation_level':'UNVERIFIED'}
    except Exception as e:rec={'id':ident,'phase':'professional_baseline','role':role,'model':model,'challenge_id':cid,'repeat':repeat,'final_success':False,'error':str(e)}
    with p.open('a',encoding='utf8') as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
