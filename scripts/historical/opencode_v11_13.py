#!/usr/bin/env python3
"""V11.13 read-only audit, combined simulated integration, and real telemetry observation."""
import argparse, collections, datetime as dt, hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile
os.umask(0o077)
BASE=pathlib.Path(os.environ.get('XDG_CONFIG_HOME',pathlib.Path.home()/'.config'))/'opencode'
STATE=pathlib.Path(os.environ.get('XDG_STATE_HOME',pathlib.Path.home()/'.local/state'))/'opencode-v11'
SPECS={'tool': {'directory': 'opencode-tool-guard', 'sha256': 'c491c04e8d9208aa30c6bb0f43d1c0d31b4db93ce1d711bffa6b2ea38812da33', 'loaded': 'tool_guard_loaded', 'pattern': 'tool-*.jsonl'}, 'progress': {'directory': 'opencode-progress-guard', 'sha256': '4b176b7ead16e8f3dd75ca435a3cd2bef2b9cb0a785cc585cabab37cbb2ef026', 'loaded': 'progress_guard_loaded_v114', 'pattern': 'progress-*.jsonl'}, 'context': {'directory': 'opencode-context-guard', 'sha256': 'c112f53d5f968d67f2c571f6e66016a0323bcfdf43f7e1431b7cbaeaef30f2e3', 'loaded': 'context_guard_loaded_v115', 'pattern': 'context-*.jsonl'}, 'completion': {'directory': 'opencode-completion-guard', 'sha256': '6ceaf45de824d15d681bfafb1d96baf44fcbcff3c1e06011180b170842db5518', 'loaded': 'completion_guard_loaded_v116', 'pattern': 'completion-v116.jsonl'}, 'toolkit': {'directory': 'opencode-engineering-toolkit', 'sha256': '19a7d35d490cb356ef2414c583701e008f47c12003de24602a00bc8ef73bb775', 'loaded': 'loaded_v1110', 'pattern': 'toolkit-v1110.jsonl'}}
RESEARCH={'index.ts': 'c74e77dbed1a9bf07869be0eeb2555aa1a63aa49ff85b5acb22b0ac69a5ee1f5', 'package.json': 'f991d17d29890dc5727b06bc943348fcbf8bd746fcd5ade377a71c9bbcbda9b3', 'scripts/integrate.mjs': 'a582358c9c6af957270ff9839393a7c35f59bc07c48550d83e42921f36c63d59', 'README.md': '4de52a86b72d42e0eb8fbbe208cca5fa755e1854f26d21acfe42e213b09538a9', 'src/team.ts': '5a572a478defec24440ac8faab21c41a3ac8dd542db774a5526340b1fb55e5eb', 'src/progress.ts': '68c9fc0bda23fd89c1dd59836db87edd36dda8e4f944b3f325e8ca06341570a3', 'src/evidence.ts': 'e0adf897c531ddf32ede36085e8daec47d692c950b743338dec555b6f8d40c87', 'src/source.ts': '5a80048b592ac1a1f995b05e92fb6b081213d5377206732b3d8e9e0947bd7c04', 'src/guard.ts': 'b65550ac358752807fd733dbfa08bafa6f62148505c32972bf83e06b23f30867', 'src/core.ts': 'c669885c693651aef07a4c59f0f96e1330e90b83a3b5de0432ffe623e78d637c', 'src/state.ts': '1f0a336db244ad7df984fb345c1a5df6ce9fc750b6a96107182ffe5571ed9a26', 'src/binding.ts': 'd1331e20520ca989bbbc5bdb0d22237a6929a35c7399966d37fd184cd7a4d979', 'test/team.test.ts': '122a8e2d5b66676b188dd3017913ec85aa0093557f25be720279545b96551b70', 'test/source.test.ts': 'd6a9a3a60299947ce8105696d9619f8178e167d49b9fcb3e9c85bf0df04f78fe', 'test/progress.test.ts': '761462690f231aa7590e3dd5e3fb25b1e08e1033272d4533706e4fd6f8ed2c05', 'test/core.test.ts': 'a8a2d38de9f7ac45702f419b6679518a88d639e5e9e6ac7a026ecd0c3a64b06a', 'test/evidence.test.ts': '95d51a1f915f64c28580ed699d1f45374591a3d527961b1036a8b563326d2467', 'test/hooks.test.ts': '960edb06e7bbc70da0603a87abf93ed1c27557af4dd0906fac2e327cd4d86c3f'}
HARNESS="\nimport assert from 'node:assert/strict';\nimport {mkdir,writeFile,readFile,readdir} from 'node:fs/promises';\nimport {join} from 'node:path';\nimport {createHash} from 'node:crypto';\nimport {pathToFileURL} from 'node:url';\nconst [root,plugins]=process.argv.slice(2), project=join(root,'project'), state=join(root,'state');\nawait mkdir(project,{recursive:true});await mkdir(state);await writeFile(join(project,'pom.xml'),'<project/>');\nconst hooks=new Map(), tools={};\nconst hook=async(n,f)=>{if(!hooks.has(n))hooks.set(n,[]);hooks.get(n).push(f);};\nconst ctx={location:{directory:project,project:{directory:project}},session:{hook},tool:{hook,transform:async f=>f({add:t=>{assert(!tools[t.name]);tools[t.name]=t;}})}};\nfor(const [name,dir] of [['tool','tool-guard'],['progress','progress-guard'],['context','context-guard'],['completion','completion-guard'],['toolkit','engineering-toolkit']]){\n const m=await import(pathToFileURL(join(plugins,'opencode-'+dir,'core.mjs')).href);\n if(['tool','progress','context'].includes(name))await m.install(ctx,name,{root:state,project});else await m.install(ctx,{root:state,project});\n}\nconst dispatch=async(n,e)=>{for(const f of hooks.get(n)||[])await f(e);};\nconst digest=x=>createHash('sha256').update(x).digest('hex');\nawait mkdir(join(state,'toolkit-projects'));await writeFile(join(state,'toolkit-projects',digest(project)+'.json'),JSON.stringify({project}));\nawait writeFile(join(state,'policy-v112.json'),JSON.stringify({version:1,mode:'ADVISE'}));\nconst id={sessionID:'ses-smoke',agent:'developer-32k',model:{providerID:'bonsai'}};\nconst context=()=>({...id,system:[],tools:{...tools,read:{input:{type:'object',properties:{filePath:{type:'string'}},required:['filePath']}}}});\nlet e=context();await dispatch('context',e);assert(e.system.some(x=>x.text?.includes('Completion Guard')));assert(e.tools.eng_project_info);\nlet res=await tools.eng_project_info.execute({},id);assert.match(res.content,/pom.xml/);\nfor(let i=0;i<3;i++){const call={...id,id:'call-'+i,tool:'read',input:{filePath:'pom.xml'},status:'completed',result:{content:'same'}};await dispatch('execute.before',call);await dispatch('execute.after',call);}\ne=context();await dispatch('context',e);assert(e.system.some(x=>x.text?.includes('Progress Guard')));\nawait dispatch('compaction',{...id,system:[]});e=context();await dispatch('context',e);assert(e.system.some(x=>x.text?.includes('Context recovery')));\nconst excluded={...context(),agent:'researcher'};await dispatch('context',excluded);assert(!excluded.tools.eng_project_info);await assert.rejects(()=>tools.eng_project_info.execute({},excluded));\nconst remote={...context(),model:{providerID:'openai'}};await dispatch('context',remote);assert(!remote.tools.eng_project_info);await assert.rejects(()=>tools.eng_project_info.execute({},remote));\nconst events=[];for(const f of await readdir(state)){if(f.endsWith('.jsonl'))for(const l of (await readFile(join(state,f),'utf8')).trim().split('\\n'))events.push(JSON.parse(l).event);}\nfor(const expected of ['tool_guard_loaded','progress_guard_loaded_v114','context_guard_loaded_v115','completion_guard_loaded_v116','loaded_v1110','before_v113','after_v113','read_cycle_v114','recovery_fallback_v115','completion_observation','completed'])assert(events.includes(expected),expected);\nconsole.log('PASS: combined hooks, tool invocation, repeated-read warning, compaction fallback, completion advisory, provider/role exclusion and telemetry (SIMULATED).');\n"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inventory(base=BASE):
 result={}
 for name,s in SPECS.items():
  d=base/'plugins'/s['directory']; p=d/'core.mjs'; idx=d/'index.ts'
  if not p.is_file() or not idx.is_file(): status='MISSING'
  elif p.is_symlink() or idx.is_symlink() or d.is_symlink(): status='SYMLINK_UNVERIFIED'
  else: status='MATCH' if sha(p)==s['sha256'] else 'DIFFERENT'
  result[name]=status;print(f'{name}: {status}')
 return result

def audit():
 if not shutil.which('opencode'):raise RuntimeError('OpenCode executable not found')
 p=subprocess.run(['opencode','--version'],capture_output=True,text=True,timeout=15); print(p.stdout.strip());
 if p.returncode or p.stdout.strip() not in ('2.4.2','v2.4.2','opencode v2.4.2','opencode 2.4.2'):raise RuntimeError('Expected OpenCode 2.4.2')
 r=inventory(); print('Research Guard present:',(BASE/'plugins/opencode-research-guard/index.ts').is_file()); print('AGENTS.md SHA256:',sha(BASE/'AGENTS.md') if (BASE/'AGENTS.md').is_file() else 'missing');
 if any(x!='MATCH' for x in r.values()):raise RuntimeError('Resolve missing/different versions before combined test. No changes made.')
 verify_research(); print('PASS: expected core and Research Guard source files. Runtime still unverified.')

def combined(base=BASE):
 if any(x!='MATCH' for x in inventory(base).values()):raise RuntimeError('Combined test requires exact expected core files')
 node=shutil.which('node') or shutil.which('bun')
 if not node:raise RuntimeError('Node or Bun required')
 with tempfile.TemporaryDirectory(prefix='opencode-v1113-') as d:
  root=pathlib.Path(d); f=root/'combined.mjs';f.write_text(HARNESS)
  subprocess.run([node,str(f),str(root),str(base/'plugins')],check=True,timeout=60)


def verify_research():
 for name,digest in RESEARCH.items():
  p=BASE/'plugins/opencode-research-guard'/name
  if any(x.is_symlink() for x in (p,*p.parents)) or not p.is_file() or sha(p)!=digest:raise RuntimeError('Research Guard baseline mismatch: '+name)
 print('Research Guard / Team Control source: MATCH')

def mark():
 STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
 if any(x.is_symlink() for x in (STATE,*STATE.parents)):raise RuntimeError('Symlink state path')
 p=STATE/'validation-v1113-start.json'
 fd,tmp=tempfile.mkstemp(dir=STATE,prefix='.validation-')
 with os.fdopen(fd,'w') as f:json.dump({'since':dt.datetime.now(dt.timezone.utc).isoformat()},f)
 os.replace(tmp,p); print('Observation window opened. No model calls.')

def status():
 marker=STATE/'validation-v1113-start.json'
 if not marker.is_file() or marker.is_symlink():raise RuntimeError('Run mark first')
 since=dt.datetime.fromisoformat(json.loads(marker.read_text())['since'])
 print('Observation window:',since)
 for name,s in SPECS.items():
  events=collections.Counter(); malformed=0
  for p in STATE.glob(s['pattern']):
   if p.is_symlink() or not p.is_file():continue
   with p.open(errors='replace') as f:
    for line in f:
     try:
      x=json.loads(line); stamp=dt.datetime.fromisoformat(x['at'].replace('Z','+00:00'))
      if stamp>=since and isinstance(x['event'],str):events[x['event']]+=1
     except (ValueError,TypeError,KeyError,AttributeError):malformed+=1
  print(name,'LOAD_EVENT_SEEN' if events[s['loaded']] else 'LOAD_UNVERIFIED',json.dumps(dict(events),sort_keys=True),'malformed:',malformed)
 print('Window counts are not same-session proof. Team Control, Research Guard, permission enforcement and behavioral correctness require separate real scenarios.')

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['audit','test','mark','status']);a=p.parse_args()
 try: {'audit':audit,'test':combined,'mark':mark,'status':status}[a.command]()
 except (OSError,RuntimeError,ValueError,subprocess.SubprocessError) as e:print('ERROR:',e,file=sys.stderr);return 1
 return 0
if __name__=='__main__':sys.exit(main())
