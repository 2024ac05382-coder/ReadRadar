"""Web UI (Gradio) for the Book Finder.

Run:  python -m bookfinder.web            (then open http://127.0.0.1:7860)
      python -m bookfinder.web --encoder hf-api --port 8000
      python -m bookfinder.web --catalogue tests/fixtures/books.csv --encoder minilm    (offline, reproducible)
Each browser tab gets its own agent, tied to the username typed in the UI, so saved
preferences follow that username across sessions.

Besides the chat, the page shows (all read from the agent, nothing is stored in the UI):
  * the last answer as a table (score, genre, why),
  * the user's saved likes/dislikes, with "remove one" and "forget everything",
  * the trace of the last turn (intent, slots, retrieval hits, memory reads/writes),
  * a "diversify results" switch (MMR, see index.mmr_select).

The functions above `make_app` hold all the logic and do not import Gradio, so they can be unit-tested
(tests/test_web.py); `make_app` only wires them to widgets.
"""
from __future__ import annotations

import argparse
import dataclasses
import html
import re
from pathlib import Path
from urllib.parse import quote

from .app import build_agent
from .cli import books_label
from .config import Settings

NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
EXAMPLES = ["a cozy whodunit on a tea plantation", "suggest me a good book",
            "I love fantasy and my favourite author is Adaeze Okafor",
            "what do you remember about me?"]
TABLE_HEADERS = ["#", "Title", "Author", "Genre", "Year", "Pages", "Match", "Why"]
MEMORY_HEADERS = ["Kind", "Value", "Stance", "Weight"]


# ---------------------------------------------------------------- logic (no Gradio)
def clean_username(name: str | None) -> str | None:
    """Normalised username, or None if it contains characters we do not accept."""
    name = (name or "guest").strip().lower()
    return name if NAME_RE.match(name) else None


def start_session(name: str | None, settings: Settings, diversify: bool = False):
    """Create an agent for this browser tab. Returns (agent, chat history with the greeting).

    Each agent gets its own copy of the settings, so switching 'diversify' in one tab never affects another."""
    user = clean_username(name)
    if user is None:
        raise ValueError("Use only letters, numbers, '_' or '-' (max 32 characters).")
    own = dataclasses.replace(settings, diversify=bool(diversify))
    agent = build_agent(user, own, log_path=own.log_path)
    hello = (f"Hi {user}! Tell me what you feel like reading, or type 'help' for examples. "
             f"(encoder: {agent.index.encoder.name}, source: {books_label(agent)})")
    return agent, [{"role": "assistant", "content": hello}]


def set_diversify(agent, on: bool) -> None:
    if agent is not None:
        agent.s = dataclasses.replace(agent.s, diversify=bool(on))


def results_table(reply) -> list[list] | None:
    """Rows for the 'last results' table, or None when this reply carries no result list."""
    hits = reply.data.get("hits")
    if hits is None:
        return None
    return [[n, h["title"], h["author"], h["genre"], h["year"] or "", h["pages"] or "",
             f"{h['final']:.2f}" + (" (weak)" if h["weak"] else ""), "; ".join(h["reasons"])]
            for n, h in enumerate(hits, start=1)]


def memory_rows(agent) -> list[list]:
    """One row per saved preference: [kind, value, 'likes'|'avoids', weight]."""
    if agent is None:
        return []
    p = agent.store.profile(agent.user_id)
    rows = [["genre", g, "likes", w] for g, w in sorted(p.liked_genres.items(), key=lambda kv: -kv[1])]
    rows += [["author", a, "likes", w] for a, w in sorted(p.liked_authors.items(), key=lambda kv: -kv[1])]
    rows += [["genre", g, "avoids", ""] for g in sorted(p.disliked_genres)]
    rows += [["author", a, "avoids", ""] for a in sorted(p.disliked_authors)]
    return rows


def memory_choices(agent) -> list[str]:
    """Labels for the 'remove one' dropdown, e.g. 'genre: Horror'."""
    return [f"{kind}: {value}" for kind, value, _, _ in memory_rows(agent)]


def remove_preference(agent, choice: str | None) -> bool:
    """Delete one saved preference named by a label from memory_choices(). True if something was removed."""
    if agent is None or not choice or ": " not in choice:
        return False
    kind, value = choice.split(": ", 1)
    if kind not in ("genre", "author"):
        return False
    return agent.store.remove(agent.user_id, kind, value)


def forget_all(agent) -> int:
    return agent.store.forget(agent.user_id) if agent is not None else 0


def trace_view(agent) -> dict:
    """The trace record of the last turn (intent, slots, retrieval, memory reads/writes, latency)."""
    return dict(agent.last_trace) if agent is not None and agent.last_trace else {}


def chat_turn(agent, text: str | None, history: list[dict]):
    """Run one user turn. Returns (history, table_rows_or_None). Empty input or no agent changes nothing."""
    text = (text or "").strip()
    if not text or agent is None:
        return history, None
    reply = agent.handle(text)
    history = history + [{"role": "user", "content": text}, {"role": "assistant", "content": reply.text}]
    return history, results_table(reply)


# ---------------------------------------------------------------- HTML rendering (pure, escaped)
# Material Design icons (24x24 paths, Apache-2.0). Inline SVG so nothing is fetched from a CDN.
ICONS = {
    "book": "M21 5c-1.11-.35-2.33-.5-3.5-.5-1.95 0-4.05.4-5.5 1.5-1.45-1.1-3.55-1.5-5.5-1.5S2.45 4.9 1 6v14.65c0 .25.25.5.5.5.1 0 .15-.05.25-.05C3.1 20.45 5.05 20 6.5 20c1.95 0 4.05.4 5.5 1.5 1.35-.85 3.8-1.5 5.5-1.5 1.65 0 3.35.3 4.75 1.05.1.05.15.05.25.05.25 0 .5-.25.5-.5V6c-.6-.45-1.25-.75-2-1zm0 13.5c-1.1-.35-2.3-.5-3.5-.5-1.7 0-4.15.65-5.5 1.5V8c1.35-.85 3.8-1.5 5.5-1.5 1.2 0 2.4.15 3.5.5v11.5z",
    "search": "M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 13.09 3 9.5 3S3 5.91 3 9.5 5.91 16 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z",
    "heart": "M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z",
    "block": "M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zM4 12c0-4.42 3.58-8 8-8 1.85 0 3.55.63 4.9 1.69L5.69 16.9C4.63 15.55 4 13.85 4 12zm8 8c-1.85 0-3.55-.63-4.9-1.69L18.31 7.1C19.37 8.45 20 10.15 20 12c0 4.42-3.58 8-8 8z",
    "person": "M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z",
    "send": "M2.01 21L23 12 2.01 3 2 10l15 2-15 2z",
    "calendar": "M20 3h-1V1h-2v2H7V1H5v2H4c-1.1 0-2 .9-2 2v16c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm0 18H4V8h16v13z",
    "pages": "M14 2H6c-1.1 0-1.99.9-1.99 2L4 20c0 1.1.89 2 1.99 2H18c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z",
    "sparkle": "M19 9l1.25-2.75L23 5l-2.75-1.25L19 1l-1.25 2.75L15 5l2.75 1.25L19 9zm-7.5.5L9 4 6.5 9.5 1 12l5.5 2.5L9 20l2.5-5.5L17 12l-5.5-2.5zM19 15l-1.25 2.75L15 19l2.75 1.25L19 23l1.25-2.75L23 19l-2.75-1.25L19 15z",
    "bulb": "M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z",
    "chat": "M20 2H4c-1.1 0-1.99.9-1.99 2L2 22l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z",
    "delete": "M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z",
    "logout": "M17 7l-1.41 1.41L18.17 11H8v2h10.17l-2.58 2.58L17 17l5-5zM4 5h8V3H4c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h8v-2H4V5z",
    "close": "M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z",
    "shuffle": "M10.59 9.17L5.41 4 4 5.41l5.17 5.17 1.42-1.41zM14.5 4l2.04 2.04L4 18.59 5.41 20 17.96 7.46 20 9.5V4h-5.5zm.33 9.41l-1.41 1.41 3.13 3.13L14.5 20H20v-5.5l-2.04 2.04-3.13-3.13z",
    "label": "M17.63 5.84C17.27 5.33 16.67 5 16 5L5 5.01C3.9 5.01 3 5.9 3 7v10c0 1.1.9 1.99 2 1.99L16 19c.67 0 1.27-.33 1.63-.84L22 12l-4.37-6.16z",
    "arrow": "M12 4l-1.41 1.41L16.17 11H4v2h12.17l-5.58 5.59L12 20l8-8z",
    "robot": "M20 9V7c0-1.1-.9-2-2-2h-3c0-1.66-1.34-3-3-3S9 3.34 9 5H6c-1.1 0-2 .9-2 2v2c-1.66 0-3 1.34-3 3s1.34 3 3 3v4c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2v-4c1.66 0 3-1.34 3-3s-1.34-3-3-3zM7.5 11.5c0-.83.67-1.5 1.5-1.5s1.5.67 1.5 1.5S9.83 13 9 13s-1.5-.67-1.5-1.5zM16 17H8v-2h8v2zm-1-4c-.83 0-1.5-.67-1.5-1.5S14.17 10 15 10s1.5.67 1.5 1.5S15.83 13 15 13z",
}


def ico(name: str, cls: str = "") -> str:
    """Inline Material icon (decorative, so hidden from screen readers)."""
    return f'<svg class="mi {cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="{ICONS[name]}"/></svg>'


_PALETTE = ["#b388ff", "#64ffda", "#ff80ab", "#ffd180", "#82b1ff", "#a7ffeb", "#ccff90", "#ff9e80"]


def _genre_color(genre: str) -> str:
    return _PALETTE[sum(map(ord, genre or "?")) % len(_PALETTE)]


def _rich(text: str) -> str:
    """Escape, then allow just **bold** and line breaks."""
    out = html.escape(str(text))
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return out.replace("\n", "<br>")


def chat_html(history: list[dict] | None) -> str:
    """The conversation as flat flex rows (avatar + bubble). The newest message comes first in the markup:
    the container uses column-reverse, so it stays scrolled to the newest message without any JS."""
    if not history:
        return (f'<div class="md-chat"><div class="md-empty">{ico("chat", "big")}'
                '<div>Ask me for a book. Try a mood, a theme or an author.</div></div></div>')
    rows = []
    for m in reversed(history):
        who = "user" if m.get("role") == "user" else "bot"
        content = m.get("content", "")
        if not isinstance(content, str):
            content = str(content)
        rows.append(f'<div class="md-msg {who}"><span class="md-ava">{ico("person" if who == "user" else "robot")}</span>'
                    f'<p class="md-bubble">{_rich(content)}</p></div>')
    return '<div class="md-chat">' + "".join(rows) + "</div>"


def heading(icon: str, text: str) -> str:
    return f'<div class="md-section">{ico(icon)}<span>{html.escape(text)}</span></div>'


def results_html(rows: list[list] | None) -> str:
    """The last results as flex cards (rank badge, title/author, chips, match bar, reasons)."""
    if not rows:
        return (f'<div class="md-empty">{ico("book", "big")}'
                '<div>No results yet. Ask for a book and the matches appear here, each with the reason it was picked.</div></div>')
    e = html.escape
    out = ['<div class="md-results">']
    for n, title, author, genre, year, pages, match, why in rows:
        try:
            pct = max(4, min(100, int(float(str(match).split()[0]) * 100)))
        except (ValueError, IndexError):
            pct = 4
        weak = "weak" in str(match)
        color = _genre_color(str(genre))
        chips = "".join(f'<span class="md-why">{e(w.strip())}</span>' for w in str(why).split(";") if w.strip())
        meta = ""
        if year:
            meta += f'<span class="md-meta">{ico("calendar")}{e(str(year))}</span>'
        if pages:
            meta += f'<span class="md-meta">{ico("pages")}{e(str(pages))} pp</span>'
        out.append(
            f'<div class="md-result" style="--gc:{color};animation-delay:{(int(n) - 1) * 70}ms">'
            f'<span class="md-rank">{int(n)}</span>'
            f'<div class="md-body"><div class="md-rtop"><div class="md-titles"><span class="md-title">{e(str(title))}</span>'
            f'<span class="md-author">by {e(str(author))}</span></div>'
            f'<span class="md-genre">{ico("label")}{e(str(genre))}</span></div>'
            f'<div class="md-bar{" weak" if weak else ""}"><i style="width:{pct}%"></i></div>'
            f'<div class="md-row"><span class="md-score">{e(str(match))}</span>{meta}</div>'
            f'<div class="md-whys">{chips}</div></div></div>')
    out.append("</div>")
    return "".join(out)


def memory_html(rows: list[list] | None) -> str:
    """Saved preferences as two flex groups of chips: likes (with weight) and avoids."""
    if not rows:
        return (f'<div class="md-empty small">{ico("bulb", "big")}'
                '<div>Nothing saved yet. Tell me what you like or avoid.</div></div>')
    e = html.escape

    def chip(kind, value, stance, weight):
        w = f'<b>{float(weight):.1f}</b>' if weight not in ("", None) else ""
        return f'<span class="md-pref {stance}">{ico("label" if kind == "genre" else "person")}{e(str(value))}{w}</span>'
    likes = "".join(chip(*r) for r in rows if r[2] == "likes")
    avoids = "".join(chip(*r) for r in rows if r[2] != "likes")
    parts = ['<div class="md-mem">']
    if likes:
        parts.append(f'<div class="md-mem-h like">{ico("heart")}Likes</div><div class="md-flex">{likes}</div>')
    if avoids:
        parts.append(f'<div class="md-mem-h avoid">{ico("block")}Avoids</div><div class="md-flex">{avoids}</div>')
    parts.append("</div>")
    return "".join(parts)


def session_html(agent) -> str:
    """Header strip for the chat area: who is logged in, which encoder and data source are in use."""
    if agent is None:
        return ""
    e = html.escape
    user = agent.user_id
    return ('<div class="md-session"><span class="md-avatar">' + e(user[:1].upper()) + '</span>'
            f'<span class="md-sinfo"><b>{e(user)}</b><i>signed in</i></span>'
            f'<span class="md-badge">{ico("bulb")}{e(str(agent.index.encoder.name))}</span>'
            f'<span class="md-badge">{ico("book")}{e(str(books_label(agent)))}</span></div>')


# ---------------------------------------------------------------- Gradio wiring
# Dark Material palette: near-black surfaces that get lighter with elevation, a soft violet primary
# and a mint accent (Material "dark theme" guidance: desaturated, light tints on dark surfaces).
CSS = """
:root, .dark, body { --bg:#0e1015; --s1:#161a22; --s2:#1d222c; --s3:#262c38; --line:#2e3646; --text:#e8eaf2; --muted:#9aa3b8;
  --primary:#b388ff; --primary-d:#7c4dff; --accent:#64ffda; --pink:#ff80ab; --warn:#ffd180; --ok:#69f0ae;
  --e1:0 1px 3px rgba(0,0,0,.6),0 1px 2px rgba(0,0,0,.5); --e2:0 4px 10px rgba(0,0,0,.55); --e3:0 10px 24px rgba(0,0,0,.65);
  --ease:cubic-bezier(.4,0,.2,1);
  --body-background-fill:var(--bg); --background-fill-primary:var(--s1); --background-fill-secondary:var(--s2);
  --block-background-fill:var(--s1); --block-border-color:var(--line); --border-color-primary:var(--line);
  --body-text-color:var(--text); --block-label-text-color:var(--muted); --block-title-text-color:var(--muted);
  --input-background-fill:var(--s3); --input-border-color:var(--line); --input-border-color-focus:var(--primary);
  --button-primary-background-fill:var(--primary-d); --button-primary-background-fill-hover:#9575ff; --button-primary-text-color:#fff;
  --button-secondary-background-fill:var(--s3); --button-secondary-text-color:var(--text); --button-secondary-border-color:var(--line);
  --checkbox-background-color:var(--s3); --checkbox-label-background-fill:transparent; --color-accent:var(--primary); }
body, .gradio-container { background:var(--bg) !important; color:var(--text) !important; font-family:'Roboto','Inter',system-ui,sans-serif !important; }
.gradio-container { max-width:1280px !important; margin:auto; }
footer { opacity:.45; }
.mi { width:1.15em; height:1.15em; fill:currentColor; flex:none; vertical-align:-.2em; }
.mi.big { width:34px; height:34px; color:var(--primary); animation: md-float 3s ease-in-out infinite; }
@keyframes md-rise { from {opacity:0; transform:translateY(14px);} to {opacity:1; transform:none;} }
@keyframes md-pop { 0%{opacity:0; transform:scale(.92);} 100%{opacity:1; transform:scale(1);} }
@keyframes md-float { 0%,100%{transform:translateY(0);} 50%{transform:translateY(-4px);} }
@keyframes md-spin { to { transform:rotate(360deg);} }
@keyframes md-grow { from { width:0 !important; } }
@keyframes md-glow { 0%,100%{box-shadow:0 0 0 0 rgba(124,77,255,.55);} 50%{box-shadow:0 0 0 10px rgba(124,77,255,0);} }
/* app bar */
.md-appbar { display:flex; align-items:center; gap:16px; padding:14px 22px; border-radius:12px; color:#fff;
  background:linear-gradient(120deg,#311b92,#512da8 55%,#7c4dff); box-shadow:var(--e2); animation: md-rise .5s var(--ease) both; }
.md-logo { display:flex; align-items:center; justify-content:center; width:46px; height:46px; border-radius:12px; background:rgba(255,255,255,.14); }
.md-logo .mi { width:28px; height:28px; color:var(--accent); animation: md-float 3.2s ease-in-out infinite; }
.md-appbar h1 { margin:0; font-size:1.3rem; font-weight:500; color:#fff; }
.md-appbar p { margin:2px 0 0; font-size:.84rem; opacity:.85; }
.md-chips { margin-left:auto; display:flex; gap:8px; flex-wrap:wrap; }
.md-chip { display:inline-flex; align-items:center; gap:6px; height:30px; padding:0 13px; border-radius:15px; font-size:.78rem;
  background:rgba(255,255,255,.14); transition: background .25s, transform .25s var(--ease); }
.md-chip:hover { background:rgba(255,255,255,.28); transform:translateY(-2px); }
.md-chip.accent { background:var(--accent); color:#00332a; font-weight:500; }
/* surfaces */
.md-card { background:var(--s1) !important; border:1px solid var(--line) !important; border-radius:12px !important; box-shadow:var(--e1) !important;
  animation: md-rise .5s var(--ease) both; transition: box-shadow .3s var(--ease), border-color .3s; }
.md-card:hover { box-shadow:var(--e2) !important; border-color:#3a4458 !important; }
.md-login { max-width:480px; margin:34px auto; padding:26px 28px; border-top:3px solid var(--primary) !important; animation: md-pop .5s var(--ease) both; }
.md-status { min-height:26px; margin-top:6px; font-size:.9rem; color:var(--accent); }
.md-spin { display:inline-block; width:14px; height:14px; margin-right:8px; vertical-align:-2px; border:2px solid #3a2f66;
  border-top-color:var(--accent); border-radius:50%; animation: md-spin .8s linear infinite; }
.md-section { display:flex; align-items:center; gap:10px; margin:10px 0 4px; padding:2px 0 2px 12px; border-left:3px solid var(--accent);
  font-weight:500; font-size:1rem; color:var(--text); animation: md-rise .5s var(--ease) both; }
.md-section .mi { color:var(--accent); }
.md-hint { font-size:.82rem; color:var(--muted); }
.md-area { animation: md-rise .45s var(--ease) both; gap:18px; }
.md-side { animation: md-rise .6s .08s var(--ease) both; }
/* chat: flat rows, newest at the bottom, scrolls itself */
.md-chat { display:flex; flex-direction:column-reverse; gap:12px; height:420px; overflow-y:auto; padding:16px; background:var(--s1);
  border:1px solid var(--line); border-radius:12px; box-shadow:var(--e1); scrollbar-width:thin; scrollbar-color:var(--s3) transparent; }
.md-msg { display:flex; align-items:flex-end; gap:10px; max-width:88%; animation: md-pop .3s var(--ease) both; }
.md-msg.user { align-self:flex-end; flex-direction:row-reverse; }
.md-ava { display:flex; align-items:center; justify-content:center; width:32px; height:32px; border-radius:50%; flex:none; background:var(--s3); color:var(--accent); }
.md-msg.user .md-ava { background:var(--primary-d); color:#fff; }
.md-bubble { margin:0; padding:10px 14px; font-size:.93rem; line-height:1.45; border-radius:16px 16px 16px 4px; background:var(--s3); color:var(--text); box-shadow:var(--e1); }
.md-msg.user .md-bubble { border-radius:16px 16px 4px 16px; background:linear-gradient(135deg,#7c4dff,#9c6bff); color:#fff; }
/* buttons with Material icons (mask so they take the text colour) */
button { transition: box-shadow .2s var(--ease), transform .2s var(--ease), background .2s, filter .2s !important; }
button.primary, button.stop, button.secondary { display:inline-flex !important; align-items:center; justify-content:center; gap:8px;
  border-radius:8px !important; font-weight:500 !important; letter-spacing:.03em; box-shadow:var(--e1); }
button.primary { background:var(--primary-d) !important; color:#fff !important; }
button.primary:hover:not(:disabled) { background:#9575ff !important; box-shadow:var(--e3); transform:translateY(-2px); }
button.stop { background:transparent !important; color:var(--pink) !important; border:1px solid var(--pink) !important; }
button.stop:hover:not(:disabled) { background:rgba(255,128,171,.14) !important; box-shadow:var(--e2); transform:translateY(-2px); }
button.secondary { background:var(--s3) !important; color:var(--text) !important; border:1px solid var(--line) !important; }
button.secondary:hover:not(:disabled) { background:#313a4b !important; box-shadow:var(--e2); transform:translateY(-1px); }
button:active:not(:disabled) { transform:scale(.97); box-shadow:none; }
button.md-fab { min-width:52px !important; max-width:56px; height:52px; border-radius:50% !important; padding:0 !important; font-size:0 !important;
  background:var(--accent) !important; color:#00332a !important; animation: md-glow 2.6s infinite; }
button.md-fab:hover:not(:disabled) { background:#a7ffeb !important; }
.md-login button.primary { animation: md-glow 2.6s infinite; }
/* inputs */
textarea, input[type=text] { background:var(--s3) !important; color:var(--text) !important; border:none !important; border-bottom:2px solid var(--line) !important;
  border-radius:8px 8px 0 0 !important; transition: border-color .25s, background .25s; }
textarea:focus, input[type=text]:focus { border-bottom-color:var(--accent) !important; background:#2d3443 !important; }
.md-input textarea { font-size:.98rem; }
/* results */
.md-results { display:flex; flex-direction:column; gap:12px; }
.md-result { display:flex; gap:14px; padding:14px 16px; background:var(--s2); border:1px solid var(--line); border-left:5px solid var(--gc); border-radius:12px;
  box-shadow:var(--e1); animation: md-rise .5s var(--ease) both; transition: transform .25s var(--ease), box-shadow .25s var(--ease), background .25s; }
.md-result:hover { transform:translateY(-3px) translateX(2px); box-shadow:var(--e3); background:#232936; }
.md-rank { flex:0 0 36px; height:36px; display:flex; align-items:center; justify-content:center; border-radius:50%; background:var(--gc); color:#10131a; font-weight:700; }
.md-body { flex:1; min-width:0; display:flex; flex-direction:column; gap:8px; }
.md-rtop { display:flex; justify-content:space-between; align-items:flex-start; gap:10px; flex-wrap:wrap; }
.md-titles { display:flex; flex-direction:column; min-width:0; }
.md-title { font-size:1.04rem; font-weight:600; color:var(--text); line-height:1.25; }
.md-author { font-size:.84rem; color:var(--muted); }
.md-genre { display:inline-flex; align-items:center; gap:5px; padding:3px 12px 3px 9px; border-radius:14px; font-size:.75rem; font-weight:500;
  color:var(--gc); border:1px solid var(--gc); background:rgba(255,255,255,.03); white-space:nowrap; }
.md-bar { height:6px; border-radius:3px; background:var(--s3); overflow:hidden; }
.md-bar > i { display:block; height:100%; border-radius:3px; background:linear-gradient(90deg,var(--gc),var(--accent)); animation: md-grow .9s var(--ease) both; }
.md-bar.weak > i { background:var(--warn); }
.md-row { display:flex; flex-wrap:wrap; gap:8px; align-items:center; font-size:.8rem; }
.md-score { font-weight:700; color:var(--accent); }
.md-meta { display:inline-flex; align-items:center; gap:5px; padding:2px 10px; border-radius:12px; background:var(--s3); color:var(--muted); }
.md-whys { display:flex; flex-wrap:wrap; gap:6px; }
.md-why { padding:3px 10px; border-radius:12px; font-size:.75rem; background:rgba(179,136,255,.14); color:#d1b8ff; transition: background .2s, color .2s; }
.md-why:hover { background:var(--primary); color:#10131a; }
.md-empty { display:flex; align-items:center; gap:14px; padding:22px; border:2px dashed var(--line); border-radius:12px; color:var(--muted); background:var(--s1); }
.md-empty.small { padding:14px; font-size:.88rem; }
.md-chat > .md-empty { margin:auto; border:none; background:transparent; }
/* memory */
.md-mem { display:flex; flex-direction:column; gap:8px; padding:14px; background:var(--s1); border:1px solid var(--line); border-radius:12px; box-shadow:var(--e1); }
.md-mem-h { display:flex; align-items:center; gap:7px; font-weight:500; font-size:.85rem; }
.md-mem-h.like { color:var(--ok); } .md-mem-h.avoid { color:var(--pink); }
.md-flex { display:flex; flex-wrap:wrap; gap:8px; }
.md-pref { display:inline-flex; align-items:center; gap:6px; padding:5px 12px; border-radius:16px; font-size:.82rem; animation: md-pop .3s var(--ease) both;
  transition: transform .2s var(--ease), box-shadow .2s; }
.md-pref:hover { transform:translateY(-2px); box-shadow:var(--e2); }
.md-pref b { padding:0 6px; border-radius:8px; background:rgba(255,255,255,.12); font-size:.72rem; }
.md-pref.likes { background:rgba(105,240,174,.10); color:var(--ok); border:1px solid rgba(105,240,174,.45); }
.md-pref.avoids { background:rgba(255,128,171,.10); color:var(--pink); border:1px solid rgba(255,128,171,.45); }
/* session strip */
.md-session { display:flex; align-items:center; gap:12px; flex-wrap:wrap; padding:10px 16px; background:var(--s1); border:1px solid var(--line); border-radius:12px;
  box-shadow:var(--e1); animation: md-rise .45s var(--ease) both; }
.md-avatar { width:36px; height:36px; border-radius:50%; display:flex; align-items:center; justify-content:center; color:#10131a; font-weight:700;
  background:linear-gradient(135deg,var(--primary),var(--accent)); }
.md-sinfo { display:flex; flex-direction:column; line-height:1.2; margin-right:auto; } .md-sinfo i { font-style:normal; font-size:.74rem; color:var(--ok); }
.md-badge { display:inline-flex; align-items:center; gap:6px; padding:4px 12px; border-radius:14px; font-size:.78rem; background:rgba(100,255,218,.10); color:var(--accent); border:1px solid rgba(100,255,218,.3); }
.md-diversify { border-left:3px solid var(--accent) !important; }
@media (max-width:760px){ .md-chips{display:none;} .md-msg{max-width:96%;} }
@media (prefers-reduced-motion: reduce) { * { animation:none !important; transition:none !important; } }
"""


def _mask_css() -> str:
    """CSS that puts a Material icon in front of the label of a Gradio button (via mask, so it follows the text colour)."""
    rules = []
    for cls, icon in (("send", "send"), ("start", "arrow"), ("remove", "close"), ("forget", "delete"), ("switch", "logout")):
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONS[icon]}"/></svg>'
        url = f'url("data:image/svg+xml;utf8,{quote(svg)}") center/contain no-repeat'
        rules.append(f'button.md-ic-{cls}::before {{ content:""; width:20px; height:20px; flex:none; background:currentColor;'
                     f' -webkit-mask:{url}; mask:{url}; }}')
    return "\n".join(rules)


CSS += _mask_css()
JS = "() => { document.body.classList.add('dark'); }"


def theme():
    import gradio as gr
    return gr.themes.Base(primary_hue="violet", secondary_hue="teal", neutral_hue="slate", radius_size="md",
                          font=[gr.themes.GoogleFont("Roboto"), "system-ui", "sans-serif"])


def launch(demo, **kw):
    """Launch with the theme, styles and dark mode (Gradio 6 takes them here, not in the Blocks constructor)."""
    return demo.launch(theme=theme(), css=CSS, js=JS, **kw)


def make_app(settings: Settings, diversify_default: bool = False):
    import gradio as gr   # imported here so the logic above can be tested without Gradio installed

    keep = gr.update()

    def memory_updates(agent):
        return memory_html(memory_rows(agent)), gr.update(choices=memory_choices(agent), value=None)

    def start(name, _agent):
        try:
            agent, history = start_session(name, settings, diversify_default)
        except ValueError as exc:
            gr.Warning(str(exc))
            return (_agent,) + (keep,) * 10
        except Exception as exc:   # e.g. the encoder model could not be loaded / downloaded
            gr.Warning(f"Could not start the assistant: {exc}")
            return (_agent,) + (keep,) * 10
        rows, choices = memory_updates(agent)
        return (agent, history, chat_html(history), gr.update(visible=False), gr.update(visible=True), rows, choices,
                results_html(None), {}, gr.update(value=diversify_default), session_html(agent))

    def chat(text, history, agent):
        history, table = chat_turn(agent, text, history)
        rows, choices = memory_updates(agent)
        return (history, chat_html(history), "", (keep if table is None else results_html(table)), rows, choices,
                trace_view(agent))

    def remove(choice, agent):
        if not remove_preference(agent, choice):
            gr.Warning("Pick a saved preference to remove.")
        return memory_updates(agent)

    def forget(agent):
        forget_all(agent)
        return memory_updates(agent)

    def toggle(on, agent):
        set_diversify(agent, on)

    def logout():
        return (None, [], chat_html(None), gr.update(visible=True), gr.update(visible=False), memory_html(None),
                gr.update(choices=[], value=None), {}, "")

    with gr.Blocks(title="Semantic Library Book Finder") as demo:
        gr.HTML(f"""<div class="md-appbar"><span class="md-logo">{ico("book")}</span><div>
            <h1>Semantic Library Book Finder</h1>
            <p>Search the catalogue by meaning. I ask when a request is vague and remember what you like.</p></div>
            <div class="md-chips"><span class="md-chip">{ico("search")}Semantic search</span><span class="md-chip">{ico("heart")}Memory</span>
            <span class="md-chip">{ico("chat")}Clarifies</span><span class="md-chip accent">{ico("sparkle")}Explains matches</span></div></div>""")
        agent_state = gr.State(None)
        history_state = gr.State([])
        with gr.Group(visible=True, elem_classes="md-card md-login") as login:
            gr.HTML(heading("person", "Welcome"))
            gr.Markdown("Choose a username so your preferences follow you next time, or leave it empty to browse as a guest.",
                        elem_classes="md-hint")
            name = gr.Textbox(label="Username", placeholder="e.g. hari (leave empty for guest)")
            start_btn = gr.Button("Start chatting", variant="primary", size="lg", elem_classes="md-ic-start")
            status = gr.HTML("", elem_classes="md-status")
        with gr.Row(visible=False, elem_classes="md-area") as chat_area:
            with gr.Column(scale=3):
                badge = gr.HTML("")
                view = gr.HTML(chat_html(None))
                with gr.Row():
                    msg = gr.Textbox(placeholder="Ask for a book…  (Enter to send)", show_label=False, scale=9,
                                     elem_classes="md-input", autofocus=True)
                    send_btn = gr.Button("Send", variant="primary", scale=1, min_width=56, elem_classes="md-fab md-ic-send")
                gr.Examples(EXAMPLES, inputs=msg, label="Try one of these")
                gr.HTML(heading("book", "Last results"))
                table = gr.HTML(results_html(None))
                with gr.Accordion("Trace of the last turn (state read / written)", open=False, elem_classes="md-card"):
                    trace = gr.JSON(label="trace", value={})
            with gr.Column(scale=2, elem_classes="md-side"):
                with gr.Group(elem_classes="md-card md-diversify"):
                    gr.HTML(heading("shuffle", "Result variety"))
                    diversify = gr.Checkbox(label="Diversify results (MMR)", value=diversify_default,
                                            info="Trades a little relevance for more variety in the top results.")
                gr.HTML(heading("heart", "What I remember about you"))
                memory = gr.HTML(memory_html(None))
                gr.Markdown("Say *“I love Fantasy”* or *“I don't like horror”* and it shows up here.", elem_classes="md-hint")
                pick = gr.Dropdown(choices=[], label="Remove one preference", value=None)
                with gr.Row():
                    remove_btn = gr.Button("Remove selected", elem_classes="md-ic-remove")
                    forget_btn = gr.Button("Forget everything", variant="stop", elem_classes="md-ic-forget")
                switch = gr.Button("Switch user", elem_classes="md-ic-switch")

        start_outs = [agent_state, history_state, view, login, chat_area, memory, pick, table, trace, diversify, badge]
        chat_outs = [history_state, view, msg, table, memory, pick, trace]
        loading = '<span class="md-spin"></span>Loading the encoder and building the index… the first start can take a minute.'
        for trigger in (start_btn.click, name.submit):
            trigger(lambda: loading, None, status, queue=False).then(
                start, [name, agent_state], start_outs).then(lambda: "", None, status, queue=False)
        for trigger in (msg.submit, send_btn.click):
            trigger(chat, [msg, history_state, agent_state], chat_outs)
        diversify.change(toggle, [diversify, agent_state], None)
        remove_btn.click(remove, [pick, agent_state], [memory, pick])
        forget_btn.click(forget, [agent_state], [memory, pick])
        switch.click(logout, None, [agent_state, history_state, view, login, chat_area, memory, pick, trace, badge])
    return demo


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="bookfinder.web")
    ap.add_argument("--encoder", choices=["auto", "minilm", "hf-api", "spacy"])
    ap.add_argument("--catalogue", type=Path, help="optional offline CSV catalogue (default: live book API)")
    ap.add_argument("--port", type=int, default=7860)
    ap.add_argument("--share", action="store_true", help="create a public gradio.live link")
    ap.add_argument("--diversify", action="store_true", help="start with MMR result diversification switched on")
    args = ap.parse_args(argv)
    s = Settings()
    if args.encoder:
        s.encoder = args.encoder
    if args.catalogue:
        s.catalogue_path = args.catalogue; s.index_dir = s.index_dir / args.catalogue.stem
    launch(make_app(s, diversify_default=args.diversify or s.diversify), server_port=args.port, share=args.share)


if __name__ == "__main__":
    main()
