
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
os.makedirs(OUT, exist_ok=True)

# Paleta e njëtrajtshme
INK, MUTED, GRID = "#1a202c", "#64748b", "#e2e8f0"
BLUE, GREEN, ORANGE, RED, GRAY = "#2563eb", "#16a34a", "#ea580c", "#dc2626", "#94a3b8"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Inter", "DejaVu Sans", "Arial"],
    "font.size": 13, "text.color": INK, "axes.labelcolor": MUTED,
    "xtick.color": INK, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.spines.bottom": False,
    "axes.grid": False, "figure.facecolor": "white", "axes.facecolor": "white",
})


def header(fig, title, subtitle):
    fig.text(0.04, 0.955, title, fontsize=19, fontweight="bold", va="top", ha="left")
    fig.text(0.04, 0.885, subtitle, fontsize=12.5, color=MUTED, va="top", ha="left")


def footer(fig, text):
    fig.text(0.04, 0.02, text, fontsize=10, color=MUTED, ha="left", va="bottom")


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=170, bbox_inches=None)
    plt.close(fig)


def hgrid(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, linewidth=1)
    ax.set_axisbelow(True)


def badge(ax, x, y, text, color):
    ax.text(x, y, text, ha="center", va="center", fontsize=12, fontweight="bold",
            color="white",
            bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.5", fc=color, ec="none"))


# 1 --------------------------------------------------------------------------
def chart_path_search():
    names = ["Dijkstra", "A*", "A* dypalësh"]
    nodes = [549.0, 321.5, 43.5]
    colors = [GRAY, BLUE, GREEN]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.17, right=0.95, top=0.78, bottom=0.22)
    header(fig, "Kërkimi i rrugës: A* dypalësh eksploron 92% më pak nyje",
           "Medium (1000 planetë, 10,000 rrugë), 25 çifte; të tria metodat gjejnë rrugë me kosto identike")
    y = range(len(names))[::-1]
    ax.barh(list(y), nodes, color=colors, height=0.55)
    hgrid(ax, "x")
    ax.set_yticks(list(y))
    ax.set_yticklabels(names, fontsize=14, color=INK)
    ax.set_xlim(0, 700)
    ax.set_xlabel("Nyje të eksploruara (mesatarisht për çift)")
    for yi, v, n in zip(y, nodes, names):
        ax.text(v + 12, yi, f"{v:.1f}", va="center", fontsize=13, fontweight="bold")
        if n != "Dijkstra":
            badge(ax, v + 110, yi, f"-{100 * (1 - v / nodes[0]):.0f}%", GREEN)
    footer(fig, "Burimi: experiments.py, eksperimenti 3 (README, seksioni 10.15)")
    save(fig, "path_search.png")


# 2 --------------------------------------------------------------------------
def chart_schedulers():
    names = ["Greedy", "Gjenetik", "Hybrid"]
    planned = [299, 309, 313]
    secs = [1.55, 4.42, 4.16]
    colors = [GRAY, ORANGE, GREEN]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 5.2))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.74, bottom=0.22, wspace=0.28)
    header(fig, "Skedulimi: Hybrid planifikon 14 misione më shumë se Greedy",
           "Medium, 700 misione, 100 anije; +4.7% misione, por rreth 2.7 herë më shumë kohë")
    bars = a1.bar(names, planned, color=colors, width=0.6)
    hgrid(a1)
    a1.set_ylim(0, 380)
    a1.set_title("Misione të planifikuara (nga 700)", fontsize=13, color=INK, pad=12, loc="left")
    for b, v in zip(bars, planned):
        a1.text(b.get_x() + b.get_width() / 2, v + 6, str(v), ha="center",
                fontsize=14, fontweight="bold")
    badge(a1, 2, 345, "+14 kundrejt Greedy", GREEN)
    bars = a2.bar(names, secs, color=colors, width=0.6)
    hgrid(a2)
    a2.set_ylim(0, 5.4)
    a2.set_title("Koha e skedulimit (sekonda)", fontsize=13, color=INK, pad=12, loc="left")
    for b, v in zip(bars, secs):
        a2.text(b.get_x() + b.get_width() / 2, v + 0.1, f"{v:.2f}s", ha="center",
                fontsize=14, fontweight="bold")
    footer(fig, "Burimi: experiments.py, eksperimenti 2 (medium). Boshti vertikal fillon nga zero.")
    save(fig, "schedulers.png")


# 3 --------------------------------------------------------------------------
def chart_replan():
    events = ["Rrugë e\nbllokuar", "Anije e\nshkatërruar", "Rrugë e\nrrezikshme",
              "Mision\nemergjent", "Defekt\nmekanik"]
    inc = [4.5, 0.9, 2.3, 0.3, 0.7]
    full = [21.6, 18.5, 18.4, 18.2, 18.7]
    speedup = [4.8, 21.5, 8.1, 61.7, 25.0]       # nga README 10.16
    x = list(range(len(events)))
    w = 0.36
    fig, ax = plt.subplots(figsize=(11, 5.6))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.76, bottom=0.25)
    header(fig, "Re-planning inkremental: 11 herë më shpejt në total",
           "Small; vetëm misionet e prekura rillogariten (8.7 ms kundrejt 95.4 ms për 5 ngjarje, 0 shkelje)")
    ax.bar([i - w / 2 for i in x], inc, w, color=GREEN, label="Inkremental")
    ax.bar([i + w / 2 for i in x], full, w, color=GRAY, label="Rillogaritje e plotë")
    hgrid(ax)
    ax.set_yscale("log")
    ax.set_ylim(0.15, 300)
    ax.set_yticks([0.1, 1, 10, 100])
    ax.set_yticklabels(["0.1", "1", "10", "100"])
    ax.set_ylabel("Koha në ms (shkallë logaritmike)")
    ax.set_xticks(x)
    ax.set_xticklabels(events, color=INK)
    for i in x:
        ax.text(i - w / 2, inc[i] * 1.18, f"{inc[i]:g}", ha="center", fontsize=11.5, fontweight="bold")
        ax.text(i + w / 2, full[i] * 1.18, f"{full[i]:g}", ha="center", fontsize=11.5, color=MUTED)
        badge(ax, i, 110, f"{speedup[i]:.1f}x", BLUE)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.01), frameon=False, ncol=2,
              fontsize=12)
    footer(fig, "Burimi: simulation.py (README, seksioni 10.16). Shkalla logaritmike: çdo vijë është 10 herë më lart.")
    save(fig, "replanning.png")


# 4 --------------------------------------------------------------------------
def chart_mcf():
    labels = ["k=5", "k=10", "k=20", "k=None\n(pa pruning)"]
    unmet = [10435.7, 236.9, 0.0, 0.0]
    secs = [0.11, 0.17, 0.24, 2.89]
    cols_q = [RED, ORANGE, GREEN, GREEN]
    cols_t = [BLUE, BLUE, GREEN, GRAY]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 5.4))
    fig.subplots_adjust(left=0.08, right=0.97, top=0.74, bottom=0.25, wspace=0.28)
    header(fig, "Min-Cost Flow: k=20 arrin optimumin 12 herë më shpejt",
           "Medium, 1000 planetë; k = numri i donatorëve më të afërt që shqyrtohen për çdo marrës")
    bars = a1.bar(labels, unmet, color=cols_q, width=0.6)
    hgrid(a1)
    a1.set_ylim(0, 12500)
    a1.set_title("Nevoja e paplotësuar (më pak = më mirë)", fontsize=13, color=INK, pad=12, loc="left")
    for b, v in zip(bars, unmet):
        a1.text(b.get_x() + b.get_width() / 2, v + 250, f"{v:,.0f}", ha="center",
                fontsize=13, fontweight="bold")
    bars = a2.bar(labels, secs, color=cols_t, width=0.6)
    hgrid(a2)
    a2.set_ylim(0, 3.5)
    a2.set_title("Koha (sekonda)", fontsize=13, color=INK, pad=12, loc="left")
    for b, v in zip(bars, secs):
        a2.text(b.get_x() + b.get_width() / 2, v + 0.07, f"{v:.2f}s", ha="center",
                fontsize=13, fontweight="bold")
    badge(a2, 2, 1.25, "k=20: optimum", GREEN)
    footer(fig, "Burimi: experiments.py, eksperimenti 5. Meta-Optimizer e rrit k automatikisht: 10, 20, 40.")
    save(fig, "mcf_k.png")


# 5 --------------------------------------------------------------------------
def chart_pruning():
    names = ["small", "medium"]
    possible = [1831, 51465]
    evaluated = [354, 4166]
    red = [80.7, 91.9]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    fig.subplots_adjust(left=0.13, right=0.96, top=0.74, bottom=0.25)
    header(fig, "Pruning: vetëm 8 deri 19% e kandidatëve vlerësohen",
           "Çifte të mundshme anije-mision që duhen vlerësuar, kundrejt atyre që vlerësohen realisht")
    y = [1, 0]
    for yi, n, p, e, r in zip(y, names, possible, evaluated, red):
        share = e / p * 100
        ax.barh(yi, 100, color=GRID, height=0.5)
        ax.barh(yi, share, color=GREEN, height=0.5)
        ax.text(share + 1, yi, f"vlerësuar {e:,} nga {p:,}", va="center", fontsize=12)
        badge(ax, 92, yi, f"-{r:.1f}%", BLUE)
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=14, color=INK)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel("Pjesa e hapësirës së kërkimit që vlerësohet (e gjelbër)")
    footer(fig, "Burimi: experiments.py, eksperimenti 9. Reduktimi rritet me madhësinë e problemit.")
    save(fig, "pruning.png")


# 6 --------------------------------------------------------------------------
def chart_failures():
    names = ["small\n(130 misione)", "medium\n(700 misione)"]
    done = [58, 299]
    impossible = [40, 76]
    compet = [32, 325]
    fig, ax = plt.subplots(figsize=(10.5, 5))
    fig.subplots_adjust(left=0.17, right=0.96, top=0.75, bottom=0.30)
    header(fig, "Pse dështojnë misionet: në medium kryesisht nga konkurrenca për anijet",
           "Greedy top_k=10; 'e pamundur' = dështon edhe me të gjitha anijet të lira")
    y = [1, 0]
    for yi, d, i, c in zip(y, done, impossible, compet):
        tot = d + i + c
        parts = [(d, GREEN, "Planifikuar"), (i, GRAY, "E pamundur (afat, ngarkesë, karburant)"),
                 (c, ORANGE, "Konkurrencë për anijet")]
        left = 0
        for v, col, _ in parts:
            ax.barh(yi, v / tot * 100, left=left, color=col, height=0.55)
            if v / tot > 0.07:
                ax.text(left + v / tot * 50, yi, f"{v}", ha="center", va="center",
                        color="white", fontsize=14, fontweight="bold")
            left += v / tot * 100
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=13.5, color=INK)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (GREEN, GRAY, ORANGE)]
    ax.legend(handles, ["Planifikuar", "E pamundur (afat, ngarkesë, karburant)",
                        "Konkurrencë për anijet"], loc="upper center",
              bbox_to_anchor=(0.45, -0.12), ncol=3, frameon=False, fontsize=11)
    footer(fig, "Burimi: experiments.py, eksperimenti 11. Në medium 81% e dështimeve janë nga konkurrenca.")
    save(fig, "failures.png")


if __name__ == "__main__":
    chart_path_search()
    chart_schedulers()
    chart_replan()
    chart_mcf()
    chart_pruning()
    chart_failures()
    print("Grafikët u ruajtën në", os.path.abspath(OUT))
