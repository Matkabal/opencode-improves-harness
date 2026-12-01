import { evidenceRecord, requireEvidence, evidenceStatus } from "./evidence.js"
import { createTeamGuard } from "./team.js"
import { append, beginQuery, completeQuery, edit, finalize, openResearch, PENDING_MESSAGE, INFLIGHT_MESSAGE, serialExecutor, summary, type ResearchTarget } from "./core.js"
import { readBinding } from "./binding.js"
import { bounded, clip, previewResult, readSource, toolText } from "./source.js"

import { advance, checkpoint, duplicateSource, loadProgress, observe, registerRead, saveProgress, recordAction, WARN, RECOVER, STOP } from "./progress.js"

const retrieval = (name: string) => name === "websearch" || name === "webfetch" || name.startsWith("deepwiki_") || name.startsWith("gitmcp_")
function deny(message: string): never { throw new Error(message) }
function guardAgent(agent: string) { if (agent !== "researcher") deny("Research Guard mutations are restricted to the researcher agent.") }
function text(value: unknown) { return { content: bounded(typeof value === "string" ? value : JSON.stringify(value, null, 2)) } }

export async function installGuard(ctx: any) {
    const team = createTeamGuard(ctx)
    const serial = serialExecutor(), inflight = new Map<string, ResearchTarget>()
    const binding = () => readBinding(ctx.location.project?.directory ?? ctx.location.directory)
    const notRunning = () => { if (inflight.size) deny(INFLIGHT_MESSAGE) }
    const sessionBindings = new Map<string,string>(), recovery = new Set<string>()
    async function sessionTarget(sessionID:string) {
      const target=await binding(), key=target.taskDir+"/"+target.researchId, previous=sessionBindings.get(sessionID)
      if(previous&&previous!==key)deny("Researcher session cannot change its assigned research binding.")
      sessionBindings.set(sessionID,key);return target
    }
    async function progress(sessionID:string){const target=await sessionTarget(sessionID),{state}=await openResearch(target),p=await loadProgress(target,state,sessionID);return {target,state,p}}
    async function allow(sessionID:string){const x=await progress(sessionID);if(x.p.stopped||x.p.closed)deny("Research execution closed. Return the persisted report to Planner.");return x}
    await ctx.session.hook("compaction", async event => {
      if(event.agent!=="researcher")return team.compaction(event)
      await serial(async()=>{
        try {
          const {state,p}=await progress(event.sessionID)
          event.result={summary:checkpoint(state,p)}
          recovery.add(event.sessionID)
        } catch(error:any) {
          // Never invent a checkpoint for a different/missing task. Native fallback remains available.
          console.warn("Research Guard compaction checkpoint unavailable:",error?.message)
        }
      })
    })
    await ctx.session.hook("context", async event => {
      if(event.agent!=="researcher")return team.context(event)
      for(const key of ["team_control","team_report","team_status","team_note"])delete event.tools[key]
      try { await team.researchAdmission(event) } catch(error:any) { for(const key of Object.keys(event.tools))delete event.tools[key];event.system.push({type:"text",text:String(error?.message??error)});return }
      await serial(async()=>{
        try {
          const first=!sessionBindings.has(event.sessionID)
          const {target,state,p}=await progress(event.sessionID)
          if(!p.stopped&&!p.closed){advance(p,state);if(p.calls>=STOP&&!inflight.size){if(state.status!=="finalized")await finalize(target,{status:state.findings.length?"partial":"blocked",reason:"Progress Guard: 12 model requests without new persisted finding state; preserve evidence and return to Planner."});p.stopped=true}}
          await saveProgress(target,p)
          if(p.stopped||p.closed){for(const key of Object.keys(event.tools))delete event.tools[key];event.system.push({type:"text",text:checkpoint((await openResearch(target)).state,p)});return}
          if(first||recovery.delete(event.sessionID)||p.calls===WARN||p.calls===RECOVER||!!p.cycle)event.system.push({type:"text",text:checkpoint(state,p)+((p.calls>=WARN||p.cycle)?"\nProgress warning: stop repeating checks. Persist the smallest supported finding or finalize partial/blocked.":"")})
        }catch(error:any){for(const key of Object.keys(event.tools))delete event.tools[key];event.system.push({type:"text",text:"Research Guard cannot validate active binding/state. Report BLOCKED without tools: "+clip(String(error?.message??error),500)})}
      })
    })
    await ctx.tool.transform((editor) => {
      team.register(editor)
      editor.add({name:"research_evidence",description:"Persist structured dataset or exact rational reference cases from recorded sources; register/resolve conflicts; status lists required evidence. Case expression is rational string or {op,args}; ops add,sub,mul,div,floor,half_down. Dataset is {rows,columns,values}. Send data_json as a JSON string. Read with action=read,id,page. Structural/arithmetic validation is not proof of provenance.",input:{type:"object",properties:{action:{type:"string",enum:["record","status","read","conflict","resolve"]},id:{type:"string"},kind:{type:"string",enum:["cases","dataset"]},sources:{type:"array",items:{type:"string"}},provenance:{type:"string",enum:["DIRECT","DERIVED","CORROBORATED","INFERRED","UNVERIFIED"]},evidence:{type:"string"},reason:{type:"string"},page:{type:"integer",minimum:1},data_json:{type:"string"}},required:["action"],additionalProperties:false},options:{codemode:false},execute:async(input:any,call:any)=>serial(async()=>{guardAgent(call.agent);notRunning();const {target,p}=await allow(call.sessionID);if(input.action==="record"){if(typeof input.data_json!=="string"||input.data_json.length>250000)deny("Supply bounded data_json containing the dataset/cases JSON.");try{input={...input,data:JSON.parse(input.data_json)}}catch{deny("data_json must be valid JSON.")}}const result:any=await evidenceRecord(target,input);if(input.action==="record"&&result.first){const seen=p.evidenceSeen??=[];if(seen.length<10&&!seen.includes(input.id)){seen.push(input.id);p.calls=0;p.evidenceSeen=seen;await saveProgress(target,p)}}return text(result)})})

      editor.add({ name: "research_append", description: "Persist a pending result, or add an independent finding to a recorded source (source ID). Discard pending result with reason. Supply only supported criterion IDs.", input: { type: "object", properties: { source: { type: "string" }, finding: { type: "string" }, evidence: { type: "string" }, scope: { type: "string" }, reason: { type: "string" }, criteria: { type: "array", items: { type: "string" } } }, additionalProperties: false }, options: { codemode: false }, execute: async (input: any, call) => serial(async () => { guardAgent(call.agent); notRunning(); const {target,p}=await allow(call.sessionID);const state=await append(target,input,true);observe(p,state);await saveProgress(target,p);return text(summary(state)) }) })
      editor.add({ name: "research_edit", description: "Correct a finding, preserve history and explicitly re-establish the criteria it satisfies.", input: { type: "object", properties: { id: { type: "string" }, finding: { type: "string" }, reason: { type: "string" }, evidence: { type: "string" }, scope: { type: "string" }, criteria: { type: "array", items: { type: "string" } } }, required: ["id", "finding", "reason"], additionalProperties: false }, options: { codemode: false }, execute: async (input: any, call) => serial(async () => { guardAgent(call.agent); notRunning(); const {target,p}=await allow(call.sessionID);const state=await edit(target,input);observe(p,state);await saveProgress(target,p);return text(summary(state)) }) })
      editor.add({ name: "research_status", description: "Return compact persisted progress, pending result and outstanding criterion IDs.", input: { type: "object", properties: {}, additionalProperties: false }, options: { codemode: false }, execute: async (_input: any, call) => serial(async () => { if (call.agent !== "researcher" && call.agent !== "planner") deny("Research status is limited to researcher and planner."); const { state } = await openResearch(call.agent==="planner"?await binding():await sessionTarget(call.sessionID)); return text({...summary(state, inflight.size > 0),structuredEvidence:await evidenceStatus(call.agent==="planner"?await binding():await sessionTarget(call.sessionID))}) }) })
      editor.add({ name: "research_read", description: "Read stored source or full persisted finding in bounded pages; no ID lists both. Repeated read requires reason. To authorize one deliberate refresh of a stored source use source and refresh_reason. Never refetch for recovery.", input: { type: "object", properties: { finding: {type:"string"}, reason: {type:"string"}, refresh_reason: {type:"string"}, source: { type: "string" }, page: { type: "integer", minimum: 1 }, search: { type: "string" }, section: { type: "string" }, cursor: { type: "integer", minimum: 1 }, view: { type: "string", enum: ["clean", "original"] } }, additionalProperties: false }, options: { codemode: false }, execute: async (input: any, call) => serial(async () => { guardAgent(call.agent); notRunning(); const {target,state,p}=await allow(call.sessionID);
        if(input.refresh_reason!==undefined){
          if(state.pendingQueryId)deny(PENDING_MESSAGE)
          if(Object.keys(input).some(k=>!["source","refresh_reason"].includes(k))||typeof input.refresh_reason!=="string"||input.refresh_reason.trim().length<20||!state.queries.some(q=>q.id===input.source&&q.resultFile))deny("Refresh requires existing source ID and concrete reason (at least 20 characters).")
          p.refresh={source:input.source,reason:input.refresh_reason.trim()};await saveProgress(target,p);return text("One refresh authorized for "+input.source+" with the same tool and arguments. This is not progress evidence.")
        }
        const count=registerRead(p,input);const result=await readSource(target,input);if(count===1&&(input.source||input.finding)&&(p.readGrace??0)<3){p.readGrace=(p.readGrace??0)+1;p.calls=Math.max(0,p.calls-1)}await saveProgress(target,p);return text(result) }) })
      editor.add({ name: "research_finalize", description: "Structurally finalize or record justified partial/blocked research.", input: { type: "object", properties: { status: { type: "string", enum: ["finalized", "partial", "blocked"] }, reason: { type: "string" } }, additionalProperties: false }, options: { codemode: false }, execute: async (input: any, call) => serial(async () => { guardAgent(call.agent); notRunning(); const {target,p}=await allow(call.sessionID);if((input.status??"finalized")==="finalized")await requireEvidence(target);const state=await finalize(target,input);p.closed=true;await saveProgress(target,p);return text(summary(state)) }) })
    })
    await ctx.tool.hook("execute.before", async (event) => {
      if(event.agent!=="researcher")return team.before(event)
      await team.researchAdmission(event)
      if (event.tool === "read") {
        const args = event.input as Record<string, unknown> | undefined
        const path = args?.filePath ?? args?.path ?? args?.file
        if (typeof path === "string" && /(?:^|[\\/])(?:research[\\/](?:sources(?:[\\/]|$)|RES-[^/\\]+\.json$)|handoffs[\\/]RES-[^/\\]+\.md$)/i.test(path)) deny("Use research_status/research_read for managed research sources and findings.")
      }
      return serial(async () => {
        const {target,state,p}=await allow(event.sessionID)
        recordAction(p,event.tool,event.input);await saveProgress(target,p)
        if(!retrieval(event.tool))return
        if(inflight.size||state.pendingQueryId)deny(PENDING_MESSAGE)
        const duplicate=duplicateSource(state,event.tool,event.input)
        if(duplicate&&p.refresh?.source!==duplicate.id)deny(`SOURCE ALREADY AVAILABLE: ${duplicate.id}. Use research_read; do not refetch.`)
        if(duplicate){delete p.refresh;await saveProgress(target,p)}
        await beginQuery(target,event.tool,event.input,event.id)
        inflight.set(event.id, target)
      })
    })
    await ctx.tool.hook("execute.after", async (event) => {
      if (event.agent !== "researcher") return team.after(event)
      if (!retrieval(event.tool)) return
      return serial(async () => {
        // Only complete a retrieval that this instance actually admitted.
        const target = inflight.get(event.id)
        if (!target) return
        try {
          if (event.status === "completed") {
            const original = event.result
            // Suppress the large result even if persistence/preview fails.
            event.result = toolText("Research Guard: storing source. If persistence fails, stop and report BLOCKED.")
            const stored = await completeQuery(target, event.id, original)
            if (stored.body === undefined) {
              event.result = toolText(`Source ${stored.id}: no output persisted. Use research_append to discard with an honest reason.`)
            } else event.result = previewResult(stored.body, stored.id)
          } else await completeQuery(target, event.id, undefined, event.error?.message ?? "Retrieval did not complete.")
        } finally { inflight.delete(event.id) }
      })
    })
}
