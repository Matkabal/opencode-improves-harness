"""Viability-only KV stage; does not mutate Bonsai configuration."""
from pathlib import Path
import json,subprocess
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results'/'v1.1-20261127'
def main():
 help=subprocess.run([r'C:\Users\Gamer\Desktop\novasias\Bonsai-demo\bin\cuda\llama-server.exe','--help'],capture_output=True,text=True).stdout
 candidates=['q4_0','q8_0','f16'];data={'status':'PREPARED_NOT_EXECUTED','supported_cli_option':'--cache-type-k' in help and '--cache-type-v' in help,'candidates':candidates,'baseline':{'k':'q4_0','v':'q4_0'},'reason':'Temporary preset/restart experiment is queued only after dedicated smoke-test implementation.'}
 (OUT/'KV_CACHE_BENCHMARK.md').write_text('# KV Cache Benchmark\n\n```json\n'+json.dumps(data,indent=2)+'\n```\n',encoding='utf8')
if __name__=='__main__':main()
