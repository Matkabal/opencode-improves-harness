import { createHash, randomBytes } from 'node:crypto';
import { mkdir, appendFile, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { homedir } from 'node:os';
const roles=new Set(['planner-local','developer-32k','developer-64k','reviewer','debugger','tester','test-engineer','runtime-engineer','explorer','documenter','database']);
const reads=new Set(['read','grep','glob']);
const commands=new Set(['shell','bash','run_tests','build_project']);
const rootDefault=join(process.env.XDG_STATE_HOME||join(homedir(),'.local/state'),'opencode-v11');
const salt=randomBytes(32);
const stable=x=>Array.isArray(x)?x.map(stable):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,stable(x[k])])):x;
const hash=x=>createHash('sha256').update(salt).update(JSON.stringify(stable(x))??'undefined').digest('hex');
const key=e=>JSON.stringify([e.sessionID,e.agent]);
const bounded=(m,k,v,max=512)=>{if(!m.has(k)&&m.size>=max)m.delete(m.keys().next().value);m.set(k,v)};
export function cycle(h){for(let n=1;n<=4;n++){if(h.length<n*3)continue;const t=h.slice(-n*3);if(t.every((x,i)=>x===t[i%n]))return n;}return 0;}
// Only explicit structured exit status or failed hook status qualifies as a failure.
export function failed(e){if(e.status==='failed'||e.status==='error')return true;const r=e.result;return !!r&&typeof r==='object'&&[r.exitCode,r.exit_code,r.metadata?.exitCode,r.metadata?.exit_code].some(n=>Number.isInteger(n)&&n!==0);}
// V11.12: invalid policy is observation-only; ENFORCE is deliberately unavailable.
async function advisory(root){try{const x=JSON.parse(await readFile(join(root,'policy-v112.json'),'utf8'));return x.version===1&&x.mode==='ADVISE';}catch(e){return e.code==='ENOENT';}}
export async function install(ctx,feature,opts={}){
 if(feature!=='progress')return;
 const root=opts.root||rootDefault, sessions=new Map(), pending=new Map();
 const log=async(e,event,extra={})=>{try{await mkdir(root,{recursive:true,mode:0o700});await appendFile(join(root,`progress-${new Date().toISOString().slice(0,10)}.jsonl`),JSON.stringify({at:new Date().toISOString(),event,session:hash(e.sessionID),agent:e.agent,tool:e.tool,...extra})+'\n',{mode:0o600});}catch(err){console.warn('Progress Guard telemetry unavailable:',err.code||'error');}};
 const enabled=async()=>{try{return JSON.parse(await readFile(join(root,'settings.json'),'utf8')).progress!==false;}catch{return true;}};
 await ctx.session.hook('context',async e=>{
  if(!roles.has(e.agent)||!e.sessionID)return;
  const k=key(e);if(e.model?.providerID!=='bonsai'||!(await enabled())){sessions.delete(k);return;}
  let s=sessions.get(k);if(!s){s={history:[],failedCommands:new Map(),warning:null,epoch:0};bounded(sessions,k,s);}
  await log(e,'context_v114');
  if(s.warning){const w=s.warning;s.warning=null;if(await advisory(root))e.system.push({type:'text',text:`Progress Guard: ${w.kind==='command'?'Repeated command failure with identical observed arguments and result':'Repeated read/search pattern with identical observed results'} (count ${w.count}${w.period?`, period ${w.period}`:''}). This is a warning, not proof that project or external state is unchanged. Check whether new evidence or a code/environment change justifies repetition. Otherwise change strategy, persist progress, or report the blocker. Never claim success without validation.`});await log(e,await advisory(root)?'warning_delivered_v114':'warning_observed_v112',w);}
 });
 await ctx.tool.hook('execute.before',async e=>{
  if(!roles.has(e.agent)||!e.sessionID||!e.id||!(await enabled()))return;
  const k=key(e),s=sessions.get(k);if(!s)return;
  // Any non-read operation may change state. Do not infer a stable workspace.
  if(!reads.has(e.tool)&&!commands.has(e.tool)){s.history=[];s.failedCommands.clear();s.warning=null;s.epoch++;}
  bounded(pending,JSON.stringify([k,e.id]),{tool:e.tool,input:hash(e.input),epoch:s.epoch,session:s},2048);
 });
 await ctx.tool.hook('execute.after',async e=>{
  if(!e.sessionID||!e.id)return;
  const k=key(e),pk=JSON.stringify([k,e.id]),p=pending.get(pk);pending.delete(pk);
  const s=sessions.get(k);if(!p||!s||p.session!==s||p.epoch!==s.epoch||p.tool!==e.tool||!(await enabled()))return;
  const sig=hash([e.tool,p.input,e.status,e.result??null,e.error?.message??null]);
  if(reads.has(e.tool)){
   if(e.status!=='completed'||e.result===undefined){s.history=[];return;}
   s.history.push(sig);if(s.history.length>12)s.history.shift();const n=cycle(s.history);
   if(n){s.warning={kind:'read_cycle',period:n,count:3};await log(e,'read_cycle_v114',s.warning);}
  }else if(commands.has(e.tool)){
   s.history=[];
   // An arbitrary command may mutate files even if it fails. This remains observation only.
   if(!failed(e)){s.failedCommands.clear();s.warning=null;return;}
   const prev=s.failedCommands.get(p.input);const count=prev?.sig===sig?prev.count+1:1;
   bounded(s.failedCommands,p.input,{sig,count},32);
   if(count>=3){s.warning={kind:'command',count};await log(e,'failed_command_repeat_v114',s.warning);}
  }
 });
 await log({},'progress_guard_loaded_v114');
}
