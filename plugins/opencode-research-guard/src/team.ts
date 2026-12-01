import { readFile, realpath, stat, lstat, readdir } from 'node:fs/promises';
import { resolve, join, dirname, isAbsolute } from 'node:path';
import { existsSync } from 'node:fs';
import { atomicWrite } from './state.js';
import { serialExecutor, openResearch, finalize } from './core.js';
import { parseCriteria, readBinding } from './binding.js';
import { hash } from './progress.js';
import { bounded, clip } from './source.js';
import { requireEvidence } from './evidence.js';
const ROLES: Record<string, number> = { 'developer-32k': 40, 'developer-64k': 60, debugger: 30, reviewer: 25, tester: 40, 'test-engineer': 40, 'runtime-engineer': 30, explorer: 20, documenter: 30, database: 30, researcher: 30 };
const ID = /^[A-Za-z0-9][A-Za-z0-9_-]{0,199}$/;
const external = (n: string) => /^(webfetch$|websearch$|deepwiki_|gitmcp_)/.test(n);
const own = (n: string) => n.startsWith('team_');
const fail = (m: string): never => { throw new Error('Agent Guard: ' + m); };
const nonblank = (v: unknown): v is string => typeof v === 'string' && !!v.trim();
const unique = (a: string[]) => [...new Set(a)];
const reply = (v: unknown) => ({ content: bounded(typeof v === 'string' ? v : JSON.stringify(v, null, 2)) });
const readJSON = async (p: string) => { try {
    return JSON.parse(await readFile(p, 'utf8'));
}
catch (e: any) {
    if (e.code === 'ENOENT')
        return undefined;
    throw e;
} };
const writeJSON = (p: string, v: unknown) => atomicWrite(p, JSON.stringify(v, null, 2) + '\n');
const redact = (s: string) => s.replace(/(?:Bearer\s+)[\w.\-]+|(?:api[_-]?key|password|token|secret)\s*[:=]\s*[^\s,;]+/gi, '[REDACTED]');
const clean = (s: string) => clip(redact(s), 600);
type Check = {
    id: string;
    criterion: number;
    command: string;
    contains?: string;
};
type Contract = {
    demand: string;
    task: string;
    owner: string;
    artifacts: string[];
    references: string[];
    dependencies: string[];
    checks: Check[];
    manual: number[];
    criteria: string[];
    contractHash: string;
    referenceHash: string;
    objective: string;
    atomicRationale: string;
    allowExternal: boolean;
    dependencyReview: string;
    expectedMissing: string[];
};
type EventRecord = {
    id: string;
    tool: string;
    key: string;
    revision: string;
    afterRevision?: string;
    status: string;
    resultHash?: string;
    check?: string;
    exitCode?: number;
    outcome?: 'passed' | 'failed' | 'unknown';
    excerpt?: string;
    at?: string;
    durationMs?: number;
    started?: number;
    backgroundID?: string;
    failureKind?: string;
    resultFile?: string;
};
type Reconciliation = {
    criterion: number;
    status: 'satisfied' | 'unmet' | 'unverified';
    evidence: string;
};
type Observation = {
    criterion: number;
    kind: string;
    summary: string;
    events: string[];
    at: string;
};
type Run = {
    version: 1;
    contract: Contract;
    attempt: number;
    sessionID?: string;
    parentID: string;
    dispatchCall?: string;
    phase: 'prepared' | 'dispatching' | 'running' | 'stopping' | 'reported' | 'closed';
    requests: number;
    idle: number;
    external: number;
    events: EventRecord[];
    seen: string[];
    revisions: string[];
    grace: number;
    observations: Observation[];
    initial: Record<string, string>;
    latest: Record<string, string>;
    reason?: string;
    report?: {
        status: string;
        notes: string;
        background: string;
        revision: string;
        criteria: Reconciliation[];
    };
    decision?: string;
    review?: Reconciliation[];
    acceptedResearch?: Record<string, string>;
    prior?: { attempt: number; reason?: string; observations: Observation[]; failed: EventRecord[] };
    updated: string;
};
async function projectWork(start: string) { let cur = resolve(start); for (;;) {
    const p = join(cur, '.opencode', 'work');
    if (existsSync(p)) {
        if (await realpath(p) !== p)
            fail('symlink work directory');
        return { root: cur, work: p };
    }
    const parent = dirname(cur);
    if (parent === cur)
        return undefined;
    cur = parent;
} }
async function safePath(root: string, path: string, missing = false) { if (!nonblank(path) || isAbsolute(path) || path.includes('\\') || path.split('/').some(x => !x || x === '.' || x === '..'))
    fail('invalid relative path: ' + path); const full = join(root, path); let p = full; while (!existsSync(p)) {
    if (!missing)
        fail('missing file: ' + path);
    p = dirname(p);
} if (await realpath(p) !== p)
    fail('symlink path: ' + path); return full; }
// Only literal paths and explicit recursive directory scopes (dir/**).
// Keep one digest per declared scope, preserving ledger shape and old literal hashes.
export async function snapshot(root: string, files: string[]) {
    const out: Record<string, string> = Object.create(null); let bytes = 0, entries = 0;
    async function inspect(rel: string) {
        const p = await safePath(root, rel, true);
        try { const st = await lstat(p); if (st.isSymbolicLink()) fail('symlink path: ' + rel); return {p, st}; }
        catch (e: any) { if (e.code === 'ENOENT') return undefined; throw e; }
    }
    async function digest(rel: string) {
        const item = await inspect(rel); if (!item) return 'MISSING';
        if (!item.st.isFile() || item.st.size > 10 * 1024 * 1024) fail('artifact must be a file <=10 MiB: ' + rel);
        bytes += item.st.size; if (bytes > 32 * 1024 * 1024) fail('declared fingerprint scope exceeds 32 MiB');
        return hash((await readFile(item.p)).toString('base64'));
    }
    async function walk(rel: string, depth: number, found: [string,string][]) {
        if (depth > 32) fail('recursive scope depth exceeds 32');
        const item = await inspect(rel); if (!item) return;
        if (!item.st.isDirectory()) fail('recursive scope must be a directory: ' + rel);
        for (const name of (await readdir(item.p)).sort()) {
            if (++entries > 4096) fail('recursive scope exceeds 4096 entries');
            if (['.git','.opencode','node_modules'].includes(name)) fail('reserved directory in recursive scope: ' + name);
            const child = rel + '/' + name, entry = await inspect(child);
            if (!entry) fail('scope changed during fingerprint: ' + child);
            if (entry.st.isDirectory()) await walk(child, depth + 1, found);
            else found.push([child, await digest(child)]);
        }
    }
    for (const f of [...files].sort()) {
        if (f.endsWith('/**')) {
            const base = f.slice(0,-3); if (/[*?\[\]]/.test(base)) fail('unsupported artifact pattern: ' + f);
            const found: [string,string][] = []; await walk(base,0,found);
            out[f] = found.length ? hash(found) : 'MISSING';
        } else {
            if (/[*?\[\]]/.test(f)) fail('unsupported artifact pattern: ' + f);
            out[f] = await digest(f);
        }
    }
    return out;
}
const revision = (r: Run) => hash(r.latest);
export function cycle(events: EventRecord[]) { const keys = events.filter(e => e.status !== 'running' && !own(e.tool)).map(e => hash([e.tool, e.key, e.revision, e.resultHash, e.status])); for (let w = 1; w <= 4; w++) {
    const a = keys.slice(-w * 3);
    if (a.length === w * 3 && a.every((x, i) => x === a[i % w]))
        return w;
} return 0; }
export function exitCode(result: any): number | undefined { if (result?.metadata?.status === 'running' || result?.metadata?.interrupted || result?.output?.shellID)
    return undefined; const n = result?.output?.exitCode ?? result?.metadata?.exitCode ?? result?.metadata?.exit_code ?? result?.metadata?.exit ?? result?.exitCode; return Number.isInteger(n) ? n : undefined; }
function resultText(result: any): string { if (typeof result?.output?.output === 'string')
    return result.output.output; if (typeof result === 'string')
    return result; const c = result?.content; if (typeof c === 'string')
    return c; if (Array.isArray(c))
    return c.filter(x => x?.type === 'text' && typeof x.text === 'string').map(x => x.text).join('\n'); return ''; }
export function evaluate(check: Check, result: any, status: string) { const code = exitCode(result), text = resultText(result); if (status !== 'completed' || (code !== undefined && code !== 0))
    return 'failed'; if (code !== 0)
    return 'unknown'; if (check.contains && !text.includes(check.contains))
    return result?.metadata?.truncated ? 'unknown' : 'failed'; return 'passed'; }
function currentChecks(r: Run) { return r.contract.checks.map(c => { const e = [...r.events].reverse().find(x => x.check === c.id); return { id: c.id, criterion: c.criterion, outcome: e?.revision === revision(r) && e?.afterRevision === revision(r) ? e?.outcome ?? 'unknown' : 'unknown', event: e?.id }; }); }
function changed(r: Run) { return Object.keys(r.latest).filter(f => r.latest[f] !== r.initial[f]); }
function missingOutputs(r: Run) { return r.contract.artifacts.filter(f => r.contract.expectedMissing.includes(f) ? r.latest[f] !== 'MISSING' : r.latest[f] === 'MISSING'); }
function reconciled(r: Run, items: any, complete: boolean) { if (!Array.isArray(items) || items.length !== r.contract.criteria.length || new Set(items.map(i => i.criterion)).size !== items.length || items.some(i => !Number.isInteger(i.criterion) || i.criterion < 1 || i.criterion > r.contract.criteria.length || !['satisfied', 'unmet', 'unverified'].includes(i.status) || !nonblank(i.evidence) || (complete && i.status !== 'satisfied')))
    fail('provide one honest reconciliation for every acceptance criterion'); return items.map(i => ({ criterion: i.criterion, status: i.status, evidence: clip(i.evidence, 1000) })) as Reconciliation[]; }
const terminal = 'REPORT RECORDED. Your specialist task is finished. Do not call any more tools, including team_status or team_report. Return a short final textual response now. Planner acceptance is separate.';
function checkpoint(r: Run) { return bounded(`Managed task ${r.contract.demand}/${r.contract.task} (${r.contract.owner}), attempt ${r.attempt}/3, phase ${r.phase}.\nContract: .opencode/work/${r.contract.demand}/tasks/${r.contract.task}.md\nRequests: ${r.requests}; no-progress: ${r.idle}; external: ${r.external}.\nChanged declared files: ${changed(r).join(', ') || 'none'}\nMissing/unexpected outputs: ${missingOutputs(r).join(', ') || 'none'}\nRegistered checks (run exact commands): ${JSON.stringify(r.contract.checks.map(c => ({ id: c.id, command: clip(c.command, 400), criterion: c.criterion })))}\nCurrent-revision checks: ${JSON.stringify(currentChecks(r))}\nPrior attempt (historical, not current validation): ${JSON.stringify(r.prior ?? null)}\nObservations (agent claims, not tool truth): ${JSON.stringify((r.observations ?? []).slice(-4))}\nRecent observed tool events: ${JSON.stringify(r.events.slice(-5).map(e => ({ id: e.id, tool: e.tool, status: e.status, outcome: e.outcome, excerpt: e.excerpt })))}\n${r.reason ?? ''}\n${r.phase === 'reported' ? terminal : 'Use team_status for persisted state. team_note requires criterion, kind, summary, events: [completed event ID from status]. Run registered commands literally, without pipes or chained commands. team_report requires criteria array and background: none when no jobs. Tool completion is not semantic acceptance. Do not retry refuted hypotheses.'}`); }
export function createTeamGuard(ctx: any) {
    const serial = serialExecutor(), start = ctx.location.project?.directory ?? ctx.location.directory;
    const location = () => projectWork(start);
    const activePath = (w: string) => join(w, 'team-active.json');
    async function load() { const loc = await location(); if (!loc)
        return; const active = await readJSON(activePath(loc.work)); if (!active)
        return; if (!ID.test(active.demand) || !ID.test(active.task))
        fail('invalid active task'); const p = await safePath(loc.work, `${active.demand}/execution/${active.task}.json`); const r = await readJSON(p) as Run; if (!r || r.version !== 1 || r.contract.demand !== active.demand || r.contract.task !== active.task)
        fail('invalid ledger identity'); return { ...loc, r, p }; }
    async function persist(x: {
        root: string;
        work: string;
        r: Run;
        p: string;
    }) { const { r, work } = x; r.updated = new Date().toISOString(); await writeJSON(x.p, r); if (r.contract.owner === 'researcher')
        return; const hp = await safePath(work, `${r.contract.demand}/handoffs/${r.contract.task}.md`, true); const old = existsSync(hp) ? await readFile(hp, 'utf8') : ''; if (!old || old.startsWith('<!-- AGENT-GUARD GENERATED -->')) {
        const status = r.decision === 'blocked' || r.report?.status === 'BLOCKED' ? 'BLOCKED' : r.report?.status === 'COMPLETED' && (r.phase === 'reported' || r.decision === 'accepted') ? 'COMPLETED' : 'PARTIAL';
        await atomicWrite(hp, `<!-- AGENT-GUARD GENERATED -->\nSTATUS: ${status}\nTASK_IDS: ${r.contract.task}\nARTIFACT: execution/${r.contract.task}.json\nCHANGED_FILES: ${changed(r).join(', ') || 'none observed in declared files'}\nVALIDATION: ${JSON.stringify(currentChecks(r))}\nCRITERIA: ${JSON.stringify(r.report?.criteria ?? [])}\nBLOCKERS: ${r.reason ?? 'semantic acceptance pending'}\nPENDING_WORK: ${r.report?.notes ?? 'specialist report pending'}\nBACKGROUND_JOBS: ${r.report?.background ?? 'UNVERIFIED'}\n\nThis is a checkpoint, not Planner acceptance. Declared file scope only.\n`);
    } }
    async function refresh(x: any) { const r: Run = x.r; r.latest = await snapshot(x.root, unique([...r.contract.artifacts, ...r.contract.references])); const ref = Object.fromEntries(r.contract.references.map(f => [f, r.latest[f]])); const cp = await safePath(x.work, `${r.contract.demand}/tasks/${r.contract.task}.md`); if (hash(await readFile(cp, 'utf8')) !== r.contract.contractHash || hash(ref) !== r.contract.referenceHash) {
        r.phase = 'stopping';
        r.reason = 'Frozen contract/reference changed; Planner must reconcile.';
    } }
    async function assigned(event: any, claim = false) { if (!ROLES[event.agent] || !event.sessionID)
        return; const x = await load(); if (!x || x.r.contract.owner !== event.agent || x.r.phase === 'closed')
        return; const r = x.r; if (!r.sessionID && claim && r.phase === 'dispatching') {
        if (typeof ctx.session.get !== 'function')
            fail('session identity API unavailable');
        const session = await ctx.session.get({ sessionID: event.sessionID });
        if (session?.parentID !== r.parentID)
            return;
        r.sessionID = event.sessionID;
        r.phase = 'running';
        await persist(x);
    } if (r.sessionID !== event.sessionID)
        return; return x; }
    async function dispatch(event: any) { const x = await load(); if (!x)
        fail('team_control prepare is required before delegation'); const r = x!.r; if (r.parentID !== event.sessionID || r.phase !== 'prepared' || r.contract.owner !== event.input?.agent || event.input?.sessionID || event.input?.model || !String(event.input?.prompt ?? '').includes(r.contract.task) || !String(event.input?.prompt ?? '').includes(r.contract.demand))
        fail('dispatch must match prepared task, owner, parent, prompt and fresh child'); await refresh(x); if (r.phase !== 'prepared') {
        await persist(x);
        fail(r.reason ?? 'contract changed');
    } r.phase = 'dispatching'; r.dispatchCall = event.id; await persist(x!); }
    async function dispatchResult(event: any) { const x = await load(); if (!x || x.r.parentID !== event.sessionID || x.r.dispatchCall !== event.id)
        return; const r = x.r; const child = event.result?.metadata?.sessionID ?? event.result?.output?.sessionID; if (r.phase === 'reported' && r.sessionID && event.status !== 'completed' && (child === undefined || child === r.sessionID)) return; if (event.status !== 'completed' || typeof child !== 'string' || (r.sessionID && r.sessionID !== child)) {
        r.phase = 'stopping';
        r.reason = 'Native dispatch failed or child identity could not be reconciled.';
    }
    else {
        r.sessionID = child;
        if (r.phase === 'dispatching')
            r.phase = 'running';
    } await persist(x); }
    async function researchAdmission(event: any) { const x = await load(); if (!x)
        return; const r = x.r; if (r.contract.owner !== 'researcher')
        fail('another managed specialist is active'); const assignedRun = await assigned(event, true); if (!assignedRun || assignedRun.r.phase !== 'running')
        fail('research session does not match prepared child'); }
    function note(event: any, text: string) { event.system.push({ type: 'text', text }); }
    function restrict(event: any) { for (const key of Object.keys(event.tools))
        if (!['team_status', 'team_report'].includes(key))
            delete event.tools[key]; }
    async function context(event: any) { if (event.agent === 'planner') {
        delete event.tools.team_report;
        delete event.tools.team_status;
        delete event.tools.team_note;
        for (const k of ['research_evidence', 'research_append', 'research_edit', 'research_read', 'research_finalize'])
            delete event.tools[k];
        if (await location())
            note(event, 'Use team_control prepare before EVERY delegated specialist; close after confirmed termination and criterion-by-criterion semantic review. Research also requires the existing research-active.json binding. For a closed partial task use team_control retry with demand, task and review; it reuses the original contract. Never bypass the persisted attempt budget.');
        return;
    } delete event.tools.team_control; for (const k of ['research_evidence', 'research_append', 'research_edit', 'research_read', 'research_finalize', 'research_status'])
        delete event.tools[k]; await serial(async () => { const x = await assigned(event, true); if (!x) {
        delete event.tools.team_status;
        delete event.tools.team_report;
        delete event.tools.team_note;
        return;
    } const r = x.r; if (r.phase === 'reported') {
        for (const key of Object.keys(event.tools)) delete event.tools[key];
        note(event, terminal); return;
    } await refresh(x); if (r.phase === 'running') {
        r.requests++;
        r.idle++;
        if (r.idle >= 12 || r.requests >= ROLES[event.agent] - 3 || r.events.length >= 180) {
            r.phase = 'stopping';
            r.reason = 'Budget/no-progress limit; finish team_report with actual evidence.';
        }
    } await persist(x); if (!r.contract.allowExternal)
        for (const key of Object.keys(event.tools))
            if (external(key))
                delete event.tools[key]; if (r.phase === 'stopping') {
        restrict(event);
        note(event, checkpoint(r));
        return;
    } if (r.requests === 1 || r.idle === 6 || r.idle === 9 || cycle(r.events))
        note(event, checkpoint(r) + '\nUse a different strategy; if unresolved, report PARTIAL.'); }); }
    async function before(event: any) { if (event.agent === 'planner' && event.tool === 'subagent')
        return serial(() => dispatch(event)); if (!ROLES[event.agent] || event.agent === 'researcher')
        return; await serial(async () => { const x = await assigned(event, true); if (!x)
        return; const r = x.r; if (r.phase === 'reported') fail(terminal); await refresh(x); if (own(event.tool))
        return; if (r.phase !== 'running')
        fail('task is closing; use team_report'); if (event.tool === 'execute')
        fail('Code Mode disabled for managed specialists'); if (['shell', 'bash'].includes(event.tool) && event.input?.background === true && event.agent !== 'runtime-engineer')
        fail('background shell requires Runtime Engineer'); if (r.events.length >= 180) {
        r.phase = 'stopping';
        r.reason = 'Tool budget reached';
        await persist(x);
        fail(r.reason);
    } const key = hash([event.tool, event.input]); const rev = revision(r); const matches = r.events.filter(e => e.key === key && e.revision === rev && e.status !== 'running'); const recent = r.events.slice(-12).filter(e => e.key === key && e.revision === rev && e.status !== 'running'); if (external(event.tool)) {
        if (!r.contract.allowExternal || r.external >= 8 || matches.length) {
            r.reason = 'External research repeated or budget exceeded; return to Planner/Researcher';
            r.phase = 'stopping';
            await persist(x);
            fail(r.reason);
        }
        r.external++;
    } if (recent.length >= 3 && new Set(recent.map(e => e.resultHash)).size === 1 && (r.idle >= 6 || recent.every(e => e.status === 'error' || e.outcome === 'failed'))) {
        r.reason = 'Repeated identical operation/result on unchanged declared revision';
        r.phase = 'stopping';
        await persist(x);
        fail(r.reason);
    } const check = r.contract.checks.find(c => ['shell', 'bash'].includes(event.tool) && event.input?.command === c.command && (!event.input?.workdir || resolve(x.root, event.input.workdir) === x.root)); r.events.push({ id: event.id, tool: event.tool, key, revision: rev, status: 'running', check: check?.id, at: new Date().toISOString(), started: Date.now() }); await persist(x); }); }
    async function after(event: any) {
        if (event.agent === 'planner' && event.tool === 'subagent')
            return serial(() => dispatchResult(event));
        if (!ROLES[event.agent] || event.agent === 'researcher' || own(event.tool))
            return;
        await serial(async () => {
            const x = await assigned(event);
            if (!x)
                return;
            const r = x.r, e = r.events.find(e => e.id === event.id && e.status === 'running');
            if (!e)
                return;
            await refresh(x);
            e.afterRevision = revision(r);
            e.status = event.status;
            e.durationMs = e.started === undefined ? undefined : Date.now() - e.started;
            delete e.started;
            const bg = event.result?.metadata?.shellID ?? event.result?.output?.shellID;
            if (typeof bg === 'string' && (event.result?.metadata?.status === 'running' || event.result?.output?.shellID)) {
                e.backgroundID = bg;
                e.status = 'background';
                r.reason = 'Observed background shell: ' + bg + '; completion requires Planner verification.';
            }
            e.resultHash = hash(event.status === 'completed' ? [resultText(event.result), exitCode(event.result)] : event.error?.message);
            const c = r.contract.checks.find(c => c.id === e.check);
            if (c) {
                e.exitCode = exitCode(event.result);
                e.outcome = evaluate(c, event.result, event.status);
                if (e.revision !== e.afterRevision)
                    e.outcome = 'unknown';
                const raw = event.status === 'completed' ? resultText(event.result) : String(event.error?.message ?? '');
                e.excerpt = clean(raw);
                const validationFile = `${r.contract.demand}/execution/${r.contract.task}/validation/${hash([r.attempt, e.id]).slice(0, 24)}.txt`;
                await atomicWrite(await safePath(x.work, validationFile, true), clip(redact(raw), 16000) + '\n');
                e.resultFile = validationFile;
                if (e.outcome === 'failed')
                    e.failureKind = /SyntaxError|IndentationError/.test(e.excerpt) ? 'syntax-or-verifier' : /AssertionError/.test(e.excerpt) ? 'assertion-or-reference' : /Permission denied/i.test(e.excerpt) ? 'permission' : 'execution-failure';
            }
            else if (event.status !== 'completed') {
                e.excerpt = clean(String(event.error?.message ?? 'tool failed'));
                e.failureKind = /permission/i.test(e.excerpt) ? 'permission' : 'tool-failure';
            }
            const novelty = hash([e.tool, e.key, e.resultHash]);
            // A new observed artifact revision is progress, not semantic acceptance.
            // Never credit a return to an already seen revision; absolute budgets stay unchanged.
            if (r.phase === 'running' && event.status === 'completed' && e.afterRevision !== e.revision && !r.revisions.includes(e.afterRevision) && ['write','edit','apply_patch','patch','shell','bash'].includes(event.tool)) {
                r.idle = 0;
                r.grace = 0;
            }
            if (c && e.outcome === 'passed' && !r.seen.includes('check:' + c.id)) {
                r.seen.push('check:' + c.id);
                r.idle = 0;
                r.grace = 0;
            }
            else if (event.status === 'completed' && !r.seen.includes(novelty) && r.grace < 3) {
                r.seen.push(novelty);
                r.grace++;
                r.idle = Math.max(0, r.idle - 1);
            }
            if (e.afterRevision !== r.revisions.at(-1)) {
                if (r.revisions.includes(e.afterRevision) && r.idle >= 6) {
                    r.reason = 'Artifact revision returned to a previous state; change strategy.';
                    if (r.idle >= 9)
                        r.phase = 'stopping';
                }
                r.revisions.push(e.afterRevision);
            }
            if (cycle(r.events)) {
                r.reason = 'Repeated action/result cycle; change strategy or report partial.';
                if (r.idle >= 9)
                    r.phase = 'stopping';
            }
            await persist(x);
        });
    }
    async function compaction(event: any) { await serial(async () => { const x = await assigned(event); if (x) {
        if (x.r.phase === 'reported') { event.result = { summary: terminal }; return; }
        await refresh(x);
        await persist(x);
        event.result = { summary: checkpoint(x.r) };
    } }); }
    function register(editor: any) {
        const schema = (properties: any, required: string[] = []) => ({ type: 'object', properties, required, additionalProperties: false });
        const str = { type: 'string' }, reconciliation = { type: 'array', items: schema({ criterion: { type: 'integer' }, status: { type: 'string', enum: ['satisfied', 'unmet', 'unverified'] }, evidence: { type: 'string' } }, ['criterion', 'status', 'evidence']) }, arr = { type: 'array', items: str }, numarr = { type: 'array', items: { type: 'integer', minimum: 1 } };
        const add = (name: string, description: string, input: any, execute: any) => editor.add({ name, description, input, options: { codemode: false }, execute: (i: any, c: any) => serial(() => execute(i, c)) });
        add('team_control', 'Planner only. Prepare one atomic task with frozen artifacts/references, approved checks and manual criteria. Retry a closed partial/blocked task using demand, task and review only; optional refreshOperationalIndex requires explicit review and changes only the index reference fingerprint. Close after confirmed child termination; accept only with explicit semantic review.', schema({ action: { type: 'string', enum: ['prepare', 'retry', 'close', 'status'] }, demand: str, task: str, owner: str, objective: str, atomicRationale: str, allowExternal: { type: 'boolean' }, dependencyReview: str, artifacts: arr, expectedMissing: arr, references: arr, dependencies: arr, manual: numarr, checks: { type: 'array', items: schema({ id: str, criterion: { type: 'integer' }, command: str, contains: str }, ['id', 'criterion', 'command']) }, decision: { type: 'string', enum: ['accepted', 'partial', 'blocked'] }, terminationConfirmed: { type: 'boolean' }, refreshOperationalIndex: { type: 'boolean' }, review: str, reviews: reconciliation }, ['action']), async (i: any, c: any) => {
            if (c.agent !== 'planner')
                fail('Planner only');
            const loc = await location();
            if (!loc)
                fail('project has no work directory');
            const l = loc!;
            const active = await load();
            if (i.action === 'status')
                return reply(active ? checkpoint(active.r) : 'No active managed task');
            if (i.action === 'close') {
                if (!active || i.terminationConfirmed !== true || !nonblank(i.review) || !['accepted', 'partial', 'blocked'].includes(i.decision))
                    fail('confirmed termination and explicit review required');
                const x = active!;
                if (x.r.parentID !== c.sessionID)
                    fail('only the preparing parent can close');
                await refresh(x);
                const r = x.r;
                if (r.dispatchCall && !r.sessionID)
                    fail('dispatch identity unresolved; reconcile native session before closing');
                if (r.sessionID && typeof ctx.session.get === 'function') {
                    const session = await ctx.session.get({ sessionID: r.sessionID });
                    if (session?.parentID !== r.parentID || !['succeeded', 'failed', 'interrupted'].includes(session?.outcome))
                        fail('native session termination is not confirmed by session info');
                }
                if (i.decision === 'accepted') {
                    r.review = reconciled(r, i.reviews, true);
                    if (!r.sessionID)
                        fail('no child session was observed');
                    if (r.contract.owner === 'researcher') {
                        const target = await readBinding(x.root);
                        if (target.researchId !== r.contract.task || !target.taskDir.endsWith('/' + r.contract.demand))
                            fail('research binding changed before acceptance');
                        const { state } = await openResearch(target);
                        await requireEvidence(target);
                        if (state.status !== 'finalized' || state.pendingQueryId || state.contradictions.length || state.criteria.some(k => !k.satisfiedBy.length))
                            fail('research not structurally finalized');
                        const prefix = `.opencode/work/${r.contract.demand}/research/${r.contract.task}`;
                        const candidates = [prefix + '.json', prefix + '.evidence.json'];
                        r.acceptedResearch = await snapshot(x.root, candidates);
                    }
                    else if (r.phase !== 'reported' || r.report?.status !== 'COMPLETED' || r.report.background !== 'none' || r.report.revision !== revision(r) || currentChecks(r).some(k => k.outcome !== 'passed') || missingOutputs(r).length || r.events.some(e => e.status === 'background'))
                        fail('acceptance requires completed report, current passing registered checks and no background jobs');
                    if (r.reason === 'Frozen contract/reference changed; Planner must reconcile.')
                        fail(r.reason);
                }
                else {
                    if (i.reviews)
                        r.review = reconciled(r, i.reviews, false);
                    if (r.contract.owner === 'researcher') {
                        const target = await readBinding(x.root);
                        if (target.researchId !== r.contract.task || !target.taskDir.endsWith('/' + r.contract.demand))
                            fail('research binding changed before closure');
                        const { state } = await openResearch(target);
                        if (state.status === 'active')
                            await finalize(target, { status: i.decision, reason: i.review });
                    }
                }
                r.phase = 'closed';
                r.decision = i.decision;
                r.reason = i.review;
                await persist(x);
                await writeJSON(activePath(l.work), null);
                return reply('Recorded ' + i.decision);
            }
            if (!['prepare','retry'].includes(i.action) || active)
                fail('close previous task before preparation');
            const retry = i.action === 'retry';
            const retryReview = retry ? i.review : undefined;
            const refreshIndex = retry && i.refreshOperationalIndex === true;
            if (retry) {
                if (!ID.test(i.demand ?? '') || !ID.test(i.task ?? '') || !nonblank(i.review)) fail('retry requires demand, task and explicit review');
                const previous = await readJSON(await safePath(l.work, `${i.demand}/execution/${i.task}.json`)) as Run;
                if (previous.phase !== 'closed' || !['partial','blocked'].includes(previous.decision ?? '') || previous.attempt >= 3 || previous.contract.demand !== i.demand || previous.contract.task !== i.task || previous.contract.owner === 'researcher') fail('retry requires eligible closed non-research task and remaining budget');
                if (Object.keys(i).some(k => !['action','demand','task','review','refreshOperationalIndex'].includes(k))) fail('retry reuses frozen contract; do not supply replacement fields');
                i = {...previous.contract, action:'prepare'};
            }
            if (i.owner !== 'researcher') {
                const rb = await readJSON(join(l.work, 'research-active.json'));
                if (rb?.researchId)
                    fail('clear prior research binding after confirmed closure');
            }
            if (!ID.test(i.demand ?? '') || !String(i.demand).startsWith('TASK-') || !ID.test(i.task ?? '') || !ROLES[i.owner] || !nonblank(i.objective) || !nonblank(i.atomicRationale))
                fail('invalid task identity/objective/rationale');
            const cp = await safePath(l.work, `${i.demand}/tasks/${i.task}.md`), contract = await readFile(cp, 'utf8'), criteria = parseCriteria(contract);
            if (criteria.length > 5)
                fail('split contract into <=5 independently verifiable criteria');
            if (!contract.split('\n').some(line => new RegExp('^\\s*-?\\s*Owner:\\s*' + i.owner + '(?:\\s|$)').test(line)) || !contract.includes(`handoffs/${i.task}.md`))
                fail('owner or exact handoff missing in contract');
            const artifacts = unique(i.artifacts ?? []), expectedMissing = unique(i.expectedMissing ?? []), references = unique(i.references ?? []), dependencies = unique(i.dependencies ?? []), checks: Check[] = i.checks ?? [], manual: number[] = i.manual ?? [];
            if (expectedMissing.some(f => !artifacts.includes(f)) || artifacts.length + references.length > 40 || artifacts.some(f => references.includes(f) || f.startsWith('.opencode/') || f.startsWith('.git/') || f === '.git' || f === '.opencode' || (f.endsWith('/**') && references.some(ref => ref.startsWith(f.slice(0,-2))))) || references.some(f => /[*?\[\]]/.test(f)))
                fail('invalid declared artifact scope');
            if (!artifacts.length && !manual.length)
                fail('declare outputs or manual evidence');
            if (i.owner === 'researcher') {
                const target = await readBinding(l.root);
                if (target.researchId !== i.task || !target.taskDir.endsWith('/' + i.demand) || artifacts.length || checks.length)
                    fail('research requires exact Research Guard binding; no production artifacts or shell checks');
                await openResearch(target);
            }
            if (checks.some(k => !ID.test(k.id) || !nonblank(k.command) || !Number.isInteger(k.criterion) || k.criterion < 1 || k.criterion > criteria.length) || unique(checks.map(k => k.id)).length !== checks.length || unique(checks.map(k => k.command)).length !== checks.length || manual.some(k => !Number.isInteger(k) || k < 1 || k > criteria.length) || criteria.some((_, idx) => !manual.includes(idx + 1) && !checks.some(k => k.criterion === idx + 1)))
                fail('every criterion needs registered check or explicit manual review');
            if (dependencies.length && !nonblank(i.dependencyReview))
                fail('explicit dependency semantic review required');
            for (const d of dependencies) {
                if (!ID.test(d) || d === i.task)
                    fail('invalid dependency');
                const dep = await readJSON(await safePath(l.work, `${i.demand}/execution/${d}.json`, true));
                if (dep?.decision === 'accepted') {
                    if (dep.contract?.owner === 'researcher') {
                        if (!dep.acceptedResearch)
                            fail('missing accepted research fingerprint: ' + d);
                        const actual = await snapshot(l.root, Object.keys(dep.acceptedResearch));
                        if (hash(actual) !== hash(dep.acceptedResearch))
                            fail('accepted research changed: ' + d);
                        for (const [f, v] of Object.entries(dep.acceptedResearch))
                            if (v !== 'MISSING' && !references.includes(f))
                                fail('freeze accepted research artifact: ' + f);
                    }
                    continue;
                }
                fail('dependency lacks managed acceptance: ' + d);
            }
            const initial = await snapshot(l.root, unique([...artifacts, ...references]));
            if (references.some(f => initial[f] === 'MISSING'))
                fail('missing approved reference');
            const referenceHash = hash(Object.fromEntries(references.map(f => [f, initial[f]])));
            const tc: Contract = { demand: i.demand, task: i.task, owner: i.owner, artifacts, expectedMissing, references, dependencies, checks, manual, criteria, contractHash: hash(contract), referenceHash, objective: i.objective, atomicRationale: i.atomicRationale, allowExternal: i.allowExternal === true, dependencyReview: i.dependencyReview ?? '' };
            const p = await safePath(l.work, `${i.demand}/execution/${i.task}.json`, true), old = await readJSON(p) as Run | undefined;
            if (old) {
                if (old.phase !== 'closed' || !['partial','blocked'].includes(old.decision ?? '') || old.attempt >= 3 || old.contract.owner !== tc.owner) fail('previous attempt not eligible; closed partial/blocked and remaining budget required');
                if (hash(old.contract) !== hash(tc)) {
                    const operational = `.opencode/work/${tc.demand}/index.md`;
                    const sameContract = hash({...old.contract, referenceHash: tc.referenceHash}) === hash(tc);
                    const onlyIndex = tc.references.every(f => f === operational || initial[f] === old.initial[f]);
                    if (!(refreshIndex && sameContract && onlyIndex && tc.references.includes(operational))) fail('frozen contract or references changed; inspect exact differences; retry cannot change scope');
                }
            }
            if (old) {
                const archive = await safePath(l.work, `${i.demand}/execution/${i.task}.attempt-${old.attempt}.json`, true);
                if (existsSync(archive)) fail('attempt archive already exists; reconcile before retry');
                await writeJSON(archive, old);
            }
            const r: Run = { version: 1, contract: tc, attempt: (old?.attempt ?? 0) + 1, parentID: c.sessionID, phase: 'prepared', requests: 0, idle: 0, external: 0, events: [], seen: [], revisions: [hash(initial)], grace: 0, observations: [], initial: old ? {...initial, ...Object.fromEntries(artifacts.map(f => [f, old.initial[f]]))} : initial, latest: initial, prior: old ? { attempt: old.attempt, reason: retryReview ? (old.reason ?? '') + '\nRetry review: ' + clean(retryReview) : old.reason, observations: old.observations.slice(-3), failed: old.events.filter(e => e.outcome === 'failed').slice(-3).map(e => ({...e, excerpt: clip(e.excerpt ?? '', 200)})) } : undefined, updated: new Date().toISOString() };
            await persist({ ...l, r, p });
            await writeJSON(activePath(l.work), { demand: i.demand, task: i.task });
            return reply(checkpoint(r));
        });
        add('team_status', 'Read current managed task evidence and checks. No semantic acceptance implied.', schema({}), async (_i: any, c: any) => { const x = await assigned(c); if (!x)
            fail('no assigned managed task'); if (x!.r.phase === 'reported') return reply(terminal); await refresh(x); await persist(x); return reply(checkpoint(x!.r)); });
        add('team_note', 'Persist a criterion observation or refuted hypothesis linked to actual observed tool IDs. No automatic acceptance.', schema({ criterion: { type: 'integer' }, kind: { type: 'string', enum: ['observation', 'refuted', 'blocker'] }, summary: str, events: arr }, ['criterion', 'kind', 'summary', 'events']), async (i: any, c: any) => { const x = await assigned(c); if (!x || x.r.phase !== 'running')
            fail('no running assigned task'); const r = x!.r; if (!Number.isInteger(i.criterion) || i.criterion < 1 || i.criterion > r.contract.criteria.length || !nonblank(i.summary) || !['observation', 'refuted', 'blocker'].includes(i.kind) || !Array.isArray(i.events) || !i.events.length || i.events.some(id => !r.events.some(e => e.id === id && e.status !== 'running')))
            fail('team_note requires criterion, kind, summary and events: [observed completed event ID]; call team_status for IDs'); const key = hash([i.criterion, i.kind, [...i.events].sort()]); if (r.observations.length >= 20 || r.observations.some(o => hash([o.criterion, o.kind, [...o.events].sort()]) === key))
            fail('duplicate or excess observation'); const first = !r.observations.some(o => o.criterion === i.criterion); r.observations.push({ criterion: i.criterion, kind: i.kind, summary: clean(i.summary), events: i.events, at: new Date().toISOString() }); if (first && !r.contract.owner.startsWith('developer'))
            r.idle = 0; await persist(x!); return reply(checkpoint(r)); });
        add('team_report', 'Persist final specialist report. COMPLETED requires current registered checks passing; manual criteria remain for Planner review.', schema({ status: { type: 'string', enum: ['COMPLETED', 'PARTIAL', 'BLOCKED'] }, notes: str, background: str, criteria: reconciliation }, ['status', 'notes', 'background', 'criteria']), async (i: any, c: any) => { const x = await assigned(c); if (!x)
            fail('no assigned managed task'); const r = x!.r; if (r.phase === 'reported') return reply(terminal); await refresh(x); if (!['running','stopping'].includes(r.phase) || !['COMPLETED', 'PARTIAL', 'BLOCKED'].includes(i.status) || !nonblank(i.notes) || !nonblank(i.background))
            fail('invalid or already submitted report'); if (i.status === 'COMPLETED' && (currentChecks(r).some(k => k.outcome !== 'passed') || r.reason === 'Frozen contract/reference changed; Planner must reconcile.' || r.events.some(e => e.status === 'running' || e.status === 'background') || missingOutputs(r).length || i.background !== 'none'))
            fail('cannot complete; unresolved checks/changes/jobs. Report PARTIAL.'); const criteria = reconciled(r, i.criteria, i.status === 'COMPLETED'); r.report = { status: i.status, criteria, notes: clip(i.notes, 4000), background: clip(i.background, 500), revision: revision(r) }; r.phase = 'reported'; await persist(x!); return reply(terminal); });
    }
    return { context, before, after, compaction, register, researchAdmission: (e: any) => serial(() => researchAdmission(e)) };
}
