import { readFile, realpath } from 'node:fs/promises';
import { join } from 'node:path';
import { atomicWrite, save, now } from './state.js';
import { openResearch, type ResearchTarget } from './core.js';
import { hash } from './progress.js';
import { renderSource } from './source.js';
const ID = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;
const fail = (m: string): never => { throw new Error('Research evidence: ' + m); };
const nonblank = (s: any) => typeof s === 'string' && s.trim().length > 0;
const read = async (p: string) => { try {
    return JSON.parse(await readFile(p, 'utf8'));
}
catch (e: any) {
    if (e.code === 'ENOENT')
        return undefined;
    throw e;
} };
const write = (p: string, v: any) => atomicWrite(p, JSON.stringify(v, null, 2) + '\n');
type Rational = [
    bigint,
    bigint
];
function norm(n: bigint, d: bigint): Rational { if (d === 0n)
    fail('zero denominator'); if (d < 0n) {
    n = -n;
    d = -d;
} let a = n < 0n ? -n : n, b = d; while (b) {
    const r = a % b;
    a = b;
    b = r;
} const g = a || 1n; if (n.toString().length > 100 || d.toString().length > 100)
    fail('arithmetic size limit'); return [n / g, d / g]; }
function floor([n, d]: Rational) { const q = n / d; return n < 0n && n % d !== 0n ? q - 1n : q; }
export function rational(expr: any, depth = 0): Rational { if (depth > 20)
    fail('expression depth limit'); if (typeof expr === 'string' && /^-?\d{1,30}(?:\/\d{1,30})?$/.test(expr)) {
    const [n, d = '1'] = expr.split('/');
    return norm(BigInt(n), BigInt(d));
} if (!expr || !Array.isArray(expr.args) || expr.args.length < 1 || expr.args.length > 2)
    fail('expected rational string or operation tree'); const a = rational(expr.args[0], depth + 1); if (expr.op === 'floor' && expr.args.length === 1)
    return [floor(a), 1n]; if (expr.op === 'half_down' && expr.args.length === 1) {
    const q = floor(a), r = a[0] - q * a[1];
    return [q + (2n * r > a[1] ? 1n : 0n), 1n];
} if (expr.args.length !== 2)
    fail('binary operation needs two operands'); const b = rational(expr.args[1], depth + 1); switch (expr.op) {
    case 'add': return norm(a[0] * b[1] + b[0] * a[1], a[1] * b[1]);
    case 'sub': return norm(a[0] * b[1] - b[0] * a[1], a[1] * b[1]);
    case 'mul': return norm(a[0] * b[0], a[1] * b[1]);
    case 'div': return norm(a[0] * b[1], a[1] * b[0]);
    default: return fail('unsupported operation');
} }
export function validateData(kind: string, data: any) { if (kind === 'cases') {
    if (!Array.isArray(data) || !data.length || data.length > 100)
        fail('provide 1..100 reference cases');
    for (const c of data) {
        if (!nonblank(c.label) || typeof c.expected !== 'string')
            fail('case label and exact rational expected required');
        const a = rational(c.expression), b = rational(c.expected);
        if (a[0] !== b[0] || a[1] !== b[1])
            fail(`case ${c.label} disagrees: computed ${a.join('/')}, expected ${b.join('/')}`);
    }
    return;
} if (kind === 'dataset') {
    if (!data || !Array.isArray(data.rows) || !Array.isArray(data.columns) || !Array.isArray(data.values) || !data.rows.length || !data.columns.length || data.rows.length * data.columns.length > 10000)
        fail('dataset requires rows, columns, rectangular values <=10000 cells');
    for (const labels of [data.rows, data.columns])
        if (labels.some(x => !nonblank(x)) || new Set(labels).size !== labels.length)
            fail('unique nonblank labels required');
    if (data.values.length !== data.rows.length || data.values.some(r => !Array.isArray(r) || r.length !== data.columns.length || r.some(v => v !== null && !['string', 'number', 'boolean'].includes(typeof v))))
        fail('nonrectangular or non-scalar dataset');
    return;
} fail('unsupported evidence kind'); }
async function evidencePath(t: ResearchTarget) { const contract = join(t.taskDir, 'tasks', t.researchId + '.md'); if (await realpath(contract) !== contract)
    fail('invalid contract path'); return contract; }
async function required(t: ResearchTarget) { const text = await readFile(await evidencePath(t), 'utf8'); const section = text.match(/^## Required evidence\s*\n([\s\S]*?)(?=^#{1,6} |(?![\s\S]))/m); if (!section)
    return []; return section[1].split('\n').filter(x => x.trim()).map(x => { const m = x.match(/^\s*-\s*(dataset|cases):\s*([A-Za-z0-9][A-Za-z0-9_-]{0,63})\s*$/); if (!m)
    fail('Required evidence entries must be - dataset: ID or - cases: ID'); return { kind: m![1], id: m![2] }; }); }
async function sourcesHash(t: ResearchTarget, ids: string[]) { const { state, p } = await openResearch(t); const out: Record<string, string> = {}; for (const id of ids) {
    const q = state.queries.find(q => q.id === id && q.status === 'recorded' && q.resultFile);
    if (!q)
        fail('missing recorded source ' + id);
    const expected = join(p.sourceDir, id + '.txt');
    if (join(t.taskDir, q!.resultFile!) !== expected || await realpath(expected) !== expected)
        fail('invalid stored source path');
    out[id] = hash((await readFile(expected)).toString('base64'));
} return out; }
const path = (t: ResearchTarget) => join(t.taskDir, 'research', t.researchId + '.evidence.json');
export async function evidenceStatus(t: ResearchTarget) { const s = await read(path(t)) ?? { items: {}, conflicts: [], history: [] }; return { required: await required(t), items: Object.values(s.items).map((x: any) => ({ id: x.id, kind: x.kind, sources: x.sources, hash: x.hash, provenance: x.provenance })), conflicts: s.conflicts }; }
export async function evidenceRecord(t: ResearchTarget, input: any) {
    const { state, p } = await openResearch(t);
    const s = await read(path(t)) ?? { items: {}, conflicts: [], history: [] };
    if (input.action === 'status')
        return evidenceStatus(t);
    if (input.action === 'read') {
        if (!ID.test(input.id ?? '') || !Object.hasOwn(s.items, input.id))
            fail('unknown evidence ID');
        return renderSource(JSON.stringify(s.items[input.id], null, 2), input.id, { page: input.page ?? 1, view: 'original' });
    }
    if (state.pendingQueryId)
        fail('resolve pending retrieval first');
    if (input.action === 'conflict') {
        if (!nonblank(input.reason))
            fail('conflict reason required');
        const id = 'X-' + (s.conflicts.length + 1);
        s.conflicts.push({ id, reason: input.reason, resolved: false });
        state.contradictions.push(id + ': ' + input.reason);
        state.status = 'active';
        delete state.finalization;
        await write(path(t), s);
        await save(p.json, p.markdown, state);
        return { id };
    }
    if (input.action === 'resolve') {
        const c = s.conflicts.find(x => x.id === input.id && !x.resolved);
        if (!c || !nonblank(input.reason) || !Array.isArray(input.sources) || !input.sources.length || input.sources.some(id => !state.queries.some(q => q.id === id && q.status === 'recorded' && q.resultFile)))
            fail('resolution requires open conflict, reason and recorded sources');
        c.resolved = true;
        c.resolution = input.reason;
        c.sources = input.sources;
        state.contradictions = state.contradictions.filter(x => !x.startsWith(c.id + ':'));
        await write(path(t), s);
        await save(p.json, p.markdown, state);
        return { resolved: c.id };
    }
    if (input.action !== 'record' || !ID.test(input.id ?? '') || ['__proto__', 'constructor', 'prototype'].includes(input.id) || !['DIRECT', 'DERIVED', 'CORROBORATED', 'INFERRED', 'UNVERIFIED'].includes(input.provenance) || !nonblank(input.evidence) || !Array.isArray(input.sources) || !input.sources.length || input.sources.some(id => !state.queries.some(q => q.id === id && q.status === 'recorded' && q.resultFile)))
        fail('record requires id, provenance, evidence and recorded source IDs');
    if (input.provenance === 'CORROBORATED' && new Set(input.sources).size < 2)
        fail('corroboration needs multiple sources');
    if (JSON.stringify(input.data).length > 250000)
        fail('data too large');
    validateData(input.kind, input.data);
    const item = { id: input.id, kind: input.kind, data: input.data, sources: input.sources, provenance: input.provenance, evidence: input.evidence, sourceHashes: await sourcesHash(t, input.sources), hash: hash(input.data) };
    const old = s.items[input.id];
    if (old) {
        if (old.hash === item.hash)
            fail('duplicate dataset/cases');
        if (!nonblank(input.reason))
            fail('correction needs reason');
        s.history.push({ ...old, reason: input.reason, at: now() });
    }
    s.items[input.id] = item;
    await write(path(t), s);
    return { id: item.id, hash: item.hash, kind: item.kind, first: !old };
}
export async function requireEvidence(t: ResearchTarget) { const s = await read(path(t)) ?? { items: {}, conflicts: [] }; if (s.conflicts.some(c => !c.resolved))
    fail('unresolved structured conflicts'); for (const r of await required(t)) {
    const e = s.items[r.id];
    if (!e || e.kind !== r.kind || !['DIRECT', 'DERIVED', 'CORROBORATED'].includes(e.provenance) || hash(e.data) !== e.hash)
        fail('missing or unverified required evidence ' + r.id);
    validateData(e.kind, e.data);
    if (hash(await sourcesHash(t, e.sources)) !== hash(e.sourceHashes))
        fail('stored source changed for ' + r.id);
} }
