from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

IMAGE = "python:3.13-alpine"

@dataclass
class Execution:
    status: str
    stdout: str
    stderr: str
    elapsed_ms: int

DOCKER = ["wsl.exe", "-u", "root", "-e", "docker"]

def _wsl_path(path: Path) -> str:
    return subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(path)], capture_output=True, text=True, check=True, timeout=10).stdout.strip()

def docker_available() -> bool:
    try:
        return subprocess.run(DOCKER+["info"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10).returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False

def run_python(code: str, harness: str, timeout_seconds: int = 8) -> Execution:
    """Run only in a disposable Docker container; never execute model code on host."""
    if not docker_available(): return Execution("SECURITY_RESTRICTION","","Docker sandbox unavailable",0)
    import time
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="lmb-") as td:
        root=Path(td); (root/"solution.py").write_text(code,encoding="utf-8")
        # The harness is benchmark-owned; -I omits the script directory, so add
        # only the read-only container work directory explicitly.
        (root/"harness.py").write_text("import sys\nsys.path.insert(0, '/work')\n"+harness,encoding="utf-8")
        name="lmb-"+next(tempfile._get_candidate_names())
        mount_root=_wsl_path(root)
        cmd=DOCKER+["run","--rm","--name",name,"--network","none","--read-only","--tmpfs","/tmp:rw,noexec,nosuid,size=16m","--workdir","/work","--user","65534:65534","--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","64","--memory","512m","--cpus","1","--mount",f"type=bind,src={mount_root},dst=/work,readonly","--stop-timeout","1",IMAGE,"python","-I","harness.py"]
        try:
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout_seconds)
            return Execution("PASS" if p.returncode==0 else "FAIL",p.stdout[-8000:],p.stderr[-8000:],int((time.monotonic()-start)*1000))
        except subprocess.TimeoutExpired as e:
            subprocess.run(DOCKER+["kill",name],capture_output=True,timeout=5)
            return Execution("TIMEOUT",(e.stdout or "")[-8000:] if isinstance(e.stdout,str) else "","container timeout",int((time.monotonic()-start)*1000))
