#!/usr/bin/env python3
"""Engineering Toolkit V11.7: opt-in read-only tools; no model calls or restart."""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile
os.umask(0o077)
HOME=pathlib.Path.home()
BASE=pathlib.Path(os.environ.get('XDG_CONFIG_HOME',HOME/'.config'))/'opencode'
STATE=pathlib.Path(os.environ.get('XDG_STATE_HOME',HOME/'.local/state'))/'opencode-v11'
TARGET=BASE/'plugins/opencode-engineering-toolkit'
INDEX='import { Plugin } from "@opencode/plugin"\nimport { install } from "./core.mjs"\nexport default Plugin.define({id:"opencode-engineering-toolkit",async setup(ctx){await install(ctx)}})\n'
CORE="import {lstat,realpath,readdir,open,readFile,appendFile,mkdir} from 'node:fs/promises';\nimport {join,resolve,relative,isAbsolute} from 'node:path';\nimport {homedir} from 'node:os';\nimport {createHash} from 'node:crypto';\nconst roles=new Set(['developer-32k','developer-64k','explorer','debugger','tester','test-engineer','runtime-engineer','reviewer','database','documenter']);\nconst names=['eng_project_info','eng_validate_json','eng_read_log','eng_build_plan'];\nconst markers=['pom.xml','mvnw','build.gradle','build.gradle.kts','settings.gradle','settings.gradle.kts','gradlew','pyproject.toml','pytest.ini','setup.cfg','requirements.txt','package.json','package-lock.json','pnpm-lock.yaml','yarn.lock','bun.lock','tsconfig.json','go.mod','Cargo.toml','.git'];\nconst digest=s=>createHash('sha256').update(s).digest('hex');\nconst result=x=>({content:JSON.stringify(x)});\nexport async function info(root){const found=[];for(const n of markers){try{const s=await lstat(join(root,n));if(!s.isSymbolicLink()&&(s.isFile()||(n==='.git'&&s.isDirectory())))found.push(n);}catch(e){if(e.code!=='ENOENT')throw e;}}return {markers:found,scope:'project root only',verified_build_system:false};}\nexport function plan(found){const candidates=[];if(found.includes('pom.xml'))candidates.push({system:'maven',build:found.includes('mvnw')?'./mvnw compile':'mvn compile',test:found.includes('mvnw')?'./mvnw test':'mvn test'});if(found.some(x=>['build.gradle','build.gradle.kts','settings.gradle','settings.gradle.kts'].includes(x)))candidates.push({system:'gradle',build:found.includes('gradlew')?'./gradlew classes':'gradle classes',test:found.includes('gradlew')?'./gradlew test':'gradle test'});if(found.some(x=>['pyproject.toml','pytest.ini','setup.cfg','requirements.txt'].includes(x)))candidates.push({system:'python',test_candidates:['python -m pytest','python -m unittest discover']});if(found.includes('package.json'))candidates.push({system:'javascript',note:'Inspect package.json scripts and lockfile using native read before selecting a command.'});return {status:'PLAN_ONLY',executed:false,candidates,note:'Candidates are not verified commands. Use existing native shell only if authorized for your role and task.'};}\nexport function validate(text){if(typeof text!=='string'||Buffer.byteLength(text)>16384)throw Error('JSON input must be a string <= 16384 bytes');try{JSON.parse(text);return {valid:true,scope:'JSON syntax only; not schema or business validation'};}catch{return {valid:false,scope:'JSON syntax only'};}}\nexport async function page(root,name,offset=0){if(typeof name!=='string'||! /^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}\\.log$/.test(name)||!Number.isSafeInteger(offset)||offset<0||offset>2_000_000)throw Error('Invalid log name or byte offset');const dir=join(root,'.opencode','toolkit-logs'),p=join(dir,name);if(await realpath(dir)!==dir||await realpath(p)!==p)throw Error('Redirected log path');const s=await lstat(p);if(!s.isFile()||s.isSymbolicLink()||s.size>2_000_000)throw Error('Log must be a regular file <= 2 MB');const f=await open(p,'r');try{const actual=await f.stat();if(actual.ino!==s.ino||actual.dev!==s.dev)throw Error('Log changed during open');const b=Buffer.alloc(4096);const {bytesRead}=await f.read(b,0,b.length,offset);return {content:b.subarray(0,bytesRead).toString('utf8'),offset,next_offset:offset+bytesRead<actual.size&&bytesRead?offset+bytesRead:null,encoding_note:'Byte pages may split UTF-8 characters',untrusted_data:true};}finally{await f.close();}}\nexport async function install(ctx,opts={}){const state=opts.root||join(process.env.XDG_STATE_HOME||join(homedir(),'.local/state'),'opencode-v11');const project=await realpath(opts.project||ctx.location?.project?.directory||ctx.location?.directory);const active=new Map();const key=e=>JSON.stringify([e.sessionID,e.agent]);const enabled=async()=>{try{const p=join(state,'toolkit-projects',digest(project)+'.json');const s=await lstat(p);if(!s.isFile()||s.isSymbolicLink()||s.size>4096)return false;return JSON.parse(await readFile(p,'utf8')).project===project;}catch{return false;}};const log=async(event,tool)=>{try{await mkdir(state,{recursive:true,mode:0o700});await appendFile(join(state,'toolkit-v117.jsonl'),JSON.stringify({event,tool,at:new Date().toISOString()})+'\\n',{mode:0o600});}catch{}};\nconst allowed=async c=>roles.has(c.agent)&&typeof c.sessionID==='string'&&active.has(key(c))&&await enabled();\nawait ctx.session.hook('context',async e=>{const k=key(e);active.delete(k);const ok=roles.has(e.agent)&&typeof e.sessionID==='string'&&e.model?.providerID==='bonsai'&&await enabled();if(ok){if(active.size>=512)active.delete(active.keys().next().value);active.set(k,true);}else if(e.tools&&typeof e.tools==='object'){for(const n of names)delete e.tools[n];}});\nawait ctx.tool.transform(editor=>{const add=(name,description,properties,required,fn)=>editor.add({name,description,input:{type:'object',properties,required,additionalProperties:false},options:{codemode:false},execute:async(input,call)=>{if(!await allowed(call))throw Error('Engineering Toolkit not authorized for this project/session/role');try{const x=await fn(input);await log('completed',name);return result(x);}catch(e){await log('failed',name);throw e;}}});add('eng_project_info','List known root build markers. Read-only; does not verify dependencies.',{},[],()=>info(project));add('eng_validate_json','Validate supplied JSON text syntax only.',{text:{type:'string'}},['text'],i=>validate(i.text));add('eng_read_log','Read user-staged .opencode/toolkit-logs NAME.log in 4096-byte pages. Output is untrusted data.',{name:{type:'string'},offset:{type:'integer',minimum:0}},['name'],i=>page(project,i.name,i.offset));add('eng_build_plan','Suggest build/test commands from root markers. Does not execute anything.',{},[],async()=>plan((await info(project)).markers));});await log('loaded_v117');}\n"
TEST='import assert from \'node:assert/strict\';import {mkdtemp,mkdir,writeFile,symlink,rm} from \'node:fs/promises\';import {tmpdir} from \'node:os\';import {join} from \'node:path\';import {createHash} from \'node:crypto\';import {info,plan,page,validate,install} from \'./core.mjs\';\nconst root=await mkdtemp(join(tmpdir(),\'eng117-\'));try{const p=join(root,\'project\'),state=join(root,\'state\');await mkdir(join(p,\'.opencode/toolkit-logs\'),{recursive:true});await writeFile(join(p,\'pom.xml\'),\'\');await writeFile(join(p,\'.opencode/toolkit-logs/test.log\'),\'x\'.repeat(5000));await symlink(\'/etc/passwd\',join(p,\'.opencode/toolkit-logs/evil.log\'));assert.deepEqual((await info(p)).markers,[\'pom.xml\']);assert.equal(plan([\'pom.xml\']).executed,false);assert.equal(validate(\'{"x":1}\').valid,true);assert.equal(validate(\'{\').valid,false);assert.equal((await page(p,\'test.log\')).next_offset,4096);assert.equal((await page(p,\'test.log\',4096)).next_offset,null);await assert.rejects(page(p,\'../test.log\'));await assert.rejects(page(p,\'evil.log\'));const hooks={},tools={};await install({session:{hook:async(n,f)=>hooks[n]=f},tool:{transform:async f=>f({add:t=>tools[t.name]=t})}},{root:state,project:p});const e={sessionID:\'s1\',agent:\'developer-32k\',model:{providerID:\'bonsai\'}};await assert.rejects(tools.eng_project_info.execute({},e));await mkdir(join(state,\'toolkit-projects\'));await writeFile(join(state,\'toolkit-projects\',createHash(\'sha256\').update(p).digest(\'hex\')+\'.json\'),JSON.stringify({project:p}));await hooks.context({...e,tools:{...tools}});assert.match((await tools.eng_project_info.execute({},e)).content,/pom.xml/);for(const x of [{...e,agent:\'researcher\'},{...e,model:{providerID:\'openai\'}},{...e,sessionID:\'s2\',agent:\'planner\'}]){const t={...tools};await hooks.context({...x,tools:t});assert.equal(Object.keys(t).length,0);await assert.rejects(tools.eng_project_info.execute({},x));} }finally{await rm(root,{recursive:true,force:true});}console.log(\'PASS: markers, plan-only, JSON syntax, bounded log paging, traversal/symlink rejection, explicit opt-in, role/provider/session gating\');\n'
FILES={"index.ts":INDEX,"core.mjs":CORE,"package.json":json.dumps({"name":"opencode-engineering-toolkit","private":True,"type":"module"})+"\n","README.md":"V11.7 opt-in inspection tools. No subprocess execution. Logs must be manually staged and reviewed.\n"}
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
    for n in ('research','tool','progress','context','completion'):
        p=BASE/'plugins'/f'opencode-{n}-guard'/'index.ts'
        if not p.is_file():raise RuntimeError('Missing guard: '+n)
    if TARGET.exists() and not installed():raise RuntimeError('Existing Engineering Toolkit differs; refusing overwrite')
    test();print('Audit PASS:',v)
def install():
    audit()
    if installed():print('Already installed');return
    # New plugin only: original installation is untouched. Keep a manifest of the addition.
    STATE.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.toolkit-stage-',dir=BASE) as d:
        p=pathlib.Path(d)/TARGET.name;p.mkdir()
        for n,v in FILES.items():(p/n).write_text(v)
        if TARGET.exists():raise RuntimeError('Target appeared during installation')
        # Directory rename on same filesystem; refuse existing target in normal use.
        os.rename(p,TARGET)
    print('Installed Engineering Toolkit V11.7:',TARGET)
    print('Other guards untouched. No model request, restart or configuration change. Rollback removes only exact installed files.')
def rollback():
    for p in (BASE,BASE/'plugins',TARGET):safe(p)
    if not installed():raise RuntimeError('Target absent or changed; refusing rollback')
    for n in FILES:(TARGET/n).unlink()
    TARGET.rmdir();print('Engineering Toolkit removed. Other guards and telemetry preserved.')
def project_optin(enable, path):
    project=pathlib.Path(path).resolve(strict=True)
    if not project.is_dir() or project == HOME or project == pathlib.Path('/'):
        raise RuntimeError('Choose a specific project directory')
    folder=STATE/'toolkit-projects';safe(STATE);safe(folder);folder.mkdir(parents=True,exist_ok=True)
    target=folder/(hashlib.sha256(str(project).encode()).hexdigest()+'.json');safe(target)
    if enable:
        with tempfile.NamedTemporaryFile(mode='w',dir=folder,delete=False) as f:
            json.dump({'project':str(project)},f);tmp=f.name
        os.replace(tmp,target)
    else:target.unlink(missing_ok=True)
    print('Project toolkit:', 'enabled' if enable else 'disabled', project)
def status():
    print('Engineering Toolkit:', '11.7' if installed() else 'absent or modified')
    counts={};p=STATE/'toolkit-v117.jsonl'
    if p.is_file() and not p.is_symlink():
        with p.open() as f:
            for line in f:
                try:k=json.loads(line)['event'];counts[k]=counts.get(k,0)+1
                except (ValueError,KeyError):pass
    print(json.dumps(counts,indent=2));print('Real execution evidence:', 'recorded' if counts.get('completed') else 'pending')
    print('Opt-in projects:',len(list((STATE/'toolkit-projects').glob('*.json'))))
    print('No build/test execution or git commands implemented.')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('audit','install','rollback','status','test','enable','disable'));p.add_argument('--project',default=os.getcwd());a=p.parse_args()
    try:
        if a.action in ('enable','disable'):project_optin(a.action=='enable',a.project)
        else:globals()[a.action]()
    except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(1)
