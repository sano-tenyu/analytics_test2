"""Run frozen Codex measurement cases and additional fully synthetic checks."""
import argparse
import csv
import hashlib
import importlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "config/K_N5_Independent_Remediation_Source_Snapshot.json"


def write_fixture(frozen, path, n_games=1):
    rows = []
    for n in range(n_games):
        for row in frozen.game():
            copied = {key: value for key, value in row.items() if key != "p_pre"}
            copied["gid"] = f"TEST-R{n:04d}"
            rows.append(copied)
    payload = io.StringIO(newline="")
    writer = csv.DictWriter(payload, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    with ZipFile(path, "x") as archive:
        archive.writestr("2023plays.csv", payload.getvalue())


def additional(frozen, parser, state, builder, agg, cli, scratch):

    def half_carry():
        rows = frozen.game()
        target = next(i for i, row in enumerate(rows) if row["inning"] == 2 and row["top_bot"] == 1)
        rows[target-1].update(pa=0, pitches="SB", nump=2)
        rows[target].update(pitches="B", nump=1)
        calls = []
        restore = builder.restore_pa_pitch_sequence

        def observe(pa):
            calls.append(tuple(r["pn"] for r in pa))
            return restore(pa)

        with patch.object(builder, "restore_pa_pitch_sequence", side_effect=observe):
            support, measurement = builder.build_ic02a_opportunities(rows, 2023)
        correct = [m for m in measurement if m.first_physical_code == "B"]
        assert len(correct) == 1
        origin = next(row for row in support if row.half_index == 2)
        return ((rows[target]["pn"],) in calls,
                any(rows[target-1]["pn"] in group for group in calls),
                (correct[0].first_physical_code, correct[0].swing_class, correct[0].recovery_status),
                origin.in_state_valid_half)

    def no_next_batter_fallback():
        rows = frozen.game()
        target = next(row for row in rows if row["inning"] == 2 and row["top_bot"] == 1)
        target.update(pitches="N", nump=0)
        support, measurement = builder.build_ic02a_opportunities(rows, 2023)
        origin = next(row for row in support if row.half_index == 2)
        return origin.has_leadoff_pa, origin.is_classifiable, sum(m.recovery_status == "no_pitch" for m in measurement)

    def no_shared_identifier():
        forbidden = {"gid", "opportunity_id"}
        support = set(builder.SupportLaneRecord.__dataclass_fields__)
        measurement = set(builder.MeasurementLaneRecord.__dataclass_fields__)
        return not (forbidden & (support | measurement)) and "swing_class" not in support and "u_exposure" not in measurement

    def start_with_runner():
        rows = [frozen.row(1, 0, 0, 3, br2_pre="TEST-RUNNER"), frozen.row(2, 1, 0, 3)]
        return state.reconstruct_half_innings(rows)[0].state_valid

    def wrong_defense():
        rows = [frozen.row(1, 0, 0, 3), frozen.row(2, 1, 0, 3, batteam="AWAY", pitteam="HOME")]
        return state.reconstruct_half_innings(rows)[1].state_valid

    def partially_missing_actor():
        rows = [frozen.row(1, 0, 0, 0, pitches="B", pa=0, batter="", pitcher=""),
                frozen.row(2, 0, 0, 1, pitches="B.C", nump=2)]
        return parser.restore_pa_pitch_sequence(rows).is_pure_pa

    def boundary_support():
        records = [frozen.defensive_record(builder, n, u) for n, u in enumerate([.1]*10+[.2]*10)]
        return agg.summarize_support_blinded(records, 2023).supported_opportunities

    contract = scratch / frozen.CONTRACT

    def run_qa(stage, n_games, occurrence):
        path = scratch / f"synthetic_{occurrence}.zip"
        write_fixture(frozen, path, n_games)
        return cli.run_blind_qa_cli(path, 2023, scratch / f"result_{occurrence}",
                                    mode="synthetic", qa_stage=stage,
                                    contract_path=contract, allowed_root=scratch)

    def stage_one_does_not_compute_p():
        with patch.object(builder, "_validate_p_pre", wraps=builder._validate_p_pre) as calls:
            result = run_qa("blind_qa_1", 1, "stage1")
        return calls.call_count, "support_yield" in result

    def stage_two_needs_reference():
        return stop_code(lambda: run_qa("blind_qa_2", 1, "stage2"))

    def stop_code(call):
        try:
            call()
        except cli.ContractStop as stop:
            return str(stop)
        return "ACCEPTED"

    def read_count_on_locked_entry():
        with patch.object(cli, "load_retrosheet_zip_rows") as load:
            result = stop_code(lambda: cli.run_blind_qa_cli(
                scratch/"synthetic_unused.zip", 2023, scratch/"denied",
                mode="production", contract_path=contract))
        return result, load.call_count, (scratch/"denied").exists()

    def year_before_open():
        path = scratch / "synthetic_year.zip"
        write_fixture(frozen, path)
        with patch.object(cli.zipfile, "ZipFile", wraps=ZipFile) as load:
            result = stop_code(lambda: cli.load_retrosheet_zip_rows(path, 1900, allowed_root=scratch))
        return result, load.call_count

    def fixed_bands():
        outcomes = []
        for n in (19, 20):
            payload = run_qa("blind_qa_1", n, f"count{n}")
            outcomes.append((payload["annual_games"], payload["first_pitch_recovery"]))
        return outcomes

    def exclusive_write():
        dest = scratch / "exclusive_calculated.json"
        cli._write_atomic_exclusive(dest, "{}")
        try:
            cli._write_atomic_exclusive(dest, "null")
        except FileExistsError:
            return dest.read_text(), sorted(p.name for p in scratch.iterdir() if p.is_dir()
                                           and p.name.startswith("tmp"))
        return "overwritten"

    def sanitized_parse_error():
        path = scratch / "synthetic_missing_inning.zip"
        with ZipFile(path, "x") as archive:
            archive.writestr("2023plays.csv", "gid,inning,gametype\nTEST-G0001,,regular\n")
        try:
            cli.main(["--zip", str(path), "--year", "2023", "--output-dir", str(scratch/"bad"),
                      "--mode", "synthetic", "--contract", str(contract)])
        except cli.ContractStop:
            return "SANITIZED_STOP"
        except ValueError:
            return "RAW_PARSE_ERROR"
        return "NO_ERROR"

    def pair_commit_failure():
        emit = cli._write_atomic_exclusive

        def inject_io_error(path, content):
            if path.suffix == ".jsonl":
                raise OSError("synthetic I/O interruption")
            emit(path, content)

        with patch.object(cli, "_write_atomic_exclusive", side_effect=inject_io_error):
            try:
                run_qa("blind_qa_1", 1, "atomic_pair")
            except OSError:
                pass
        return sorted(path.suffix for path in (scratch/"result_atomic_pair").iterdir())

    return [
        ("M11-A", "M11代替：投球復元入力・初物理球・起点の除外",
         (True, False, ("B", "take", "ok"), False), half_carry),
        ("M11-B", "先頭PAに物理球なし、後続PAを採用しない", (True, False, 1), no_next_batter_fallback),
        ("M11-C", "代替測定に共通行キーとレーン値を復活させない", True, no_shared_identifier),
        ("R01", "規定回の空塁開始を強制", False, start_with_runner),
        ("R02", "隣接半回の攻守反転を検査", False, wrong_defense),
        ("R03", "PA内一部の打者・投手欠測は純粋帰属から保留", False, partially_missing_actor),
        ("R04", "アウト数増だけでは終端のZを確定しない", None,
         lambda: builder.compute_pa_on_base_z({"pa":1, "outs_pre":0, "outs_post":1})),
        ("R05", "明示された三振は既知のZ=0", 0.0, lambda: builder.compute_pa_on_base_z({"pa":1, "k":1})),
        ("R06", "PAの相反する安打・三振フラグを保留", None,
         lambda: builder.compute_pa_on_base_z({"pa":1, "single":1, "k":1})),
        ("R07", "日付が片方欠けたpは未認証", None,
         lambda: builder._validate_p_pre({"p_pre":.25, "pa_start_date":"2023-04-01"})),
        ("R08", "日付が両方欠けたpは未認証", None, lambda: builder._validate_p_pre({"p_pre":.25})),
        ("R09", "同日pは現在PAの予測用に採用しない", None,
         lambda: builder._validate_p_pre({"p_pre":.25, "pa_start_date":"2023-04-01", "p_available_date":"2023-04-01"})),
        ("R10", "認証済み前日のp=1は数学的な有効端点", 1.0,
         lambda: builder._validate_p_pre({"p_pre":1, "pa_start_date":"2023-04-01", "p_available_date":"2023-03-31"})),
        ("R11", "p>1、p<0、無限は除外", (None, None, None),
         lambda: tuple(builder._validate_p_pre({"p_pre":v}) for v in (1.1, -.1, float("inf")))),
        ("R12", "偶数セルの中央値と幅0.10を境界で受理", 20, boundary_support),
        ("R13", "QA-1はp処理に入らずUも出力しない", (0, False), stage_one_does_not_compute_p),
        ("R14", "QA-2はpのない入力を拒否", "DENIED", lambda:
         "ACCEPTED" if stage_two_needs_reference() == "ACCEPTED" else "DENIED"),
        ("R15", "未承認の本番入口を内容読取・出力より前に停止",
         ("PRODUCTION_MODE_UNAPPROVED", 0, False), read_count_on_locked_entry),
        ("R16", "対象外年度をZIP open前に拒否", ("UNAPPROVED_YEAR_PARTITION", 0), year_before_open),
        ("R17", "少数セルと補集合の19を抑止、20を区間化",
         (None, None, {"lower":.5, "upper":.55}),
         lambda: (agg.band_rate(19,45), agg.band_rate(26,45), agg.band_rate(20,40))),
        ("R18", "別表ではなく単体の件数・率の丸めと最低試合数の境界",
         [(None,None), ({"lower":20,"upper":30},{"lower":.75,"upper":.8})], fixed_bands),
        ("R19", "未登録トップレベル項目を拒否", "OUTPUT_NOT_WHITELISTED",
         lambda: stop_code(lambda: agg.validate_whitelisted_output({"unregistered_metric":None}))),
        ("R20", "登録済み項目の型スキーマ外の任意フィールドを拒否", "DENIED", lambda:
         "ACCEPTED" if stop_code(lambda: agg.validate_whitelisted_output(
            {"annual_games":{"lower":20,"upper":30,"format_note":"synthetic schema test"}})) == "ACCEPTED" else "DENIED"),
        ("R21", "同じファイルに二度書き込まず一時ファイルを清掃", ("{}", []), exclusive_write),
        ("R22", "入力解析失敗は詳細を含まない構造化停止", "SANITIZED_STOP", sanitized_parse_error),
        ("R23", "監査記録保存失敗では配布用の片側だけを残さない", [], pair_commit_failure),
    ]


def require_digest(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Reviewed source digest differs: {path.name}")
    return data


def run(gemini, out):
    pin = json.loads(PIN.read_text())
    original = ROOT / "scripts/phase_kn5_independent_measurement_audit.py"
    require_digest(original, pin["frozen_script_sha256"])
    spec = importlib.util.spec_from_file_location("frozen_kn5_measurement", original)
    frozen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frozen)
    if set(pin["paths"]) != frozen.CODE_PATHS | {frozen.CONTRACT}:
        raise ValueError("Unexpected review allowlist")
    with tempfile.TemporaryDirectory(prefix="kn5-reaudit-synthetic-") as temporary:
        scratch=Path(temporary)
        for leaf, expected in pin["paths"].items():
            target=scratch/leaf
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(require_digest(gemini/leaf,expected))
        sys.path.insert(0,str(scratch))
        modules = [importlib.import_module(f"src.g_blind_qa.{name}") for name in frozen.MODULES]
        assert all(Path(module.__file__).is_relative_to(scratch) for module in modules)
        groups = (("frozen", frozen.cases(*modules,scratch)),
                  ("additional", additional(frozen,*modules,scratch)))
        with out.open("x",encoding="utf-8",newline="") as stream:
            writer=csv.writer(stream)
            writer.writerow(["suite","id","boundary_condition","expected","observed","status","reviewed_head"])
            for group, cases in groups:
                for identifier, desc, expected, execute in cases:
                    try:
                        actual = execute()
                    except Exception as exc:
                        actual = f"raised:{type(exc).__name__}"
                    writer.writerow([group,identifier,desc,repr(expected),repr(actual),
                                     "PASS" if expected==actual else "FAIL",pin["git_head"]])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run audit checks without Python optimization")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--gemini", type=Path, required=True)
    args.add_argument("--out", type=Path, required=True)
    parsed = args.parse_args()
    run(parsed.gemini, parsed.out)
