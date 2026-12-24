"""The two charts used in the README and docs/mlops.md."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

from ..config import ROOT  # noqa: E402

RED, INK, GREY, PALE = "#DA291C", "#1A1A1A", "#8C8C8C", "#E9E9E9"
IMAGES = ROOT / "docs" / "images"


def _style() -> None:
    for font in (ROOT / "assets" / "fonts").glob("*.ttf"):
        font_manager.fontManager.addfont(font)
    plt.rcParams.update({"font.family": "Jost", "font.size": 15, "axes.spines.top": False, "text.color": INK,
                         "axes.spines.right": False, "axes.spines.left": False, "axes.edgecolor": "#BBBBBB",
                         "axes.axisbelow": True, "xtick.color": INK, "ytick.color": "#555555"})


def _titles(fig, title: str, subtitle: str) -> None:
    fig.text(0.04, 0.925, title, fontsize=23, fontweight="bold")
    fig.text(0.04, 0.862, subtitle, fontsize=14.5, color="#555555")


def drift(records: list[dict], without: list[dict]) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.6), sharey=True)
    fig.subplots_adjust(left=0.07, right=0.97, top=0.70, bottom=0.10, wspace=0.12)
    panels = ((without, "Without the recent rate"), (records, "With the recent rate"))
    for ax, (rows, name) in zip(axes, panels, strict=True):
        x = range(len(rows))
        expected = [100 * r["exam"]["predicted_share"] for r in rows]
        actual = [100 * r["exam"]["actual_share"] for r in rows]
        ax.fill_between(x, actual, expected, color=RED, alpha=0.10, linewidth=0)
        ax.plot(x, expected, color=RED, linewidth=3.2, solid_capstyle="round")
        ax.plot(x, actual, color=INK, linewidth=3.2, solid_capstyle="round")
        alarms = [i for i, r in enumerate(rows) if r["alerts"]]
        ax.scatter(alarms, [expected[i] for i in alarms], s=110, color="white", edgecolor=RED, linewidth=3, zorder=3)
        ax.set_title(name, loc="left", fontsize=17, fontweight="bold", pad=30)
        note = f"{len(alarms)} monthly alarms" if alarms else "No alarms"
        ax.text(0, 1.035, note, transform=ax.transAxes, color=RED if alarms else "#555555", fontsize=14)
        ax.text(1, expected[1] + 0.8, "Expected", color=RED, fontweight="bold")
        ax.text(1, actual[1] - 1.5, "Actual", color=INK, fontweight="bold")
        ax.set_xticks(list(x), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov",
                                "Dec"][: len(rows)])
        ax.set_ylim(0, 16)
        ax.set_yticks([0, 5, 10, 15], ["0%", "5%", "10%", "15%"])
        ax.grid(axis="y", color=PALE)
        ax.tick_params(length=0)
    _titles(fig, "Long delays got rarer in 2026. Did the model notice?",
            "Share of delays lasting 15 minutes or more, over the three months up to each point. Circles are alarms.")
    fig.savefig(IMAGES / "model-drift.png", dpi=130, facecolor="white")
    plt.close(fig)


def risk_groups(groups: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(11, 5.4))
    fig.subplots_adjust(left=0.04, right=0.97, top=0.76, bottom=0.12)
    actual = [100 * g["actual"] for g in groups]
    expected = [100 * g["expected"] for g in groups]
    ax.bar(range(5), actual, color=RED, width=0.65)
    ax.scatter(range(5), expected, s=130, color="white", edgecolor=INK, linewidth=2.6, zorder=3)
    for i, value in enumerate(actual):
        inside = value > 3
        ax.text(i, value / 2 if inside else expected[i] + 1.6, f"{value:.0f}%", ha="center", va="center",
                color="white" if inside else INK, fontweight="bold", fontsize=17)
    ax.set_xticks(range(5), ["Lowest risk", "Low", "Middle", "High", "Highest risk"])
    ax.set_yticks([])
    ax.tick_params(length=0)
    _titles(fig, "The delays it worries about really do last longer",
            "Share of 2026 delays that lasted 15 minutes or more, by predicted risk. Dots show the prediction.")
    fig.savefig(IMAGES / "model-risk.png", dpi=130, facecolor="white")
    plt.close(fig)


def draw(results: dict, records: list[dict]) -> None:
    _style()
    drift(records, results["replay_without_recent_rate"])
    risk_groups(results["confirm_groups"])
