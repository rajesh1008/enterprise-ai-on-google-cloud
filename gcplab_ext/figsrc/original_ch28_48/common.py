import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
IND, TEAL, CORAL, LAV, SKY = "#3F51B5", "#00897B", "#E8604C", "#8E7CC3", "#5DADE2"
CH, G1, G2 = "#263238", "#90A4AE", "#ECEFF1"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": CH, "axes.labelcolor": CH,
                     "xtick.color": CH, "ytick.color": CH, "figure.facecolor": "white", "savefig.facecolor": "white"})

def box(ax, x, y, w, h, text, color, ls="-", fill=0.12, fs=9, bold=False):
    import matplotlib.colors as mc
    r, g, b = mc.to_rgb(color)
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", lw=1.6, ls=ls,
                                ec=color, fc=(r, g, b, fill)))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=CH, wrap=True,
            fontweight="bold" if bold else "normal")

def arrow(ax, x1, y1, x2, y2, color=CH, ls="-", text=None, fs=8, off=(0, 0.12)):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color=color, lw=1.4, ls=ls))
    if text:
        ax.text((x1 + x2) / 2 + off[0], (y1 + y2) / 2 + off[1], text, fontsize=fs, ha="center", color=CH)

def zone(ax, x, y, w, h, label, color, ls="--"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", lw=1.2, ls=ls, ec=color, fc="none"))
    ax.text(x + 0.1, y + h - 0.12, label, fontsize=8.5, color=color, va="top", fontweight="bold")

def canvas(w=8, h=6, xlim=10, ylim=7.5):
    fig, ax = plt.subplots(figsize=(w, h)); ax.set_xlim(0, xlim); ax.set_ylim(0, ylim); ax.axis("off")
    return fig, ax

def save(fig, name):
    fig.tight_layout(); fig.savefig(f"/workspace/book/figures/{name}.png", dpi=180); plt.close(fig)
