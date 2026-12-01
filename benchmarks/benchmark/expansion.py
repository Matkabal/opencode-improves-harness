"""Non-invasive infrastructure inventory and experiment-plan generator for V1.1 expansion."""
from __future__ import annotations
import json, os, subprocess
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'results'/'v1.1-20261127'
def now(): return datetime.now(timezone.utc).isoformat()
def cmd(args):
 try:return subprocess.run(args,capture_output=True,text=True,timeout=20).stdout.strip()
 except Exception as e:return f'UNAVAILABLE: {e}'
def main():
 OUT.mkdir(exist_ok=True); records=OUT/'RESULTS.jsonl'; n=sum(1 for x in records.open(encoding='utf8')) if records.exists() else 0
 inventory={'captured_utc':now(),'llama_server_version':cmd([r'C:\Users\Gamer\Desktop\novasias\Bonsai-demo\bin\cuda\llama-server.exe','--version']),'gpu':cmd(['nvidia-smi','--query-gpu=name,driver_version,memory.total,memory.used,utilization.gpu,temperature.gpu','--format=csv,noheader']),'wsl_memory':cmd(['wsl.exe','-e','sh','-lc','free -h']),'docker':cmd(['wsl.exe','-u','root','-e','docker','info','--format','{{.ServerVersion}} {{.SecurityOptions}}']),'observed_cases_v11':n,'verified':'No inference-server configuration was changed by this inventory.'}
 (OUT/'INFRASTRUCTURE_INVENTORY.json').write_text(json.dumps(inventory,indent=2,ensure_ascii=False),encoding='utf8')
 (OUT/'INFRASTRUCTURE_INVENTORY.md').write_text('# Infrastructure inventory\n\n```json\n'+json.dumps(inventory,indent=2,ensure_ascii=False)+'\n```\n',encoding='utf8')
 budget={'v1_historical_cases':230,'v11_original_max_cases':600,'v11_original_observed_cases':n,'expansion_max_cases':400,'expansion_max_calls':1500,'expansion_max_hours':6,'expansion_used_cases':0,'status':'prepared_not_started'}
 (OUT/'EXPERIMENT_BUDGET.json').write_text(json.dumps(budget,indent=2),encoding='utf8')
 (OUT/'PENDING_EXPERIMENTS.md').write_text('# Pending experiments\n\n## Requires explicit temporary Bonsai-change authorization\n\n- MTP on/off\n- KV01–KV05 cache precision\n- 32K/64K controlled comparison\n- GPU/offload/batch/Flash Attention alternatives\n\n## Ready without server changes\n\n- resource inventory and telemetry\n- context-pressure prompts within current 32K profiles\n- local GGUF inventory\n- V1.1 professional, tools, loops, escalation validators\n',encoding='utf8')
 cp=OUT/'CHECKPOINT.json'; data=json.loads(cp.read_text(encoding='utf-8-sig')); data.update({'updated_utc':now(),'stage':'v11_original_completed','completed_cases':n,'budget':{**data['budget'],'used_cases':n},'pending':['expansion_context_retrieval','kv_cache_temporary_preset','quantization_comparison_if_equivalent'],'expansion':budget}); cp.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':main()
