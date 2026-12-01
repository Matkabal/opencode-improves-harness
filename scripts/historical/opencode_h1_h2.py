#!/usr/bin/env python3
"""H1/H2 offline diagnostics. No plugin changes, subprocesses, network or model calls."""
import argparse, collections, datetime as dt, json, os, pathlib, re, stat, tempfile
ROOT=pathlib.Path(os.environ.get('XDG_STATE_HOME',pathlib.Path.home()/'.local/state'))/'opencode-v11'
LIMIT=32*1024*1024
MAX_LINE=65536
SPECS={'tool':('tool-*.jsonl','tool_guard_loaded context_v113 alias_candidate argument_shape_warning before_v113 after_v113 repeat_warning checkpoint_error compaction recovery recovery_error'), 'progress':('progress-*.jsonl','context_v114 warning_delivered_v114 warning_observed_v112 read_cycle_v114 failed_command_repeat_v114 progress_guard_loaded_v114'), 'context':('context-*.jsonl','compaction_v115 checkpoint_error_v115 recovery_fallback_v115 recovery_bound_v115 context_guard_loaded_v115'), 'completion':('completion-v116.jsonl','completion_observation completion_guard_loaded_v116'), 'toolkit':('toolkit-v1110.jsonl','native_shell_observed completed failed')}
ROLES=set('system planner planner-local developer-32k developer-64k reviewer debugger researcher tester test-engineer runtime-engineer explorer documenter database'.split())
TOOLS=set('read grep glob shell bash write edit patch eng_project_info eng_validate_json eng_read_log eng_build_plan eng_validation_plan eng_last_execution'.split())

def safe_open(p):
    p=pathlib.Path(os.path.abspath(p))
    if any(x.is_symlink() for x in (p,*p.parents)): raise ValueError('symlink rejected')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_size>LIMIT: raise ValueError('not a regular bounded file')
        return os.fdopen(fd,'rb'),s.st_size
    except BaseException: os.close(fd);raise

def lines(p):
    f,remaining=safe_open(p)
    with f:
        n=0
        while remaining:
            b=f.readline(min(remaining,MAX_LINE+1));remaining-=len(b)
            if not b:break
            n+=1
            if len(b)>MAX_LINE:
                while b and not b.endswith(b'\n') and remaining:
                    b=f.readline(min(remaining,MAX_LINE+1));remaining-=len(b)
                yield n,None
            else: yield n,b.decode('utf-8',errors='replace')

def stamp(x):
    if not isinstance(x,str): raise ValueError('timestamp missing')
    d=dt.datetime.fromisoformat(x.replace('Z','+00:00'))
    if d.tzinfo is None:raise ValueError('timestamp needs offset')
    return d

def report(root,since=None):
    result={'mode':'offline','since':since.isoformat() if since else None,'sources':{},'limits':{'bytes_per_file':LIMIT,'files_per_source':90},'unavailable':['token_usage','cache_hits','task_acceptance','end_to_end_latency','cross_plugin_session_correlation']}
    if any(x.is_symlink() for x in (root,*root.parents)):raise ValueError('symlink state path')
    for name,(pattern,allowed) in SPECS.items():
        counts=collections.Counter();roles=collections.Counter();tools=collections.Counter();status=collections.Counter();durations=[];sessions=set();bad=unknown=skipped=used=0
        paths=sorted(root.glob(pattern)); omitted=max(0,len(paths)-90)
        for p in paths[-90:]:
            try:
                for _,line in lines(p):
                    try:
                        e=json.loads(line); t=stamp(e['at']);event=e['event']
                        if since and t<since:continue
                        if not isinstance(event,str) or event not in allowed.split():unknown+=1;continue
                        counts[event]+=1
                        if isinstance(e.get('agent'),str):roles[e['agent'] if e['agent'] in ROLES else 'other']+=1
                        if isinstance(e.get('tool'),str):tools[e['tool'] if e['tool'] in TOOLS else 'other']+=1
                        if isinstance(e.get('session'),str) and re.fullmatch('[a-f0-9]{64}',e['session']):sessions.add(e['session'])
                        d=e.get('durationMs')
                        if event=='after_v113' and type(d) in (int,float) and 0<=d<=86400000:durations.append(d)
                    except (ValueError,TypeError,KeyError,AttributeError):bad+=1
                used+=1
            except (OSError,ValueError):skipped+=1
        result['sources'][name]={'files_read':used,'files_skipped':skipped,'older_files_omitted':omitted,'invalid_records':bad,'unknown_events':unknown,'events':dict(counts),'agent_events':dict(roles),'tool_events':dict(tools),'distinct_session_keys_within_source':len(sessions) if sessions else None,'observed_tool_duration_ms':{'samples':len(durations),'mean':round(sum(durations)/len(durations),2)} if durations else None}
    return result

PATTERNS=[('maven_test_summary',r'Tests run:\s*(\d+),\s*Failures:\s*(\d+),\s*Errors:\s*(\d+),\s*Skipped:\s*(\d+)'),('maven_error',r'^\s*\[ERROR\]'),('gradle_failed_task',r'^> Task .* FAILED\s*$'),('gradle_failure',r'^FAILURE: Build failed'),('pytest_failure',r'^FAILED\s'),('pytest_summary',r'^=+.*\b(?:\d+ (?:failed|passed|skipped|errors?))\b.*=+\s*$'),('compiler_error',r'\b(?:error:|error TS\d+:)'),('exception',r'^\s*(?:Caused by:|Exception in thread)|^\s*[\w.$]+(?:Exception|Error):'),('build_failure',r'\bBUILD (?:FAILED|FAILURE)\b'),('build_success_claim',r'\bBUILD SUCCESS(?:FUL)?\b')]
PATTERNS=[(k,re.compile(v)) for k,v in PATTERNS]

def analyze(p):
    counts=collections.Counter(); refs=collections.defaultdict(list); summaries=[]; skipped=0; total=0
    for n,line in lines(p):
        total=n
        if line is None:skipped+=1;continue
        line=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',line)
        for k,rx in PATTERNS:
            m=rx.search(line)
            if not m:continue
            counts[k]+=1
            if len(refs[k])<30:refs[k].append(n)
            if k=='maven_test_summary' and len(summaries)<30:
                nums=list(map(int,m.groups()));summaries.append(dict(zip(('total','failures','errors','skipped'),nums),line=n))
    return {'lines':total,'oversize_lines':skipped,'counts':dict(counts),'line_references_first_30':dict(refs),'reported_maven_summaries_first_30':summaries,'exit_code':None,'acceptance_verified':False,'note':'Text markers only; counts may overlap or repeat. No raw log text emitted.'}

def test():
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d); f=p/'tool-2026-11-28.jsonl'; event={'at':'2026-11-28T00:00:00Z','event':'after_v113','session':'a'*64,'agent':'developer-32k','tool':'read','durationMs':5,'secret':'NEVER_PRINT'}
        f.write_text(json.dumps(event)+'\ninvalid\n'+json.dumps({**event,'event':'NEVER_PRINT'})+'\n')
        a=report(p);assert a['sources']['tool']['events']=={'after_v113':1};assert a['sources']['tool']['invalid_records']==1;assert a['sources']['tool']['unknown_events']==1;assert 'NEVER_PRINT' not in json.dumps(a)
        assert not report(p,stamp('2026-11-29T00:00:00Z'))['sources']['tool']['events']
        (p/'progress-2026-11-28.jsonl').symlink_to(f);assert report(p)['sources']['progress']['files_skipped']==1
        l=p/'build.log';l.write_text('[ERROR] SECRET\nTests run: 10, Failures: 1, Errors: 0, Skipped: 2\nBUILD FAILURE\n'+('x'*(MAX_LINE+1))+'\nFAILED test_a\n')
        b=analyze(l);assert b['reported_maven_summaries_first_30'][0]['failures']==1;assert b['oversize_lines']==1;assert b['line_references_first_30']['pytest_failure']==[5];assert 'SECRET' not in json.dumps(b);assert not b['acceptance_verified']
    print('PASS: source-specific aggregation, timestamp filtering, unknown/malformed records, symlink rejection, log markers, bounded lines, no raw content, no inferred acceptance')

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True);sub.add_parser('test');r=sub.add_parser('report');r.add_argument('--since');l=sub.add_parser('log');l.add_argument('file',type=pathlib.Path);a=p.parse_args()
    if a.cmd=='test':test()
    else:print(json.dumps(report(ROOT,stamp(a.since) if a.since else None) if a.cmd=='report' else analyze(a.file),indent=2,ensure_ascii=False))
if __name__=='__main__':
    try:main()
    except (OSError,ValueError) as e:raise SystemExit('ERROR: '+str(e))
