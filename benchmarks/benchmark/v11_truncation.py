from __future__ import annotations
import json,os
from pathlib import Path
from .main import Bonsai,safe_json
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'; M='qwen38-27b-32k'
PROMPTS=[('TR1','Return a Python implementation of round_half_down for non-negative Fraction with exact .5 ties down. Include the final code.'),('TR2','Diagnose the half-down tie error, then provide corrected final code.'),('TR3','Return JSON with a 20-step dependency plan and a final one-line summary.'),('TR4','Use the provided facts: A depends B, B depends C. Return final order only after reasoning.')]
def run():
 p=OUT/'RESULTS.jsonl';done={json.loads(x)['id']for x in p.read_text(encoding='utf8').splitlines()if x.strip()}if p.exists()else set();api=Bonsai()
 for budget in (2048,4096,8192):
  for rep in range(2):
   for cid,prompt in PROMPTS:
    ident=f'v1.1|truncation|{M}|{cid}|b{budget}|r{rep}'
    if ident in done:continue
    body={'model':M,'messages':[{'role':'user','content':prompt}],'seed':16000+rep,'max_tokens':4096,'reasoning_budget':budget}
    try:
     res,ms=api.chat(body);msg=res['choices'][0]['message'];finish=res['choices'][0].get('finish_reason');text=msg.get('content')or'';reason=msg.get('reasoning_content')or''
     cls='OUTPUT_TOKEN_LIMIT' if finish=='length' else ('INCOMPLETE_FINAL_ANSWER' if not text else None)
     rec={'id':ident,'benchmark_version':'1.1.0','phase':'truncation_probe','model':M,'challenge_id':cid,'repeat':rep,'seed':16000+rep,'prompt':prompt,'request':body,'raw_response':res,'finish_reason':finish,'reasoning_present':bool(reason),'final_answer_complete':bool(text),'truncation_reason':cls,'total_wall_clock_time_ms':ms,'configuration_confirmation_level':'ACCEPTED_NOT_CONFIRMED'}
    except Exception as e:rec={'id':ident,'phase':'truncation_probe','model':M,'challenge_id':cid,'repeat':rep,'error':str(e),'truncation_reason':'TRUNCATION_UNDETERMINED'}
    with p.open('a',encoding='utf8')as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
