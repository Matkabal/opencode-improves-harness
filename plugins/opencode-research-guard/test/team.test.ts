import { test, expect } from 'bun:test';
import { mkdtemp, mkdir, writeFile, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { installGuard } from '../src/guard.js';
import { cycle, evaluate } from '../src/team.js';
async function fixture(fn: any) { const root = await mkdtemp(join(tmpdir(), 'team-')), dir = join(root, '.opencode/work/TASK-demo'); try {
    await mkdir(join(dir, 'tasks'), { recursive: true });
    await writeFile(join(dir, 'tasks/DEV-001.md'), '# Task\n- Owner: developer-32k\n## Acceptance\n1. known behavior\n## Exact handoff\nhandoffs/DEV-001.md\n');
    await writeFile(join(root, 'app.py'), 'x=1');
    const hooks: any = {}, tools: any = {};
    await installGuard({ location: { directory: root }, session: { get: async ({ sessionID }: any) => ({ id: sessionID, parentID: 'parent', outcome: 'succeeded' }), hook: async (n: any, cb: any) => hooks[n] = cb }, tool: { transform: async (cb: any) => cb({ add: (t: any) => tools[t.name] = t }), hook: async (n: any, cb: any) => hooks[n] = cb } });
    const args = { agent: 'developer-32k', sessionID: 'child' }, planner = { agent: 'planner', sessionID: 'parent' };
    const prepare = { action: 'prepare', demand: 'TASK-demo', task: 'DEV-001', owner: 'developer-32k', objective: 'one behavior', atomicRationale: 'one function', artifacts: ['app.py'], references: [], dependencies: [], manual: [], checks: [{ id: 'check1', criterion: 1, command: 'python3 app.py', contains: 'OK' }] };
    const reviews = [{ criterion: 1, status: 'satisfied', evidence: 'observed check1' }];
    const control = (i: any) => tools.team_control.execute(i, planner);
    const launch = async () => { const e = { ...planner, id: 'dispatch', tool: 'subagent', input: { agent: 'developer-32k', prompt: 'TASK-demo DEV-001' } }; await hooks['execute.before'](e); await hooks['execute.after']({ ...e, status: 'completed', result: { metadata: { sessionID: 'child' } } }); };
    const context = async () => { const e: any = { ...args, tools: { shell: {}, team_report: {}, team_status: {} }, system: [] }; await hooks.context(e); return e; };
    const call = async (id: string, result: any, tool = 'shell', input: any = { command: 'python3 app.py' }) => { await hooks['execute.before']({ ...args, id, tool, input }); await hooks['execute.after']({ ...args, id, tool, status: 'completed', result }); };
    const state = async () => JSON.parse(await readFile(join(dir, 'execution/DEV-001.json'), 'utf8'));
    await fn({ root, dir, hooks, tools, args, prepare, control, context, call, state, launch, reviews });
}
finally {
    await rm(root, { recursive: true, force: true });
} }
test('managed task checkpoint, current checks, semantic decision and immutable reference revision', () => fixture(async (f) => { await f.control(f.prepare); await f.launch(); expect(await readFile(join(f.dir, 'handoffs/DEV-001.md'), 'utf8')).toContain('STATUS: PARTIAL'); await f.context(); await f.call('1', { metadata: { exitCode: 0 }, content: [{ type: 'text', text: 'OK' }] }); expect((await f.state()).events[0].outcome).toBe('passed'); await writeFile(join(f.root, 'app.py'), 'x=2'); await expect(f.tools.team_report.execute({ status: 'COMPLETED', notes: 'done', background: 'none', criteria: f.reviews }, f.args)).rejects.toThrow('unresolved'); await f.call('2', { metadata: { exitCode: 0 }, content: 'OK' }); await f.tools.team_report.execute({ status: 'COMPLETED', notes: 'criterion 1 confirmed', background: 'none', criteria: f.reviews }, f.args); await f.control({ action: 'close', terminationConfirmed: true, decision: 'accepted', review: 'independent criterion review', reviews: f.reviews }); expect((await f.state()).decision).toBe('accepted'); expect(await readFile(join(f.dir, 'handoffs/DEV-001.md'), 'utf8')).toContain('STATUS: COMPLETED'); }));
test('unknown exit is not a pass; budget reserves report and prevents mutations', () => fixture(async (f) => { await f.control(f.prepare); await f.launch(); await f.context(); await f.call('1', { content: 'OK' }); expect((await f.state()).events[0].outcome).toBe('unknown'); let e: any; for (let i = 0; i < 15; i++)
    e = await f.context(); expect(Object.keys(e.tools).sort()).toEqual(['team_report', 'team_status']); await expect(f.hooks['execute.before']({ ...f.args, id: 'late', tool: 'edit', input: {} })).rejects.toThrow('closing'); await f.tools.team_report.execute({ status: 'PARTIAL', notes: 'missing exit', background: 'none', criteria: f.reviews }, f.args); await f.control({ action: 'close', terminationConfirmed: true, decision: 'partial', review: 'cannot certify' }); expect((await f.state()).decision).toBe('partial'); }));
test('repeated results and external calls are bounded; compaction uses observed ledger', () => fixture(async (f) => { await f.control(f.prepare); await f.launch(); await f.context(); for (let i = 0; i < 3; i++)
    await f.call('r' + i, { content: 'same' }, 'read', { path: 'app.py' }); for (let i = 0; i < 7; i++)
    await f.context(); const e: any = { ...f.args }; await f.hooks.compaction(e); expect(e.result.summary).toContain('Recent observed tool events'); await expect(f.hooks['execute.before']({ ...f.args, id: 'r4', tool: 'read', input: { path: 'app.py' } })).rejects.toThrow('Repeated'); expect((await f.state()).phase).toBe('stopping'); }));
test('prepare requires coverage; refuses duplicate active task and traversal', () => fixture(async (f) => { await expect(f.control({ ...f.prepare, checks: [] })).rejects.toThrow('every criterion'); await expect(f.control({ ...f.prepare, artifacts: ['../outside'] })).rejects.toThrow('relative path'); await f.control(f.prepare); await expect(f.control(f.prepare)).rejects.toThrow('close previous'); }));
test('direct dispatch requires prepared contract and denies model override', () => fixture(async (f) => { const e = { agent: 'planner', sessionID: 'parent', id: 'd', tool: 'subagent', input: { agent: 'developer-32k', prompt: 'TASK-demo DEV-001' } }; await expect(f.hooks['execute.before'](e)).rejects.toThrow('prepare'); await f.control(f.prepare); await expect(f.hooks['execute.before']({ ...e, input: { ...e.input, model: 'override' } })).rejects.toThrow('match prepared'); await f.launch(); await expect(f.hooks['execute.before'](e)).rejects.toThrow('match prepared'); }));
test('evaluation distinguishes failure and unverified, periodic actions detected', () => { const c = { id: 'x', criterion: 1, command: 'x', contains: 'PASS' }; expect(evaluate(c, { content: 'PASS' }, 'completed')).toBe('unknown'); expect(evaluate(c, { output: { exitCode: 0, output: 'PASS' } }, 'completed')).toBe('passed'); expect(evaluate(c, { output: { exitCode: null, shellID: 'sh_1' }, metadata: { status: 'running' }, content: 'PASS' }, 'completed')).toBe('unknown'); expect(evaluate(c, { metadata: { exitCode: 1 }, content: 'PASS' }, 'completed')).toBe('failed'); expect(evaluate(c, { metadata: { exitCode: 0 }, content: 'wrong' }, 'completed')).toBe('failed'); expect(cycle(Array.from({ length: 6 }, (_, i) => ({ id: String(i), tool: i % 2 ? 'a' : 'b', key: String(i % 2), revision: 'same', status: 'completed', resultHash: 'same' })))).toBe(2); });
test('managed researcher can prepare and claim child before native dispatch response', () => fixture(async (f) => {
    await writeFile(join(f.dir,'tasks/RES-001.md'),'# Task\n- Owner: researcher\n## Acceptance\n1. one sourced rule\n## Exact handoff\nhandoffs/RES-001.md\n');
    await writeFile(join(f.root,'.opencode/work/research-active.json'),JSON.stringify({demand:'TASK-demo',researchId:'RES-001'}));
    await f.control({...f.prepare,task:'RES-001',owner:'researcher',artifacts:[],manual:[1],checks:[]});
    const e={agent:'planner',sessionID:'parent',id:'res-dispatch',tool:'subagent',input:{agent:'researcher',prompt:'TASK-demo RES-001'}};
    await f.hooks['execute.before'](e);
    const child={agent:'researcher',sessionID:'child',tools:{research_status:{},research_read:{}},system:[]};
    await f.hooks.context(child);
    await f.hooks['execute.after']({...e,status:'completed',result:{metadata:{sessionID:'child'}}});
    const r=JSON.parse(await readFile(join(f.dir,'execution/RES-001.json'),'utf8'));
    expect(r.sessionID).toBe('child'); expect(r.phase).toBe('running');
    await f.control({action:'close',terminationConfirmed:true,decision:'partial',review:'research incomplete'});
}));
