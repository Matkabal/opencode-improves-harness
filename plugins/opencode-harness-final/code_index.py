#!/usr/bin/env python3
"""Offline code index, H3–H5. Python 3.10+, Git, stdlib only."""
import argparse, ast, hashlib, json, os, re, sqlite3, stat, subprocess, tempfile
from pathlib import Path

VERSION='1'
MAX_FILE=512*1024
MAX_FILES=20000
MAX_TOTAL=128*1024*1024
LANG={'.py':'python','.java':'java','.scala':'scala','.ts':'typescript','.tsx':'typescript','.js':'javascript','.jsx':'javascript'}
SKIP={'.git','.opencode','.env','.venv','venv','node_modules','target','build','dist','vendor','__pycache__','.idea','.gradle','secrets','credentials'}
SECRET=re.compile(r'(^|[._-])(secret[s]?|credential[s]?|password[s]?|token[s]?|private[_-]?key[s]?)([._-]|$)',re.I)
IDENT=re.compile(r'^[A-Za-z_$][\w$]*$')
TOK=re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"""[\s\S]*?"""|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|[A-Za-z_$][\w$]*|[^\s]')
DECL={'class','interface','enum','record','trait','object','function','def','type'}

def emit(x): print(json.dumps(x,ensure_ascii=False,indent=2))
def sha(b): return hashlib.sha256(b).hexdigest()
def git(root,*args):
    return subprocess.run(['git','-C',str(root),*args],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30).stdout

def root_for(p):
    p=Path(p).expanduser().resolve(strict=True)
    try: return Path(os.fsdecode(git(p,'rev-parse','--show-toplevel').rstrip(b'\n'))).resolve(strict=True)
    except subprocess.CalledProcessError as e: raise ValueError('Not a Git repository. Enter the project or use --project PATH.') from e

def eligible(name):
    p=Path(name)
    return not p.is_absolute() and '..' not in p.parts and p.suffix.lower() in LANG and not any(x.lower() in SKIP or x.startswith('.') or SECRET.search(x) for x in p.parts)

def read_source(root,name):
    p=root/name
    if any((root.joinpath(*p.relative_to(root).parts[:i])).is_symlink() for i in range(1,len(p.relative_to(root).parts)+1)): raise ValueError('symlink')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_size>MAX_FILE: raise ValueError('nonregular or oversized')
        b=f.read(MAX_FILE+1); z=os.fstat(f.fileno())
        if len(b)>MAX_FILE or (a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(z.st_size,z.st_mtime_ns,z.st_ctime_ns): raise ValueError('changed during read')
        return b

def parse(src,lang):
    symbols=[]; refs=[]; imports=[]
    if lang=='python':
        try: tree=ast.parse(src)
        except (SyntaxError,ValueError,RecursionError): return [],[],[],'parse_error'
        for n in ast.walk(tree):
            if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)):
                symbols.append((n.name,'class' if isinstance(n,ast.ClassDef) else 'function',n.lineno))
            if isinstance(n,ast.Name): refs.append((n.id,n.lineno))
            if isinstance(n,ast.Attribute): refs.append((n.attr,n.lineno))
            if isinstance(n,ast.Import): imports.extend((a.name,n.lineno) for a in n.names)
            if isinstance(n,ast.ImportFrom): imports.extend(('.'*n.level+(n.module or '')+':'+a.name,n.lineno) for a in n.names)
        return symbols,refs,imports,'python_ast'
    # Lightweight token scan, not an AST or semantic resolver. No claims about overloads or call graphs.
    ts=[]; line=1; prev=0
    for m in TOK.finditer(src):
        line+=src.count('\n',prev,m.start()); t=m.group(); prev=m.end()
        if not t.startswith(('//','/*','"',"'",'`')): ts.append((t,line))
        line+=t.count('\n')
    for i,(t,l) in enumerate(ts):
        if IDENT.fullmatch(t): refs.append((t,l))
        if t in DECL and i+1<len(ts) and IDENT.fullmatch(ts[i+1][0]): symbols.append((ts[i+1][0],t,ts[i+1][1]))
        if t=='import':
            # retain only tokens on import line; quoted JS module strings intentionally omitted
            parts=[]
            for v,ln in ts[i+1:i+40]:
                if ln!=l or v==';': break
                parts.append(v)
            if parts: imports.append((' '.join(parts),l))
        if lang=='java' and i+1<len(ts) and ts[i+1][0]=='(' and IDENT.fullmatch(t) and t not in {'if','for','while','switch','catch','return','new','super','this','throw','assert','synchronized'}:
            # Candidate method-like names; invocations may also match. Never mark as declarations.
            refs.append((t,l))
    return symbols,refs,imports,'lexical_candidates'

def connect(root,state=None):
    base=Path(state) if state else Path(os.environ.get('XDG_CACHE_HOME',Path.home()/'.cache'))/'opencode-harness'/'code-index'
    base.mkdir(parents=True,exist_ok=True,mode=0o700)
    if base.is_symlink(): raise ValueError('cache directory symlink')
    path=base/(sha(os.fsencode(str(root)))+'.sqlite3')
    if path.is_symlink(): raise ValueError('cache symlink')
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600); os.close(fd)
    db=sqlite3.connect(path,timeout=10)
    db.executescript('''PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT);
    CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY,hash TEXT,lang TEXT,parser TEXT);
    CREATE TABLE IF NOT EXISTS symbols(path TEXT REFERENCES files(path) ON DELETE CASCADE,name TEXT,kind TEXT,line INTEGER, UNIQUE(path,name,kind,line));
    CREATE TABLE IF NOT EXISTS refs(path TEXT REFERENCES files(path) ON DELETE CASCADE,name TEXT,line INTEGER, UNIQUE(path,name,line));
    CREATE TABLE IF NOT EXISTS imports(path TEXT REFERENCES files(path) ON DELETE CASCADE,name TEXT,line INTEGER, UNIQUE(path,name,line));
    CREATE INDEX IF NOT EXISTS sym_name ON symbols(name); CREATE INDEX IF NOT EXISTS ref_name ON refs(name);''')
    old=db.execute("SELECT v FROM meta WHERE k='version'").fetchone()
    if old and old[0]!=VERSION: raise ValueError('index schema mismatch')
    with db: db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)',('version',VERSION))
    return db

def scan(root,db):
    raw=git(root,'ls-files','-z','--cached','--others','--exclude-standard')
    names=sorted(set(os.fsdecode(x) for x in raw.split(b'\0') if x))
    # Honor ignore rules even for tracked files (git normally does not).
    candidates=[n for n in names if eligible(n)]
    if candidates:
        proc=subprocess.run(['git','-C',str(root),'check-ignore','--no-index','--stdin','-z'],input=b'\0'.join(os.fsencode(x) for x in candidates)+b'\0',stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
        if proc.returncode not in (0,1): raise ValueError('git ignore check failed')
        ignored=set(os.fsdecode(x) for x in proc.stdout.split(b'\0') if x)
        candidates=[n for n in candidates if n not in ignored]
    if len(candidates)>MAX_FILES: raise ValueError('file count exceeds limit; index unchanged')
    old=dict(db.execute('SELECT path,hash FROM files')); seen=set(); updated=hits=skipped=total=0; parsers={}
    with db:
        for name in candidates:
            try: b=read_source(root,name); src=b.decode('utf-8')
            except (OSError,ValueError,UnicodeError): skipped+=1; continue
            total+=len(b)
            if total>MAX_TOTAL: raise ValueError('source byte budget exceeded; transaction rolled back')
            seen.add(name); digest=sha(b); lang=LANG[Path(name).suffix.lower()]
            if old.get(name)==digest: hits+=1; continue
            sy,rf,im,parser=parse(src,lang); parsers[parser]=parsers.get(parser,0)+1
            db.execute('DELETE FROM files WHERE path=?',(name,)); db.execute('INSERT INTO files VALUES (?,?,?,?)',(name,digest,lang,parser))
            db.executemany('INSERT OR IGNORE INTO symbols VALUES (?,?,?,?)',((name,*x) for x in sy))
            db.executemany('INSERT OR IGNORE INTO refs VALUES (?,?,?)',((name,*x) for x in rf))
            db.executemany('INSERT OR IGNORE INTO imports VALUES (?,?,?)',((name,*x) for x in im)); updated+=1
        removed=set(old)-seen
        db.executemany('DELETE FROM files WHERE path=?',((x,) for x in removed))
    return {'project':str(root),'indexed':len(seen),'reparsed':updated,'cache_hits':hits,'removed':len(removed),'skipped_unreadable_or_oversized':skipped,'excluded':len(names)-len(candidates),'bytes_hashed':total,'parsers_reparsed':parsers,'semantic_resolution':False,'snapshot':'files read individually; not an atomic repository snapshot'}

def query(db,kind,term='',limit=50):
    db.row_factory=sqlite3.Row
    if kind=='symbols': sql='SELECT s.path,s.name,s.kind,s.line,f.parser FROM symbols s JOIN files f USING(path) WHERE s.name=? ORDER BY s.path,s.line'; args=(term,)
    elif kind=='refs': sql='SELECT s.path,s.name,s.line,f.parser FROM refs s JOIN files f USING(path) WHERE s.name=? ORDER BY s.path,s.line'; args=(term,)
    elif kind=='imports': sql='SELECT s.path,s.name,s.line,f.parser FROM imports s JOIN files f USING(path) WHERE s.path=? ORDER BY s.line'; args=(term,)
    elif kind=='tests': sql="SELECT path,lang,parser FROM files WHERE (lower(path) LIKE '%test%' OR lower(path) LIKE '%spec%') AND instr(lower(path),lower(?))>0 ORDER BY path"; args=(term,)
    else: sql='SELECT f.path,f.lang,f.parser,count(s.name) AS declarations FROM files f LEFT JOIN symbols s USING(path) GROUP BY f.path ORDER BY f.path'; args=()
    rows=[dict(x) for x in db.execute(sql+' LIMIT ?',(*args,limit+1))]; return {'kind':kind,'results':rows[:limit],'truncated':len(rows)>limit,'semantic_resolution':False,'note':'References are name candidates; test paths are heuristic; verify against source.'}

def test():
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp); root=base/'repo'; root.mkdir(); git(root,'init','-q')
        (root/'a.py').write_text('import os\nclass Order:\n def run(self):\n  return self.value\n')
        (root/'Order.java').write_text('package x;\n// class Fake {}\nclass Order { void run() {} }\n')
        (root/'x.scala').write_text('trait Worker\nobject Main\n'); (root/'x.ts').write_text('interface Item {}\nfunction run() {}\n'); (root/'x.js').write_text('class JS {}\n')
        (root/'test_order.py').write_text('def test_order(): pass\n'); (root/'.gitignore').write_text('ignored.py\n'); (root/'ignored.py').write_text('class Hidden: pass\n'); (root/'secret.py').write_text('class Secret: pass\n'); (root/'link.py').symlink_to(root/'a.py')
        git(root,'add','-f','ignored.py'); db=connect(root,base/'cache')
        a=scan(root,db); assert a['indexed']==6,a
        assert len(query(db,'symbols','Order')['results'])==2
        assert not query(db,'symbols','Fake')['results']; assert not query(db,'symbols','Hidden')['results']; assert not query(db,'symbols','Secret')['results']
        assert query(db,'refs','value')['results']; assert query(db,'tests','order')['results']; assert query(db,'imports','a.py')['results']
        b=scan(root,db); assert b['cache_hits']==6 and b['reparsed']==0,b
        (root/'a.py').write_text('class Changed: pass\n'); (root/'x.js').unlink(); c=scan(root,db); assert c['reparsed']==1 and c['removed']==1,c
        assert len(query(db,'symbols','Order')['results'])==1; assert query(db,'symbols','Changed')['results']; assert not query(db,'symbols','JS')['results']
        (root/'broken.py').write_text('def ('); scan(root,db); assert db.execute("SELECT parser FROM files WHERE path='broken.py'").fetchone()[0]=='parse_error'
        db.close(); root2=base/'other'; root2.mkdir(); git(root2,'init','-q'); db2=connect(root2,base/'cache'); assert not query(db2,'map')['results']; db2.close()
    print('PASS: five languages, Python AST, lexical candidates, comments, ignored tracked files, sensitive names, symlinks, exact name search, imports, tests, cache reuse, modification/deletion invalidation, parse errors, project isolation')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('command',choices=['test','index','symbols','refs','imports','tests','map','status']); p.add_argument('term',nargs='?',default=''); p.add_argument('--project',default='.'); p.add_argument('--limit',type=int,default=50); p.add_argument('--no-refresh',action='store_true',help='query stored snapshot; may be stale'); a=p.parse_args()
    if a.command=='test': test(); return
    if not 1<=a.limit<=200: p.error('limit must be 1–200')
    if a.command in {'symbols','refs','imports','tests'} and not a.term: p.error('term required')
    root=root_for(a.project); db=connect(root)
    try:
        if a.command=='index': emit(scan(root,db)); return
        if a.command=='status': emit({'project':str(root),'files':db.execute('SELECT count(*) FROM files').fetchone()[0],'symbols':db.execute('SELECT count(*) FROM symbols').fetchone()[0],'references':db.execute('SELECT count(*) FROM refs').fetchone()[0],'freshness':'not checked'}); return
        stats=None if a.no_refresh else scan(root,db); out=query(db,a.command,a.term,a.limit); out['refresh']=stats; out['freshness']='unchecked cached snapshot' if a.no_refresh else 'refreshed'; emit(out)
    finally: db.close()

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,sqlite3.Error,subprocess.SubprocessError) as e: raise SystemExit('ERROR: '+str(e))
