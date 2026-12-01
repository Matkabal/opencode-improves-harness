import { test, expect } from 'bun:test';
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { rational, validateData, evidenceRecord, requireEvidence } from '../src/evidence.js';
import { beginQuery, completeQuery, append, openResearch } from '../src/core.js';
test('exact fractions: correct ties and quarter boundaries, reject inconsistent expected value', () => { expect(rational({ op: 'half_down', args: ['1/2'] })).toEqual([0n, 1n]); expect(rational({ op: 'half_down', args: ['7/2'] })).toEqual([3n, 1n]); expect(rational({ op: 'half_down', args: ['451/100'] })).toEqual([5n, 1n]); expect(rational({ op: 'floor', args: ['7/4'] })).toEqual([1n, 1n]); expect(() => validateData('cases', [{ label: 'tie', expression: { op: 'half_down', args: ['1/2'] }, expected: '1' }])).toThrow('disagrees'); expect(() => validateData('dataset', { rows: ['a'], columns: ['b', 'c'], values: [[1]] })).toThrow('nonrectangular'); });
test('required structured evidence and conflicts block research finalization gate', async () => { const root = await mkdtemp(join(tmpdir(), 'evidence-')); try {
    const t = { taskDir: root, researchId: 'RES-001', criteria: ['dataset'] };
    await mkdir(join(root, 'tasks'));
    await writeFile(join(root, 'tasks/RES-001.md'), '# Task\n## Acceptance\n1. dataset\n## Required evidence\n- dataset: chart\n');
    await beginQuery(t, 'webfetch', {}, '1');
    await completeQuery(t, '1', 'source');
    await append(t, { finding: 'dataset', evidence: 'source', scope: 'scope', criteria: ['C-00001'] });
    await expect(requireEvidence(t)).rejects.toThrow('missing');
    await evidenceRecord(t, { action: 'record', id: 'chart', kind: 'dataset', sources: ['Q-001'], provenance: 'DIRECT', evidence: 'section', data: { rows: ['a'], columns: ['b'], values: [[1]] } });
    await requireEvidence(t);
    const c: any = await evidenceRecord(t, { action: 'conflict', reason: 'conflicting entry' });
    expect((await openResearch(t)).state.contradictions.length).toBe(1);
    await expect(requireEvidence(t)).rejects.toThrow('conflicts');
    await evidenceRecord(t, { action: 'resolve', id: c.id, reason: 'verified source', sources: ['Q-001'] });
    await requireEvidence(t);
}
finally {
    await rm(root, { recursive: true, force: true });
} });
