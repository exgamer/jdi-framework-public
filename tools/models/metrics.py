#!/usr/bin/env python3
"""Local model metrics from a server response → fields of the metrics journal (`tools/metrics/metrics.py`; not that one).

  metrics.py parse <file|-> [--model NAME] [--journal JOURNAL]  — server response → JSON line of fields; --journal — append
      it as a `model` row to the metrics journal
  metrics.py runtime --project P                               — slot `runtime.metrics` of the runtime module: its
      commands print JSON lines per request and agent from the gateway or server log; no slot — «n/a» (exit 2)
  metrics.py probe-cache --url URL --model NAME [--api ollama|openai] [--key-env VAR] [--prefix FILE] [--chars N]
      — does the server reuse a prompt prefix: the same long prefix (default — the orchestrator files, PROBE_CHARS chars
      ≈ 9K tokens, after a random tag so an earlier run does not warm it) twice with a different short suffix, output 1
      token; Ollama (`<url>/api/generate`) — `prompt_eval_duration`, OpenAI-compatible (`<url>/chat/completions`, url with
      `/v1`) — time to the first stream chunk; one line `prefix cache: reused|not reused (2nd prompt X s vs Y s)`:
      reused — the 2nd under REUSED_SHARE of the 1st

Responses: Ollama `/api/generate`, `/api/chat` (last stream object with `done`; durations in nanoseconds; `/api/ps` —
memory), llama.cpp (`timings`), vLLM (`/metrics`, Prometheus text — averages since server start).
Fields: `provider`, `tps` (generation, tokens/s), `prompt_tps` (prompt reading, tokens/s), `ttft_ms` (to first token:
for Ollama — model load plus prompt reading), `mem_mb`, `prompt_tokens`, `gen_tokens`; missing in the response — «n/a»
(old journals: «нет»), not 0.
Exit: 0; 1 — response not recognized, probe request failed; 2 — the runtime has no slot `runtime.metrics`.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "lang"))
from terms import en, forms  # noqa: E402

NO = en("metrics.none")
FIELDS = ("provider", "tps", "prompt_tps", "ttft_ms", "mem_mb", "prompt_tokens", "gen_tokens")
SLOT = "runtime.metrics"
PROBE_FILES = ("skills/jdi/SKILL.md", "approaches/process/role-chain.md")  # stand-in for the fixed part of a request
PROBE_CHARS, PROBE_CTX, PROBE_TIMEOUT = 32000, 16384, 600  # prefix chars (≈ 9K tokens); Ollama num_ctx; seconds per call
REUSED_SHARE = 0.5  # 2nd prompt time under this share of the 1st — the prefix was reused
PROM = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{[^}]*\})?\s+([-+0-9.eEinfNa]+)")


def rate(count, seconds):
    return round(count / seconds, 2) if isinstance(count, (int, float)) and isinstance(seconds, (int, float)) and seconds > 0 else NO


def num(v, scale=1.0, digits=1):
    return round(v * scale, digits) if isinstance(v, (int, float)) and not isinstance(v, bool) else NO


def ollama(d: dict) -> dict:
    ns = 1e-9
    load, prompt = d.get("load_duration"), d.get("prompt_eval_duration")
    ttft = (load or 0) + prompt if isinstance(prompt, (int, float)) else NO
    return {"provider": "ollama",
            "tps": rate(d.get("eval_count"), num(d.get("eval_duration"), ns, 6)),
            "prompt_tps": rate(d.get("prompt_eval_count"), num(prompt, ns, 6)),
            "ttft_ms": num(ttft, 1e-6), "mem_mb": NO,
            "prompt_tokens": d.get("prompt_eval_count", NO), "gen_tokens": d.get("eval_count", NO)}


def llamacpp(d: dict) -> dict:
    t = d["timings"]
    return {"provider": "llama.cpp", "tps": num(t.get("predicted_per_second"), 1, 2),
            "prompt_tps": num(t.get("prompt_per_second"), 1, 2), "ttft_ms": num(t.get("prompt_ms")), "mem_mb": NO,
            "prompt_tokens": t.get("prompt_n", NO), "gen_tokens": t.get("predicted_n", NO)}


def ollama_ps(d: dict) -> dict:
    vram = sum(m.get("size_vram") or m.get("size") or 0 for m in d["models"])
    return {"provider": "ollama", "tps": NO, "prompt_tps": NO, "ttft_ms": NO, "mem_mb": round(vram / 2**20) if vram else NO,
            "prompt_tokens": NO, "gen_tokens": NO}


def vllm(text: str) -> dict:
    m: dict[str, float] = {}
    for line in text.splitlines():
        hit = PROM.match(line)
        if hit and not line.startswith("#"):
            try:
                m[hit.group(1)] = m.get(hit.group(1), 0.0) + float(hit.group(2))
            except ValueError:
                continue

    def mean(name):
        s, c = m.get(f"vllm:{name}_sum"), m.get(f"vllm:{name}_count")
        return s / c if s is not None and c else None

    ttft, tpot = mean("time_to_first_token_seconds"), mean("time_per_output_token_seconds")
    prompt, gen = m.get("vllm:prompt_tokens_total"), m.get("vllm:generation_tokens_total")
    return {"provider": "vllm", "tps": round(1 / tpot, 2) if tpot else NO,
            "prompt_tps": rate(prompt, m.get("vllm:request_prefill_time_seconds_sum")),
            "ttft_ms": num(ttft, 1000) if ttft is not None else NO, "mem_mb": NO,
            "prompt_tokens": int(prompt) if prompt is not None else NO, "gen_tokens": int(gen) if gen is not None else NO}


def parse(text: str) -> dict | None:
    """Server response → journal fields; not recognized — None."""
    if "vllm:" in text:
        return vllm(text)
    objs = []
    for chunk in [text] + text.splitlines():  # whole JSON or an NDJSON stream
        try:
            v = json.loads(chunk)
        except ValueError:
            continue
        if isinstance(v, dict):
            objs.append(v)
    for d in reversed(objs):
        if isinstance(d.get("timings"), dict):
            return llamacpp(d)
        if "eval_count" in d or "prompt_eval_duration" in d:
            return ollama(d)
        if isinstance(d.get("models"), list) and any(isinstance(x, dict) and "size_vram" in x for x in d["models"]):
            return ollama_ps(d)
    return None


def post(url: str, body: dict, key: str | None):
    headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})}
    return urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers),
                                  timeout=PROBE_TIMEOUT)


def prompt_sec(api: str, url: str, model: str, prompt: str, key: str | None) -> float:
    """Prompt reading time of one call, seconds: Ollama — `prompt_eval_duration`; OpenAI-compatible — to the first chunk."""
    if api == "ollama":
        body = {"model": model, "prompt": prompt, "stream": False, "options": {"num_predict": 1, "num_ctx": PROBE_CTX}}
        with post(url.rstrip("/") + "/api/generate", body, key) as r:
            return json.loads(r.read())["prompt_eval_duration"] / 1e9
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 1, "stream": True}
    t0 = time.monotonic()
    with post(url.rstrip("/") + "/chat/completions", body, key) as r:
        for line in r:
            if line.startswith(b"data:") and line[5:].strip() != b"[DONE]":
                return time.monotonic() - t0
    raise ValueError("no stream chunk")


def probe_cache(a) -> int:
    text = Path(a.prefix).read_text(encoding="utf-8") if a.prefix else \
        "\n\n".join((DF / f).read_text(encoding="utf-8") for f in PROBE_FILES)
    prefix = f"[probe {secrets.token_hex(4)}]\n" + text[:a.chars]
    key = os.environ.get(a.key_env) if a.key_env else None
    try:
        first, second = (prompt_sec(a.api, a.url, a.model, prefix + f"\n\nQuestion {i}: reply OK.", key) for i in (1, 2))
    except Exception as e:  # noqa: BLE001 — any network or parse error: the probe did not run
        print(f"prefix cache: {NO} (request failed: {type(e).__name__}: {str(e)[:120]})")
        return 1
    word = "reused" if second < REUSED_SHARE * first else "not reused"
    print(f"prefix cache: {word} (2nd prompt {second:.2f} s vs {first:.2f} s)")
    return 0


def runtime(project: str) -> int:
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from manifest import manifests, project_modules  # noqa: E402
    allm = manifests()
    names, _ = project_modules(project, allm)
    envs = [n for n in names if allm.get(n, {}).get("kind") == "runtime"] or \
        [n for n, m in allm.items() if m.get("kind") == "runtime" and m.get("default")]
    code = 0
    for n in envs:
        cmds = allm[n].get("slots", {}).get(SLOT, [])
        if not cmds:
            print(f"runtime {n}: model speed metrics — {NO} (no slot {SLOT})")
            code = code or 2
        for c in cmds:
            c = c.split("  #")[0].strip().replace("{DF}", shlex.quote(str(DF)))
            for ph in forms("placeholder.project"):
                c = c.replace(ph, shlex.quote(str(Path(project).resolve())))
            code = subprocess.run(["sh", "-c", c]).returncode and 1 or code
    return code


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("parse")
    a.add_argument("file")
    a.add_argument("--model")
    a.add_argument("--journal")
    r = sub.add_parser("runtime")
    r.add_argument("--project", default=".")
    c = sub.add_parser("probe-cache")
    c.add_argument("--url", required=True, help="Ollama root (http://host:11434) or OpenAI-compatible base (…/v1)")
    c.add_argument("--model", required=True)
    c.add_argument("--api", choices=("ollama", "openai"), default="ollama")
    c.add_argument("--key-env", help="env variable with the API key (OpenAI-compatible)")
    c.add_argument("--prefix", help="prefix file (default — the orchestrator files)")
    c.add_argument("--chars", type=int, default=PROBE_CHARS)
    args = p.parse_args()
    if args.cmd == "probe-cache":
        return probe_cache(args)
    if args.cmd == "runtime":
        return runtime(args.project)
    text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    row = parse(text)
    if row is None:
        print("response not recognized: not Ollama, llama.cpp or vLLM")
        return 1
    if args.model:
        row = {"model": args.model, **row}
    print(json.dumps(row, ensure_ascii=False))
    if args.journal:
        spec = importlib.util.spec_from_file_location("journal", DF / "tools" / "metrics" / "metrics.py")
        journal = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(journal)  # namesake in tools/metrics/ — loaded by path, not by name
        journal.append(Path(args.journal), {"kind": "model", **row})
    return 0


if __name__ == "__main__":
    sys.exit(main())
