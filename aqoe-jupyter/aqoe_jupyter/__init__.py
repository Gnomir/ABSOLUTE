"""
aqoe_jupyter — AQOE O(1) Engine integration for Jupyter notebooks.
Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA

Quick start:
    %load_ext aqoe_jupyter
    %aqoe_connect --base_url http://localhost:8000 --api_key aqoe_live_xxx
    %aqoe_compute --qubits 1000
    %%aqoe_screen --target_protein EGFR
    CC1=CC=CC=C1
"""
from .aqoe_magic import AqoeMagics, load_ipython_extension
from .widgets import display_results, plot_scores, aqoe_score_color

__version__ = "1.0.0"
__author__  = "Mironov Mykhailo Viktorovych"
__all__ = [
    "AqoeMagics",
    "load_ipython_extension",
    "display_results",
    "plot_scores",
    "aqoe_score_color",
]
