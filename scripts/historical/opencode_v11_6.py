#!/usr/bin/env python3
"""Completion Guard V11.6: advisory only; no model calls or restart."""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile
os.umask(0o077)
HOME=pathlib.Path.home()
BASE=pathlib.Path(os.environ.get('XDG_CONFIG_HOME',HOME/'.config'))/'opencode'
STATE=pathlib.Path(os.environ.get('XDG_STATE_HOME',HOME/'.local/state'))/'opencode-v11'
TARGET=BASE/'plugins/opencode-completion-guard'
INDEX='import { Plugin } from "@opencode/plugin"\nimport { install } from "./core.mjs"\nexport default Plugin.define({id:"opencode-completion-guard",async setup(ctx){await install(ctx)}})\n'
CORE="import {createHash} from 'node:crypto';\nimport {readFile,appendFile,mkdir,realpath,lstat,open} from 'node:fs/promises';\nimport {join} from 'node:path';\nimport {homedir} from 'node:os';\nconst roles=new Set(['planner-local','developer-32k','developer-64k','reviewer','debugger','tester','test-engineer','runtime-engineer','explorer','documenter','database']);\nconst valid=s=>typeof s==='string'&&/^[A-Za-z0-9][A-Za-z0-9_-]{0,199}$/.test(s);\nconst hash=s=>createHash('sha256').update(s).digest('hex');\nconst key=e=>hash(JSON.stringify([e.sessionID,e.agent]));\nconst local=e=>roles.has(e.agent)&&valid(e.sessionID)&&e.model?.providerID==='bonsai';\nasync function bounded(p,max){const s=await lstat(p);if(!s.isFile()||s.isSymbolicLink()||s.size>max)throw Error('unsafe artifact');const f=await open(p,'r');try{const b=Buffer.alloc(max+1);let n=0;while(n<b.length){const r=await f.read(b,n,b.length-n,null);if(!r.bytesRead)break;n+=r.bytesRead;}if(n>max)throw Error('oversize');return new TextDecoder('utf-8',{fatal:true}).decode(b.subarray(0,n));}finally{await f.close();}}\nexport function assess(contract,handoff){\n const section=contract.match(/^## Acceptance\\s*\\n([\\s\\S]*?)(?=^#{1,2} |$(?![\\s\\S]))/m)?.[1]||'';\n const criteria=section.split('\\n').filter(x=>/^\\s*\\d+[.)]\\s+\\S/.test(x)).length;\n const status=handoff.match(/^\\s*(?:[-*]\\s*)?(?:\\*\\*)?STATUS(?:\\*\\*)?\\s*:\\s*(?:\\*\\*)?(COMPLETED|PARTIAL|BLOCKED)\\b/im)?.[1]?.toUpperCase()||'UNDECLARED';\n return {criteriaCount:criteria,handoffPresent:!!handoff.trim(),reportedStatus:status,verification:'UNVERIFIED',missingAcceptance:criteria===0};\n}\nasync function inspect(root,project,e){\n const b=JSON.parse(await bounded(join(root,'context-bindings',key(e)+'.json'),4096));\n if(!valid(b.task)||!valid(b.demand)||!b.demand.startsWith('TASK-'))throw Error('invalid binding');\n const p=await realpath(project);if(b.project!==p)throw Error('project mismatch');\n const dir=join(p,'.opencode','work',b.demand),contract=join(dir,'tasks',b.task+'.md'),handoff=join(dir,'handoffs',b.task+'.md');\n if(await realpath(contract)!==contract)throw Error('redirected contract');\n const c=await bounded(contract,6000);let h='';try{if(await realpath(handoff)===handoff)h=await bounded(handoff,12000);}catch{}\n return assess(c,h);\n}\nexport async function install(ctx,opts={}){\n const root=opts.root||join(process.env.XDG_STATE_HOME||join(homedir(),'.local/state'),'opencode-v11');\n const project=opts.project||ctx.location?.project?.directory||ctx.location?.directory;\n const active=new Map();\n const log=async(event,e,extra={})=>{try{await mkdir(root,{recursive:true,mode:0o700});await appendFile(join(root,'completion-v116.jsonl'),JSON.stringify({at:new Date().toISOString(),event,session:e.sessionID?key(e):undefined,agent:e.agent,...extra})+'\\n',{mode:0o600});}catch{}};\n const enabled=async()=>{try{return JSON.parse(await readFile(join(root,'settings.json'),'utf8')).completion!==false;}catch{return true;}};\n const eligible=e=>roles.has(e.agent)&&valid(e.sessionID)&&active.has(key(e));\n await ctx.session.hook('context',async e=>{if(!local(e)||!Array.isArray(e.system)||!await enabled())return;\n const k=key(e);let a=active.get(k);if(!a){if(active.size>=512)active.delete(active.keys().next().value);a={failed:0,completed:0,unknown:0,last:''};active.set(k,a);}\n let assessment;try{assessment=await inspect(root,project,e);}catch{assessment={verification:'UNVERIFIED',binding:'unavailable'};}\n const snapshot=JSON.stringify({assessment,failed:a.failed,completed:a.completed,unknown:a.unknown});\n if(snapshot!==a.last){a.last=snapshot;await log('completion_observation',e,{assessment,failed:a.failed,completed:a.completed,unknown:a.unknown});}\n // Inject on every request: context hooks may receive a freshly constructed system prompt.\n const note='Completion Guard (advisory): report COMPLETED only after every assigned acceptance criterion has independent evidence and the required handoff exists. A completed tool call is not proof of a passing test. If evidence is missing, report PARTIAL or BLOCKED with exact missing checks. Never change requirements to pass validation. Session observations (not acceptance proof): '+snapshot;\n if(!e.system.some(x=>x?.text===note))e.system.push({type:'text',text:note});\n });\n await ctx.tool.hook('execute.after',async e=>{if(!eligible(e)||!await enabled())return;const a=active.get(key(e));if(e.status==='completed')a.completed++;else if(e.status==='error'||e.status==='failed')a.failed++;else a.unknown++;});\n await log('completion_guard_loaded_v116',{});\n}\n"
TEST='import assert from \'node:assert/strict\';import {mkdtemp,rm,mkdir,writeFile,readFile} from \'node:fs/promises\';import {tmpdir} from \'node:os\';import {join} from \'node:path\';import {createHash} from \'node:crypto\';import {install,assess} from \'./core.mjs\';\nconst c=\'## Acceptance\\n1. first\\n2. second\\n## Validation\\nrun tests\';assert.equal(assess(c,\'STATUS: COMPLETED\').criteriaCount,2);assert.equal(assess(c,\'STATUS: COMPLETED\').verification,\'UNVERIFIED\');assert.equal(assess(\'no criteria\',\'\').missingAcceptance,true);\nconst root=await mkdtemp(join(tmpdir(),\'cg116-\'));try{const project=join(root,\'p\'),d=join(project,\'.opencode/work/TASK-one\');await mkdir(join(d,\'tasks\'),{recursive:true});await mkdir(join(d,\'handoffs\'));await writeFile(join(d,\'tasks/DEV-01.md\'),c);await writeFile(join(d,\'handoffs/DEV-01.md\'),\'STATUS: COMPLETED\\nPRIVATE TEXT\');const h={};await install({session:{hook:async(n,f)=>h[n]=f},tool:{hook:async(n,f)=>h[n]=f}},{root,project});const e={sessionID:\'ses-one\',agent:\'developer-32k\',model:{providerID:\'bonsai\'},system:[]};const k=createHash(\'sha256\').update(JSON.stringify([e.sessionID,e.agent])).digest(\'hex\');await mkdir(join(root,\'context-bindings\'));await writeFile(join(root,\'context-bindings\',k+\'.json\'),JSON.stringify({project,demand:\'TASK-one\',task:\'DEV-01\'}));await h.context(e);assert.match(e.system[0].text,/UNVERIFIED/);assert.match(e.system[0].text,/criteriaCount":2/);await h[\'execute.after\']({...e,status:\'completed\'});const next={...e,system:[]};await h.context(next);assert.match(next.system[0].text,/completed":1/);assert.match(next.system[0].text,/UNVERIFIED/);for(const x of [{...e,agent:\'researcher\',system:[]},{...e,model:{providerID:\'openai\'},system:[]}]){await h.context(x);assert.equal(x.system.length,0);}await writeFile(join(root,\'settings.json\'),\'{"completion":false}\');const off={...e,system:[]};await h.context(off);assert.equal(off.system.length,0);assert.doesNotMatch(await readFile(join(root,\'completion-v116.jsonl\'),\'utf8\'),/PRIVATE TEXT|first|second/);}finally{await rm(root,{recursive:true,force:true});}console.log(\'PASS: acceptance count, unverified completion, binding, session/provider isolation, opt-out, telemetry privacy\');\n'
FILES={'index.ts':INDEX,'core.mjs':CORE,'package.json':json.dumps({'name':'opencode-completion-guard','private':True,'type':'module'})+'\n','README.md':'V11.6 advisory guard. No automatic acceptance, no blocking. Explicit binding from V11.5.\n'}
def command(args):
    p=subprocess.run(args,text=True,capture_output=True,timeout=90)
    if p.returncode:raise RuntimeError(p.stdout+p.stderr)
    return p.stdout.strip()
def safe(p):
    if p.is_symlink():raise RuntimeError(f'Refusing symlink: {p}')
def installed():
    return TARGET.is_dir() and not TARGET.is_symlink() and set(p.name for p in TARGET.iterdir())==set(FILES) and all((TARGET/n).is_file() and not (TARGET/n).is_symlink() and (TARGET/n).read_bytes()==v.encode() for n,v in FILES.items())
def test():
    runtime=shutil.which('bun') or shutil.which('node')
    if not runtime:raise RuntimeError('Bun or Node required')
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d);(p/'core.mjs').write_text(CORE);(p/'test.mjs').write_text(TEST)
        print(command([runtime,str(p/'test.mjs')]))
def audit():
    for p in (BASE,BASE/'plugins',TARGET,STATE):safe(p)
    v=command(['opencode','--version'])
    if not re.fullmatch(r'(?:opencode\s+)?v?2\.4\.2',v,re.I):raise RuntimeError('Unsupported version: '+v)
    for n in ('research','tool','progress','context'):
        p=BASE/'plugins'/f'opencode-{n}-guard'/'index.ts'
        if not p.is_file():raise RuntimeError('Missing guard: '+n)
    if TARGET.exists() and not installed():raise RuntimeError('Existing Completion Guard differs; refusing overwrite')
    test();print('Audit PASS:',v)
def install():
    audit()
    if installed():print('Already installed');return
    # New plugin only: original installation is untouched. Keep a manifest of the addition.
    STATE.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.completion-stage-',dir=BASE) as d:
        p=pathlib.Path(d)/TARGET.name;p.mkdir()
        for n,v in FILES.items():(p/n).write_text(v)
        if TARGET.exists():raise RuntimeError('Target appeared during installation')
        # Directory rename on same filesystem; refuse existing target in normal use.
        os.rename(p,TARGET)
    print('Installed Completion Guard V11.6:',TARGET)
    print('Other guards untouched. No model request, restart or configuration change. Rollback removes only exact installed files.')
def rollback():
    for p in (BASE,BASE/'plugins',TARGET):safe(p)
    if not installed():raise RuntimeError('Target absent or changed; refusing rollback')
    for n in FILES:(TARGET/n).unlink()
    TARGET.rmdir();print('Completion Guard removed. Other guards and telemetry preserved.')
def status():
    print('Completion Guard:', '11.6' if installed() else 'absent or modified')
    counts={};p=STATE/'completion-v116.jsonl'
    if p.is_file() and not p.is_symlink():
        with p.open() as f:
            for line in f:
                try:k=json.loads(line)['event'];counts[k]=counts.get(k,0)+1
                except (ValueError,KeyError):pass
    print(json.dumps(counts,indent=2));print('Real hook evidence:', 'observations recorded' if counts.get('completion_observation') else 'pending')
    print('Advisory only; no acceptance certification or blocking.')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('audit','install','rollback','status','test'));a=p.parse_args()
    try:globals()[a.action]()
    except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(1)
