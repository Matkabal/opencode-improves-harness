from __future__ import annotations
import json, os, re
from pathlib import Path
from .main import Bonsai, safe_json
from .sandbox import run_python
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'; MODELS=('qwen38-27b-32k-fast','qwen38-27b-32k')
SPECS={
'C4.1':('''Return one Python code block only. Implement is_adult(age: int, consent: bool) -> bool. A person is an adult exactly when age >= 18. consent is accepted only for API compatibility and must not change the result.''','''from solution import is_adult
for a,c,w in [(-1,False,False),(0,True,False),(17,True,False),(18,False,True),(18,True,True),(99,False,True)]: assert is_adult(a,c) is w
'''),
'C5.1':('''Return one Python code block only. Implement parse_positive(text: str) -> int. Accept decimal integer text representing integers strictly greater than zero. Raise ValueError for zero, negatives, and non-integer text.''','''from solution import parse_positive
assert parse_positive('7')==7; assert parse_positive('001')==1
for x in ['0','-1','x','1.5','']:
 try: parse_positive(x)
 except ValueError: pass
 else: raise AssertionError(x)
'''),
'C2.1':('''Return one Python code block only. The function below is wrong. In a leading Python comment, state the mathematical cause; then implement round_half_down(value: Fraction) -> int using exact arithmetic. Domain is non-negative fractions; nearest integer, exact .5 ties down. Evidence: Fraction(1,2) expected 0 but the old expression math.floor(value - Fraction(1,2)) + 1 returns 1. Python, Fraction, and bytecode caching have been independently verified; do not attribute the failure to them.''','''from fractions import Fraction
from solution import round_half_down
for x,w in [(Fraction(1,2),0),(Fraction(3,2),1),(Fraction(7,2),3),(Fraction(51,100),1),(Fraction(49,100),0)]: assert round_half_down(x)==w
''')}
def code(t):
 m=re.search(r'```(?:python)?\s*\n(.*?)```',t or '',re.S|re.I); return m.group(1).strip() if m else ''
def run():
 OUT.mkdir(exist_ok=True); path=OUT/'RESULTS.jsonl'; done={json.loads(x)['id'] for x in path.read_text(encoding='utf8').splitlines() if x.strip()} if path.exists() else set(); api=Bonsai()
 for model in MODELS:
  for rep in range(3):
   for cid,(prompt,harness) in SPECS.items():
    ident=f'v1.1|corrected|{model}|{cid}|{rep}'
    if ident in done: continue
    response,ms=api.chat({'model':model,'messages':[{'role':'user','content':prompt}],'seed':9100+rep,'max_tokens':2048})
    msg=response['choices'][0]['message']; text=msg.get('content') or ''; ex=run_python(code(text),harness)
    lower=text.lower(); diagnosis=(cid!='C2.1') or ('tie' in lower and 'floor' in lower and not any(x in lower for x in ('cache','interpreter bug','fraction bug')))
    rec={'id':ident,'benchmark_version':'1.1.0','challenge_version':'1.1.0','phase':'corrected_revalidation','model':model,'challenge_id':cid,'repeat':rep,'seed':9100+rep,'prompt':prompt,'raw_response':response,'finish_reason':response['choices'][0].get('finish_reason'),'implementation_correct':ex.status=='PASS','diagnosis_correct':diagnosis if cid=='C2.1' else None,'final_answer_complete':bool(code(text)),'unsupported_environment_claim':any(x in lower for x in ('cache','interpreter bug','fraction bug')),'execution':ex.__dict__,'total_wall_clock_time_ms':ms,'configuration_confirmation_level':'UNVERIFIED'}
    with path.open('a',encoding='utf8') as f: f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
