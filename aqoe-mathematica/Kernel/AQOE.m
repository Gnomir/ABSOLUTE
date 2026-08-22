(* AQOE.m — Wolfram Language package for AQOE O(1) Engine
   Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA
   Requires: Mathematica 12.0+ or Wolfram Engine 13.0+

   Install:
     PacletInstall["/path/to/aqoe-mathematica"]
     << AQOE`

   Quick start:
     AqoeConnect["http://localhost:8000", "aqoe_live_xxx"]
     AqoeCompute[1000]
     AqoeScreen[{"CC1=CC=CC=C1", "c1ccc(cc1)N"}, "EGFR"]
*)

BeginPackage["AQOE`"]

(* ── Public symbol declarations ─────────────────────────────────────────── *)

$AqoeVersion::usage =
  "$AqoeVersion — current AQOE Mathematica SDK version string."

$AqoeEndpoint::usage =
  "$AqoeEndpoint — REST API v1 base path."

AqoeConnect::usage =
  "AqoeConnect[baseUrl, apiKey:\"\"] — configure API server and credentials."

AqoeHealth::usage =
  "AqoeHealth[] — GET /health. Returns Association with status info."

AqoeCompute::usage =
  "AqoeCompute[qubits, target:1.0] — O(1) amplitude via cos\[Sup2](2\[Epsilon]\[Theta]).\n" <>
  "Returns Association: <|\"probability\"->, \"engine\"->, \"computation_ms\"->|>."

AqoeScreen::usage =
  "AqoeScreen[smilesList, targetProtein:\"EGFR\", topHits:10]\n" <>
  "— Pharma SMILES screening. Returns list of hit Associations."

AqoeBenchmark::usage =
  "AqoeBenchmark[] — GET /benchmark/quick. Returns engine throughput metrics."

AqoeCertify::usage =
  "AqoeCertify[paramBudget, taskType:\"nlp\", target:\"balanced\"]\n" <>
  "— EU AI Act certified NAS via O(1)+O(\[Sqrt]N) Synergy pipeline.\n" <>
  "paramBudget must be \[GreaterEqual] 1000."

AqoeCredits::usage =
  "AqoeCredits[] — GET /billing/credits/balance. Returns credit balance."

AqoeCite::usage =
  "AqoeCite[] — print BibTeX citation for A.B.S.O.L.U.T.E. / AQOE."

Begin["`Private`"]

(* ── Module-level state ──────────────────────────────────────────────────── *)

$AqoeVersion  = "1.0.0"
$AqoeEndpoint = "/api/v1"
$AqoeBaseUrl  = "http://localhost:8000"
$AqoeApiKey   = ""

(* ── Internal helpers ────────────────────────────────────────────────────── *)

aqoeHeaders[] :=
  If[StringStartsQ[$AqoeApiKey, "aqoe_"],
    {"Authorization" -> "Bearer " <> $AqoeApiKey,
     "Content-Type"  -> "application/json"},
    {"X-License-Key" -> $AqoeApiKey,
     "Content-Type"  -> "application/json"}
  ]

aqoeUrl[path_String] :=
  StringRiffle[{StringTrimRight[$AqoeBaseUrl, "/"], $AqoeEndpoint, path}, ""]

(* /health lives at the app root, not under /api/v1 -- every other
   AQOE client (aqoe-galaxy, aqoe-nextflow, aqoe-schrodinger, etc., all
   Python) special-cases this exact endpoint the same way. Confirmed
   live 2026-08-22: GET /health -> 200, GET /api/v1/health -> 404. *)
aqoeRawUrl[path_String] :=
  StringRiffle[{StringTrimRight[$AqoeBaseUrl, "/"], path}, ""]

aqoeGet[path_String] := Module[{req},
  req = HTTPRequest[aqoeUrl[path],
    <|"Method" -> "GET", "Headers" -> aqoeHeaders[]|>];
  URLRead[req, "Body"]
]

aqoeGetRaw[path_String] := Module[{req},
  req = HTTPRequest[aqoeRawUrl[path],
    <|"Method" -> "GET", "Headers" -> aqoeHeaders[]|>];
  URLRead[req, "Body"]
]

aqoePost[path_String, body_String] := Module[{req},
  req = HTTPRequest[aqoeUrl[path],
    <|"Method"  -> "POST",
      "Headers" -> aqoeHeaders[],
      "Body"    -> body|>];
  URLRead[req, "Body"]
]

aqoeJSON[s_String] := ImportString[s, "RawJSON"]

(* ── Public functions ────────────────────────────────────────────────────── *)

AqoeConnect[baseUrl_String, apiKey_String:""] :=
  ($AqoeBaseUrl = baseUrl;
   $AqoeApiKey  = apiKey;
   "AQOE connected to " <> baseUrl)

AqoeHealth[] :=
  aqoeJSON[aqoeGetRaw["/health"]]

AqoeCompute[qubits_Integer, target_Real:1.0] :=
  aqoeJSON[aqoePost["/optimize",
    ExportString[<|"qubits" -> qubits, "target" -> target|>, "RawJSON"]]]

AqoeScreen[smiles_List, targetProtein_String:"EGFR", topHits_Integer:10] :=
  aqoeJSON[aqoePost["/pharma/screen-smiles",
    ExportString[<|"compounds"      -> smiles,
                   "target_protein" -> targetProtein,
                   "top_hits"       -> topHits|>, "RawJSON"]]]

AqoeBenchmark[] :=
  aqoeJSON[aqoeGet["/benchmark/quick"]]

(* 2026-08-22 fix: "/developer/credits" was never a real endpoint at all
   (confirmed live: GET /api/v1/developer/credits -> 404) -- the real
   credit balance endpoint is /billing/credits/balance. *)
AqoeCredits[] :=
  aqoeJSON[aqoeGet["/billing/credits/balance"]]

AqoeCertify[paramBudget_Integer, taskType_String:"nlp", target_String:"balanced"] :=
  If[paramBudget < 1000,
    Message[AqoeCertify::budget, paramBudget]; $Failed,
    aqoeJSON[aqoePost["/synergy/certified-nas",
      ExportString[<|"param_budget"          -> paramBudget,
                     "task_type"             -> taskType,
                     "target"                -> target,
                     "eu_ai_act_compliance"  -> True|>, "RawJSON"]]]
  ]

AqoeCertify::budget =
  "param_budget must be \[GreaterEqual] 1000 (got `1`). Aborting."

AqoeCite[] := Print[
"@misc{mironov2026absolute,
  author    = {Mironov, Mykhailo Viktorovych},
  title     = {{A.B.S.O.L.U.T.E.: O(1) Analytical Amplitude Amplification
                Without Quantum Hardware}},
  year      = {2026},
  note      = {RealityForge {\\Omega}-7 MAXIMA. AQOE API v1.0.
               \\url{https://realityforge.ai/aqoe}},
}"]

End[]
EndPackage[]
