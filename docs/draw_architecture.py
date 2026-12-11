"""Updated architecture figure (final Phase I system) drawn with matplotlib. Output path in argv[1]."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(15, 8.2))
ax.set_xlim(0, 100); ax.set_ylim(0, 56); ax.axis("off")

COL = {"flow": ("#F4F6F8", "#5B6770"), "orch": ("#FCEFD9", "#B7791F"), "mem": ("#E5F3E6", "#2E7D32"),
       "ret": ("#E3EEFA", "#1565C0"), "ui": ("#EDE7F6", "#5E35B1"), "log": ("#FFFFFF", "#5B6770")}


def box(x, y, w, h, text, kind="flow", size=8.6, bold_first=True):
    fc, ec = COL[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.9", fc=fc, ec=ec, lw=1.4))
    lines = text.split("\n")
    ax.text(x + w / 2, y + h / 2 + (0.0 if len(lines) == 1 else 0), text, ha="center", va="center", fontsize=size, linespacing=1.35)
    return (x, y, w, h)


def arrow(p, q, label="", color="#5B6770", style="-|>", ls="-", lw=1.4, off=(0, 0), rad=0.0):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle=style, color=color, lw=lw, ls=ls,
                                                      connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))
    if label:
        ax.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], label, fontsize=7.6, color=color, ha="center", va="center",
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9))


def group(x, y, w, h, title, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=1.2", fc="none", ec=color, lw=1.3, ls="--"))
    ax.text(x + 1.2, y + h - 1.3, title, fontsize=9, color=color, fontweight="bold", va="center")


ax.text(50, 54.6, "Figure 1 - Final architecture of the Semantic Library Book Finder (P09)", ha="center", fontsize=13, fontweight="bold")

# interfaces + L1-L3 flow (top band)
group(1, 33, 98, 19, "L1-L3  Conversation workflow and controlled output", "#8A6D3B")
user = box(2.5, 38, 10, 8, "User\n(CLI or\nGradio web UI)", "ui")
val = box(16, 38, 12, 8, "Input validation\nvalidation.py\nempty / >500 chars /\nno letters")
nlu = box(31.5, 38, 14, 8, "Preprocessing + NLU\nnlu.py\nintent, slots, negation,\nyear/pages, ordinals")
orch = box(49, 36.5, 16.5, 11, "Dialogue orchestrator\ndialogue.py\ngoal/action loop:\nanswer, clarify, refine,\nmore, details, prefs", "orch", size=8.6)
outv = box(69, 38, 12, 8, "Output validation\nvalidation.py\nreal ids, no dupes,\nnot blocked, <= k")
resp = box(84, 38, 13.5, 8, "Template responder\nresponder.py\nresults + 'why',\nclarify, errors")

arrow((12.5, 42), (16, 42), "text")
arrow((28, 42), (31.5, 42), "clean")
arrow((45.5, 42), (49, 42), "Parse")
arrow((65.5, 42), (69, 42), "hits")
arrow((81, 42), (84, 42))
arrow((90.7, 38), (90.7, 36), color="#5E35B1")
ax.text(94.5, 35.0, "reply to user", fontsize=7.6, color="#5E35B1", ha="center")
arrow((21, 46), (88, 46.9), "reject (invalid input)", ls="--", rad=-0.12, off=(0, 2.0))

# L5 memory (bottom-left)
group(1, 3, 38, 27, "L5  Memory  (R = read, W = write, every turn)", "#2E7D32")
sess = box(2.8, 18.5, 33.4, 8.5, "Short-term SessionState  (RAM, per session)\nhistory (<= 20 turns), last query + filters,\nlast results, shown ids, pending clarification", "mem", size=8.2)
pref = box(2.8, 5, 33.4, 10.5, "Long-term PreferenceStore  (SQLite, per user)\npreferences(user, kind, value, polarity, weight,\nsource explicit|implicit): liked/disliked genres+authors\nexplicit weight 2.0, implicit 0.5; remove one; forget all", "mem", size=8.0)
arrow((50.5, 36.5), (36.4, 24.5), "R/W: context", color="#2E7D32", style="<|-|>", off=(1.0, 3.2))
arrow((49.5, 36.5), (36.4, 11.5), "R/W: profile", color="#2E7D32", style="<|-|>", off=(-3.6, -3.2))

# trace log (between the two groups)
log = box(41, 5, 11.5, 11, "Trace log\nlogs/*.jsonl\nintent, slots,\nhits + scores,\nmemory R/W,\nlatency", "log", size=7.6)
arrow((52.8, 36.5), (46.5, 16.4), "append", ls=":", color="#5B6770", off=(3.6, 4.5))

# L6 retrieval (bottom-right)
group(54, 3, 45, 27, "L6  Semantic retrieval", "#1565C0")
enc = box(55.8, 18.5, 14.5, 8.5, "Encoder\nembedder.py\nall-MiniLM-L6-v2\n(384-d); fallbacks:\nspaCy, HF API", "ret", size=7.8)
idx = box(73, 18.5, 24.5, 8.5, "BookIndex (index.py)\nFAISS IndexFlatIP cosine search\n+ filters (genre, author, year,\npages, dislikes) + optional MMR", "ret", size=7.8)
src = box(73, 5, 24.5, 10, "Data source\nlive book API (api_source.py)\nor offline CSV (60 synthetic books,\ntests/fixtures/books.csv); index\nreused, rebuilt if data/model change", "ret", size=7.6)
arrow((62, 36.5), (62, 27.2), "query", color="#1565C0", off=(2.2, 0))
arrow((70.3, 22.7), (73, 22.7), color="#1565C0")
ax.text(71.6, 25.3, "vec", fontsize=7, color="#1565C0", ha="center")
arrow((85, 15.3), (85, 18.5), "embed + index", color="#1565C0", ls="--", off=(-7.2, 0))
arrow((86, 27.2), (66, 36.5), "Hits(score)", color="#1565C0", off=(7.0, 1.2), rad=0.0)

ax.text(50, 0.8, "Solid arrows: data flow.  Green double arrows: where conversation state is read (R) and updated (W).  Dashed: reject path and index build.",
        ha="center", fontsize=8, color="#444")
fig.savefig(sys.argv[1] if len(sys.argv) > 1 else "docs/architecture_final.png", dpi=170, bbox_inches="tight", facecolor="white")
print("saved", sys.argv[1] if len(sys.argv) > 1 else "docs/architecture_final.png")
