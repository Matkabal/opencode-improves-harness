import {createHash} from 'node:crypto';
import {readFile,appendFile,mkdir,realpath,lstat,open} from 'node:fs/promises';
import {join} from 'node:path';
import {homedir} from 'node:os';
const roles=new Set(['planner-local','developer-32k','developer-64k','reviewer','debugger','tester','test-engineer','runtime-engineer','explorer','documenter','database']);
const valid=s=>typeof s==='string'&&/^[A-Za-z0-9][A-Za-z0-9_-]{0,199}$/.test(s);
const hash=s=>createHash('sha256').update(s).digest('hex');
const key=e=>hash(JSON.stringify([e.sessionID,e.agent]));
const local=e=>roles.has(e.agent)&&valid(e.sessionID)&&e.model?.providerID==='bonsai';
async function bounded(p,max){const s=await lstat(p);if(!s.isFile()||s.isSymbolicLink()||s.size>max)throw Error('unsafe artifact');const f=await open(p,'r');try{const b=Buffer.alloc(max+1);let n=0;while(n<b.length){const r=await f.read(b,n,b.length-n,null);if(!r.bytesRead)break;n+=r.bytesRead;}if(n>max)throw Error('oversize');return new TextDecoder('utf-8',{fatal:true}).decode(b.subarray(0,n));}finally{await f.close();}}
export function assess(contract,handoff){
 const section=contract.match(/^## Acceptance\s*\n([\s\S]*?)(?=^#{1,2} |$(?![\s\S]))/m)?.[1]||'';
 const criteria=section.split('\n').filter(x=>/^\s*\d+[.)]\s+\S/.test(x)).length;
 const status=handoff.match(/^\s*(?:[-*]\s*)?(?:\*\*)?STATUS(?:\*\*)?\s*:\s*(?:\*\*)?(COMPLETED|PARTIAL|BLOCKED)\b/im)?.[1]?.toUpperCase()||'UNDECLARED';
 return {criteriaCount:criteria,handoffPresent:!!handoff.trim(),reportedStatus:status,verification:'UNVERIFIED',missingAcceptance:criteria===0};
}
async function inspect(root,project,e,ctx){
 const b=await managedBinding(project,e,ctx,async()=>JSON.parse(await bounded(join(root,'context-bindings',key(e)+'.json'),4096)));
 if(!valid(b.task)||!valid(b.demand)||!b.demand.startsWith('TASK-'))throw Error('invalid binding');
 const p=await realpath(project);if(b.project!==p)throw Error('project mismatch');
 const dir=join(p,'.opencode','work',b.demand),contract=join(dir,'tasks',b.task+'.md'),handoff=join(dir,'handoffs',b.task+'.md');
 if(await realpath(contract)!==contract)throw Error('redirected contract');
 const c=await bounded(contract,6000);let h='';try{if(await realpath(handoff)===handoff)h=await bounded(handoff,12000);}catch{}
 return assess(c,h);
}
// V11.12: invalid policy is observation-only; ENFORCE is deliberately unavailable.
async function advisory(root){try{const x=JSON.parse(await readFile(join(root,'policy-v112.json'),'utf8'));return x.version===1&&x.mode==='ADVISE';}catch(e){return e.code==='ENOENT';}}
export async function install(ctx,opts={}){
 const root=opts.root||join(process.env.XDG_STATE_HOME||join(homedir(),'.local/state'),'opencode-v11');
 const project=opts.project||ctx.location?.project?.directory||ctx.location?.directory;
 const active=new Map();
 const log=async(event,e,extra={})=>{try{await mkdir(root,{recursive:true,mode:0o700});await appendFile(join(root,'completion-v116.jsonl'),JSON.stringify({at:new Date().toISOString(),event,session:e.sessionID?key(e):undefined,agent:e.agent,...extra})+'\n',{mode:0o600});}catch{}};
 const enabled=async()=>{try{return JSON.parse(await readFile(join(root,'settings.json'),'utf8')).completion!==false;}catch{return true;}};
 const eligible=e=>roles.has(e.agent)&&valid(e.sessionID)&&active.has(key(e));
 await ctx.session.hook('context',async e=>{if(!local(e)||!Array.isArray(e.system)||!await enabled())return;
 const k=key(e);let a=active.get(k);if(!a){if(active.size>=512)active.delete(active.keys().next().value);a={failed:0,completed:0,unknown:0,last:''};active.set(k,a);}
 let assessment;try{assessment=await inspect(root,project,e,ctx);}catch{assessment={verification:'UNVERIFIED',binding:'unavailable'};}
 const snapshot=JSON.stringify({assessment,failed:a.failed,completed:a.completed,unknown:a.unknown});
 if(snapshot!==a.last){a.last=snapshot;await log('completion_observation',e,{assessment,failed:a.failed,completed:a.completed,unknown:a.unknown});}
 // Inject on every request: context hooks may receive a freshly constructed system prompt.
 const note='Completion Guard (advisory): report COMPLETED only after every assigned acceptance criterion has independent evidence and the required handoff exists. A completed tool call is not proof of a passing test. If evidence is missing, report PARTIAL or BLOCKED with exact missing checks. Never change requirements to pass validation. Session observations (not acceptance proof): '+snapshot;
 if(await advisory(root)&&!e.system.some(x=>x?.text===note))e.system.push({type:'text',text:note});
 });
 await ctx.tool.hook('execute.after',async e=>{if(!eligible(e)||!await enabled())return;const a=active.get(key(e));if(e.status==='completed')a.completed++;else if(e.status==='error'||e.status==='failed')a.failed++;else a.unknown++;});
 await log('completion_guard_loaded_v116',{});
}

// V11.11.1: read-only Team Control binding, no ledger writes.
export async function managedBinding(project,e,ctx,manual){
 if(!project)throw Error('missing project');
 const base=await realpath(project),work=join(base,'.opencode','work'),active=join(work,'team-active.json');
 const read=async(p,max)=>{if(await realpath(p)!==p)throw Error('redirected ledger');return bounded(p,max);};
 // Manual bindings are only eligible where no team-active marker exists.
 try{await lstat(active);}catch(err){if(err.code==='ENOENT')return manual();throw err;}
 const raw=await read(active,4096),a=JSON.parse(raw);
 if(!a||!valid(a.demand)||!a.demand.startsWith('TASK-')||!valid(a.task))throw Error('no active managed task');
 const dir=join(work,a.demand),lp=join(dir,'execution',a.task+'.json');
 const ledger=await read(lp,4*1024*1024),r=JSON.parse(ledger),c=r?.contract;
 if(r?.version!==1||r.phase!=='running'||r.sessionID!==e.sessionID||!valid(r.parentID)||r.parentID===r.sessionID||c?.owner!==e.agent||c.demand!==a.demand||c.task!==a.task||!Number.isInteger(r.attempt)||r.attempt<1||r.attempt>3)throw Error('unverified managed identity');
 if(typeof ctx.session?.get!=='function')throw Error('session API unavailable');
 const s=await ctx.session.get({sessionID:e.sessionID});if(s?.parentID!==r.parentID)throw Error('parent mismatch');
 const contract=await read(join(dir,'tasks',a.task+'.md'),6000);
 if(createHash('sha256').update(JSON.stringify(contract)).digest('hex')!==c.contractHash)throw Error('frozen contract mismatch');
 if(await read(active,4096)!==raw||await read(lp,4*1024*1024)!==ledger)throw Error('ledger changed during read');
 return {project:base,demand:a.demand,task:a.task,attempt:r.attempt,contractHash:c.contractHash,source:'team-control'};
}
