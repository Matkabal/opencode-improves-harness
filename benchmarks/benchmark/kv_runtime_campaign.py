"""Restart-safe, temporary-preset KV-cache campaign.

The operational models.ini is never edited.  Each configuration is a complete
copy in the results directory and the router is launched with that copy.  The
original preset is restored in ``finally`` even when an individual candidate
cannot start.  Results are appended one-at-a-time, so this module is safe to
resume after interruption.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .main import Bonsai, safe_json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "v1.1-20261127"
RESULTS = OUT / "RESULTS.jsonl"
INI = Path(r"C:\Users\Gamer\Bonsai\models.ini")
SERVER = Path(r"C:\Users\Gamer\Desktop\novasias\Bonsai-demo\bin\cuda\llama-server.exe")
LOG_DIR = OUT / "kv-runtime-logs"
PROFILES = ("qwen38-27b-32k-fast", "qwen38-27b-32k")
CONFIGS = (
    ("KV01", "q4_0", "q4_0"),
    ("KV02", "q8_0", "q4_0"),
    ("KV03", "q4_0", "q8_0"),
    ("KV04", "q8_0", "q8_0"),
    ("KV05", "f16", "f16"),
)

# Defined before observing this campaign.  The last two calls preserve a
# substantial prompt so cache precision is assessed beyond tiny requests.
TASKS = (
    ("math", "Return JSON only: {\"answer\": 4}. What is round-half-down of 9/2?", ("4",)),
    ("integer_division", "Return JSON only: {\"answer\": -3}. What is Python -7 // 3?", ("-3",)),
    ("diagnosis", "A function uses floor(value - 1/2)+1 for nonnegative Fraction half-down. Reply JSON with cause=tie and location=floor.", ("tie", "floor")),
    ("requirements", "Return JSON only: {\"status\":\"complete\",\"tests\":true}. Requirement: preserve valid behavior and add boundary tests.", ("complete", "true")),
    ("tool_choice", "Return JSON only: {\"tool\":\"lookup_status\",\"item_id\":\"beta\"}. To learn beta status choose lookup_status, not list_items.", ("lookup_status", "beta")),
    ("long_retrieval", None, ("orchid", "7319", "cedar")),
)


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def long_prompt() -> str:
    # Around 16K ordinary tokens for this tokenizer; actual token count is
    # recorded from the server response rather than inferred from characters.
    filler = " filler" * 8_000
    return (
        "REQUIREMENT_ALPHA: output must include alpha=orchid.\n"
        + filler[: len(filler) // 3]
        + "\nFACT_MIDDLE: project code is 7319.\n"
        + filler[len(filler) // 3 : 2 * len(filler) // 3]
        + "\nREQUIREMENT_OMEGA: output must include omega=cedar and code=7319.\n"
        + filler[2 * len(filler) // 3 :]
        + '\nReturn JSON only: {"alpha":"orchid","code":7319,"omega":"cedar"}.'
    )


def gpu_snapshot() -> dict:
    fields = "name,memory.total,memory.used,utilization.gpu,temperature.gpu"
    try:
        text = subprocess.check_output(
            ["nvidia-smi", f"--query-gpu={fields}", "--format=csv,noheader,nounits"],
            text=True,
            stderr=subprocess.STDOUT,
            timeout=15,
        ).strip()
        return {"available": True, "raw": text}
    except Exception as exc:
        return {"available": False, "error": repr(exc)}


def router_pids() -> list[int]:
    # Only llama-server processes are ever stopped; unrelated user processes
    # are intentionally out of scope.
    try:
        raw = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", "(Get-Process llama-server -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id) -join ','"],
            text=True,
            timeout=15,
        ).strip()
        return [int(x) for x in raw.split(",") if x.strip()]
    except Exception:
        return []


def stop_router() -> None:
    pids = router_pids()
    # Router workers are also llama-server.exe.  Killing just whichever PID is
    # enumerated first can leave the router parent alive, so stop every process
    # in this explicitly identified server family (never generic user apps).
    for pid in pids:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, text=True, timeout=30)
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if not router_pids():
            return
        time.sleep(1)
    raise RuntimeError("llama-server did not stop within 45 seconds")


def start_router(preset: Path, label: str) -> subprocess.Popen:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = (LOG_DIR / f"router-{label}.log").open("w", encoding="utf-8")
    return subprocess.Popen(
        [str(SERVER), "--models-preset", str(preset), "--models-max", "1", "--models-autoload", "--host", "127.0.0.1", "--port", "18080"],
        stdout=log,
        stderr=subprocess.STDOUT,
        cwd=str(SERVER.parent),
    )


def wait_api(seconds: int = 180) -> tuple[bool, str]:
    api = Bonsai()
    deadline = time.monotonic() + seconds
    last = "not tried"
    while time.monotonic() < deadline:
        try:
            models = api.get("/models")
            return True, f"models={len(models.get('data', []))}"
        except Exception as exc:
            last = repr(exc)
            time.sleep(2)
    return False, last


def make_preset(config_id: str, cache_k: str, cache_v: str) -> Path:
    # Bonsai's INI permits global keys before its first section, which Python's
    # ConfigParser deliberately rejects.  Make a textual copy and replace only
    # cache keys within the explicitly named Qwen sections; all unrelated text
    # (including global router settings and comments) remains byte-for-byte.
    lines = INI.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    section = None
    found = {name: set() for name in PROFILES}
    output: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1]
        if section in found and stripped.startswith("cache-type-k"):
            ending = "\r\n" if line.endswith("\r\n") else "\n"
            line = f"cache-type-k = {cache_k}{ending}"
            found[section].add("k")
        elif section in found and stripped.startswith("cache-type-v"):
            ending = "\r\n" if line.endswith("\r\n") else "\n"
            line = f"cache-type-v = {cache_v}{ending}"
            found[section].add("v")
        output.append(line)
    missing = [name for name, keys in found.items() if keys != {"k", "v"}]
    if missing:
        raise RuntimeError(f"missing cache keys in expected preset sections: {missing}")
    target = OUT / "kv-presets" / f"{config_id}-{cache_k}-{cache_v}.ini"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(output), encoding="utf-8", newline="")
    return target


def append(record: dict) -> None:
    with RESULTS.open("a", encoding="utf-8") as fh:
        fh.write(safe_json(record) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def done_ids() -> set[str]:
    if not RESULTS.exists():
        return set()
    found = set()
    with RESULTS.open(encoding="utf-8-sig") as fh:
        for line in fh:
            try:
                found.add(json.loads(line).get("id"))
            except json.JSONDecodeError:
                pass
    return found


def task_prompt(name: str, source: str | None) -> str:
    return long_prompt() if name == "long_retrieval" else str(source)


def run_candidate(config_id: str, cache_k: str, cache_v: str) -> None:
    preset = make_preset(config_id, cache_k, cache_v)
    started = time.monotonic()
    stop_router()
    start_router(preset, config_id)
    healthy, detail = wait_api()
    load_ms = int((time.monotonic() - started) * 1000)
    manifest = {
        "configuration_id": config_id,
        "cache_k": cache_k,
        "cache_v": cache_v,
        "preset": str(preset),
        "router_healthy": healthy,
        "health_detail": detail,
        "model_load_and_switch_ms": load_ms,
        "gpu_after_start": gpu_snapshot(),
        "timestamp_utc": utc(),
    }
    (OUT / "kv-runtime-manifest.json").open("a", encoding="utf-8").write(safe_json(manifest) + "\n")
    if not healthy:
        append({"id": f"expansion|kv_runtime|{config_id}|startup", "phase": "expansion_kv_runtime", "configuration_id": config_id, "cache_k": cache_k, "cache_v": cache_v, "status": "SERVER_START_FAILED", "detail": detail, "model_load_and_switch_ms": load_ms, "gpu": gpu_snapshot(), "timestamp_utc": utc()})
        return
    api = Bonsai()
    complete = done_ids()
    for model in PROFILES:
        for repeat in range(2):
            for name, source, expected in TASKS:
                ident = f"expansion|kv_runtime|{config_id}|{model}|{name}|{repeat}"
                if ident in complete:
                    continue
                prompt = task_prompt(name, source)
                request = {"model": model, "messages": [{"role": "user", "content": prompt}], "seed": 61000 + repeat, "max_tokens": 512}
                before = gpu_snapshot()
                record = {"id": ident, "phase": "expansion_kv_runtime", "configuration_id": config_id, "cache_k": cache_k, "cache_v": cache_v, "model": model, "challenge_id": name, "repeat": repeat, "configuration_confirmation_level": "CONFIRMED_EFFECTIVE_FROM_ROUTER_COMMANDLINE", "router_preset": str(preset), "gpu_before": before, "timestamp_utc": utc()}
                try:
                    response, elapsed = api.chat(request)
                    message = response["choices"][0]["message"]
                    text = message.get("content") or ""
                    usage = response.get("usage", {})
                    timings = response.get("timings", {})
                    record.update({
                        "raw_response": response,
                        "final_success": all(word.lower() in text.lower() for word in expected),
                        "finish_reason": response["choices"][0].get("finish_reason"),
                        "prompt_tokens": usage.get("prompt_tokens"),
                        "completion_tokens": usage.get("completion_tokens"),
                        "reasoning_content_present": bool(message.get("reasoning_content")),
                        "total_wall_clock_time_ms": elapsed,
                        "timings": timings,
                        "gpu_after": gpu_snapshot(),
                    })
                except Exception as exc:
                    record.update({"final_success": False, "failure_class": "SERVER_ERROR", "error": repr(exc), "gpu_after": gpu_snapshot()})
                append(record)


def write_status(status: str, extra: dict | None = None) -> None:
    data = {"phase": "KV_CACHE_RUNTIME", "status": status, "updated_utc": utc(), "original_models_ini": str(INI), "original_sha256": __import__("hashlib").sha256(INI.read_bytes()).hexdigest(), "configurations": [{"id": x[0], "cache_k": x[1], "cache_v": x[2]} for x in CONFIGS]}
    if extra:
        data.update(extra)
    (OUT / "KV_RUNTIME_CHECKPOINT.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=[item[0] for item in CONFIGS])
    args = parser.parse_args()
    if not SERVER.exists() or not INI.exists():
        raise SystemExit("Bonsai executable or models.ini not found")
    original = INI.read_bytes()
    write_status("RUNNING", {"gpu_preflight": gpu_snapshot()})
    try:
        candidates = [item for item in CONFIGS if not args.only or item[0] == args.only]
        for config_id, cache_k, cache_v in candidates:
            write_status("RUNNING", {"active_configuration": config_id})
            try:
                run_candidate(config_id, cache_k, cache_v)
            except Exception as exc:
                append({"id": f"expansion|kv_runtime|{config_id}|campaign_exception", "phase": "expansion_kv_runtime", "configuration_id": config_id, "cache_k": cache_k, "cache_v": cache_v, "status": "CONFIGURATION_ABORTED", "error": repr(exc), "timestamp_utc": utc()})
    finally:
        # The permanent preset was never edited.  Validate that invariant and
        # make the operational router available again using the original.
        unchanged = INI.read_bytes() == original
        try:
            stop_router()
            start_router(INI, "rollback-original")
            healthy, detail = wait_api()
        except Exception as exc:
            healthy, detail = False, repr(exc)
        write_status("COMPLETED_RESTORED" if unchanged and healthy else "ROLLBACK_ATTENTION_REQUIRED", {"models_ini_unchanged": unchanged, "rollback_api_healthy": healthy, "rollback_detail": detail, "gpu_postflight": gpu_snapshot()})


if __name__ == "__main__":
    main()
