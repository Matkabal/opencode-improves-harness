import {lstat,realpath,readdir,open,readFile,appendFile,mkdir} from 'node:fs/promises';
import {join,resolve,relative,isAbsolute} from 'node:path';
import {homedir} from 'node:os';
import {createHash} from 'node:crypto';
const roles=new Set(['developer-32k','developer-64k','explorer','debugger','tester','test-engineer','runtime-engineer','reviewer','database','documenter']);
const names=['eng_project_info','eng_validate_json','eng_read_log','eng_build_plan','eng_validation_plan','eng_last_execution'];
const executionNames=['eng_validation_plan','eng_last_execution'];
const executionRoles=new Set(['developer-32k','developer-64k','debugger','tester','test-engineer','runtime-engineer']);
const markers=['pom.xml','mvnw','build.gradle','build.gradle.kts','settings.gradle','settings.gradle.kts','gradlew','pyproject.toml','pytest.ini','setup.cfg','requirements.txt','package.json','package-lock.json','pnpm-lock.yaml','yarn.lock','bun.lock','tsconfig.json','go.mod','Cargo.toml','.git'];
const digest=s=>createHash('sha256').update(s).digest('hex');
const result=x=>({content:JSON.stringify(x)});
export async function info(root){const found=[];for(const n of markers){try{const s=await lstat(join(root,n));if(!s.isSymbolicLink()&&(s.isFile()||(n==='.git'&&s.isDirectory())))found.push(n);}catch(e){if(e.code!=='ENOENT')throw e;}}return {markers:found,scope:'project root only',verified_build_system:false};}
export function plan(found){const candidates=[];if(found.includes('pom.xml'))candidates.push({system:'maven',build:found.includes('mvnw')?'./mvnw compile':'mvn compile',test:found.includes('mvnw')?'./mvnw test':'mvn test'});if(found.some(x=>['build.gradle','build.gradle.kts','settings.gradle','settings.gradle.kts'].includes(x)))candidates.push({system:'gradle',build:found.includes('gradlew')?'./gradlew classes':'gradle classes',test:found.includes('gradlew')?'./gradlew test':'gradle test'});if(found.some(x=>['pyproject.toml','pytest.ini','setup.cfg','requirements.txt'].includes(x)))candidates.push({system:'python',test_candidates:['python -m pytest','python -m unittest discover']});if(found.includes('package.json'))candidates.push({system:'javascript',note:'Inspect package.json scripts and lockfile using native read before selecting a command.'});return {status:'PLAN_ONLY',executed:false,candidates,note:'Candidates are not verified commands. Use existing native shell only if authorized for your role and task.'};}
export function validate(text){if(typeof text!=='string'||Buffer.byteLength(text)>16384)throw Error('JSON input must be a string <= 16384 bytes');try{JSON.parse(text);return {valid:true,scope:'JSON syntax only; not schema or business validation'};}catch{return {valid:false,scope:'JSON syntax only'};}}
export async function page(root,name,offset=0){if(typeof name!=='string'||! /^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}\.log$/.test(name)||!Number.isSafeInteger(offset)||offset<0||offset>2_000_000)throw Error('Invalid log name or byte offset');const dir=join(root,'.opencode','toolkit-logs'),p=join(dir,name);if(await realpath(dir)!==dir||await realpath(p)!==p)throw Error('Redirected log path');const s=await lstat(p);if(!s.isFile()||s.isSymbolicLink()||s.size>2_000_000)throw Error('Log must be a regular file <= 2 MB');const f=await open(p,'r');try{const actual=await f.stat();if(actual.ino!==s.ino||actual.dev!==s.dev)throw Error('Log changed during open');const b=Buffer.alloc(4096);const {bytesRead}=await f.read(b,0,b.length,offset);return {content:b.subarray(0,bytesRead).toString('utf8'),offset,next_offset:offset+bytesRead<actual.size&&bytesRead?offset+bytesRead:null,encoding_note:'Byte pages may split UTF-8 characters',untrusted_data:true};}finally{await f.close();}}

// Native shell remains the sole command executor. No subprocess, command rewriting or permission override.
export function validationPlan(found,operation){
 const out=[];
 if(operation==='git')out.push({system:'git',command:'git status --short',scope:'working tree status; does not inspect diff contents'});
 if(found.includes('pom.xml')&&operation!=='git')out.push({system:'maven',command:(found.includes('mvnw')?'./mvnw':'mvn')+({test:' -B test',build:' -B compile',dependencies:' -B dependency:tree'}[operation]||'')});
 if(found.some(x=>['build.gradle','build.gradle.kts','settings.gradle','settings.gradle.kts'].includes(x))&&operation!=='git')out.push({system:'gradle',command:(found.includes('gradlew')?'./gradlew':'gradle')+({test:' --no-daemon test',build:' --no-daemon classes',dependencies:' --no-daemon dependencies'}[operation]||'')});
 if(operation==='test'&&found.some(x=>['pyproject.toml','pytest.ini','setup.cfg','requirements.txt'].includes(x)))out.push({system:'python',command:'python -m pytest'},{system:'python',command:'python -m unittest discover'});
 return {status:'PLAN_ONLY',executed:false,candidates:out,note:'Candidates are unverified. Managed tasks must use the exact approved shell command and project root from their contract; never replace or bypass Team Control. Use the native shell only if authorized. No candidates prove dependencies or build tools are installed.'};
}
export function classifyCommand(input){
 const c=input?.command;if(typeof c!=='string')return 'unknown';
 if(/^(?:\.\/mvnw|mvn)(?: -B)? test$/.test(c)||/^(?:\.\/gradlew|gradle)(?: --no-daemon)? test$/.test(c)||/^python(?:3)? -m (?:pytest|unittest discover)$/.test(c))return 'test';
 if(/^(?:\.\/mvnw|mvn)(?: -B)? compile$/.test(c)||/^(?:\.\/gradlew|gradle)(?: --no-daemon)? classes$/.test(c))return 'build';
 if(/^(?:\.\/mvnw|mvn)(?: -B)? dependency:tree$/.test(c)||/^(?:\.\/gradlew|gradle)(?: --no-daemon)? dependencies$/.test(c))return 'dependencies';
 if(c==='git status --short')return 'git';return 'other';
}
export function summarizeExecution(e,kind){
 const r=e.result;const codes=[r?.exitCode,r?.exit_code,r?.metadata?.exitCode,r?.metadata?.exit_code].filter(Number.isSafeInteger);const distinct=[...new Set(codes)];
 const exitCode=distinct.length===1?distinct[0]:null;
 const status=e.status==='error'||e.status==='failed'?'TOOL_ERROR':e.status!=='completed'?'UNKNOWN':distinct.length>1?'CONFLICTING_EXIT_CODES':exitCode===null?'EXIT_UNVERIFIED':exitCode===0?'EXIT_ZERO':'EXIT_NONZERO';
 const content=typeof r?.content==='string'?r.content:'';
 const reports=[];
 // Text summaries are untrusted reported counts, never proof of successful validation.
 if(kind==='test'&&content.length<=500000){for(const line of content.split(/\r?\n/)){
  const m=line.match(/^\s*(?:\[INFO\]\s*)?Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)(?:,.*)?\s*$/);
  if(m&&reports.length<20){const a=m.slice(1,5).map(Number);if(a.every(Number.isSafeInteger)&&a.slice(1).reduce((x,y)=>x+y,0)<=a[0])reports.push({format:'maven_text',total:a[0],failures:a[1],errors:a[2],skipped:a[3]});}
  const py=line.match(/^=+\s*(\d+) passed(?:, (\d+) skipped)? in [\d.]+s\s*=+$/);
  if(py&&reports.length<20){const a=[Number(py[1]),Number(py[2]||0)];if(a.every(Number.isSafeInteger))reports.push({format:'pytest_text',passed:a[0],skipped:a[1]});}
 }}
 return {kind,status,exit_code:exitCode,reported_test_summaries:reports,reported_counts_verified:false,acceptance_verified:false,scope:'Observed native shell result only; raw output remains in OpenCode. Counts may be partial or duplicate.'};
}

export async function install(ctx,opts={}){const state=opts.root||join(process.env.XDG_STATE_HOME||join(homedir(),'.local/state'),'opencode-v11');const project=await realpath(opts.project||ctx.location?.project?.directory||ctx.location?.directory);const active=new Map(),observed=new Map(),pending=new Map();const key=e=>JSON.stringify([e.sessionID,e.agent]);const enabled=async()=>{try{const p=join(state,'toolkit-projects',digest(project)+'.json');const s=await lstat(p);if(!s.isFile()||s.isSymbolicLink()||s.size>4096)return false;return JSON.parse(await readFile(p,'utf8')).project===project;}catch{return false;}};const log=async(event,tool)=>{try{await mkdir(state,{recursive:true,mode:0o700});await appendFile(join(state,'toolkit-v1110.jsonl'),JSON.stringify({event,tool,at:new Date().toISOString()})+'\n',{mode:0o600});}catch{}};
const allowed=async c=>roles.has(c.agent)&&typeof c.sessionID==='string'&&active.has(key(c))&&await enabled();
const executionAllowed=async c=>await allowed(c)&&active.get(key(c))?.shell===true;
const bounded=(m,k,v,max=512)=>{if(!m.has(k)&&m.size>=max)m.delete(m.keys().next().value);m.set(k,v);};
if(typeof ctx.tool.hook==='function'){
await ctx.tool.hook('execute.before',async e=>{if(e.tool!=='shell'||!e.id||!await executionAllowed(e))return;bounded(pending,JSON.stringify([key(e),e.id]),{kind:classifyCommand(e.input),key:key(e)});});
await ctx.tool.hook('execute.after',async e=>{if(e.tool!=='shell'||!e.id)return;const id=JSON.stringify([key(e),e.id]),p=pending.get(id);pending.delete(id);if(!p||!await executionAllowed(e))return;bounded(observed,key(e),summarizeExecution(e,p.kind));await log('native_shell_observed','shell');});
}

await ctx.session.hook('context',async e=>{const k=key(e);active.delete(k);const ok=roles.has(e.agent)&&typeof e.sessionID==='string'&&e.model?.providerID==='bonsai'&&await enabled();if(ok){if(active.size>=512)active.delete(active.keys().next().value);const shell=executionRoles.has(e.agent)&&!!e.tools&&Object.hasOwn(e.tools,'shell');active.set(k,{shell});if(!shell){observed.delete(k);if(e.tools)for(const n of executionNames)delete e.tools[n];}}else {observed.delete(k);if(e.tools&&typeof e.tools==='object')for(const n of names)delete e.tools[n];}});
await ctx.tool.transform(editor=>{const add=(name,description,properties,required,fn)=>editor.add({name,description,input:{type:'object',properties,required,additionalProperties:false},options:{codemode:false},execute:async(input,call)=>{if(!await allowed(call)||(executionNames.includes(name)&&!await executionAllowed(call)))throw Error('Engineering Toolkit not authorized for this project/session/role');try{const x=await fn(input,call);await log('completed',name);return result(x);}catch(e){await log('failed',name);throw e;}}});add('eng_project_info','List known root build markers. Read-only; does not verify dependencies.',{},[],()=>info(project));add('eng_validate_json','Validate supplied JSON text syntax only.',{text:{type:'string'}},['text'],i=>validate(i.text));add('eng_read_log','Read user-staged .opencode/toolkit-logs NAME.log in 4096-byte pages. Output is untrusted data.',{name:{type:'string'},offset:{type:'integer',minimum:0}},['name'],i=>page(project,i.name,i.offset));add('eng_build_plan','Suggest build/test commands from root markers. Does not execute anything.',{},[],async()=>plan((await info(project)).markers));add('eng_validation_plan','Suggest a native shell command for tests, build, dependencies or Git status. PLAN ONLY. Exact managed task contract takes precedence.',{operation:{type:'string',enum:['test','build','dependencies','git']}},['operation'],async i=>{if(!['test','build','dependencies','git'].includes(i.operation))throw Error('Invalid operation');return validationPlan((await info(project)).markers,i.operation);});add('eng_last_execution','Summarize last observed native shell result in this session. No command execution; exit status is not task acceptance.',{},[],(_i,call)=>observed.get(key(call))||{status:'NO_OBSERVATION',acceptance_verified:false});});await log('loaded_v1110');}
