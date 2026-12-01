#!/usr/bin/env python3
"""Install independent OpenCode V11 guard plugins. No network or inference calls."""
import argparse, datetime, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile
os.umask(0o077)
HOME=pathlib.Path.home()
BASE=pathlib.Path(os.environ.get('XDG_CONFIG_HOME',HOME/'.config'))/'opencode'
STATE=pathlib.Path(os.environ.get('XDG_STATE_HOME',HOME/'.local/state'))/'opencode-v11'
NAMES=('tool','progress','context')
PREFIX='opencode-'

def run(args, cwd=None):
    return subprocess.run(args,cwd=cwd,check=True,text=True,capture_output=True,timeout=90).stdout.strip()

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def target(n): return BASE/'plugins'/f'opencode-{n}-guard'
def ensure_safe(p):
    if p.is_symlink(): raise RuntimeError(f'Refusing symbolic link: {p}')
def preflight():
    for p in (BASE,BASE/'plugins',STATE): ensure_safe(p)
    version=run(['opencode','--version'])
    if not re.fullmatch(r'(?:opencode\s+)?v?2\.4\.2', version.strip(), flags=re.IGNORECASE): raise RuntimeError(f'Expected OpenCode 2.4.2; found {version}. Audit required before install.')
    rg=BASE/'plugins/opencode-research-guard'
    entry=rg/'index.ts'
    if not entry.is_file() or '@opencode/plugin' not in entry.read_text(): raise RuntimeError('Expected V2 Research Guard not found; no changes applied.')
    print('OpenCode:',version,'| Bun:',run(['bun','--version']))
    print('Research Guard SHA256:',sha(entry))
    return rg

def payload(root):
    for name in NAMES:
        d=root/f'opencode-{name}-guard';d.mkdir(parents=True)
        (d/'index.ts').write_text('import { Plugin } from "@opencode/plugin"\nimport { install } from "./core.mjs"\nexport default Plugin.define({id:"opencode-'+name+'-guard",async setup(ctx){await install(ctx,"'+name+'")}})\n')
        (d/'core.mjs').write_text(CORE)
        (d/'package.json').write_text(json.dumps({'name':f'opencode-{name}-guard','private':True,'type':'module'},indent=2)+'\n')
        (d/'README.md').write_text('V11 initial release. No changes to existing permissions. See installer help. Researcher and online planner excluded.\n')
    (root/'core.mjs').write_text(CORE);(root/'test.mjs').write_text(TEST)

def audit():
    rg=preflight()
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp);payload(root);print(run(['bun','run',str(root/'test.mjs')]))
    for name in NAMES: print(name, 'present' if target(name).exists() else 'not installed')
    print('State:',STATE)
    print('Audit done; no configuration changed.')

def install():
    rg=preflight(); before={str(p.relative_to(rg)):sha(p) for p in rg.rglob('*') if p.is_file() and not p.is_symlink() and 'node_modules' not in p.parts}
    for name in NAMES:
        p=target(name);ensure_safe(p)
        if p.exists(): raise RuntimeError(f'{p} exists; rollback first or inspect manually. No overwrite.')
    STATE.mkdir(parents=True,exist_ok=True); BASE.joinpath('plugins').mkdir(parents=True,exist_ok=True)
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup=STATE/'backups'/stamp;backup.mkdir(parents=True)
    # Preserve configuration and the Research Guard; never copy secrets into an export.
    for n in ('opencode.json','opencode.jsonc','AGENTS.md'):
        p=BASE/n
        if p.is_file() and not p.is_symlink(): shutil.copy2(p,backup/n)
    shutil.copytree(rg,backup/'research-guard',symlinks=True,ignore=shutil.ignore_patterns('node_modules','.git'))
    created=[]
    try:
        with tempfile.TemporaryDirectory(prefix='.v11-stage-',dir=STATE) as tmp:
            root=pathlib.Path(tmp);payload(root);print(run(['bun','run',str(root/'test.mjs')]))
            for name in NAMES:
                p=target(name)
                # Stage on the same filesystem as the destination, then atomic rename.
                stage=pathlib.Path(tempfile.mkdtemp(prefix='.v11-stage-',dir=BASE/'plugins'))
                try:
                    shutil.copytree(root/p.name,stage,dirs_exist_ok=True)
                    if p.exists(): raise RuntimeError(f'Destination appeared: {p}')
                    stage.rename(p);created.append(p)
                finally:
                    if stage.exists(): shutil.rmtree(stage)
        after={str(p.relative_to(rg)):sha(p) for p in rg.rglob('*') if p.is_file() and not p.is_symlink() and 'node_modules' not in p.parts}
        if before!=after: raise RuntimeError('Research Guard changed during installation; concurrent modification detected.')
        manifest={'created':{p.name:{str(f.relative_to(p)):sha(f) for f in p.rglob('*') if f.is_file()} for p in created},'backup':str(backup),'version':'11.0-initial'}
        (backup/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        (STATE/'last-install.json').write_text(json.dumps(manifest,indent=2)+'\n')
    except BaseException:
        for p in created: shutil.rmtree(p)
        raise
    print('Installed:',*[str(p) for p in created],sep='\n')
    print('Backup:',backup)
    print('Research Guard unchanged. No restart, model request or provider configuration change.')
    print('Restart OpenCode manually only in an idle window; real hook execution still requires verification.')

def rollback():
    manifest=json.loads((STATE/'last-install.json').read_text())
    for name,files in manifest['created'].items():
        if name not in [target(n).name for n in NAMES]: raise RuntimeError('Unexpected manifest path')
        p=BASE/'plugins'/name;ensure_safe(p)
        if not p.exists(): continue
        actual={str(f.relative_to(p)):sha(f) for f in p.rglob('*') if f.is_file() and not f.is_symlink()}
        if actual!=files: raise RuntimeError(f'{p} changed since installation; refusing automatic removal.')
    for name in manifest['created']:
        p=BASE/'plugins'/name
        if p.exists(): shutil.rmtree(p)
    print('New plugins removed. Research Guard and existing configuration untouched. Logs retained.')

def configure(args):
    STATE.mkdir(parents=True,exist_ok=True)
    p=STATE/'settings.json';ensure_safe(p)
    cfg=json.loads(p.read_text()) if p.exists() else {}
    cfg[args.feature]=args.value=='on'
    fd,tmp=tempfile.mkstemp(dir=STATE)
    with os.fdopen(fd,'w') as f: json.dump(cfg,f,indent=2);f.write('\n')
    os.replace(tmp,p);print(json.dumps(cfg,indent=2))

def status():
    for n in NAMES: print(f'{n}: {target(n)} ({"present" if target(n).exists() else "absent"})')
    p=STATE/'settings.json';print('Settings:',p.read_text() if p.exists() else 'defaults: tool/progress/context on; normalizeRead off')
    for p in sorted(STATE.glob('*.jsonl')):
        counts={}
        for line in p.open():
            try: k=json.loads(line)['event'];counts[k]=counts.get(k,0)+1
            except (ValueError,KeyError): continue
        print(p.name,counts)

CORE = "import { createHash, randomBytes } from 'node:crypto';\nimport { mkdir, appendFile, readFile, writeFile, rename } from 'node:fs/promises';\nimport { join } from 'node:path';\nimport { homedir } from 'node:os';\nconst roles = new Set(['planner-local','developer-32k','developer-64k','reviewer','debugger','tester','test-engineer','runtime-engineer','explorer','documenter','database']);\nconst eligible = e => roles.has(e.agent);\nconst local = e => eligible(e) && e.model?.providerID === 'bonsai';\nconst stable = x => Array.isArray(x) ? x.map(stable) : x && typeof x==='object' ? Object.fromEntries(Object.keys(x).sort().map(k=>[k,stable(x[k])])) : x;\n// Per-process salted hashes: no raw commands, source, prompts or tool results in telemetry.\nconst salt = randomBytes(32);\nconst hash = x => createHash('sha256').update(salt).update(JSON.stringify(stable(x)) ?? 'undefined').digest('hex');\nconst key = e => `${e.sessionID}:${e.agent}`;\nconst stateRoot = join(process.env.XDG_STATE_HOME || join(homedir(),'.local/state'),'opencode-v11');\nexport function reorder(schema) {\n  if (!schema || schema.type !== 'object' || !schema.properties || !Array.isArray(schema.required)) return schema;\n  const entries = Object.entries(schema.properties);\n  const sorted = [...entries].sort(([a],[b])=>Number(schema.required.includes(b))-Number(schema.required.includes(a)) || Number(/^(content|newString|text)$/.test(a))-Number(/^(content|newString|text)$/.test(b)));\n  return {...schema,properties:Object.fromEntries(sorted)};\n}\nexport function normalizeRead(input, schema) {\n  if (!input || typeof input!=='object' || Array.isArray(input) || schema?.properties?.filePath?.type!=='string') return input;\n  const aliases=['file_path','path'].filter(k=>Object.hasOwn(input,k));\n  if(aliases.length!==1 || Object.hasOwn(input,'filePath') || Object.hasOwn(schema.properties,aliases[0]) || typeof input[aliases[0]]!=='string' || !input[aliases[0]].trim()) return input;\n  const copy={...input,filePath:input[aliases[0]]}; delete copy[aliases[0]]; return copy;\n}\nexport function cycle(history) {\n  for(let n=1;n<=4;n++) { if(history.length<n*3)continue; const tail=history.slice(-n*3); if(tail.every((v,i)=>v===tail[i%n]))return n; } return 0;\n}\nfunction boundedMap(map,k,v,max=512){if(!map.has(k)&&map.size>=max)map.delete(map.keys().next().value);map.set(k,v);}\nexport async function install(ctx, feature, opts={}) {\n  const root=opts.root || stateRoot;\n  const schemas=new Map(), histories=new Map(), warnings=new Map(), starts=new Map();\n  const log=async (e,event,extra={})=>{try{await mkdir(root,{recursive:true,mode:0o700});await appendFile(join(root,`${feature}-${new Date().toISOString().slice(0,10)}.jsonl`),JSON.stringify({at:new Date().toISOString(),event,session:hash(e.sessionID),agent:e.agent,tool:e.tool,...extra})+'\\n',{mode:0o600});}catch(err){console.warn('OpenCode V11 telemetry unavailable:',err.code||'error');}};\n  const config=async()=>{try{return JSON.parse(await readFile(join(root,'settings.json'),'utf8'));}catch{return {};}};\n  const ctxFile=e=>join(root,'checkpoints',hashSession(e.sessionID,e.agent)+'.json');\n  const hashSession=(s,a)=>createHash('sha256').update(JSON.stringify([s,a])).digest('hex');\n  if(feature==='tool'){\n    await ctx.session.hook('context',async e=>{if(!local(e))return;const settings=await config();if(settings.tool===false)return; const read=e.tools?.read?.input;if(read)boundedMap(schemas,key(e),read);else schemas.delete(key(e));for(const [name,t] of Object.entries(e.tools||{})){if(['read','write','edit'].includes(name)&&t?.input)t.input=reorder(t.input);}if(read?.properties?.filePath)e.system.push({type:'text',text:'Tool contract: use the exact argument names in the current schema. For read use filePath; if a call fails, correct the reported argument rather than repeating it.'});await log(e,'context',{tools:Object.keys(e.tools||{}).length});});\n    await ctx.tool.hook('execute.before',async e=>{if(!eligible(e)||(await config()).tool===false)return;const schema=schemas.get(key(e));if(!schema)return;const cfg=await config();if(cfg.normalizeRead===true&&e.tool==='read'){const next=normalizeRead(e.input,schema);if(next!==e.input){e.input=next;await log(e,'normalized_read');}}boundedMap(starts,`${key(e)}:${e.id}`,Date.now(),2048);await log(e,'before',{argumentsHash:hash(e.input)});});\n    await ctx.tool.hook('execute.after',async e=>{if(!eligible(e)||(await config()).tool===false||!schemas.has(key(e)))return;const k=`${key(e)}:${e.id}`,start=starts.get(k);starts.delete(k);await log(e,'after',{status:e.status,durationMs:start===undefined?null:Date.now()-start});});\n  }\n  if(feature==='progress'){\n    await ctx.session.hook('context',async e=>{if(!local(e)||(await config()).progress===false)return;const k=key(e);if(!histories.has(k))boundedMap(histories,k,[]);const w=warnings.get(k);if(w){e.system.push({type:'text',text:`Progress Guard: repeated tool pattern detected (period ${w}). Repetition may be legitimate if state changed. Check new evidence; avoid identical failed attempts, change strategy or report a blocker. Do not claim completion without validation.`});warnings.delete(k);}});\n    await ctx.tool.hook('execute.after',async e=>{if(!eligible(e)||(await config()).progress===false)return;const k=key(e),h=histories.get(k);if(!h)return; if(!['read','grep','glob'].includes(e.tool)){h.length=0;warnings.delete(k);return;}h.push(hash([e.tool,e.input??null,e.status,e.result??null]));if(h.length>12)h.shift();const n=cycle(h);if(n){boundedMap(warnings,k,n);await log(e,'repeat_warning',{period:n});}});\n  }\n  if(feature==='context'){\n    await ctx.session.hook('compaction',async e=>{if(!local(e)||(await config()).context===false)return; // Keep native compaction, never replace its summary.\n      e.system.push({type:'text',text:'Preserve all explicit requirements, unresolved acceptance criteria, verified evidence, refuted hypotheses, relevant artifact paths and exact next action. Distinguish claims from verified results.'});\n      try{const dir=join(root,'checkpoints');await mkdir(dir,{recursive:true,mode:0o700});const file=ctxFile(e),tmp=file+'.'+randomBytes(8).toString('hex');await writeFile(tmp,JSON.stringify({pending:true,at:Date.now()}),{mode:0o600});await rename(tmp,file);}catch(err){await log(e,'checkpoint_error');}await log(e,'compaction');});\n    await ctx.session.hook('context',async e=>{if(!local(e)||(await config()).context===false)return;try{const file=ctxFile(e),s=JSON.parse(await readFile(file,'utf8'));if(!s.pending)return; e.system.push({type:'text',text:'Context recovery: identify the exact assigned demand and task IDs from the conversation or persisted handoff. Read its index.md and task contract only. Recover unfinished acceptance criteria and verify the current repository state before continuing. Do not guess a task binding or repeat completed work.'});const tmp=file+'.'+randomBytes(8).toString('hex');await writeFile(tmp,JSON.stringify({...s,pending:false}),{mode:0o600});await rename(tmp,file);await log(e,'recovery');}catch(err){if(err.code!=='ENOENT')await log(e,'recovery_error');}});\n  }\n}\n"
TEST = "import assert from 'node:assert/strict';\nimport {mkdtemp,rm,writeFile,readFile,readdir} from 'node:fs/promises';\nimport {tmpdir} from 'node:os';import {join} from 'node:path';\nimport {install,reorder,normalizeRead,cycle} from './core.mjs';\nconst schema={type:'object',properties:{content:{type:'string'},filePath:{type:'string'},offset:{type:'integer'}},required:['filePath','content'],additionalProperties:false};\nassert.deepEqual(Object.keys(reorder(schema).properties),['filePath','content','offset']);assert.equal(reorder(schema).additionalProperties,false);assert.deepEqual(reorder(schema).required,schema.required);\nassert.deepEqual(normalizeRead({file_path:'a'},schema),{filePath:'a'});assert.deepEqual(normalizeRead({file_path:'a',filePath:'b'},schema),{file_path:'a',filePath:'b'});assert.equal(cycle(['a','b','a','b','a','b']),2);assert.equal(cycle(['a','b','a']),0);\nconst root=await mkdtemp(join(tmpdir(),'v11-'));try{for(const feature of ['tool','progress','context']){const h={};const ctx={session:{hook:async(n,f)=>h[n]=f},tool:{hook:async(n,f)=>h[n]=f}};await install(ctx,feature,{root});const e={agent:'developer-32k',sessionID:'ses-test',model:{providerID:'bonsai'},system:[],tools:{read:{input:schema}}};await h.context(e);if(feature==='tool'){await writeFile(join(root,'settings.json'),JSON.stringify({normalizeRead:true}));const x={...e,tool:'read',input:{path:'a'},id:'1'};await h['execute.before'](x);assert.deepEqual(x.input,{filePath:'a'});await h['execute.after']({...x,status:'completed'});await h.context({...e,agent:'researcher',system:[]});}if(feature==='progress'){for(let i=0;i<3;i++)await h['execute.after']({...e,tool:'read',input:{filePath:'a'},status:'completed',result:'same'});const x={...e,system:[]};await h.context(x);assert.match(x.system[0].text,/repeated tool/);const y={...e,sessionID:'ses-other',system:[]};await h.context(y);assert.equal(y.system.length,0);}if(feature==='context'){await h.compaction(e);assert.equal(e.result,undefined);const x={...e,system:[]};await h.context(x);assert.match(x.system[0].text,/Context recovery/);const y={...e,system:[]};await h.context(y);assert.equal(y.system.length,0);}}}finally{await rm(root,{recursive:true,force:true});}console.log('PASS: schema, aliases, cycles, mock hooks and recovery');\n"

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    for c in ('audit','install','rollback','status'):sub.add_parser(c)
    c=sub.add_parser('set');c.add_argument('feature',choices=[*NAMES,'normalizeRead']);c.add_argument('value',choices=['on','off'])
    a=p.parse_args(); {'audit':audit,'install':install,'rollback':rollback,'status':status,'set':lambda:configure(a)}[a.cmd]()

if __name__=='__main__':
    try: main()
    except Exception as e: print('ERROR:',e,file=sys.stderr);sys.exit(1)
