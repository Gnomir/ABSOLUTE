#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
widgets.py — Display helpers for AQOE results in Jupyter notebooks.
No ipywidgets hard-dependency — works with plain IPython display + pandas/matplotlib.
"""
from typing import Any, Dict, List


def display_results(data: List[Dict[str, Any]], title: str = "AQOE Results") -> None:
    """Render a list of result dicts as a styled HTML table in Jupyter."""
    try:
        from IPython.display import display, HTML
        import pandas as pd
        df   = pd.DataFrame(data)
        html = f"<h4 style='font-family:monospace'>{title}</h4>" + df.to_html(index=False, border=0)
        display(HTML(html))
    except ImportError:
        print(f"=== {title} ===")
        if data:
            keys = list(data[0].keys())
            header = "  ".join(f"{k:>16}" for k in keys)
            print(header)
            print("-" * len(header))
            for row in data:
                print("  ".join(f"{str(row.get(k, '')):>16}" for k in keys))


def plot_scores(results: List[Dict[str, Any]],
                score_field: str = "aqoe_score",
                label_field: str = "smiles",
                title: str = "AQOE Scores") -> None:
    """Plot AQOE scores as a horizontal bar chart (requires matplotlib)."""
    try:
        import matplotlib.pyplot as plt
        labels = [str(r.get(label_field, f"cpd_{i}"))[:35] for i, r in enumerate(results)]
        scores = [float(r.get(score_field, 0.0)) for r in results]
        fig, ax = plt.subplots(figsize=(10, max(3, len(results) * 0.45)))
        colors = [aqoe_score_color(s) for s in scores]
        bars   = ax.barh(range(len(scores)), scores, color=colors, alpha=0.85, edgecolor="white")
        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels, fontsize=9)
        ax.set_xlabel("AQOE Score (O(1) amplitude)", fontsize=10)
        ax.set_title(title, fontsize=12, fontweight="bold")
        ax.set_xlim(0, 1.08)
        ax.axvline(0.9, color="#4caf50", linestyle="--", linewidth=0.8, alpha=0.6)
        ax.axvline(0.7, color="#ff9800", linestyle="--", linewidth=0.8, alpha=0.6)
        for bar, score in zip(bars, scores):
            ax.text(bar.get_width() + 0.01, bar.get_y() + bar.get_height() / 2,
                    f"{score:.4f}", va="center", fontsize=8)
        plt.tight_layout()
        plt.show()
    except ImportError:
        print("[AQOE] matplotlib not available — install with: pip install matplotlib")
        for r in results:
            print(f"  {str(r.get(label_field, '?')):45s}  {r.get(score_field, 0):.6f}")


def aqoe_score_color(score: float) -> str:
    """Return hex color for AQOE score: green ≥0.9, amber ≥0.7, red <0.7."""
    if score >= 0.9:
        return "#4caf50"
    if score >= 0.7:
        return "#ff9800"
    return "#f44336"
