"""Executes every scenarios/*.txt script through the real application and saves unedited
transcripts (evidence/transcripts/*.md) and per-turn JSONL traces (evidence/logs/*.jsonl).

Usage: python scripts/run_scenarios.py [--encoder auto|minilm|spacy]
"""
from __future__ import annotations

import argparse
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bookfinder.app import build_agent  # noqa: E402
from bookfinder.config import Settings  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--encoder", default=None)
    ap.add_argument("--out", type=Path, default=ROOT / "evidence")
    args = ap.parse_args()
    s = Settings()
    s.catalogue_path = ROOT / "tests" / "fixtures" / "books.csv"   # offline fixture so evidence is reproducible
    s.index_dir = ROOT / "index" / "fixture"
    if args.encoder:
        s.encoder = args.encoder
    tdir, ldir = args.out / "transcripts", args.out / "logs"
    tdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)
    summary = ["| Scenario | Turns | Actions taken | Median latency (ms) |", "|---|---|---|---|"]
    shared_encoder = None
    for script in sorted((ROOT / "scenarios").glob("*.txt")):
        name = script.stem
        log = ldir / f"{name}.jsonl"
        log.unlink(missing_ok=True)
        user = f"demo_{name.split('_')[0].lower()}"
        agent = build_agent(user, s, log_path=log, encoder=shared_encoder)
        shared_encoder = agent.index.encoder
        agent.store.forget(user)                       # every scenario starts from an empty profile
        out = [f"# {name}", "",
               f"- Executed: {time.strftime('%Y-%m-%d %H:%M:%S')} on Python {platform.python_version()}",
               f"- Encoder: `{agent.index.encoder.name}` | catalogue: {len(agent.catalogue)} books | user: `{user}`",
               f"- Command: `python scripts/run_scenarios.py` (script: `scenarios/{script.name}`)",
               "- Transcript is unedited program output.", "", "```text"]
        actions, lats = [], []
        for line in script.read_text(encoding="utf-8").splitlines():
            if line.lstrip().startswith("#"):
                out.append(line)
                continue
            if not line.strip():
                continue
            if line.strip() == "::new_session":
                agent.new_session()
                out.append(f"--- NEW SESSION (session={agent.session_id}): short-term memory cleared, "
                           "long-term store kept ---")
                continue
            r = agent.handle(line)
            actions.append(r.action)
            lats.append(r.data["latency_ms"])
            out += [f"You: {line}", f"Bot: {r.text}", f"     <action={r.action} | {r.data['latency_ms']} ms>", ""]
        out.append("```")
        (tdir / f"{name}.md").write_text("\n".join(out) + "\n", encoding="utf-8")
        lats.sort()
        summary.append(f"| {name} | {len(actions)} | {', '.join(actions)} | {lats[len(lats) // 2]} |")
        print(f"{name}: {', '.join(actions)}")
    (args.out / "SCENARIO_SUMMARY.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
