"""
The course's plotting style with darker colours, because its pastel lines are hard to tell apart on white.
"""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager

from codelib.visualization.layout import DefaultStyle

FIGURES = Path(__file__).resolve().parents[1] / "figures"
BLUE, ORANGE, GREY, INK, MUTED = "#257de0", "#f47230", "#b4b4b4", "#191919", "#666666"


def set_style() -> None:

    """
    Applies the course style, then overrides font, grid and colours.
    """

    DefaultStyle(plot_size=(10, 5), font_size=12.0)
    installed = set(font_manager.get_font_names())
    plt.rc("font", family=[f for f in ("Arial", "Liberation Sans", "DejaVu Sans") if f in installed][0])
    plt.rc("axes", prop_cycle=plt.cycler(color=[BLUE, ORANGE, GREY]), titlesize=13, titleweight="bold",
           titlelocation="left", labelcolor=MUTED, edgecolor="#c2c2c2", xmargin=0.03, ymargin=0.05)
    plt.rc("axes.spines", top=False, right=False)
    plt.rc("grid", color="#e7e7e7", linestyle="-")
    plt.rc("xtick", color=MUTED)
    plt.rc("ytick", color=MUTED)
    plt.rc("legend", frameon=False, fontsize=11)
    plt.rc("figure", figsize=(10, 5))


def save(name: str) -> None:

    """
    Saves the current figure to ``figures``.
    """

    FIGURES.mkdir(exist_ok=True)
    plt.tight_layout()
    plt.savefig(FIGURES / f"{name}.png", dpi=160, format="png")
