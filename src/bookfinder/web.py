"""Web UI (Gradio) for the Book Finder.

Run:  python -m bookfinder.web            (then open http://127.0.0.1:7860)
      python -m bookfinder.web --encoder hf-api --port 8000
Each browser tab gets its own agent, tied to the username typed in the UI, so saved
preferences follow that username across sessions.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import gradio as gr

from .app import build_agent
from .cli import books_label
from .config import Settings

NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
EXAMPLES = ["a cozy whodunit on a tea plantation", "suggest me a good book",
            "I love fantasy and my favourite author is Adaeze Okafor",
            "what do you remember about me?"]


def make_app(settings: Settings) -> gr.Blocks:
    def start(name, _agent):
        name = (name or "guest").strip().lower()
        if not NAME_RE.match(name):
            gr.Warning("Use only letters, numbers, '_' or '-' (max 32 characters).")
            return _agent, gr.update(), gr.update(), gr.update()
        agent = build_agent(name, settings, log_path=settings.log_path)
        hello = (f"Hi {name}! Tell me what you feel like reading, or type 'help' for examples. "
                 f"(encoder: {agent.index.encoder.name}, source: {books_label(agent)})")
        return (agent, [{"role": "assistant", "content": hello}],
                gr.update(visible=False), gr.update(visible=True))

    def chat(text, history, agent):
        text = (text or "").strip()
        if not text or agent is None:
            return history, ""
        reply = agent.handle(text)
        history = history + [{"role": "user", "content": text},
                             {"role": "assistant", "content": reply.text}]
        return history, ""

    def logout():
        return None, [], gr.update(visible=True), gr.update(visible=False)

    with gr.Blocks(title="Semantic Library Book Finder") as demo:
        gr.Markdown("# 📚 Semantic Library Book Finder\nSearch the catalogue by meaning. "
                    "I'll ask questions when your request is vague and remember what you like.")
        agent_state = gr.State(None)
        with gr.Group(visible=True) as login:
            name = gr.Textbox(label="Username", placeholder="e.g. hari (leave empty for guest)")
            start_btn = gr.Button("Start chatting", variant="primary")
        with gr.Group(visible=False) as chat_area:
            bot = gr.Chatbot(height=460, label="Book Finder")
            msg = gr.Textbox(placeholder="Ask for a book...", show_label=False)
            gr.Examples(EXAMPLES, inputs=msg)
            switch = gr.Button("Switch user")

        outs = [agent_state, bot, login, chat_area]
        start_btn.click(start, [name, agent_state], outs)
        name.submit(start, [name, agent_state], outs)
        msg.submit(chat, [msg, bot, agent_state], [bot, msg])
        switch.click(logout, None, outs)
    return demo


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="bookfinder.web")
    ap.add_argument("--encoder", choices=["auto", "minilm", "hf-api", "spacy"])
    ap.add_argument("--catalogue", type=Path, help="optional offline CSV catalogue (default: live book API)")
    ap.add_argument("--port", type=int, default=7860)
    ap.add_argument("--share", action="store_true", help="create a public gradio.live link")
    args = ap.parse_args(argv)
    s = Settings()
    if args.encoder:
        s.encoder = args.encoder
    if args.catalogue:
        s.catalogue_path = args.catalogue; s.index_dir = s.index_dir / args.catalogue.stem
    make_app(s).launch(server_port=args.port, share=args.share)


if __name__ == "__main__":
    main()
