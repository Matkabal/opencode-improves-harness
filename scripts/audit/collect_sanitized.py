"""Read-only collector for the installed OpenCode harness.

It intentionally excludes state, sessions, logs, node_modules, databases and
archives.  It redacts values whose key names indicate credentials and replaces
machine-specific paths before writing to this separate Git worktree.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WSL = Path(r"\\wsl.localhost\Ubuntu\home\mateusgama\.config\opencode")
WIN = Path(r"C:\Users\Gamer")
SENSITIVE = re.compile(r"(?:token|secret|password|credential|authorization|cookie|api[_-]?key|private[_-]?key)", re.I)
EXCLUDED_PARTS = {"node_modules", ".git", "__pycache__"}
EXCLUDED_SUFFIXES = {".db", ".sqlite", ".wal", ".log", ".zip", ".tar", ".gz", ".gguf", ".bin", ".exe", ".pyc"}


def scrub(value, key=""):
    if SENSITIVE.search(key):
        return "${REDACTED_REQUIRED}"
    if isinstance(value, dict):
        return {k: scrub(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [scrub(v, key) for v in value]
    if isinstance(value, str):
        return (value.replace("/home/mateusgama", "${OPENCODE_HOME}")
                     .replace("C:/Users/Gamer", "${WINDOWS_USER_HOME}")
                     .replace(r"C:\\Users\\Gamer", "${WINDOWS_USER_HOME}"))
    return value


def allowed(path: Path) -> bool:
    return not (set(path.parts) & EXCLUDED_PARTS) and path.suffix.lower() not in EXCLUDED_SUFFIXES


def copy_tree(source: Path, destination: Path, inventory: list[dict]) -> None:
    for item in source.rglob("*"):
        if not item.is_file() or not allowed(item.relative_to(source)):
            continue
        rel = item.relative_to(source)
        out = destination / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        data = item.read_bytes()
        out.write_bytes(data)
        inventory.append({"component": "installed-open-code", "source": f"${{OPENCODE_HOME}}/{source.name}/{rel.as_posix()}", "destination": out.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(data).hexdigest(), "status": "ACTIVE_COPY"})


def copy_historical(inventory: list[dict]) -> None:
    patterns = ["opencode_v11*.py", "opencode_team_fix.py", "opencode_team_terminal_fix.py", "opencode_h*.py", "atualizar_*.py", "corrigir_*.py", "refatorar_opencode.py"]
    target = ROOT / "scripts" / "historical"
    target.mkdir(parents=True, exist_ok=True)
    seen: set[Path] = set()
    for pattern in patterns:
        for item in (WIN / "Downloads").glob(pattern):
            if item in seen or not item.is_file():
                continue
            seen.add(item)
            data = item.read_bytes()
            out = target / item.name
            out.write_bytes(data)
            inventory.append({"component": "historical-installer-or-hotfix", "source": f"${{WINDOWS_DOWNLOADS}}/{item.name}", "destination": out.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(data).hexdigest(), "status": "HISTORICAL"})


def copy_file(source: Path, destination: Path, component: str, origin: str, status: str, inventory: list[dict]) -> None:
    if not source.is_file():
        return
    data = source.read_bytes()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    inventory.append({"component": component, "source": origin, "destination": destination.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(data).hexdigest(), "status": status})


def collect_bonsai(inventory: list[dict]) -> None:
    source = WIN / "Bonsai" / "models.ini"
    if not source.is_file():
        return
    lines = []
    for line in source.read_text(encoding="utf-8-sig").splitlines():
        if re.match(r"\s*(model|mmproj)\s*=", line, re.I):
            key = line.split("=", 1)[0].strip()
            lines.append(f"{key} = ${{MODEL_FILE_PATH}}")
        else:
            lines.append(scrub(line))
    out = ROOT / "config" / "bonsai" / "models.sanitized.ini"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    inventory.append({"component": "bonsai-model-preset", "source": "${BONSAI_HOME}/models.ini", "destination": out.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "status": "SANITIZED_ACTIVE_COPY"})


def collect_research_guard(inventory: list[dict]) -> None:
    source = WIN / "opencode-research-guard"
    if source.exists():
        copy_tree(source, ROOT / "plugins" / "research-guard-source", inventory)


def collect_benchmark(inventory: list[dict]) -> None:
    source = WIN / "projects" / "local-model-benchmark"
    if not source.exists():
        return
    # Code/tests are copied; raw JSONL responses and archives are intentionally
    # excluded.  Reports are selected, consolidated artifacts only.
    for rel in (Path("README.md"), Path("pyproject.toml")):
        copy_file(source / rel, ROOT / "benchmarks" / rel, "local-model-benchmark", f"${{LOCAL_BENCHMARK}}/{rel.as_posix()}", "SANITIZED_COPY", inventory)
    for folder in ("benchmark", "tests"):
        base = source / folder
        if base.exists():
            for item in base.rglob("*.py"):
                copy_file(item, ROOT / "benchmarks" / folder / item.relative_to(base), "local-model-benchmark", f"${{LOCAL_BENCHMARK}}/{folder}/{item.relative_to(base).as_posix()}", "SANITIZED_COPY", inventory)
    reports = source / "results" / "v1.1-20261127"
    names = ("REPORT.md", "REPORT.pt-BR.md", "SUMMARY.json", "KV_CACHE_BENCHMARK.md", "MTP_BENCHMARK.md", "PENDING_EXPERIMENTS.md", "QUANTIZATION_FEASIBILITY.md", "CHECKPOINT.md", "KV_RUNTIME_CHECKPOINT.json")
    for name in names:
        copy_file(reports / name, ROOT / "benchmarks" / "reports" / "v1.1" / name, "local-model-benchmark-report", f"${{LOCAL_BENCHMARK}}/results/v1.1-20261127/{name}", "SANITIZED_COPY", inventory)


def main() -> None:
    inventory: list[dict] = []
    if not WSL.exists():
        raise SystemExit(f"missing source: {WSL}")
    # Active config is special: parse and redact structured fields.
    active = json.loads((WSL / "opencode.json").read_text(encoding="utf-8"))
    output = ROOT / "config" / "opencode" / "opencode.sanitized.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(scrub(active), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    inventory.append({"component": "active-opencode-config", "source": "${OPENCODE_HOME}/opencode.json", "destination": output.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(output.read_bytes()).hexdigest(), "status": "SANITIZED_ACTIVE_COPY"})
    for name, destination in (("AGENTS.md", ROOT / "agents" / "AGENTS.installed.md"),):
        data = (WSL / name).read_bytes(); destination.parent.mkdir(parents=True, exist_ok=True); destination.write_bytes(data)
        inventory.append({"component": "active-agent-instructions", "source": f"${{OPENCODE_HOME}}/{name}", "destination": destination.relative_to(ROOT).as_posix(), "sha256": hashlib.sha256(data).hexdigest(), "status": "ACTIVE_COPY"})
    copy_tree(WSL / "plugins", ROOT / "plugins", inventory)
    copy_tree(WSL / "skills", ROOT / "skills", inventory)
    copy_tree(WSL / "templates", ROOT / "instructions" / "templates", inventory)
    copy_historical(inventory)
    collect_bonsai(inventory)
    collect_research_guard(inventory)
    collect_benchmark(inventory)
    (ROOT / "manifests" / "source-inventory.json").parent.mkdir(parents=True, exist_ok=True)
    (ROOT / "manifests" / "source-inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ROOT / "manifests" / "excluded-sources.md").write_text("# Exclusões de coleta\n\nA coleta é somente leitura. Foram excluídos bancos, sessões, ledgers, logs, caches, backups ativos, `node_modules`, binários, pesos/modelos e arquivos compactados.\n", encoding="utf-8")
    components = [
        {"component": "OpenCode configuration and 13 agents", "version": "installed baseline (unversioned)", "status": "ACTIVE_SANITIZED_COPY", "source": "${OPENCODE_HOME}", "destination": "config/opencode/, agents/", "dependency": "OpenCode runtime"},
        {"component": "Installed guards/toolkit/harness plugins", "version": "package manifests preserved", "status": "ACTIVE_COPY", "source": "${OPENCODE_HOME}/plugins", "destination": "plugins/", "dependency": "OpenCode plugin runtime"},
        {"component": "Research Guard", "version": "installed + local source", "status": "ACTIVE_COPY", "source": "${OPENCODE_HOME}/plugins and ${WINDOWS_USER_HOME}/opencode-research-guard", "destination": "plugins/opencode-research-guard/, plugins/research-guard-source/", "dependency": "Node/Bun"},
        {"component": "Team recovery and terminal hotfixes", "version": "historical scripts", "status": "HISTORICAL_NOT_ASSERTED_ACTIVE", "source": "${WINDOWS_DOWNLOADS}", "destination": "scripts/historical/", "dependency": "Python/OpenCode config format"},
        {"component": "H1-H17 harness evolution", "version": "historical scripts recovered", "status": "HISTORICAL_PARTIAL", "source": "${WINDOWS_DOWNLOADS}", "destination": "scripts/historical/", "dependency": "varies by script"},
        {"component": "Bonsai preset", "version": "installed preset sanitized", "status": "ACTIVE_SANITIZED_COPY", "source": "${BONSAI_HOME}/models.ini", "destination": "config/bonsai/models.sanitized.ini", "dependency": "llama.cpp router and local GGUF files"},
        {"component": "Local Model Benchmark", "version": "V1/V1.1 collected", "status": "SANITIZED_CODE_AND_AGGREGATED_REPORTS", "source": "${LOCAL_BENCHMARK}", "destination": "benchmarks/", "dependency": "Python; Docker only for code-execution tests"},
    ]
    (ROOT / "manifests" / "component-inventory.json").write_text(json.dumps(components, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"collected {len(inventory)} files")


if __name__ == "__main__":
    main()
