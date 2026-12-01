#!/usr/bin/env python3
"""Incremental Progress Guard V11.4 upgrade. No inference/network/restart."""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile, datetime
os.umask(0o077)
HOME=pathlib.Path.home()
BASE=pathlib.Path(os.environ.get('XDG_CONFIG_HOME',HOME/'.config'))/'opencode'
STATE=pathlib.Path(os.environ.get('XDG_STATE_HOME',HOME/'.local/state'))/'opencode-v11'
TARGET=BASE/'plugins/opencode-progress-guard/core.mjs'
RECORD=STATE/'upgrade-11.4.json'
OLD='e41e49017a5c1d10aa5f59c4bc9899fb9a897cfc5c40150aa6fa83dcf61c5fe7'
CORE="import { createHash, randomBytes } from 'node:crypto';\nimport { mkdir, appendFile, readFile } from 'node:fs/promises';\nimport { join } from 'node:path';\nimport { homedir } from 'node:os';\nconst roles=new Set(['planner-local','developer-32k','developer-64k','reviewer','debugger','tester','test-engineer','runtime-engineer','explorer','documenter','database']);\nconst reads=new Set(['read','grep','glob']);\nconst commands=new Set(['shell','bash','run_tests','build_project']);\nconst rootDefault=join(process.env.XDG_STATE_HOME||join(homedir(),'.local/state'),'opencode-v11');\nconst salt=randomBytes(32);\nconst stable=x=>Array.isArray(x)?x.map(stable):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,stable(x[k])])):x;\nconst hash=x=>createHash('sha256').update(salt).update(JSON.stringify(stable(x))??'undefined').digest('hex');\nconst key=e=>JSON.stringify([e.sessionID,e.agent]);\nconst bounded=(m,k,v,max=512)=>{if(!m.has(k)&&m.size>=max)m.delete(m.keys().next().value);m.set(k,v)};\nexport function cycle(h){for(let n=1;n<=4;n++){if(h.length<n*3)continue;const t=h.slice(-n*3);if(t.every((x,i)=>x===t[i%n]))return n;}return 0;}\n// Only explicit structured exit status or failed hook status qualifies as a failure.\nexport function failed(e){if(e.status==='failed'||e.status==='error')return true;const r=e.result;return !!r&&typeof r==='object'&&[r.exitCode,r.exit_code,r.metadata?.exitCode,r.metadata?.exit_code].some(n=>Number.isInteger(n)&&n!==0);}\nexport async function install(ctx,feature,opts={}){\n if(feature!=='progress')return;\n const root=opts.root||rootDefault, sessions=new Map(), pending=new Map();\n const log=async(e,event,extra={})=>{try{await mkdir(root,{recursive:true,mode:0o700});await appendFile(join(root,`progress-${new Date().toISOString().slice(0,10)}.jsonl`),JSON.stringify({at:new Date().toISOString(),event,session:hash(e.sessionID),agent:e.agent,tool:e.tool,...extra})+'\\n',{mode:0o600});}catch(err){console.warn('Progress Guard telemetry unavailable:',err.code||'error');}};\n const enabled=async()=>{try{return JSON.parse(await readFile(join(root,'settings.json'),'utf8')).progress!==false;}catch{return true;}};\n await ctx.session.hook('context',async e=>{\n  if(!roles.has(e.agent)||!e.sessionID)return;\n  const k=key(e);if(e.model?.providerID!=='bonsai'||!(await enabled())){sessions.delete(k);return;}\n  let s=sessions.get(k);if(!s){s={history:[],failedCommands:new Map(),warning:null,epoch:0};bounded(sessions,k,s);}\n  await log(e,'context_v114');\n  if(s.warning){const w=s.warning;s.warning=null;e.system.push({type:'text',text:`Progress Guard: ${w.kind==='command'?'Repeated command failure with identical observed arguments and result':'Repeated read/search pattern with identical observed results'} (count ${w.count}${w.period?`, period ${w.period}`:''}). This is a warning, not proof that project or external state is unchanged. Check whether new evidence or a code/environment change justifies repetition. Otherwise change strategy, persist progress, or report the blocker. Never claim success without validation.`});await log(e,'warning_delivered_v114',w);}\n });\n await ctx.tool.hook('execute.before',async e=>{\n  if(!roles.has(e.agent)||!e.sessionID||!e.id||!(await enabled()))return;\n  const k=key(e),s=sessions.get(k);if(!s)return;\n  // Any non-read operation may change state. Do not infer a stable workspace.\n  if(!reads.has(e.tool)&&!commands.has(e.tool)){s.history=[];s.failedCommands.clear();s.warning=null;s.epoch++;}\n  bounded(pending,JSON.stringify([k,e.id]),{tool:e.tool,input:hash(e.input),epoch:s.epoch,session:s},2048);\n });\n await ctx.tool.hook('execute.after',async e=>{\n  if(!e.sessionID||!e.id)return;\n  const k=key(e),pk=JSON.stringify([k,e.id]),p=pending.get(pk);pending.delete(pk);\n  const s=sessions.get(k);if(!p||!s||p.session!==s||p.epoch!==s.epoch||p.tool!==e.tool||!(await enabled()))return;\n  const sig=hash([e.tool,p.input,e.status,e.result??null,e.error?.message??null]);\n  if(reads.has(e.tool)){\n   if(e.status!=='completed'||e.result===undefined){s.history=[];return;}\n   s.history.push(sig);if(s.history.length>12)s.history.shift();const n=cycle(s.history);\n   if(n){s.warning={kind:'read_cycle',period:n,count:3};await log(e,'read_cycle_v114',s.warning);}\n  }else if(commands.has(e.tool)){\n   s.history=[];\n   // An arbitrary command may mutate files even if it fails. This remains observation only.\n   if(!failed(e)){s.failedCommands.clear();s.warning=null;return;}\n   const prev=s.failedCommands.get(p.input);const count=prev?.sig===sig?prev.count+1:1;\n   bounded(s.failedCommands,p.input,{sig,count},32);\n   if(count>=3){s.warning={kind:'command',count};await log(e,'failed_command_repeat_v114',s.warning);}\n  }\n });\n await log({},'progress_guard_loaded_v114');\n}\n"
TEST="import assert from 'node:assert/strict';\nimport {mkdtemp,rm,readFile,readdir} from 'node:fs/promises';\nimport {tmpdir} from 'node:os';import {join} from 'node:path';\nimport {install,cycle,failed} from './core.mjs';\nassert.equal(cycle(['a','b','a','b','a','b']),2);assert.equal(cycle(['a','b','a','b']),0);\nassert.equal(failed({status:'completed',result:'failed'}),false);assert.equal(failed({status:'completed',result:{metadata:{exitCode:1}}}),true);\nconst root=await mkdtemp(join(tmpdir(),'pg114-'));try{\n const h={};await install({session:{hook:async(n,f)=>h[n]=f},tool:{hook:async(n,f)=>h[n]=f}},'progress',{root});\n const e={agent:'developer-32k',sessionID:'s1',model:{providerID:'bonsai'},system:[]};let i=0;\n const context=async(x=e)=>{const v={...x,system:[]};await h.context(v);return v.system;};\n const call=async(tool,input,result,status='completed',x=e)=>{const v={...x,id:String(++i),tool,input};await h['execute.before'](v);await h['execute.after']({...v,result,status});};\n await context();for(let j=0;j<3;j++)await call('read',{filePath:'secret-path'},'secret-content');assert.match((await context())[0].text,/Repeated read/);assert.equal((await context()).length,0);\n for(let j=0;j<2;j++)await call('shell',{command:'secret-command'},{exitCode:1});await call('edit',{},'ok');await call('shell',{command:'secret-command'},{exitCode:1});assert.equal((await context()).length,0);\n for(let j=0;j<2;j++)await call('shell',{command:'secret-command'},{exitCode:1});assert.match((await context())[0].text,/Repeated command/);\n await call('shell',{command:'secret-command'},{exitCode:0});assert.equal((await context()).length,0);\n const other={...e,sessionID:'s2',model:{providerID:'openai'}};await context(other);for(let j=0;j<3;j++)await call('read',{},'same','completed',other);assert.equal((await context(other)).length,0);\n const researcher={...e,agent:'researcher'};await context(researcher);for(let j=0;j<3;j++)await call('read',{},'same','completed',researcher);assert.equal((await context(researcher)).length,0);\n const logs=(await Promise.all((await readdir(root)).filter(x=>x.endsWith('.jsonl')).map(x=>readFile(join(root,x),'utf8')))).join('');assert.match(logs,/progress_guard_loaded_v114/);assert.match(logs,/failed_command_repeat_v114/);assert.doesNotMatch(logs,/secret-path|secret-content|secret-command/);\n}finally{await rm(root,{recursive:true,force:true});}console.log('PASS: cycles, failure evidence, mutation reset, provider/session isolation, researcher exclusion, telemetry redaction');\n"

def digest(data): return hashlib.sha256(data).hexdigest()
def sha(p): return digest(p.read_bytes())
NEW=digest(CORE.encode())
def command(args):
    p=subprocess.run(args,text=True,capture_output=True,timeout=90)
    if p.returncode: raise RuntimeError(p.stdout+p.stderr)
    return p.stdout.strip()
def safe(p):
    if p.is_symlink(): raise RuntimeError(f'Refusing symlink: {p}')
def atomic(p,data):
    fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.v114-')
    try:
        with os.fdopen(fd,'wb') as f: f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
def test():
    runtime=shutil.which('bun') or shutil.which('node')
    if not runtime: raise RuntimeError('Bun or Node required')
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d);(p/'core.mjs').write_text(CORE);(p/'test.mjs').write_text(TEST)
        print(command([runtime,str(p/'test.mjs')]))
def audit():
    for p in (BASE,BASE/'plugins',TARGET.parent,TARGET,STATE,RECORD): safe(p)
    version=command(['opencode','--version'])
    if not re.fullmatch(r'(?:opencode\s+)?v?2\.4\.2',version,re.I): raise RuntimeError('Unexpected OpenCode version: '+version)
    if not TARGET.is_file() or sha(TARGET) not in (OLD,NEW): raise RuntimeError('Progress Guard source differs from known V11.1/V11.4; refusing overwrite')
    for n in ('research','tool','context'):
        p=BASE/'plugins'/f'opencode-{n}-guard'/'index.ts'
        if not p.is_file(): raise RuntimeError(f'Missing {n} guard')
    test();print('Audit PASS:',version,'Progress Guard',sha(TARGET))
def install():
    audit()
    if sha(TARGET)==NEW: print('Already upgraded');return
    STATE.mkdir(parents=True,exist_ok=True)
    backup=STATE/'backups'/('progress-11.4-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'));backup.mkdir(parents=True)
    original=TARGET.read_bytes();(backup/'core.mjs').write_bytes(original)
    record={'backup':str(backup/'core.mjs'),'before':OLD,'after':NEW}
    atomic(RECORD,json.dumps(record,indent=2).encode())
    if sha(TARGET)!=OLD: raise RuntimeError('Concurrent modification')
    atomic(TARGET,CORE.encode());print('Updated Progress Guard only. Backup:',backup)
    print('No model request, restart, or configuration change. Restart OpenCode when idle.')
def rollback():
    for p in (BASE,BASE/'plugins',TARGET.parent,TARGET,STATE,RECORD):safe(p)
    r=json.loads(RECORD.read_text());b=pathlib.Path(r['backup']);safe(b)
    if b.resolve().parent.parent!= (STATE/'backups').resolve() or sha(b)!=OLD or sha(TARGET)!=NEW: raise RuntimeError('Unexpected backup or modified target; refusing rollback')
    atomic(TARGET,b.read_bytes());print('Restored Progress Guard V11.1. Other guards untouched.')
def status():
    print('Progress Guard:', '11.4' if TARGET.is_file() and sha(TARGET)==NEW else 'not 11.4')
    counts={}
    for p in sorted(STATE.glob('progress-*.jsonl')):
        with p.open() as f:
            for line in f:
                try:
                    e=json.loads(line);k=e['event'];counts[k]=counts.get(k,0)+1
                except (ValueError,KeyError):pass
    print(json.dumps(counts,indent=2))
    print('Real hook evidence:', 'load/context observed' if all(counts.get(k) for k in ('progress_guard_loaded_v114','context_v114')) else 'pending; observe a normal local session after restart')
    print('Counts are cumulative, not proof of complete integration or loop detection coverage.')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['audit','install','rollback','status','test']);a=p.parse_args()
    try: globals()[a.action]()
    except Exception as e: print('ERROR:',e,file=sys.stderr);sys.exit(1)
