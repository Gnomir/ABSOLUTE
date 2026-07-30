% run_aqoe_matlab.m — AQOE Pipeline Script
% Author: Mironov Mykhailo Viktorovych
%
% Reads compounds.csv, runs AQOE pharma screening, writes results.csv.
% Usage:
%   run_aqoe_matlab          % uses defaults (localhost:8000, demo key)
%   run_aqoe_matlab("http://api.aqoe.com", "aqoe_live_...", "EGFR", "compounds.csv")

function run_aqoe_matlab(base_url, api_key, target_protein, input_csv, output_csv)

if nargin < 1, base_url      = "http://localhost:8000"; end
if nargin < 2, api_key       = "aqoe_test_demo";        end
if nargin < 3, target_protein = "EGFR";                 end
if nargin < 4, input_csv     = "compounds.csv";         end
if nargin < 5, output_csv    = "aqoe_results.csv";      end

fprintf("=== AQOE Screening Pipeline (MATLAB) ===\n");
fprintf("  Target   : %s\n", target_protein);
fprintf("  Input    : %s\n", input_csv);
fprintf("  Output   : %s\n", output_csv);

% ── 1. Connect ────────────────────────────────────────────────────────────────
client = AqoeClient(base_url, api_key);
h = client.health();
if isfield(h, "error")
    fprintf("  ERROR: cannot reach API at %s\n", base_url);
    return
end
fprintf("  Health   : %s\n", h.status);

% ── 2. Load compounds ─────────────────────────────────────────────────────────
if ~isfile(input_csv)
    fprintf("  WARNING: %s not found, using built-in demo compounds.\n", input_csv);
    T = table( ...
        ["Erlotinib";"Gefitinib";"Ibuprofen";"Aspirin";"Metformin"], ...
        ["CCc1nc(Nc2nccc(-c3cccnc3)n2)c(CC)cc1";"COc1cc2ncnc(Nc3ccc(F)cc3Cl)c2cc1OCC";"CC(C)Cc1ccc(cc1)C(C)C(=O)O";"CC(=O)Oc1ccccc1C(=O)O";"CN(C)C(=N)N=C(N)N"], ...
        'VariableNames', ["name","smiles"]);
else
    T = readtable(input_csv, "TextType", "string");
end

fprintf("  Loaded   : %d compounds\n", height(T));

% ── 3. Screen ─────────────────────────────────────────────────────────────────
smiles_list = T.smiles;
result = client.screen(smiles_list, target_protein, height(T));

% ── 4. Compute O(1) amplitudes ────────────────────────────────────────────────
scores = zeros(height(T), 1);
mw_estimates = [400, 446, 206, 180, 129];  % demo MW estimates
for i = 1:height(T)
    mw = mw_estimates(min(i, numel(mw_estimates)));
    r  = client.compute(max(1, min(1023, mw)));
    if ~isfield(r, "error")
        scores(i) = r.probability;
    end
end

% ── 5. Rank + write output ────────────────────────────────────────────────────
T.aqoe_score = scores;
T = sortrows(T, "aqoe_score", "descend");
T.rank = (1:height(T))';

writetable(T, output_csv);
fprintf("  Results  : %s written (%d rows)\n", output_csv, height(T));
fprintf("\n  Top 3 hits:\n");
for i = 1:min(3, height(T))
    fprintf("    %d. %-15s  score=%.4f\n", i, T.name(i), T.aqoe_score(i));
end
fprintf("\n=== Pipeline complete ===\n");

end
