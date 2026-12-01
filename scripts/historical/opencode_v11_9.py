#!/usr/bin/env python3
"""V11.9 read-only audit, combined simulated integration, and real telemetry observation."""
import argparse, collections, datetime as dt, hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile
os.umask(0o077)
BASE=pathlib.Path(os.environ.get('XDG_CONFIG_HOME',pathlib.Path.home()/'.config'))/'opencode'
STATE=pathlib.Path(os.environ.get('XDG_STATE_HOME',pathlib.Path.home()/'.local/state'))/'opencode-v11'
SPECS={'tool': {'directory': 'opencode-tool-guard', 'sha256': '5cd9eda6a64030bbd79666fa26567a3c7d964c789f1f2d0037178812583d8dc3', 'loaded': 'tool_guard_loaded', 'pattern': 'tool-*.jsonl'}, 'progress': {'directory': 'opencode-progress-guard', 'sha256': '2c9bcd235c15f3138a762845f2407b066ead82a102076df417a25de510930096', 'loaded': 'progress_guard_loaded_v114', 'pattern': 'progress-*.jsonl'}, 'context': {'directory': 'opencode-context-guard', 'sha256': '2ee06869f1b48b399823d892a77d5722ead800100e6280d43bdb2e161af325c7', 'loaded': 'context_guard_loaded_v115', 'pattern': 'context-*.jsonl'}, 'completion': {'directory': 'opencode-completion-guard', 'sha256': '2ac05638c12bb4c453ef8833bd0c5658ca1bdc449cbc6a84f5d9884201d44cad', 'loaded': 'completion_guard_loaded_v116', 'pattern': 'completion-v116.jsonl'}, 'toolkit': {'directory': 'opencode-engineering-toolkit', 'sha256': 'a3940f1d79f1c341675b7e848522c321dc001a700e73bb55c1de51a7aac511d4', 'loaded': 'loaded_v117', 'pattern': 'toolkit-v117.jsonl'}}
HARNESS=r'''
import assert from 'node:assert/strict';
import {mkdir,writeFile,readFile,readdir} from 'node:fs/promises';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const [root,plugins]=process.argv.slice(2), project=join(root,'project'), state=join(root,'state');
await mkdir(project,{recursive:true});await mkdir(state);await writeFile(join(project,'pom.xml'),'<project/>');
const hooks=new Map(), tools={};
const hook=async(n,f)=>{if(!hooks.has(n))hooks.set(n,[]);hooks.get(n).push(f);};
const ctx={location:{directory:project,project:{directory:project}},session:{hook},tool:{hook,transform:async f=>f({add:t=>{assert(!tools[t.name]);tools[t.name]=t;}})}};
for(const [name,dir] of [['tool','tool-guard'],['progress','progress-guard'],['context','context-guard'],['completion','completion-guard'],['toolkit','engineering-toolkit']]){
 const m=await import(pathToFileURL(join(plugins,'opencode-'+dir,'core.mjs')).href);
 if(['tool','progress','context'].includes(name))await m.install(ctx,name,{root:state,project});else await m.install(ctx,{root:state,project});
}
const dispatch=async(n,e)=>{for(const f of hooks.get(n)||[])await f(e);};
const digest=x=>createHash('sha256').update(x).digest('hex');
await mkdir(join(state,'toolkit-projects'));await writeFile(join(state,'toolkit-projects',digest(project)+'.json'),JSON.stringify({project}));
const id={sessionID:'ses-smoke',agent:'developer-32k',model:{providerID:'bonsai'}};
const context=()=>({...id,system:[],tools:{...tools,read:{input:{type:'object',properties:{filePath:{type:'string'}},required:['filePath']}}}});
let e=context();await dispatch('context',e);assert(e.system.some(x=>x.text?.includes('Completion Guard')));assert(e.tools.eng_project_info);
let res=await tools.eng_project_info.execute({},id);assert.match(res.content,/pom.xml/);
for(let i=0;i<3;i++){const call={...id,id:'call-'+i,tool:'read',input:{filePath:'pom.xml'},status:'completed',result:{content:'same'}};await dispatch('execute.before',call);await dispatch('execute.after',call);}
e=context();await dispatch('context',e);assert(e.system.some(x=>x.text?.includes('Progress Guard')));
await dispatch('compaction',{...id,system:[]});e=context();await dispatch('context',e);assert(e.system.some(x=>x.text?.includes('Context recovery')));
const excluded={...context(),agent:'researcher'};await dispatch('context',excluded);assert(!excluded.tools.eng_project_info);await assert.rejects(()=>tools.eng_project_info.execute({},excluded));
const remote={...context(),model:{providerID:'openai'}};await dispatch('context',remote);assert(!remote.tools.eng_project_info);await assert.rejects(()=>tools.eng_project_info.execute({},remote));
const events=[];for(const f of await readdir(state)){if(f.endsWith('.jsonl'))for(const l of (await readFile(join(state,f),'utf8')).trim().split('\n'))events.push(JSON.parse(l).event);}
for(const expected of ['tool_guard_loaded','progress_guard_loaded_v114','context_guard_loaded_v115','completion_guard_loaded_v116','loaded_v117','before_v113','after_v113','read_cycle_v114','recovery_fallback_v115','completion_observation','completed'])assert(events.includes(expected),expected);
console.log('PASS: combined hooks, tool invocation, repeated-read warning, compaction fallback, completion advisory, provider/role exclusion and telemetry (SIMULATED).');
'''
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
 print('PASS: expected core files. Entry-point behavior and runtime still unverified.')

def combined(base=BASE):
 if any(x!='MATCH' for x in inventory(base).values()):raise RuntimeError('Combined test requires exact expected core files')
 node=shutil.which('node') or shutil.which('bun')
 if not node:raise RuntimeError('Node or Bun required')
 with tempfile.TemporaryDirectory(prefix='opencode-v119-') as d:
  root=pathlib.Path(d); f=root/'combined.mjs';f.write_text(HARNESS)
  subprocess.run([node,str(f),str(root),str(base/'plugins')],check=True,timeout=60)

def mark():
 STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
 p=STATE/'validation-v119-start.json'; v={'since':dt.datetime.now(dt.timezone.utc).isoformat()}
 fd,tmp=tempfile.mkstemp(dir=STATE,prefix='.validation-');
 with os.fdopen(fd,'w') as f:json.dump(v,f)
 os.replace(tmp,p);print('Observation window:',v['since'],'; restart OpenCode only when idle. No inference requested.')

def status():
 inventory(); marker=STATE/'validation-v119-start.json'; since=None
 if marker.is_file():since=dt.datetime.fromisoformat(json.loads(marker.read_text())['since'])
 print('Observation window:',since or 'ALL HISTORY (not current-process proof)')
 for name,s in SPECS.items():
  events=collections.Counter(); malformed=0
  for p in STATE.glob(s['pattern']):
   if p.is_symlink() or not p.is_file():continue
   with p.open(errors='replace') as f:
    for line in f:
     try:
      x=json.loads(line); event=x['event']; timestamp=dt.datetime.fromisoformat(x['at'].replace('Z','+00:00'))
      if since is not None and timestamp<since:continue
      if isinstance(event,str):events[event]+=1
     except (ValueError,KeyError,TypeError,AttributeError):malformed+=1
  print(name, 'LOAD_EVENT_SEEN' if events[s['loaded']] else 'LOAD_UNVERIFIED',json.dumps(dict(events),sort_keys=True),'malformed:',malformed)
 print('Events are cumulative within the window; not proof of parser coverage, same-session correlation, or correctness. No raw telemetry printed.')
 print('Research Guard and Team Control runtime validation: NOT TESTED.')

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['audit','test','mark','status']);a=p.parse_args()
 try: {'audit':audit,'test':combined,'mark':mark,'status':status}[a.command]()
 except (OSError,RuntimeError,ValueError,subprocess.SubprocessError) as e:print('ERROR:',e,file=sys.stderr);return 1
 return 0
if __name__=='__main__':sys.exit(main())
