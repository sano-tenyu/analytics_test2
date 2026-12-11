"""Create train/validation-only CSVs without parsing held-out Y payloads."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from baseline_models.safe_input import prepare


def input_paths(root):
    b = root / "research_pa_2026_build"
    e = b / "supplement_build_20261127"
    r = e / "rebuilt_data/research_pa_2026_build"
    return [r / "state_build_20261127/current_state_S_2026.csv",
        b / "sequence_build_20261127/research_pa_2026_sequence.csv",
        b / "metric_build_20261127/li_pa_2026.csv",
        b / "baseline_model_build_20261204/g_analysis_eligibility.csv",
        *[r / "future_outcome_build_20261127" / n for n in ("future_outcome_Y_2026.csv", "pitch_behavior_outcome_2026.csv", "half_inning_outcome_2026.csv")],
        *[r / "history_build_20261127" / n for n in ("past_history_H_2026.csv", "half_inning_summary_2026.csv")],
        *[e / n for n in ("analysis_eligibility_2026.csv", "re24_pa_rebuilt_2026.csv", "we_wpa_supplemented_2026.csv", "pa_end_state_supplemented_2026.csv", "runner_advance_supplemented_2026.csv", "official_game_data_manifest.csv", "official_pa_matching.csv", "event_state_supplemented_2026.csv")]]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    root = Path(json.loads(args.config.read_text())["data_root"])
    prepare(input_paths(root), root / "research_pa_2026_build/metric_build_20261127/game_split_2026.csv", args.output)
