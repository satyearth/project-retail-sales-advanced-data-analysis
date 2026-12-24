"""Consistent, colorblind-safe publication design system for Matplotlib, Seaborn, and Plotly."""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import seaborn as sns

# Clean, accessible corporate-editorial palette (high contrast on white background)
PALETTE = {
    "primary": "#1B4965",      # Deep slate navy
    "secondary": "#2A9D8F",    # Teal
    "accent": "#E76F51",       # Warm terracotta (alerts / losses / highlights)
    "warning": "#E9C46A",      # Soft ochre
    "neutral": "#6C757D",      # Muted gray
    "dark": "#1D2D3A",         # Charcoal ink
    "light_bg": "#F8F9FA",     # Subtle grid/panel tint
    "grid": "#E5E7EB",         # Hairline grid
    "positive": "#1E8449",     # Accessible forest green
    "negative": "#C0392B",     # Accessible crimson
}

CATEGORICAL_COLORS = [
    "#1B4965",
    "#2A9D8F",
    "#E76F51",
    "#5FA8D3",
    "#8E6C88",
    "#D99B26",
    "#4A7C59",
    "#6C757D",
]


def apply_chart_theme() -> None:
    """Apply uniform clean minimal styling across Matplotlib and Seaborn."""
    sns.set_theme(style="whitegrid", context="notebook")
    mpl.rcParams.update(
        {
            "figure.figsize": (11, 6),
            "figure.dpi": 120,
            "savefig.dpi": 180,
            "savefig.bbox": "tight",
            "savefig.facecolor": "white",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.8,
            "axes.titlesize": 14,
            "axes.titleweight": "bold",
            "axes.titlepad": 12,
            "axes.labelsize": 11,
            "axes.labelcolor": PALETTE["dark"],
            "xtick.color": "#334155",
            "ytick.color": "#334155",
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "grid.color": PALETTE["grid"],
            "grid.linewidth": 0.7,
            "grid.alpha": 0.9,
            "legend.frameon": True,
            "legend.facecolor": "white",
            "legend.edgecolor": "#E2E8F0",
            "legend.fontsize": 9.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.family": "DejaVu Sans",
        }
    )


def format_currency_axis(ax: plt.Axes, axis: str = "y", symbol: str = "$") -> None:
    """Format numeric ticks cleanly in exact / K / M currency units without collisions."""
    def _fmt(val: float, _pos: int) -> str:
        abs_val = abs(val)
        sign = "-" if val < 0 else ""
        if abs_val >= 1_000_000:
            scaled = f"{abs_val / 1_000_000:.1f}".rstrip("0").rstrip(".")
            return f"{sign}{symbol}{scaled}M"
        if abs_val >= 10_000:
            return f"{sign}{symbol}{abs_val / 1_000:.0f}K"
        return f"{sign}{symbol}{abs_val:,.0f}"

    formatter = mpl.ticker.FuncFormatter(_fmt)
    if axis == "y":
        ax.yaxis.set_major_formatter(formatter)
    else:
        ax.xaxis.set_major_formatter(formatter)


def add_source_footer(fig: plt.Figure, text: str = "Source: DataCo Smart Supply Chain Dataset (CC BY 4.0)") -> None:
    """Add a subtle source attribution line at the bottom-left of a figure."""
    fig.text(0.01, -0.02, text, fontsize=8.5, color=PALETTE["neutral"], style="italic")


def save_figure(fig: plt.Figure, output_path: Path, source_note: str | None = None) -> Path:
    """Save figure with consistent resolution, padding, and source footer."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if source_note is not None:
        add_source_footer(fig, source_note)
    else:
        add_source_footer(fig)
    fig.savefig(output_path, bbox_inches="tight", dpi=180, facecolor="white")
    plt.close(fig)
    return output_path


def get_plotly_layout(title: str, subtitle: str | None = None) -> dict:
    """Return consistent Plotly layout settings matching Matplotlib charts."""
    full_title = f"<b>{title}</b>"
    if subtitle:
        full_title += f"<br><span style='font-size:12px;color:#6C757D'>{subtitle}</span>"
    return {
        "title": {"text": full_title, "x": 0.02, "xanchor": "left", "font": {"size": 17, "color": PALETTE["dark"]}},
        "template": "plotly_white",
        "colorway": CATEGORICAL_COLORS,
        "font": {"family": "DejaVu Sans, Arial, sans-serif", "color": PALETTE["dark"], "size": 12},
        "margin": {"l": 65, "r": 35, "t": 85, "b": 60},
        "hovermode": "closest",
        "legend": {"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
    }
