import { createHash, randomBytes } from 'node:crypto';
import { mkdir, appendFile, readFile, writeFile, rename } from 'node:fs/promises';
import { join } from 'node:path';
import { homedir } from 'node:os';
const roles = new Set(['planner-local','developer-32k','developer-64k','reviewer','debugger','tester','test-engineer','runtime-engineer','explorer','documenter','database']);
const eligible = e => roles.has(e.agent);
const local = e => eligible(e) && e.model?.providerID === 'bonsai';
const stable = x => Array.isArray(x) ? x.map(stable) : x && typeof x==='object' ? Object.fromEntries(Object.keys(x).sort().map(k=>[k,stable(x[k])])) : x;
// Per-process salted hashes: no raw commands, source, prompts or tool results in telemetry.
const salt = randomBytes(32);
const hash = x => createHash('sha256').update(salt).update(JSON.stringify(stable(x)) ?? 'undefined').digest('hex');
const key = e => `${e.sessionID}:${e.agent}`;
const stateRoot = join(process.env.XDG_STATE_HOME || join(homedir(),'.local/state'),'opencode-v11');
export function reorder(schema) {
  if (!schema || schema.type !== 'object' || !schema.properties || !Array.isArray(schema.required)) return schema;
  const entries = Object.entries(schema.properties);
  const sorted = [...entries].sort(([a],[b])=>Number(schema.required.includes(b))-Number(schema.required.includes(a)) || Number(/^(content|newString|text)$/.test(a))-Number(/^(content|newString|text)$/.test(b)));
  return {...schema,properties:Object.fromEntries(sorted)};
}
export function normalizeRead(input, schema) {
  if (!input || typeof input!=='object' || Array.isArray(input) || schema?.properties?.filePath?.type!=='string') return input;
  const aliases=['file_path','path'].filter(k=>Object.hasOwn(input,k));
  if(aliases.length!==1 || Object.hasOwn(input,'filePath') || Object.hasOwn(schema.properties,aliases[0]) || typeof input[aliases[0]]!=='string' || !input[aliases[0]].trim()) return input;
  const copy={...input,filePath:input[aliases[0]]}; delete copy[aliases[0]]; return copy;
}
const ALIASES=Object.freeze({read:{filePath:['file_path','path']},write:{filePath:['file_path','path'],content:['fileContent','file_content']},edit:{filePath:['file_path','path'],oldString:['old_string'],newString:['new_string']},shell:{command:['cmd']},bash:{command:['cmd']}});
export function normalizeAliases(tool,input,schema){
  if(!Object.hasOwn(ALIASES,tool)||!input||typeof input!=='object'||Array.isArray(input)||schema?.type!=='object'||!schema.properties)return input;
  const copy={...input};let changed=false;
  for(const [canonical,aliases] of Object.entries(ALIASES[tool])){
    if(!Object.hasOwn(schema.properties,canonical)||schema.properties[canonical]?.type!=='string')continue;
    const present=aliases.filter(a=>Object.hasOwn(input,a));
    if(!present.length)continue;
    if(present.length!==1||Object.hasOwn(input,canonical)||Object.hasOwn(schema.properties,present[0])||typeof input[present[0]]!=='string')return input;
    if(canonical==='filePath'&&!input[present[0]].trim())return input;
    copy[canonical]=input[present[0]];delete copy[present[0]];changed=true;
  }
  return changed?copy:input;
}
export function structuralIssues(input,schema){
  if(schema?.type!=='object'||!schema.properties)return [];
  if(!input||typeof input!=='object'||Array.isArray(input))return ['not_object'];
  const issues=[];
  for(const k of schema.required||[])if(!Object.hasOwn(input,k))issues.push('missing_required');
  for(const k of Object.keys(input)){
    if(!Object.hasOwn(schema.properties,k)){if(schema.additionalProperties===false)issues.push('unknown_property');continue;}
    const t=schema.properties[k]?.type,v=input[k];
    if(t==='string'&&typeof v!=='string'||t==='integer'&&!Number.isInteger(v)||t==='boolean'&&typeof v!=='boolean'||t==='number'&&(typeof v!=='number'||!Number.isFinite(v)))issues.push('type_mismatch');
  }return [...new Set(issues)];
}
export function cycle(history) {
  for(let n=1;n<=4;n++) { if(history.length<n*3)continue; const tail=history.slice(-n*3); if(tail.every((v,i)=>v===tail[i%n]))return n; } return 0;
}
function boundedMap(map,k,v,max=512){if(!map.has(k)&&map.size>=max)map.delete(map.keys().next().value);map.set(k,v);}
// V11.12: invalid policy is observation-only; ENFORCE is deliberately unavailable.
async function advisory(root){try{const x=JSON.parse(await readFile(join(root,'policy-v112.json'),'utf8'));return x.version===1&&x.mode==='ADVISE';}catch(e){return e.code==='ENOENT';}}
export async function install(ctx, feature, opts={}) {
  const root=opts.root || stateRoot;
  const schemas=new Map(), histories=new Map(), warnings=new Map(), starts=new Map();
  const log=async (e,event,extra={})=>{try{await mkdir(root,{recursive:true,mode:0o700});await appendFile(join(root,`${feature}-${new Date().toISOString().slice(0,10)}.jsonl`),JSON.stringify({at:new Date().toISOString(),event,session:hash(e.sessionID),agent:e.agent,tool:e.tool,...extra})+'\n',{mode:0o600});}catch(err){console.warn('OpenCode V11 telemetry unavailable:',err.code||'error');}};
  const config=async()=>{try{return JSON.parse(await readFile(join(root,'settings.json'),'utf8'));}catch{return {};}};
  const ctxFile=e=>join(root,'checkpoints',hashSession(e.sessionID,e.agent)+'.json');
  const hashSession=(s,a)=>createHash('sha256').update(JSON.stringify([s,a])).digest('hex');
  if(feature==='tool'){
    const active=new Map();
    await log({sessionID:'startup',agent:'system'},'tool_guard_loaded',{version:'11.3'});
    await ctx.session.hook('context',async e=>{
      const k=key(e); active.delete(k); schemas.delete(k);
      if(!local(e)|| (await config()).tool===false)return;
      const available=new Map();
      for(const [name,t] of Object.entries(e.tools||{})){
        if(!t?.input)continue;
        if(await advisory(root)&&['read','write','edit'].includes(name))t.input=reorder(t.input);
        if(ALIASES[name])available.set(name,t.input);
      }
      boundedMap(active,k,true);boundedMap(schemas,k,available);
      await log(e,'context_v113',{tools:Object.keys(e.tools||{}).length,contracts:[...available.keys()]});
    });
    await ctx.tool.hook('execute.before',async e=>{
      const k=key(e); if(!eligible(e)||!active.has(k)||(await config()).tool===false)return;
      const cfg=await config(), schema=schemas.get(k)?.get(e.tool);
      const candidate=normalizeAliases(e.tool,e.input,schema);
      if(candidate!==e.input){
        // Mutating operations remain observation-only until permission ordering is verified.
        if(false){ /* No argument mutation before runtime validation. */ }
        else await log(e,'alias_candidate',{fields:Object.keys(candidate).filter(x=>!Object.hasOwn(e.input,x))});
      }
      const issues=structuralIssues(e.input,schema);
      if(issues.length)await log(e,'argument_shape_warning',{issues});
      boundedMap(starts,`${k}:${e.id}`,Date.now(),2048);
      await log(e,'before_v113',{argumentsHash:hash(e.input)});
    });
    await ctx.tool.hook('execute.after',async e=>{
      if(!eligible(e))return;const k=`${key(e)}:${e.id}`,start=starts.get(k);starts.delete(k);
      if(start===undefined|| (await config()).tool===false)return;
      await log(e,'after_v113',{status:e.status,durationMs:Date.now()-start});
    });
  }
  if(feature==='progress'){
    await ctx.session.hook('context',async e=>{if(!local(e)||(await config()).progress===false)return;const k=key(e);if(!histories.has(k))boundedMap(histories,k,[]);const w=warnings.get(k);if(w){e.system.push({type:'text',text:`Progress Guard: repeated tool pattern detected (period ${w}). Repetition may be legitimate if state changed. Check new evidence; avoid identical failed attempts, change strategy or report a blocker. Do not claim completion without validation.`});warnings.delete(k);}});
    await ctx.tool.hook('execute.after',async e=>{if(!eligible(e)||(await config()).progress===false)return;const k=key(e),h=histories.get(k);if(!h)return; if(!['read','grep','glob'].includes(e.tool)){h.length=0;warnings.delete(k);return;}h.push(hash([e.tool,e.input??null,e.status,e.result??null]));if(h.length>12)h.shift();const n=cycle(h);if(n){boundedMap(warnings,k,n);await log(e,'repeat_warning',{period:n});}});
  }
  if(feature==='context'){
    await ctx.session.hook('compaction',async e=>{if(!local(e)||(await config()).context===false)return; // Keep native compaction, never replace its summary.
      e.system.push({type:'text',text:'Preserve all explicit requirements, unresolved acceptance criteria, verified evidence, refuted hypotheses, relevant artifact paths and exact next action. Distinguish claims from verified results.'});
      try{const dir=join(root,'checkpoints');await mkdir(dir,{recursive:true,mode:0o700});const file=ctxFile(e),tmp=file+'.'+randomBytes(8).toString('hex');await writeFile(tmp,JSON.stringify({pending:true,at:Date.now()}),{mode:0o600});await rename(tmp,file);}catch(err){await log(e,'checkpoint_error');}await log(e,'compaction');});
    await ctx.session.hook('context',async e=>{if(!local(e)||(await config()).context===false)return;try{const file=ctxFile(e),s=JSON.parse(await readFile(file,'utf8'));if(!s.pending)return; e.system.push({type:'text',text:'Context recovery: identify the exact assigned demand and task IDs from the conversation or persisted handoff. Read its index.md and task contract only. Recover unfinished acceptance criteria and verify the current repository state before continuing. Do not guess a task binding or repeat completed work.'});const tmp=file+'.'+randomBytes(8).toString('hex');await writeFile(tmp,JSON.stringify({...s,pending:false}),{mode:0o600});await rename(tmp,file);await log(e,'recovery');}catch(err){if(err.code!=='ENOENT')await log(e,'recovery_error');}});
  }
}
