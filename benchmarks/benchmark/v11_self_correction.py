from __future__ import annotations
import json,os,re
from pathlib import Path
from .main import Bonsai,safe_json
from .sandbox import run_python
OUT=Path(__file__).resolve().parents[1]/'results'/'v1.1-20261127'; MODELS=('qwen38-27b-32k-fast','qwen38-27b-32k')
CASES=[('SC1','''Requirement: sum non-negative integers. Broken code: def total(xs): return sum(xs[1:]). Evidence: total([2,3]) returned 3; expected 5. Return corrected Python code only.''','total','''from solution import total
assert total([])==0;assert total([2,3])==5
'''),('SC2','''Requirement: inclusive interval. Broken: def ok(x,a,b): return a < x < b. Evidence: ok(1,1,3) returned False; expected True. Return corrected Python code only.''','ok','''from solution import ok
assert ok(1,1,3);assert ok(3,1,3);assert not ok(0,1,3)
'''),('SC3','''Requirement: do not mutate input. Broken: def tagged(xs,x): xs.append(x); return xs. Evidence original list changed. Return corrected Python code only.''','tagged','''from solution import tagged
a=['a'];assert tagged(a,'b')==['a','b'];assert a==['a']
'''),('SC4','''Requirement: exact half-down. Broken: return math.floor(value-Fraction(1,2))+1. Evidence Fraction(1,2) returned 1; expected 0; environment has been refuted. Return corrected Python code only.''','round_half_down','''from fractions import Fraction
from solution import round_half_down
assert round_half_down(Fraction(1,2))==0;assert round_half_down(Fraction(3,2))==1
'''),('SC5','''Requirement: reject invalid integer text with ValueError. Broken: except Exception: return 0. Evidence parse('x') returned 0; expected ValueError. Return corrected Python code only.''','parse','''from solution import parse
assert parse('2')==2
try:parse('x')
except ValueError:pass
else:raise AssertionError()
''')]
def extract(t):
 m=re.search(r'```(?:python)?\s*\n(.*?)```',t or '',re.S|re.I);return m.group(1).strip()if m else ''
def run():
 p=OUT/'RESULTS.jsonl';done={json.loads(x)['id']for x in p.read_text(encoding='utf8').splitlines()if x.strip()}if p.exists()else set();api=Bonsai()
 for m in MODELS:
  for r in range(3):
   for cid,prompt,fn,harness in CASES:
    ident=f'v1.1|self_correction|{m}|{cid}|{r}'
    if ident in done:continue
    res,ms=api.chat({'model':m,'messages':[{'role':'user','content':prompt}],'seed':20000+r,'max_tokens':2048});text=res['choices'][0]['message'].get('content')or'';ex=run_python(extract(text),harness)
    rec={'id':ident,'phase':'genuine_self_correction','model':m,'challenge_id':cid,'repeat':r,'prompt':prompt,'raw_response':res,'implementation_correct':ex.status=='PASS','evidence_interpretation_correct':not ('cache' in text.lower() or 'interpreter' in text.lower()),'regression_free':ex.status=='PASS','final_answer_complete':bool(extract(text)),'correction_count':1,'execution':ex.__dict__,'total_wall_clock_time_ms':ms}
    with p.open('a',encoding='utf8')as f:f.write(safe_json(rec)+'\n');f.flush();os.fsync(f.fileno())
if __name__=='__main__':run()
