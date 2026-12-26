"""Draws the animations and overview figures of the README."""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
from scipy.ndimage import uniform_filter

from sugarlib.backtest.engine import event_window
from sugarlib.dataset import build_panel, load_prices, root_mean_square
from sugarlib.plotting import BLUE, FIGURES, GREY, INK, MUTED, ORANGE, save, set_style
from sugarlib.radar.harvest import detect_cuts, remove_scene_shocks, to_db
from sugarlib.strategy import run_strategy

ROOT = Path(__file__).resolve().parents[1]
MAP_YEAR = 2019            # first season after calibration, and the one the radar follows best


def write_gif(frames: list, name: str, duration: int, hold: int) -> None:

    """
    Saves the frames with a shared palette. The last frame is held longer.
    """

    width = 1000
    frames = [f.resize((width, round(f.height * width / f.width)), Image.Resampling.LANCZOS) for f in frames]
    sample = Image.new("RGB", (width, 2 * frames[0].height))
    sample.paste(frames[len(frames) // 3], (0, 0))
    sample.paste(frames[-1], (0, frames[0].height))
    palette = sample.quantize(255, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    frames[0].save(FIGURES / f"{name}.gif", save_all=True, append_images=frames[1:], loop=0, optimize=True,
                   duration=[duration] * (len(frames) - 1) + [hold])


def to_image(fig) -> Image.Image:

    fig.canvas.draw()
    image = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3].copy())
    plt.close(fig)

    return image


def load_film() -> dict:

    """
    Detailed images of one chip, the cut fields and the share of its cane cut so far.
    """

    with np.load(ROOT / "data/raw/film.npz") as f:
        cane, dates = f["cane"], pd.DatetimeIndex(f["dates"])
        db = to_db(np.array([uniform_filter(image, 3) for image in f["vh"]]))

    land = ~cane & (np.median(db, axis=0) > -20.0)
    fields = remove_scene_shocks(db[:, cane], np.median(db[:, land], axis=1))
    confirmed, candidates = detect_cuts(fields, dates, drop_db=2.0)
    cut = np.zeros(db.shape, dtype=bool)
    cut[:, cane] = np.cumsum(confirmed, axis=0) > 0
    cut[-1, cane] |= candidates[-1]

    return {"db": db, "cut": cut, "cane": cane, "dates": dates, "share": cut[:, cane].mean(axis=1)}


def draw_radar(ax, db: np.ndarray, cut: np.ndarray = None) -> None:

    ax.imshow(db, cmap="gray", vmin=-22, vmax=-10)
    if cut is not None:
        overlay = np.zeros((*cut.shape, 4))
        overlay[cut] = plt.matplotlib.colors.to_rgba(ORANGE, 0.75)
        ax.imshow(overlay)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    ax.spines[:].set_visible(False)


def field_film(film: dict) -> None:

    """
    One season over a single chip: raw radar, detected cuts and the running total.
    """

    frames = []
    for i in range(3, len(film["dates"])):
        fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.7), width_ratios=[1, 1, 1.05])
        draw_radar(axes[0], film["db"][i])
        draw_radar(axes[1], film["db"][i], film["cut"][i])
        axes[0].set_title("What the radar sees")
        axes[1].set_title("Fields detected as cut")
        axes[2].plot(film["dates"][3:i + 1], 100 * film["share"][3:i + 1], color=ORANGE, linewidth=2.5)
        axes[2].scatter(film["dates"][i], 100 * film["share"][i], color=ORANGE, s=45, zorder=3)
        axes[2].set(xlim=(film["dates"][3], film["dates"][-1]), ylim=(-1, 100))
        axes[2].set_xticks(pd.to_datetime([f"2019-{m:02d}-01" for m in (3, 5, 7, 9, 11)]),
                           ["Mar", "May", "Jul", "Sep", "Nov"])
        axes[2].set_title("Cane cut so far (%)")
        fig.suptitle(f"{film['dates'][i]:%d %B %Y}", x=0.01, ha="left", fontsize=16, fontweight="bold")
        fig.tight_layout()
        frames.append(to_image(fig))
    write_gif(frames, "field_film", 450, 2500)


def before_after(film: dict) -> None:

    """
    A harvest darkens single fields, whereas a change in moisture shifts the whole image.
    """

    dates = film["dates"]
    picks = [("2019-04-26", "Before the harvest"), ("2019-07-19", "Cut fields turn dark"),
             ("2019-10-23", "The whole scene brightens")]
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.8))
    for ax, (date, title) in zip(axes, picks):
        draw_radar(ax, film["db"][dates.get_loc(date)])
        ax.set_title(title)
        ax.set_xlabel(f"{pd.Timestamp(date):%d %B %Y}")
    save("before_after")
    plt.close()


def load_map() -> tuple:

    cells = pd.read_csv(ROOT / "data/processed/cane_cells.csv")
    chips = pd.read_csv(ROOT / "data/processed/chips.csv")
    with np.load(ROOT / "data/processed/chip_cut_shares.npz") as f:
        ends, share, used = pd.DatetimeIndex(f["fortnight_end"]), f["values"][..., 0], f["chip"]
    season = ends.year == MAP_YEAR

    return cells[cells["cane_share"] > 0.005], chips.loc[used], ends[season], share[:, season]


def draw_map(ax, cells: pd.DataFrame, chips: pd.DataFrame, share: np.ndarray, size: float = 34):

    ax.scatter(cells["lon"], cells["lat"], color="#e3e3e3", s=5, marker="s", linewidth=0)
    points = ax.scatter(chips["lon"], chips["lat"], c=100 * share, cmap="YlOrBr", vmin=-15, vmax=100, s=size,
                        edgecolor="#8a8a8a", linewidth=0.4)
    ax.set(xlim=(-59, -44.5), ylim=(-25.4, -11.85), aspect=1.07, xticks=[], yticks=[])
    ax.grid(False)
    ax.spines[:].set_visible(False)

    return points


def harvest_map() -> None:

    """
    The harvest across the Centre-South, with the radar estimate against the official crush.
    """

    cells, chips, ends, share = load_map()
    panel = build_panel().reindex(ends)
    cumulative = np.minimum(share.cumsum(axis=1), 1.0)
    frames = []
    for i, end in enumerate(ends):
        fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.4), width_ratios=[1, 1.15])
        points = draw_map(axes[0], cells, chips, cumulative[:, i])
        bar = fig.colorbar(points, ax=axes[0], orientation="horizontal", fraction=0.04, pad=0.02,
                           boundaries=np.linspace(0, 100, 101), ticks=[0, 50, 100])
        bar.set_label("Cane cut so far (%)")
        x = np.arange(len(ends))
        axes[1].bar(x[:i + 1], panel["crush"].iloc[:i + 1], color=GREY, width=0.7, label="Official crush")
        axes[1].plot(x[:i + 1], panel["radar"].iloc[:i + 1], color=BLUE, marker="o", label="Radar estimate")
        axes[1].set(xlim=(-0.7, len(ends) - 0.3), ylim=(0, 68))
        axes[1].set_xticks(x[::2], [f"{d:%b}" for d in ends[::2]])
        axes[1].grid(axis="x", visible=False)
        axes[1].set_title("Million tonnes per fortnight")
        axes[1].legend(loc="upper right", ncol=2)
        fig.suptitle(f"Harvest up to {end:%d %B %Y}", x=0.01, ha="left", fontsize=16, fontweight="bold")
        fig.tight_layout()
        frames.append(to_image(fig))
    write_gif(frames, "harvest_map", 700, 3000)


def trade_chart(trades: pd.DataFrame) -> None:

    """
    Net return of every trade in order.
    """

    active = trades[trades["position"] != 0.0]
    x, y = np.arange(len(active)), 100 * active["net_return"].to_numpy()
    colours = np.where(y > 0, BLUE, ORANGE)
    plt.figure(figsize=(11, 4.6))
    plt.bar(x, y, color=colours, width=0.72)
    plt.axhline(0, color=MUTED, linewidth=1)
    years = active["event_date"].dt.year.to_numpy()
    first = [int(np.argmax(years == year)) for year in np.unique(years)]
    plt.xticks(first, np.unique(years))
    plt.grid(axis="x", visible=False)
    plt.ylabel("Return after costs (%)")
    plt.title(f"Every trade: {np.sum(y > 0)} winners (blue), {np.sum(y <= 0)} losers (orange)")
    save("trades")
    plt.close()


def overview(film: dict, trades: pd.DataFrame) -> None:

    """
    The four steps of the idea and how each one turned out.
    """

    panel, prices = build_panel(), load_prices()
    events = panel.dropna(subset=["surprise"])
    events = events.join(pd.DataFrame([event_window(prices, d) for d in events["event_date"]], index=events.index))
    events = events[events["roll"] == False]  # noqa: E712

    fig, axes = plt.subplots(1, 4, figsize=(17, 5.6))
    draw_radar(axes[0], film["db"][-1], film["cut"][-1])
    cells, chips, _, share = load_map()
    draw_map(axes[1], cells, chips, np.minimum(share.sum(axis=1), 1.0), size=20)

    errors = [root_mean_square(trades["surprise"]), root_mean_square(trades["estimate"] - trades["crush"])]
    axes[2].bar(["Analysts", "Radar\nmodel"], errors, color=[GREY, BLUE], width=0.6)
    for i, v in enumerate(errors):
        axes[2].text(i, v + 0.1, f"{v:.1f}", ha="center", color=INK, fontsize=15, fontweight="bold")
    axes[2].set_ylim(0, 6)
    axes[2].grid(axis="x", visible=False)
    axes[2].set_ylabel("Typical error (Mt)")

    wealth = 100 * ((1 + trades["net_return"]).cumprod() - 1)
    axes[3].fill_between(trades["event_date"], wealth, step="post", color=ORANGE, alpha=0.25, linewidth=0)
    axes[3].step(trades["event_date"], wealth, where="post", color=ORANGE, linewidth=2.5)
    axes[3].set_xticks(pd.to_datetime(["2020", "2022", "2024", "2026"]), ["2020", "2022", "2024", "2026"])
    axes[3].set_ylabel("Cumulative return (%)")

    steps = [("1  See the cut", "Works: cut fields stand out"), ("2  Add it up", "Rough: follows the season"),
             ("3  Beat the analysts", "Fails: far less accurate"),
             ("4  Trade the gap", f"Loses: {wealth.iloc[-1]:.0f}% after costs")]
    for ax, (title, verdict) in zip(axes, steps):
        ax.set_box_aspect(1)
        ax.set_title(f"{title}\n", fontsize=16)
        ax.text(0, 1.02, verdict, transform=ax.transAxes, color=MUTED, fontsize=13)
    save("overview")
    plt.close()


if __name__ == "__main__":
    set_style()
    parts = sys.argv[1:] or ["film", "map", "still"]
    if "map" in parts:
        harvest_map()
    if "film" in parts:
        field_film(load_film())
    if "still" in parts:
        results = run_strategy(build_panel(), load_prices())
        before_after(load_film())
        trade_chart(results)
        overview(load_film(), results)
