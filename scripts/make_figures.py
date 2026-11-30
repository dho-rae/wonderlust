"""Draw the README chart from data/destinations.csv.

Run:  python scripts/make_figures.py   (needs matplotlib)
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from wonderlust.data import load_destinations  # noqa: E402
from wonderlust.planner import MONTHS  # noqa: E402

ACCENT, GREY, INK, MUTED = "#B5302F", "#9AA0A6", "#1E2A32", "#5B6770"


def main():
    dests = load_destinations()
    counts = [sum(m in d.hot_months and m in d.low_budget_months for d in dests)
              for m in MONTHS]
    never = sum(not (d.hot_months & d.low_budget_months) for d in dests)
    peak = max(counts)

    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=200)
    colours = [ACCENT if c == peak else GREY for c in counts]
    bars = ax.bar([m[:3] for m in MONTHS], counts, color=colours, width=0.72)
    for bar, c in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width() / 2, c + 0.3, str(c), ha="center",
                va="bottom", fontsize=10, color=INK)

    ax.set_ylim(0, peak + 3)
    ax.set_ylabel("Destinations (of 89)", color=MUTED, fontsize=10)
    ax.tick_params(colors=MUTED, length=0, labelsize=10)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#D5DCE1")
    ax.set_yticks([])

    fig.suptitle("Sun and savings rarely coincide", x=0.06, ha="left",
                 fontsize=16, fontweight="bold", color=INK)
    ax.set_title(f"Destinations that are both hot and in their low-cost season, by month. "
                 f"{never} of {len(dests)} never are.", loc="left", fontsize=10.5, color=MUTED)
    fig.text(0.06, 0.02, "Source: Wonderlust destination data (hand-compiled for the "
             "BU CS521 project, 2024).", fontsize=8.5, color=MUTED)
    fig.subplots_adjust(left=0.06, right=0.98, top=0.82, bottom=0.12)
    out = ROOT / "figures" / "hot_and_cheap_by_month.png"
    fig.savefig(out)
    print("Saved", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
