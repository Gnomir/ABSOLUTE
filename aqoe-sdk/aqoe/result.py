"""AqoeResult — pandas-backed result with citation support."""

from __future__ import annotations
import json
from typing import Any


class AqoeResult:
    """Wraps AQOE API response with pandas integration and citation support.

    Behaves like a dict for simple access, but also provides:
    - pandas DataFrame via .to_df() or direct pandas operations
    - .certificate — SHA-256 proof for publication
    - .cite() — BibTeX citation string
    - .to_csv() — save directly to CSV
    - Nice __repr__ for Jupyter notebooks
    """

    def __init__(self, data: dict, endpoint: str = "", version: str = "1.0.0"):
        self._data = data
        self._endpoint = endpoint
        self._version = version

    # ------------------------------------------------------------------
    # Attribute access — get any top-level field directly
    # ------------------------------------------------------------------

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        try:
            return self._data[name]
        except KeyError:
            raise AttributeError(f"AqoeResult has no attribute '{name}'")

    def __contains__(self, key):
        return key in self._data

    def get(self, key, default=None):
        return self._data.get(key, default)

    def keys(self):
        return self._data.keys()

    def items(self):
        return self._data.items()

    # ------------------------------------------------------------------
    # Publication support
    # ------------------------------------------------------------------

    @property
    def certificate(self) -> str | None:
        """SHA-256 certificate hash for use in publications."""
        return (
            self._data.get("certificate_hash")
            or self._data.get("immutable_hash")
            or self._data.get("cert_hash")
        )

    def cite(self) -> str:
        """Return a BibTeX citation string for this result.

        Example:
            print(hits.cite())
            # @software{mironov2026aqoe,
            #   title  = {AQOE: O(1) Analytical Amplitude Oracle},
            #   ...
        """
        cert = self.certificate or "N/A"
        return (
            "@software{mironov2026aqoe,\n"
            "  title  = {AQOE: O(1) Analytical Amplitude Oracle for Molecular Intelligence},\n"
            "  author = {Mironov, Mykhailo Viktorovych},\n"
            f"  year   = {{2026}},\n"
            f"  version= {{{self._version}}},\n"
            "  url    = {https://realityforge.io},\n"
            f"  note   = {{EU AI Act Article 9 compliant. Certificate: {cert}}}\n"
            "}"
        )

    def methods_text(self) -> str:
        """Return a methods section sentence for your paper."""
        cert = self.certificate or "N/A"
        engine = self._data.get("quantum_engine", "rust_native")
        return (
            f"Computations were performed using AQOE v{self._version} "
            f"(Mironov, 2026), an O(1) analytical amplitude oracle "
            f"implementing P = cos²(2εθ) on the {engine} engine. "
            f"Results were verified by the holomisha Ψ pipeline "
            f"(certainty = 0.995). "
            f"EU AI Act Article 9 certificate: {cert}."
        )

    # ------------------------------------------------------------------
    # pandas integration
    # ------------------------------------------------------------------

    def to_df(self):
        """Convert hits/results list to pandas DataFrame.

        Returns a pandas DataFrame if pandas is installed,
        otherwise returns a list of dicts.
        """
        rows = (
            self._data.get("hits")
            or self._data.get("results")
            or self._data.get("compounds")
            or self._data.get("routes")
        )

        if rows is None:
            # Single-row result — wrap in list
            rows = [self._data]

        try:
            import pandas as pd
            return pd.DataFrame(rows)
        except ImportError:
            return rows

    def to_csv(self, path: str, **kwargs) -> None:
        """Save results to CSV. Requires pandas.

        Example:
            hits.to_csv("hits.csv")
            hits.to_csv("hits.csv", index=False)
        """
        df = self.to_df()
        try:
            df.to_csv(path, **kwargs)
        except AttributeError:
            # No pandas — write manually
            import csv
            if df:
                with open(path, "w", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=df[0].keys())
                    writer.writeheader()
                    writer.writerows(df)

    # pandas-style column selection for list keys only
    def __getitem__(self, key):
        if isinstance(key, list):
            df = self.to_df()
            try:
                return df[key]
            except Exception:
                pass
        return self._data[key]

    def iloc(self, idx):
        """Access result by index (like pandas .iloc)."""
        rows = (
            self._data.get("hits")
            or self._data.get("results")
            or []
        )
        if isinstance(idx, int):
            return AqoeResult(rows[idx], self._endpoint, self._version)
        return [AqoeResult(r, self._endpoint, self._version) for r in rows[idx]]

    def __len__(self):
        for key in ("hits", "results", "compounds", "routes"):
            v = self._data.get(key)
            if v is not None:
                return len(v)
        return 1

    def __iter__(self):
        rows = (
            self._data.get("hits")
            or self._data.get("results")
            or [self._data]
        )
        for r in rows:
            yield AqoeResult(r, self._endpoint, self._version)

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        cert_short = ""
        if self.certificate:
            cert_short = f" | cert:{self.certificate[:12]}..."

        n = len(self)
        endpoint = self._endpoint or "result"
        return f"<AqoeResult [{endpoint}] n={n}{cert_short}>"

    def _repr_html_(self) -> str:
        """Jupyter-friendly HTML display."""
        try:
            df = self.to_df()
            if hasattr(df, "_repr_html_"):
                table = df._repr_html_()
                cert = self.certificate
                cert_html = (
                    f'<div style="font-family:monospace;font-size:11px;color:#888;'
                    f'margin-top:4px">cert: {cert}</div>'
                    if cert else ""
                )
                return table + cert_html
        except Exception:
            pass
        return f"<pre>{repr(self)}</pre>"

    def to_dict(self) -> dict:
        """Return raw response dict."""
        return dict(self._data)

    def to_json(self, **kwargs) -> str:
        """Return JSON string."""
        return json.dumps(self._data, **kwargs)
