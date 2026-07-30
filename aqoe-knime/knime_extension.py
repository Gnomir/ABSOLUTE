"""
AQOE KNIME Extension — A.B.S.O.L.U.T.E. Quantum Optimization Nodes

Provides two KNIME nodes:
  - AqoeScreenNode  : Virtual drug screening (SMILES column → +IC50/QED/ADMET columns)
  - AqoeAdmetNode   : ADMET property prediction (SMILES column → +ADMET columns)

Install via KNIME → File → Install KNIME Extensions → local extension directory.

Author: Inventor Mironov Mykhailo Viktorovych
"""

import knime.extension as knext  # type: ignore  (provided by KNIME runtime)
import pandas as pd
import requests

_AQOE_CATEGORY = knext.category(
    path="/",
    level_id="aqoe",
    name="AQOE",
    description="A.B.S.O.L.U.T.E. Quantum Optimization Engine nodes",
    icon="icon.png",
)

VERSION = "1.0.0"
_DEFAULT_BASE_URL = "http://localhost:8000"
_API_V1 = "/api/v1"


def _auth_headers(api_key: str) -> dict:
    h = {"Content-Type": "application/json"}
    if api_key.startswith("aqoe_"):
        h["Authorization"] = f"Bearer {api_key}"
    elif api_key:
        h["X-License-Key"] = api_key
    return h


# ─────────────────────────────────────────────────────────────────────────────
# AQOE Screen Node
# ─────────────────────────────────────────────────────────────────────────────

@knext.node(
    name="AQOE Screen",
    node_type=knext.NodeType.MANIPULATOR,
    icon_path="icon.png",
    category=_AQOE_CATEGORY,
)
@knext.input_table(
    name="Input Table",
    description="Table containing a column with SMILES strings",
)
@knext.output_table(
    name="Output Table",
    description="Input table enriched with AQOE screening scores: "
                "probability, IC50, QED, ADMET risk, engine",
)
class AqoeScreenNode:
    """Screen compounds using the AQOE O(1) quantum optimization engine.

    Connects to a running AQOE API, sends the SMILES column for virtual
    screening, and appends the results as new columns. Requires no local
    quantum libraries — computation happens server-side.
    """

    smiles_col = knext.ColumnParameter(
        label="SMILES Column",
        description="Column containing SMILES strings to screen",
        port_index=0,
        column_filter=knext.column_is_string,
    )
    target_protein = knext.StringParameter(
        label="Target Protein",
        description="Protein target name or PDB ID (e.g. EGFR, ACE2, 1HVR)",
        default_value="",
    )
    top_hits = knext.IntParameter(
        label="Top Hits",
        description="Maximum number of scored compounds to return",
        default_value=500,
        min_value=1,
        max_value=10_000,
    )
    apply_lipinski = knext.BoolParameter(
        label="Apply Lipinski Filter",
        description="Pre-filter compounds by Lipinski Rule of 5 before screening",
        default_value=False,
    )
    base_url = knext.StringParameter(
        label="AQOE Base URL",
        description="Base URL of the AQOE API server",
        default_value=_DEFAULT_BASE_URL,
    )
    api_key = knext.StringParameter(
        label="API Key",
        description="AQOE API key (aqoe_* → Bearer; other → X-License-Key)",
        default_value="",
    )
    timeout_sec = knext.IntParameter(
        label="Request Timeout (s)",
        description="HTTP request timeout in seconds",
        default_value=120,
        min_value=10,
        max_value=600,
        is_advanced=True,
    )

    def configure(self, configure_context, input_schema):
        return input_schema.append([
            knext.Column(knext.double(), "aqoe_probability"),
            knext.Column(knext.double(), "aqoe_ic50_nm"),
            knext.Column(knext.double(), "aqoe_qed"),
            knext.Column(knext.string(), "aqoe_admet_risk"),
            knext.Column(knext.string(), "aqoe_engine"),
        ])

    def execute(self, exec_context, input_table):
        df = input_table.to_pyarrow().to_pandas()
        smiles_list = df[self.smiles_col].fillna("").tolist()

        url     = f"{self.base_url.rstrip('/')}{_API_V1}/pharma/screen-smiles"
        headers = _auth_headers(self.api_key)
        payload = {
            "compounds":           smiles_list,
            "target_protein":      self.target_protein or "unknown",
            "top_hits":            self.top_hits,
            "apply_lipinski_filter": self.apply_lipinski,
        }

        hits_map: dict = {}
        try:
            resp = requests.post(url, json=payload, headers=headers,
                                 timeout=self.timeout_sec)
            resp.raise_for_status()
            data = resp.json()
            for hit in data.get("hits", []):
                smi = hit.get("smiles", "")
                if smi:
                    hits_map[smi] = hit
        except Exception as exc:
            exec_context.set_warning(f"AQOE API error: {exc}")

        rows = []
        for smi in smiles_list:
            hit = hits_map.get(smi, {})
            rows.append({
                "aqoe_probability": float(hit.get("probability", 0.0)),
                "aqoe_ic50_nm":     float(hit.get("ic50_nm", 0.0)),
                "aqoe_qed":         float(hit.get("qed", 0.0)),
                "aqoe_admet_risk":  str(hit.get("admet_risk", "")),
                "aqoe_engine":      str(hit.get("engine", "")),
            })

        result_df = pd.concat(
            [df.reset_index(drop=True), pd.DataFrame(rows)], axis=1
        )
        return knext.Table.from_pandas(result_df, exec_context)


# ─────────────────────────────────────────────────────────────────────────────
# AQOE ADMET Node
# ─────────────────────────────────────────────────────────────────────────────

@knext.node(
    name="AQOE ADMET",
    node_type=knext.NodeType.MANIPULATOR,
    icon_path="icon.png",
    category=_AQOE_CATEGORY,
)
@knext.input_table(
    name="Input Table",
    description="Table containing a column with SMILES strings",
)
@knext.output_table(
    name="Output Table",
    description="Input table enriched with ADMET properties: "
                "Caco2, BCS class, BBB, PPB, t½, Vd, hepatotoxicity risk",
)
class AqoeAdmetNode:
    """Predict ADMET properties using the AQOE pharma engine.

    Absorption, Distribution, Metabolism, Excretion, Toxicity prediction
    for each SMILES in the input column. Results appended as new columns.
    """

    smiles_col = knext.ColumnParameter(
        label="SMILES Column",
        description="Column containing SMILES strings",
        port_index=0,
        column_filter=knext.column_is_string,
    )
    base_url = knext.StringParameter(
        label="AQOE Base URL",
        description="Base URL of the AQOE API server",
        default_value=_DEFAULT_BASE_URL,
    )
    api_key = knext.StringParameter(
        label="API Key",
        description="AQOE API key (aqoe_* → Bearer; other → X-License-Key)",
        default_value="",
    )
    timeout_sec = knext.IntParameter(
        label="Request Timeout (s)",
        description="HTTP request timeout per compound",
        default_value=30,
        min_value=5,
        max_value=300,
        is_advanced=True,
    )

    # ADMET output columns
    _ADMET_COLS = [
        ("aqoe_caco2_class",    knext.string()),
        ("aqoe_bcs_class",      knext.string()),
        ("aqoe_bbb_penetrant",  knext.string()),
        ("aqoe_ppb_pct",        knext.double()),
        ("aqoe_half_life_h",    knext.double()),
        ("aqoe_vd_l_kg",        knext.double()),
        ("aqoe_hepato_risk",    knext.string()),
        ("aqoe_overall_risk",   knext.string()),
        ("aqoe_qed",            knext.double()),
        ("aqoe_engine",         knext.string()),
    ]

    def configure(self, configure_context, input_schema):
        return input_schema.append([
            knext.Column(dtype, name) for name, dtype in self._ADMET_COLS
        ])

    def execute(self, exec_context, input_table):
        df = input_table.to_pyarrow().to_pandas()
        smiles_list = df[self.smiles_col].fillna("").tolist()

        url     = f"{self.base_url.rstrip('/')}{_API_V1}/pharma/admet-smiles"
        headers = _auth_headers(self.api_key)

        rows = []
        errors = 0
        for i, smi in enumerate(smiles_list):
            if not smi.strip():
                rows.append(self._empty_row())
                continue
            try:
                resp = requests.post(url, json={"smiles": smi},
                                     headers=headers, timeout=self.timeout_sec)
                resp.raise_for_status()
                data = resp.json()
                rows.append(self._extract_row(data))
            except Exception as exc:
                errors += 1
                rows.append(self._empty_row())
                if errors <= 3:
                    exec_context.set_warning(f"ADMET error for row {i}: {exc}")

        result_df = pd.concat(
            [df.reset_index(drop=True), pd.DataFrame(rows)], axis=1
        )
        return knext.Table.from_pandas(result_df, exec_context)

    @staticmethod
    def _empty_row() -> dict:
        return {
            "aqoe_caco2_class": "", "aqoe_bcs_class": "",
            "aqoe_bbb_penetrant": "", "aqoe_ppb_pct": 0.0,
            "aqoe_half_life_h": 0.0, "aqoe_vd_l_kg": 0.0,
            "aqoe_hepato_risk": "", "aqoe_overall_risk": "",
            "aqoe_qed": 0.0, "aqoe_engine": "",
        }

    @staticmethod
    def _extract_row(data: dict) -> dict:
        return {
            "aqoe_caco2_class":  str(data.get("caco2_class", "")),
            "aqoe_bcs_class":    str(data.get("bcs_class", "")),
            "aqoe_bbb_penetrant":str(data.get("bbb_penetrant", "")),
            "aqoe_ppb_pct":      float(data.get("ppb_pct", 0.0)),
            "aqoe_half_life_h":  float(data.get("half_life_h", 0.0)),
            "aqoe_vd_l_kg":      float(data.get("vd_l_kg", 0.0)),
            "aqoe_hepato_risk":  str(data.get("hepatotoxicity_risk", "")),
            "aqoe_overall_risk": str(data.get("overall_risk", "")),
            "aqoe_qed":          float(data.get("qed_score", 0.0)),
            "aqoe_engine":       str(data.get("engine", "")),
        }
