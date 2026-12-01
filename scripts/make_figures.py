"""Draw the README chart: hot places by month, and how many of them are cheap.

Uses the same thresholds as the planner: hot is a monthly mean of 24 °C or
more (and not a very wet month, over 200 mm), cheap is the $ band (everyday
prices under 45% of the US level, World Bank).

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
from wonderlust.planner import HOT_FROM, MONTHS, WET_MONTH_MM, price_band  # noqa: E402

ACCENT, GREY, INK, MUTED = "#B5302F", "#9AA0A6", "#1E2A32", "#5B6770"


def main():
    dests = load_destinations()
    hot = [[d for d in dests if d.temp_c[i] >= HOT_FROM and d.rain_mm[i] <= WET_MONTH_MM]
           for i in range(12)]
    cheap = [sum(price_band(d) == "$" for d in month) for month in hot]
    total = [len(month) for month in hot]
    pricier = [t - c for t, c in zip(total, cheap)]
    jan, aug = 0, 7

    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=200)
    x = [m[:3] for m in MONTHS]
    ax.bar(x, cheap, color=ACCENT, width=0.72)
    ax.bar(x, pricier, bottom=cheap, color=GREY, width=0.72)
    for i, (c, t) in enumerate(zip(cheap, total)):
        ax.text(i, c / 2, str(c), ha="center", va="center", fontsize=9, color="white", fontweight="bold")
        ax.text(i, t + 2, str(t), ha="center", va="bottom", fontsize=9, color=MUTED)

    ax.text(len(x) - 0.4, cheap[-1] / 2, "hot and cheap", ha="left", va="center", fontsize=9.5, color=ACCENT)
    ax.text(len(x) - 0.4, cheap[-1] + pricier[-1] / 2, "hot, pricier", ha="left", va="center",
            fontsize=9.5, color=MUTED)

    ax.set_xlim(-0.6, len(x) + 1.1)
    ax.set_ylim(0, max(total) * 1.12)
    ax.tick_params(colors=MUTED, length=0, labelsize=10)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#D5DCE1")
    ax.set_yticks([])

    fig.suptitle("Summer doubles the hot places, but not the cheap ones", x=0.04, y=0.965, ha="left",
                 fontsize=15, fontweight="bold", color=INK)
    ax.set_title(f"Of Wonderlust's {len(dests)} places, how many average {HOT_FROM:.0f} °C or more (and aren't "
                 f"too wet) each month.\n{total[jan]} in January, {total[aug]} in August, but the cheap ones only go "
                 f"from {cheap[jan]} to {cheap[aug]}.", loc="left", fontsize=10, color=MUTED, pad=14)
    fig.text(0.04, 0.02, "Sources: NASA POWER long-term monthly climate averages; World Bank price level "
             "ratio (PA.NUS.PRVT.PLI), cheap = under 45% of US prices.", fontsize=8, color=MUTED)
    fig.subplots_adjust(left=0.04, right=0.98, top=0.8, bottom=0.12)
    out = ROOT / "figures" / "hot_and_cheap_by_month.png"
    fig.savefig(out)
    print("Saved", out.relative_to(ROOT))
    print("hot:", total)
    print("cheap:", cheap)


if __name__ == "__main__":
    main()
