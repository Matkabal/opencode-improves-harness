import { createHash } from "node:crypto"
import { readFile } from "node:fs/promises"
import { join } from "node:path"
import { atomicWrite, type State } from "./state.js"
import type { ResearchTarget } from "./core.js"
import { clip } from "./source.js"

export const WARN = 6, RECOVER = 9, STOP = 12
// Structural progress, not a semantic evaluator. Hashes ignore timestamps/history.
export function stable(value: unknown): string {
  if (Array.isArray(value)) return '[' + value.map(stable).join(',') + ']'
  if (value && typeof value === 'object') return '{' + Object.entries(value).sort(([a],[b])=>a.localeCompare(b)).map(([k,v])=>JSON.stringify(k)+':'+stable(v)).join(',') + '}'
  return JSON.stringify(value) ?? 'null'
}
export const hash = (v: unknown) => createHash('sha256').update(stable(v)).digest('hex')
export function fingerprint(state: State) {
  return hash(state.findings.map(f=>[f.id,f.finding.trim(),f.evidence.trim(),f.scope.trim(),f.queryId,[...f.criteria].sort()]))
}
export function duplicateSource(state: State, tool: string, input: unknown) {
  const signature = hash([tool,input])
  return state.queries.find(q=>q.resultFile && !q.error && (q.status==='recorded'||q.status==='discarded') && hash([q.tool,q.input])===signature)
}
export type Progress = {version:1; demand:string; researchId:string; sessionID:string; calls:number; totalCalls:number; seen:string[]; lastFingerprint:string; reads:Record<string,number>; attempts:{sessionID:string;calls:number;stopped:boolean}[]; stopped:boolean; closed?:boolean; actions?:{key:string;tool:string}[]; cycle?:string; refresh?:{source:string;reason:string}; readGrace?:number; evidenceSeen?:string[] }
const file = (t:ResearchTarget) => join(t.taskDir,'research',`${t.researchId}.progress.json`)
export async function loadProgress(t:ResearchTarget,state:State,sessionID:string):Promise<Progress> {
  if (!sessionID) throw new Error('Missing Researcher session identity.')
  let p:Progress|undefined
  try { p=JSON.parse(await readFile(file(t),'utf8')) } catch(e:any) { if(e?.code!=='ENOENT') throw e }
  const fp=fingerprint(state)
  if(p && (p.version!==1||p.demand!==state.taskId||p.researchId!==state.researchId||!Array.isArray(p.seen)||!Array.isArray(p.attempts)||!p.reads||!Number.isSafeInteger(p.calls)||p.calls<0||!Number.isSafeInteger(p.totalCalls)||p.totalCalls<0)) throw new Error('Invalid persisted progress ledger; Planner must reconcile it.')
  if(!p) return {version:1,demand:state.taskId,researchId:state.researchId,sessionID,calls:0,totalCalls:0,seen:[fp],lastFingerprint:fp,reads:{},attempts:[],stopped:false}
  if(p.sessionID!==sessionID) {
    // Planner is responsible for confirmed termination before a new child.
    // Never re-enter an already replaced session.
    if(p.attempts.some(a=>a.sessionID===sessionID)) throw new Error('Stale Researcher session; Planner must resume through a fresh authorized child.')
    p.attempts.push({sessionID:p.sessionID,calls:p.calls,stopped:p.stopped})
    p.sessionID=sessionID;p.calls=0;p.readGrace=0;p.stopped=false;p.closed=false;p.actions=[];delete p.cycle;delete p.refresh
    p.lastFingerprint=fp;if(!p.seen.includes(fp))p.seen.push(fp)
  }
  return p
}
export async function saveProgress(t:ResearchTarget,p:Progress){await atomicWrite(file(t),JSON.stringify(p,null,2)+'\n')}
export function observe(p:Progress,state:State){
  const fp=fingerprint(state)
  if(fp!==p.lastFingerprint){if(!p.seen.includes(fp)){p.calls=0;p.readGrace=0;p.seen.push(fp);p.actions=[];delete p.cycle}p.lastFingerprint=fp}
}
export function advance(p:Progress,state:State){observe(p,state);p.calls++;p.totalCalls++;return p.calls}
export function registerRead(p:Progress,input:Record<string,unknown>){
  const {reason,refresh_reason,...args}=input
  if(args.source||args.finding){if(args.page===undefined&&!args.search&&!args.section)args.page=1;if(args.source&&args.view===undefined)args.view="clean";if(typeof args.search==="string")args.search=args.search.toLowerCase();if(typeof args.section==="string")args.section=args.section.toLowerCase()}
  const signature=hash(args), count=(p.reads[signature]??0)+1
  if(count>=3 && (typeof reason!=='string'||reason.trim().length<12)) throw new Error('Repeated read. Reuse the finding or provide a concrete reason (at least 12 characters) in research_read.')
  if(count>=3 && p.calls>=RECOVER)throw new Error('No-progress recovery: repeated reads are restricted. Persist/correct evidence, read a new relevant page or finalize partial/blocked.')
  p.reads[signature]=count
  return count
}
export function checkpoint(state:State,p?:Progress):string{
  const pending=state.queries.find(q=>q.id===state.pendingQueryId)
  const sources=state.queries.map(q=>`${q.id}:${q.status}${q.resultFile?' (stored)':''}`)
  const findings=state.findings.map(f=>`${f.id} from ${f.queryId} -> ${f.criteria.join(',')||'unmapped'}`)
  const unresolved=state.criteria.filter(c=>!c.satisfiedBy.length).map(c=>`${c.id}: ${c.text}`)
  const next=p?.closed?`Research closed as ${state.status}. Return the required specialist report; no further tools.`:p?.stopped?'Progress limit reached: return final PARTIAL/BLOCKED report, no further tools.':state.status==='finalized'?'Return specialist report; do not reopen finalized work unless Planner assigned correction.':pending?`Resolve ${pending.id}: read stored pages, append evidence or honestly discard. Never refetch while pending.`:unresolved.length?'Read persisted findings; address only outstanding criteria with existing sources first.':'Read persisted findings if needed; check substantive coverage and independent evidence, then finalize. Structural mappings are not proof.'
  return `## Objective\nBound research ${state.taskId}/${state.researchId}. Follow the exact contract.\n## Requirements\nContract: .opencode/work/${state.taskId}/tasks/${state.researchId}.md. Research Guard owns artifacts. No implementation/delegation.\n## Decisions\nPersisted state is authoritative; this is not semantic validation.\n## Work State\nState: ${state.status}; pending: ${pending?pending.id+' '+pending.status:'none'}; findings: ${state.findings.length}; sources: ${state.queries.length}; no-progress model requests: ${p?.calls??'unknown'}.\nSources: ${clip(sources.join('; '),700)||'none'}\nFindings: ${clip(findings.join('; '),900)||'none'}\nUnmapped criteria: ${clip(unresolved.join('; '),900)||'none'}\nContradictions registered: ${state.contradictions.length}\nRepeated tool cycle: ${p?.cycle??"none"}\n## Next Move\n${next}\n## Relevant Files\nresearch/${state.researchId}.json; handoffs/${state.researchId}.md (under bound demand).\n## Important Context\nUse research_read with finding ID for full evidence, source ID for pages. Do not repeat discovery after compaction. Planner independently accepts technical substance.`
}

// Recognize exact periodic actions, independent of tool-name alternation.
export function recordAction(p:Progress,tool:string,input:unknown){
  const args=input&&typeof input==='object'&&!Array.isArray(input)?Object.fromEntries(Object.entries(input).filter(([k])=>k!=='reason'&&k!=='refresh_reason')):input
  const actions=p.actions??=[];actions.push({key:hash([tool,args]),tool});if(actions.length>12)actions.shift()
  for(let width=1;width<=4;width++){
    if(actions.length<width*3)continue
    const tail=actions.slice(-width*3), pattern=tail.slice(0,width)
    if(tail.every((a,i)=>a.key===pattern[i%width].key)){p.cycle=pattern.map(a=>a.tool).join(' -> ');return p.cycle}
  }
  return undefined
}
