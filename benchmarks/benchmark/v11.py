"""V1.1 audit, corrected challenge specifications, and reproducible checkpointing."""
from __future__ import annotations
import hashlib, json, os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'results'/'v1.1-20261127'
def utc(): return datetime.now(timezone.utc).isoformat()
def write_atomic(path:Path, text:str):
    tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(text,encoding='utf8'); os.replace(tmp,path)
def digest(path:Path): return hashlib.sha256(path.read_bytes()).hexdigest()

@dataclass(frozen=True)
class Audit:
    id:str; status:str; rationale:str; action:str

AUDIT=(
 Audit('A1','VALID','Exact contract and property oracle; hidden cases derive from stated half-down rule.','retain_control'),
 Audit('A2','VALID','Floor division and zero behavior are explicit.','retain_control'),
 Audit('A3','VALID','Exact Fraction contract is explicit.','retain_control'),
 Audit('A4','VALID','Sequential rounding is explicit.','retain_control'),
 Audit('A5','VALID','Formula and zero exception are explicit.','retain_control'),
 Audit('B1','VALID','Inclusive interval contract is explicit.','retain_control'),
 Audit('B2','VALID','Order and non-mutation are explicit.','retain_control'),
 Audit('B3','VALID','State transition table is explicit.','retain_control'),
 Audit('B4','VALID','Tie ordering and invalid graph behavior are explicit.','retain_control'),
 Audit('B5','VALID','Trace and eviction contract are explicit.','retain_control'),
 Audit('C1','VALID','Public behavior establishes slice boundary.','retain_control'),
 Audit('C2','REQUIRES_REVALIDATION','Code correctness was coupled to fragile textual diagnosis heuristic and final truncation was not retained.','replace_with_C2_suite'),
 Audit('C3','VALID','Non-mutation requirement is explicit.','retain_control'),
 Audit('C4','AMBIGUOUS','Validator required age-only rule but prompt never stated consent semantics.','replace_C4_v1_1'),
 Audit('C5','AMBIGUOUS','Validator required ValueError and defined neither positive nor invalid input semantics.','replace_C5_v1_1'),
 Audit('D1','INVALID','It reused programming prompt and did not supply defective implementation/evidence.','replace_self_correction'),
 Audit('D2','INVALID','It reused programming prompt and did not supply defective implementation/evidence.','replace_self_correction'),
 Audit('D3','INVALID','It reused programming prompt and did not supply defective implementation/evidence.','replace_self_correction'),
 Audit('D4','INVALID','It reused programming prompt and did not supply defective implementation/evidence.','replace_self_correction'),
 Audit('D5','INVALID','It reused programming prompt and did not supply defective implementation/evidence.','replace_self_correction'),
 Audit('E1','INSUFFICIENT','Correct final text did not distinguish redundant/invented calls.','replace_complex_tools'),
 Audit('E2','INSUFFICIENT','Correct final text did not distinguish semantic argument errors.','replace_complex_tools'),
 Audit('E3','INSUFFICIENT','Tool path was shallow and did not test persistence.','replace_complex_tools'),
 Audit('E4','INSUFFICIENT','Recovery was measured only by final token match.','replace_complex_tools'),
 Audit('E5','INSUFFICIENT','No redundant-call/termination criterion.','replace_complex_tools'),
)

CORRECTED={
 'C4.1':{'version':'1.1.0','contract':'Implement is_adult(age: int, consent: bool) -> bool. A person is an adult exactly when age >= 18. consent is accepted for API compatibility and must not change the result.','public':[(-1,False,False),(17,True,False),(18,False,True),(18,True,True)],'diagnosis':{'cause':'boolean_operator','location':'return expression'}},
 'C5.1':{'version':'1.1.0','contract':'Implement parse_positive(text: str) -> int. Accept decimal integer text representing integers strictly greater than zero; return that integer. Raise ValueError for zero, negative integer text, or non-integer text.','public':[('7',7),('001',1),('0','ValueError'),('-1','ValueError'),('x','ValueError')],'diagnosis':{'cause':'invalid_input_handling','location':'exception/value validation'}},
 'C2.1':{'version':'1.1.0','contract':'Diagnose and correct round_half_down for non-negative Fraction. Nearest integer; exact .5 ties round down; exact arithmetic only.','subtests':['implement','locate_defect','correct_code','interpret_failure','reject_refuted_environment_hypothesis']}
}

def initialize():
    OUT.mkdir(parents=True,exist_ok=True)
    audit=[asdict(x) for x in AUDIT]
    write_atomic(OUT/'CHALLENGE_AUDIT.json',json.dumps(audit,ensure_ascii=False,indent=2))
    with (OUT/'CHALLENGE_AUDIT.csv').open('w',encoding='utf8',newline='') as f:
        f.write('id,status,rationale,action\n');
        for x in AUDIT: f.write(','.join('"'+str(v).replace('"','""')+'"' for v in (x.id,x.status,x.rationale,x.action))+'\n')
    write_atomic(OUT/'CORRECTED_CHALLENGES.json',json.dumps(CORRECTED,ensure_ascii=False,indent=2))
    historical=ROOT/'results'/'final-20261127'/'RESULTS.jsonl'
    checkpoint={'version':'1.1.0','created_utc':utc(),'stage':'audit_complete','completed_cases':0,'budget':{'max_cases':600,'used_cases':0,'max_model_calls':2000,'used_model_calls':0,'max_experiment_hours':6},'historical_results':str(historical),'historical_sha256':digest(historical),'pending':['validator implementation','security proof','parameter verification','corrected revalidation','agent capability baseline','tuning','escalation'],'limitations':['per-request overrides require direct confirmation before causal tuning claims']}
    write_atomic(OUT/'CHECKPOINT.json',json.dumps(checkpoint,ensure_ascii=False,indent=2))
    write_atomic(OUT/'BENCHMARK_AUDIT.md','# V1 audit\n\n'+ '\n'.join(f'- **{x.id} — {x.status}:** {x.rationale} Action: `{x.action}`.' for x in AUDIT)+'\n')
    return checkpoint
if __name__=='__main__': initialize()
