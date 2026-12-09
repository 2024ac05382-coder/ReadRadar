"""Command-line chat interface.

Interactive:  python -m bookfinder            (asks for your username)
              python -m bookfinder --user hari
Scripted:     python -m bookfinder --user hari --script scenarios/UC1_semantic_search.txt
In a script, one user message per line; '#' lines are comments; '::new_session' starts a fresh
session for the same user (to demonstrate long-term memory); '::reset_user' clears saved preferences.
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .app import build_agent
from .config import Settings


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bookfinder", description="Semantic Library Book Finder")
    ap.add_argument("--user", help="user id for long-term preference memory (asked in the terminal if omitted)")
    ap.add_argument("--script", type=Path, help="run user turns from a text file instead of the keyboard")
    ap.add_argument("--encoder", choices=["auto", "minilm", "hf-api", "spacy"], help="override BF_ENCODER")
    ap.add_argument("--catalogue", type=Path, help="optional offline CSV catalogue (default: live book API)")
    ap.add_argument("--rebuild-index", action="store_true", help="force re-embedding the catalogue")
    ap.add_argument("--reset-user", action="store_true", help="delete this user's saved preferences first")
    ap.add_argument("--log", type=Path, help="JSONL trace log path (default logs/conversation.jsonl)")
    ap.add_argument("--diversify", action="store_true", help="re-rank results with MMR so they are more varied")
    ap.add_argument("--show-trace", action="store_true",
                    help="after each reply print the trace: intent, slots, retrieval hits, memory reads/writes")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")
    if not args.user:
        args.user = "guest" if args.script else ask_username()
    s = Settings()
    if args.encoder:
        s.encoder = args.encoder
    if args.catalogue:
        s.catalogue_path = args.catalogue; s.index_dir = s.index_dir / args.catalogue.stem
    if args.diversify:
        s.diversify = True
    agent = build_agent(args.user, s, rebuild=args.rebuild_index, log_path=args.log or s.log_path)
    if args.reset_user:
        agent.store.forget(args.user)

    print(f"[Semantic Library Book Finder | user={args.user} | encoder={agent.index.encoder.name} | "
          f"{books_label(agent)} | session={agent.session_id}]")
    print("Type 'help' for examples, 'quit' to exit.\n")

    if args.script:
        lines = args.script.read_text(encoding="utf-8").splitlines()
        for line in lines:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if line.strip() == "::new_session":
                agent.new_session()
                print(f"--- new session started (session={agent.session_id}); short-term memory cleared ---\n")
                continue
            if line.strip() == "::reset_user":
                agent.store.forget(args.user)
                continue
            turn(agent, line.rstrip("\n"), show_trace=args.show_trace)
        return 0

    while True:
        try:
            text = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        reply = turn(agent, text, echo=False, show_trace=args.show_trace)
        if reply.action == "quit":
            break
    return 0


def books_label(agent) -> str:
    return "live book API" if hasattr(agent.index, "warm") else f"{len(agent.catalogue)} books (offline CSV)"


def ask_username() -> str:
    """Prompt for a user id in the terminal; letters, digits, '_' and '-' only (max 32 chars)."""
    print("Welcome to the Semantic Library Book Finder!")
    while True:
        try:
            name = input("Enter your username (press Enter for 'guest'): ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return "guest"
        if not name:
            return "guest"
        if len(name) <= 32 and all(c.isalnum() or c in "_-" for c in name):
            return name.lower()
        print("Please use only letters, numbers, '_' or '-' (max 32 characters).")


def format_trace(trace: dict) -> str:
    """Compact, readable view of the last turn's trace (what the CLI prints with --show-trace)."""
    retrieval = trace.get("retrieval") or {}
    parts = [f"intent={trace.get('intent')}", f"slots={trace.get('slots')}"]
    if retrieval:
        parts.append(f"query={retrieval.get('query')!r} filters={retrieval.get('filters')}")
        parts.append(f"raw_hits={retrieval.get('raw_hits')}")
    parts.append(f"memory_reads={trace.get('memory_reads')}")
    parts.append(f"memory_writes={trace.get('memory_writes')}")
    if trace.get("diversified"):
        parts.append(f"diversified={trace['diversified']}")
    return "\n".join("     trace> " + p for p in parts)


def turn(agent, text: str, echo: bool = True, show_trace: bool = False):
    if echo:
        print(f"You: {text}")
    reply = agent.handle(text)
    print(f"Bot: {reply.text}")
    print(f"     <action={reply.action} | {reply.data.get('latency_ms')} ms>")
    if show_trace:
        print(format_trace(agent.last_trace))
    print()
    return reply


if __name__ == "__main__":
    sys.exit(main())
