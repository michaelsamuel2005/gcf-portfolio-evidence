"""The three figures of Part B, drawn from the result tables.

Colour follows the group in every figure: blue for projects in one country, orange for projects in more than one.
Text is never coloured; names are written in a legend or beside the marks, so no figure depends on colour alone.
The titles are passed in by the caller, which words them from the results.
"""
from __future__ import annotations

import math
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")                    # draw to files; no window is needed
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import ticker  # noqa: E402

from .survival import at_risk  # noqa: E402
from .timing import GROUP_NAMES, MULTI  # noqa: E402

INK, SOFT_INK, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#257de0", "#f47230"
COLOURS = {GROUP_NAMES[0]: BLUE, GROUP_NAMES[1]: ORANGE}
YEAR = 365
DASHED = (0, (6, 4))
STYLE = {"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": INK,
         "axes.edgecolor": GRID, "xtick.color": SOFT_INK, "ytick.color": SOFT_INK, "axes.titlesize": 12,
         "axes.titleweight": "bold", "axes.titlelocation": "left", "figure.dpi": 100, "savefig.dpi": 200,
         "axes.spines.top": False, "axes.spines.right": False, "lines.solid_capstyle": "round",
         "lines.solid_joinstyle": "round"}
SOURCE = "Source: Green Climate Fund open data. Independent practice analysis, not an official assessment."


def _finish(fig, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor="white", metadata={"Software": None})      # no version stamp inside the file
    plt.close(fig)
    return path


def _wrap(text: str, width: int) -> str:
    return textwrap.fill(text, width, break_long_words=False)


def _headline(ax, title: str, subtitle: str) -> None:
    """A bold title of at most two lines with a grey line under it that says what is plotted."""
    title = _wrap(title, 66)
    ax.set_title(title, pad=26)
    ax.text(0, 1.035, subtitle, transform=ax.transAxes, fontsize=9.5, color=SOFT_INK)


def _quiet(ax, grid_axis: str) -> None:
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def first_payment_curves(curves: pd.DataFrame, frame: pd.DataFrame, cutoff, path: Path, title: str,
                         years: int = 4) -> Path:
    """Share of projects with a first payment against days since approval, one stepped line per group."""
    last_day = years * YEAR
    marks = [YEAR * k for k in range(years + 1)]
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(9, 6.0))
        fig.subplots_adjust(left=0.085, right=0.965, top=0.85, bottom=0.235)
        at_year = {}
        for group, colour in COLOURS.items():
            c = curves[(curves["group"] == group) & (curves["day"] <= last_day)]
            if c.empty:
                continue
            days = np.append(c["day"].to_numpy(), last_day)
            paid = np.append(c["share_paid"].to_numpy(), c["share_paid"].iloc[-1]) * 100
            low = np.append(1 - c["upper"].to_numpy(), 1 - c["upper"].iloc[-1]) * 100
            high = np.append(1 - c["lower"].to_numpy(), 1 - c["lower"].iloc[-1]) * 100
            ax.fill_between(days, low, high, step="post", color=colour, alpha=0.10, linewidth=0)
            ax.step(days, paid, where="post", color=colour, linewidth=1.8,
                    label=f"{group} ({int(c['at_risk'].iloc[0])} projects)")
            at_year[group] = float(c[c["day"] <= YEAR]["share_paid"].iloc[-1] * 100)
        ax.axvline(YEAR, color=SOFT_INK, linewidth=1.1, linestyle=DASHED, zorder=1)
        for group, value in at_year.items():
            above = value == max(at_year.values()) and len(at_year) > 1
            ax.plot([YEAR], [value], marker="o", markersize=7, color=COLOURS[group], markeredgecolor="white",
                    markeredgewidth=1.5, zorder=5)
            ax.annotate(f"{value:.0f}% within a year", (YEAR, value), xytext=(-9, 7) if above else (9, -7),
                        textcoords="offset points", ha="right" if above else "left",
                        va="bottom" if above else "top", fontsize=10, color=INK)
        ax.set_xlim(0, last_day)
        ax.set_ylim(0, 100)
        ax.set_xticks(marks)
        labels = ax.set_xticklabels(["Approval"] + [f"{mark:,} days\n({k} year{'s' if k > 1 else ''})"
                                                    for k, mark in enumerate(marks) if k])
        labels[0].set_horizontalalignment("left")
        labels[-1].set_horizontalalignment("right")
        ax.set_yticks(range(0, 101, 20))
        ax.set_yticklabels([f"{v}%" for v in range(0, 101, 20)])
        _quiet(ax, "y")
        ax.set_ylabel("Projects with a first payment")
        _headline(ax, title, "Share of projects with a first payment, by days since Board approval "
                             "(Kaplan-Meier estimate with 95% band)")
        ax.legend(loc="lower right", frameon=False, fontsize=10, handlelength=1.8)
        waiting = "; ".join(
            f"{name.lower()} " + ", ".join(str(n) for n in at_risk(frame.loc[frame[MULTI] == value, "days"], marks))
            for value, name in GROUP_NAMES.items())
        cutoff = pd.Timestamp(cutoff)
        notes = [f"Projects still waiting and observed at approval and after "
                 f"{', '.join(str(k) for k in range(1, years))} and {years} years: {waiting}.",
                 f"Waiting is counted up to {cutoff.day} {cutoff:%B %Y}. {SOURCE}"]
        fig.text(0.085, 0.025, "\n".join(_wrap(note, 124) for note in notes), fontsize=8.5, color=SOFT_INK,
                 va="bottom", linespacing=1.5)
        return _finish(fig, path)


def hazard_ratios(models: pd.DataFrame, model: str, path: Path, title: str) -> Path:
    """The ratios of one model with their 95% intervals on a ratio scale, with the figures written beside them."""
    rows = models[models["model"] == model].reset_index(drop=True)
    height = 0.52 * max(len(rows), 3) + 2.0
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(9, height))
        fig.subplots_adjust(left=0.45, right=0.76, top=1 - 0.95 / height, bottom=1.0 / height)
        positions = np.arange(len(rows))[::-1]
        for y, r in zip(positions, rows.to_dict("records")):
            ax.plot([r["lower"], r["upper"]], [y, y], color=BLUE, linewidth=1.8)
            ax.plot([r["ratio"]], [y], marker="o", markersize=7.5, color=BLUE, markeredgecolor="white",
                    markeredgewidth=1.5)
            ax.text(1.05, y, f"{r['ratio']:.2f}  ({r['lower']:.2f} to {r['upper']:.2f})",
                    transform=ax.get_yaxis_transform(), va="center", ha="left", fontsize=9.5, color=INK)
        ax.axvline(1, color=SOFT_INK, linewidth=1.1, linestyle=DASHED, zorder=0)
        ax.set_xscale("log")
        low = min(0.25, rows["lower"].min() * 0.9) if len(rows) else 0.25
        high = max(2.5, rows["upper"].max() * 1.1) if len(rows) else 2.5
        ax.set_xlim(low, high)
        ticks = [t for t in (0.125, 0.25, 0.5, 1, 2, 4, 8) if low <= t <= high]
        ax.xaxis.set_major_locator(ticker.FixedLocator(ticks))
        ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda value, _: f"{value:g}"))
        ax.xaxis.set_minor_locator(ticker.NullLocator())
        ax.set_yticks(positions)
        ax.set_yticklabels([_wrap(label, 46) for label in rows["label"]], fontsize=9.5, color=INK)
        ax.set_ylim(-0.7, len(rows) - 0.3)
        _quiet(ax, "x")
        ax.spines["left"].set_visible(False)
        ax.set_xlabel("Daily rate of first payment, relative to the group in brackets\n"
                      "below 1: paid later     above 1: paid sooner", fontsize=9.5, color=SOFT_INK)
        ax.text(1.05, len(rows) - 0.3, "Ratio (95% interval)", transform=ax.get_yaxis_transform(), fontsize=9,
                color=SOFT_INK, va="bottom")
        fig.text(0.02, 1 - 0.32 / height, _wrap(title, 80), fontsize=12, fontweight="bold", color=INK)
        fig.text(0.02, 1 - 0.60 / height, "Hazard ratios from one Cox model that compares projects within approval "
                                          "periods. Each row holds the other rows constant.", fontsize=9.5,
                 color=SOFT_INK)
        fig.text(0.02, 0.12 / height, SOURCE, fontsize=8.5, color=SOFT_INK)
        return _finish(fig, path)


def medians_by_period(groups: pd.DataFrame, path: Path, title: str) -> Path:
    """Estimated median wait of each group in each approval period, with its 95% interval."""
    rows = groups[groups["period"] != "All periods"]
    periods = sorted(rows["period"].unique())
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(9, 5.4))
        fig.subplots_adjust(left=0.085, right=0.97, top=0.86, bottom=0.15)
        top = 0.0
        for shift, (group, colour) in zip((-0.11, 0.11), COLOURS.items()):
            part = rows[rows["group"] == group].set_index("period").reindex(periods)
            x = np.arange(len(periods)) + shift
            for xi, r in zip(x, part.to_dict("records")):
                if not math.isfinite(r["km_median"]):
                    continue
                lower = r["km_median_lower"] if math.isfinite(r["km_median_lower"]) else r["km_median"]
                upper = r["km_median_upper"] if math.isfinite(r["km_median_upper"]) else r["km_median"]
                top = max(top, upper)
                ax.plot([xi, xi], [lower, upper], color=colour, linewidth=1.8)
                median = r["km_median"]
                ax.annotate(f"{median:,.0f}" if median == int(median) else f"{median:,.1f}", (xi, median),
                            xytext=(9 if shift > 0 else -9, 0),
                            textcoords="offset points", ha="left" if shift > 0 else "right", va="center",
                            fontsize=10, color=INK)
            ax.plot(x, part["km_median"], linestyle="none", marker="o", markersize=8, color=colour,
                    markeredgecolor="white", markeredgewidth=1.5, label=group, zorder=4)
        ax.set_xticks(range(len(periods)))
        ax.set_xticklabels([f"Approved {period}" for period in periods])
        ax.set_xlim(-0.5, len(periods) - 0.5)
        ax.set_ylim(0, max(top * 1.08, 100))
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda value, _: f"{value:,.0f}"))
        _quiet(ax, "y")
        ax.set_ylabel("Days from approval to first payment")
        _headline(ax, title, "Estimated median days to first payment (Kaplan-Meier) with 95% interval, by "
                             "approval period")
        ax.legend(loc="upper right", frameon=False, fontsize=10)
        fig.text(0.085, 0.03, SOURCE, fontsize=8.5, color=SOFT_INK)
        return _finish(fig, path)
