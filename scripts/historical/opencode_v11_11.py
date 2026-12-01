#!/usr/bin/env python3
"""Read-only V11.11 discovery; no plugin installation or model requests."""
import argparse, datetime, hashlib, json, os, pathlib, re, stat, subprocess, tempfile, zipfile
os.umask(0o077)
LIMIT=512_000
EXT={'.ts','.mts','.js','.mjs','.cjs','.md','.json'}
SKIP={'node_modules','.git','dist','coverage','cache','logs','__pycache__'}
MARKERS=re.compile(rb'team_control|team_status|team_note|team_report|team-control',re.I)

def files(root):
    if not root.is_dir() or root.is_symlink(): return
    for directory, dirs, names in os.walk(root,followlinks=False):
        d=pathlib.Path(directory)
        dirs[:]=sorted(x for x in dirs if x not in SKIP and not x.startswith('.') and not (d/x).is_symlink())
        for name in sorted(names):
            p=d/name
            if p.suffix not in EXT or p.is_symlink(): continue
            try:
                s=p.stat()
                if stat.S_ISREG(s.st_mode) and s.st_size<=LIMIT: yield p
            except OSError: continue

def shape(v, depth=0):
    if depth>=8: return 'depth_limit'
    if isinstance(v,dict): return {str(k) if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,60}',str(k)) and not re.match(r'^(TASK|ses|DEV|RES|TEST|REV|RUN|DOC|EXP|DBG|DB)[_-]',str(k),re.I) else '<dynamic_key>':shape(x,depth+1) for k,x in list(v.items())[:80]}
    if isinstance(v,list):
        variants=[]
        for x in v[:30]:
            s=shape(x,depth+1)
            if s not in variants: variants.append(s)
        return {'array_item_shapes':variants}
    return type(v).__name__

def collect(project):
    base=pathlib.Path(os.environ.get('XDG_CONFIG_HOME',pathlib.Path.home()/'.config'))/'opencode'
    project=pathlib.Path(project).resolve(strict=True)
    sources={}; roots=[('global',base/'plugins'),('project',project/'.opencode/plugins')]
    for label,root in roots:
        candidates=list(files(root))
        selected=set()
        for p in candidates:
            rel=p.relative_to(root)
            # A directory plugin is the unit of collection; standalone files are individual.
            try: hit=MARKERS.search(p.read_bytes())
            except OSError: continue
            if hit or 'team-control' in str(rel).lower(): selected.add(rel.parts[0])
        for p in candidates:
            rel=p.relative_to(root)
            if rel.parts[0] not in selected: continue
            if p.name.lower() in ('auth.json','credentials.json','secrets.json','settings.json','config.json') or re.search(r'(^|[-_.])(secret|credential|token|password|private)([-_.]|$)',p.name,re.I): continue
            sources[f'source/{label}/{rel}']=p.read_bytes()
    schemas=[]; work=project/'.opencode/work'
    if work.is_dir() and not work.is_symlink():
        for directory,dirs,names in os.walk(work,followlinks=False):
            d=pathlib.Path(directory); dirs[:]=[x for x in dirs if x not in SKIP and x not in ('sources','handoffs','research','artifacts') and not (d/x).is_symlink()]
            for n in names:
                p=d/n
                if p.suffix!='.json' or p.is_symlink() or not re.search(r'ledger|execution|team|active|binding|state',n,re.I): continue
                try:
                    if p.stat().st_size>LIMIT:continue
                    schemas.append({'filename':n,'shape':shape(json.loads(p.read_text()))})
                except (OSError,ValueError):continue
                if len(schemas)>=30:break
            if len(schemas)>=30:break
    try: version=subprocess.run(['opencode','--version'],capture_output=True,text=True,timeout=15).stdout.strip()
    except (OSError,subprocess.TimeoutExpired):version='unavailable'
    manifest={'version':version,'source_count':len(sources),'files':[{'path':n,'sha256':hashlib.sha256(b).hexdigest(),'size':len(b)} for n,b in sorted(sources.items())],'ledger_shapes':schemas}
    out=pathlib.Path.home()/('opencode-v1111-team-audit-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    out.mkdir(mode=0o700)
    for name,data in sources.items():
        p=out/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    (out/'REVIEW.txt').write_text('Review all files before sharing. Source is not automatically redacted; remove embedded credentials/private information. Ledger values were not copied, but field names and filenames can still be private. No OpenCode files changed.\n')
    print('OpenCode:',version,'| candidate source files:',len(sources),'| ledger shapes:',len(schemas))
    print('Review directory:',out)
    print('After review, archive with:')
    import shlex
    print('tar -czf '+shlex.quote(str(out)+'.tar.gz')+' -C '+shlex.quote(str(out.parent))+' '+shlex.quote(out.name))
    if not sources: print('WARNING: Team Control source not found in standard plugin directories; provide its actual source location.')
    if not schemas: print('NOTE: No matching ledger JSON schema found in current project; source inspection may establish format.')

def test():
    assert shape({'sessionID':'ses-secret','items':[{'status':'private'}]})=={'sessionID':'str','items':{'array_item_shapes':[{'status':'str'}]}}
    assert '<dynamic_key>' in shape({'ses-123':'abc'})
    with tempfile.TemporaryDirectory() as d:
        p=pathlib.Path(d);(p/'index.ts').write_text('team_control');(p/'node_modules').mkdir();(p/'node_modules/a.ts').write_text('team_control');(p/'link.ts').symlink_to(p/'index.ts')
        assert [x.name for x in files(p)]==['index.ts']
    print('PASS: schema-only extraction, dynamic key masking, excluded directories, symlink rejection')

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('action',choices=['collect','test']);a.add_argument('--project',default=os.getcwd());args=a.parse_args()
    if args.action=='test':test()
    else:collect(args.project)
