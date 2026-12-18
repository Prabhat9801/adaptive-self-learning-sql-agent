"""Architecture and decision-flow diagrams for the thesis (matplotlib only)."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parent.parent / "thesis" / "figures"
OUT.mkdir(parents=True, exist_ok=True)


def box(ax, x, y, w, h, text, fc="#e8f0fe", ec="#1a3d7c", fs=8.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs)


def arrow(ax, p, q, text=None, fs=8):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="->", lw=1.2, color="#333"))
    if text:
        ax.text((p[0] + q[0]) / 2 + 0.05, (p[1] + q[1]) / 2 + 0.07, text, fontsize=fs)


def arch():
    fig, ax = plt.subplots(figsize=(8, 5.2))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6.5); ax.axis("off")
    box(ax, 0.2, 5.3, 2.0, 0.9, "User question\n(natural language)", "#fff4d6", "#8a6d00")
    box(ax, 2.8, 5.3, 2.8, 0.9, "Parser\nslots, intent,\nstructural fingerprint")
    box(ax, 6.2, 5.3, 3.4, 0.9, "Decision engine\nC = sim x p_e  ->  tier")
    box(ax, 0.2, 3.3, 3.4, 1.1, "Evolving memory\nSQL templates, slot specs,\nconfidence, dependencies", "#e6f4ea", "#1e6b34")
    box(ax, 4.2, 3.3, 2.2, 1.1, "LLM SQL generator\n(fallback)", "#fce8e6", "#a32a1f")
    box(ax, 7.0, 3.3, 2.6, 1.1, "SQL executor\n(EXPLAIN + run)")
    box(ax, 0.2, 1.3, 3.4, 1.1, "Schema monitor\ncolumn fingerprints every P\nqueries -> invalidate", "#f3e8fd", "#5b2a86")
    box(ax, 4.2, 1.3, 2.2, 1.1, "Response router\n(template or LLM)")
    box(ax, 7.0, 1.3, 2.6, 1.1, "Answer +\nuser feedback", "#fff4d6", "#8a6d00")
    box(ax, 2.2, 0.1, 5.6, 0.8, "Database (SQLite, drifting schema and data)", "#eeeeee", "#555555", fs=8.5)
    arrow(ax, (2.2, 5.75), (2.8, 5.75)); arrow(ax, (5.6, 5.75), (6.2, 5.75))
    arrow(ax, (7.2, 5.3), (3.6, 4.4), "lookup")
    arrow(ax, (7.9, 5.3), (5.6, 4.4), "miss"); arrow(ax, (8.6, 5.3), (8.6, 4.4), "reuse")
    arrow(ax, (6.4, 3.85), (7.0, 3.85)); arrow(ax, (8.3, 3.3), (8.3, 2.4))
    arrow(ax, (7.0, 1.85), (6.4, 1.85))
    arrow(ax, (1.9, 2.4), (1.9, 3.3), "stale")
    arrow(ax, (3.6, 1.6), (4.0, 0.9)); arrow(ax, (7.4, 3.3), (6.2, 0.9))
    arrow(ax, (9.3, 2.4), (3.6, 3.3)); ax.text(5.4, 2.55, "reward / penalty / store", fontsize=7)
    fig.savefig(OUT / "arch.pdf", bbox_inches="tight"); fig.savefig(OUT / "arch.png", dpi=80, bbox_inches="tight"); plt.close(fig)


def flow():
    fig, ax = plt.subplots(figsize=(8, 6.2))
    ax.set_xlim(0, 10.6); ax.set_ylim(0, 8); ax.axis("off")
    box(ax, 3.5, 7.1, 3.0, 0.7, "Parse question", fs=9)
    box(ax, 3.5, 5.9, 3.0, 0.7, "Find non-stale template\n(same slots + fingerprint)", fs=9)
    box(ax, 3.5, 4.6, 3.0, 0.8, "Compute C = sim x p_e", fs=9)
    box(ax, 0.2, 3.0, 2.6, 0.9, "C >= theta_hi\nDIRECT: execute", "#e6f4ea", "#1e6b34")
    box(ax, 3.2, 3.0, 3.6, 0.9, "theta_lo <= C < theta_hi\nVALIDATE: EXPLAIN,\nempty-result check", "#fff4d6", "#8a6d00", fs=7.5)
    box(ax, 7.1, 3.0, 2.9, 0.9, "C < theta_lo or no entry\nLLM generates SQL", "#fce8e6", "#a32a1f", fs=8)
    box(ax, 3.5, 1.7, 3.0, 0.8, "Execute, respond", fs=9)
    box(ax, 0.2, 0.2, 4.2, 0.9, "Feedback: update (s, f);\nstore / replace / evict template", "#e8f0fe", "#1a3d7c")
    box(ax, 5.6, 0.2, 4.2, 0.9, "Every P queries: compare fingerprints;\nmark entries with changed\ndependency as stale", "#f3e8fd", "#5b2a86", fs=7.5)
    arrow(ax, (5, 7.1), (5, 6.6)); arrow(ax, (5, 5.9), (5, 5.4))
    arrow(ax, (4.0, 4.6), (1.5, 3.9)); arrow(ax, (5, 4.6), (5, 3.9)); arrow(ax, (6.0, 4.6), (8.5, 3.9))
    arrow(ax, (1.5, 3.0), (4.0, 2.5)); arrow(ax, (5, 3.0), (5, 2.5))
    arrow(ax, (8.5, 3.0), (6.0, 2.5))
    arrow(ax, (4.5, 1.7), (2.3, 1.1)); ax.plot([9.8, 10.3, 10.3], [0.65, 0.65, 6.25], color="#5b2a86", lw=1.0, ls="--")
    ax.annotate("", xy=(6.5, 6.25), xytext=(10.3, 6.25), arrowprops=dict(arrowstyle="->", lw=1.0, color="#5b2a86", ls="--"))
    ax.text(7.6, 6.4, "stale entries skipped", fontsize=8, color="#5b2a86")
    fig.savefig(OUT / "decision_flow.pdf", bbox_inches="tight"); fig.savefig(OUT / "decision_flow.png", dpi=80, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    arch(); flow(); print("wrote", OUT)
