"""Reproduce frozen cases and run new checks on synthetic inputs and pinned code."""
import argparse
import csv
import hashlib
import importlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "config/K_N5_Independent_Remediation_II_Snapshot.json"


def read_pinned(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Snapshot differs: {path.name}")
    return data


def imported_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_prior(gemini, out, pin):
    read_pinned(ROOT / "scripts/phase_kn5_independent_remediation_reaudit.py", pin["first_reaudit_runner_sha256"])
    read_pinned(ROOT / "scripts/phase_kn5_independent_measurement_audit.py", pin["frozen_script_sha256"])
    impl = imported_script("phase_kn5_independent_remediation_reaudit")
    impl.PIN = PIN
    impl.run(gemini, out)


def checks(cli, builder, aggregator, frozen, scratch):
    contract = scratch / frozen.CONTRACT

    def fixture(name, include_p=False, blank_dates=False, extra_document=False):
        path = scratch / f"{name}.zip"
        rows = frozen.game()
        for row in rows:
            if not include_p:
                row.pop("p_pre")
            if blank_dates:
                row.update(p_pre="", p_available_date="", pa_start_date="")
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        with ZipFile(path, "x") as archive:
            archive.writestr("2023plays.csv", stream.getvalue())
            if extra_document:
                archive.writestr("fixture_notes.txt", "Synthetic fixture description.")
        return path

    def execute(path, stage="blind_qa_1", destination="out"):
        return cli.run_blind_qa_cli(path, 2023, scratch / destination, mode="synthetic",
                                    qa_stage=stage, allowed_root=scratch, contract_path=contract)

    def stopped(callback):
        try:
            callback()
        except cli.ContractStop:
            return "REJECTED"
        return "ACCEPTED"

    def exclusive_path():
        path = fixture("qa1_p_present", include_p=True)
        with patch.object(cli, "build_ic02a_opportunities", wraps=cli.build_ic02a_opportunities) as qa2,              patch.object(cli, "summarize_support_blinded", wraps=cli.summarize_support_blinded) as support,              patch.object(builder, "_validate_p_pre", wraps=builder._validate_p_pre) as validate:
            payload = execute(path, destination="isolated_qa1")
        return qa2.call_count, support.call_count, validate.call_count, sorted(payload)

    def projection():
        path = fixture("materialized_fields", include_p=True)
        plays, _ = cli.load_retrosheet_zip_rows(path, 2023, qa_stage="blind_qa_1",
                                               allowed_root=scratch)
        return any("p_pre" in row for row in plays)

    def no_concurrent_release():
        path = fixture("duplicate_fixed_input")
        execute(path, destination="first_destination")
        return stopped(lambda: execute(path, destination="second_destination"))

    def commit_observation():
        destination = scratch / "first_half_visible"
        first = destination / "result.json"
        audit = destination / "audit.jsonl"
        exposed = []
        original = cli._write_atomic_exclusive

        def interrupt(leaf, content):
            if leaf == audit:
                exposed.append(first.exists())
                raise OSError("synthetic interrupted save")
            original(leaf, content)

        with patch.object(cli, "_write_atomic_exclusive", side_effect=interrupt):
            try:
                cli._commit_report_and_audit(first, "{}", audit, "{}")
            except OSError:
                pass
        return exposed, first.exists(), audit.exists()

    def locked_settings():
        observed=[]
        for stage in ("blind_qa_1","blind_qa_2"):
            with patch.object(cli, "load_retrosheet_zip_rows") as loads:
                status=stopped(lambda: cli.run_blind_qa_cli(
                    scratch/"unneeded_synthetic.zip",2023,scratch/"must_not_exist",
                    mode="production",qa_stage=stage,contract_path=contract,
                    expected_contract_sha256=hashlib.sha256(contract.read_bytes()).hexdigest(),
                    allowed_root=scratch))
            observed.append((status,loads.call_count,(scratch/"must_not_exist").exists()))
        return observed

    def io_error_exit():
        # The package's shell guard only matches a reason substring. Review the
        # unapproved/invalid synthetic CLI response itself, without running the guest.
        path = fixture("exact_reason")
        child = subprocess.run(
            [sys.executable, "-B", str(Path(cli.__file__)), "--zip",str(path),
             "--year","2023","--mode","synthetic","--qa-stage","blind_qa_2",
             "--output-dir",str(scratch/"no_qa2_output"),"--contract",str(contract)],
            capture_output=True,text=True)
        trace = "Traceback" in child.stderr
        return (child.returncode != 0, "MISSING_AUTHENTICATED_P_PRE" in child.stderr,
                trace, (scratch/"no_qa2_output").exists())

    def invalid_typed_interval():
        return stopped(lambda: aggregator.validate_whitelisted_output(
            {"season":2023,"qa_mode":"blind_qa_1","first_pitch_recovery":{"lower":1.2,"upper":1.25}}))

    def cross_stage_schema():
        return stopped(lambda: aggregator.validate_whitelisted_output(
            {"season":2023,"qa_mode":"blind_qa_1","history_five":{"lower":20,"upper":30}}))

    def extra_member():
        path=fixture("fixture_with_unregistered_notes",extra_document=True)
        return stopped(lambda: cli.load_retrosheet_zip_rows(
            path,2023,qa_stage="blind_qa_1",allowed_root=scratch))

    return [
        ("II01","QA-1を通る処理にp・QA-2・支持計算の呼び出しなし",
         (0,0,0,["annual_games","first_pitch_recovery","observed_opportunities","qa_mode","season","state_match"]),
         exclusive_path),
        ("II02","QA-1の入力段階でp列が解析レコードに残らない",False,projection),
        ("II03","QA-2のp・日付が全件欠損した入力は停止","REJECTED",
         lambda: stopped(lambda: execute(fixture("blank_reference",blank_dates=True),
                                         stage="blind_qa_2",destination="blank_reference_result"))),
        ("II04","未承認の同梱契約で両段階ともアーカイブ読取前に停止",
         [("REJECTED",0,False),("REJECTED",0,False)],locked_settings),
        ("II05","同一QA-1集計の再公開が別出力先でも抑止される","REJECTED",no_concurrent_release),
        ("II06","QA-1の公開スキーマがQA-2専用項目を拒否","REJECTED",cross_stage_schema),
        ("II07","確率の区間が0〜1の外に出たら公開拒否","REJECTED",invalid_typed_interval),
        ("II08","集計と監査の公開前後で片側だけが見える時点がない",
         ([False],False,False),commit_observation),
        ("II09","欠損pのCLIは失敗終了し、理由だけを記録して出力を残さない",
         (True,True,False,False),io_error_exit),
        ("II10","非完了PAは安打フラグがあってもZを返さない",None,
         lambda: builder.compute_pa_on_base_z({"pa":0,"single":1})),
        ("II11","正常形式だが未登録のZIP内文書は拒否","REJECTED",extra_member),
    ]


def run(gemini, out, pin):
    with tempfile.TemporaryDirectory(prefix="kn5-reaudit-ii-") as temp:
        scratch=Path(temp)
        recorded=scratch/"previous.csv"
        subprocess.run([sys.executable,"-B",__file__,"--gemini",str(gemini),
                        "--out",str(recorded),"--previous-only"],check=True)
        for leaf,digest in pin["paths"].items():
            path=scratch/leaf
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(read_pinned(gemini/leaf,digest))
        sys.path.insert(0,str(scratch))
        cli,builder,aggregator=[importlib.import_module(f"src.g_blind_qa.{name}") for name in
                               ("retrosheet_cli","ic02a_builder","qa_aggregator")]
        if not all(Path(module.__file__).is_relative_to(scratch) for module in (cli,builder,aggregator)):
            raise ValueError("Unexpected module provenance")
        frozen=imported_script("phase_kn5_independent_measurement_audit")
        with recorded.open(encoding="utf-8") as stream, out.open("x",encoding="utf-8",newline="") as result:
            original=csv.reader(stream)
            writer=csv.writer(result)
            writer.writerows(original)
            for tag,description,expected,check in checks(cli,builder,aggregator,frozen,scratch):
                try:
                    actual=check()
                except Exception as exc:
                    actual=f"raised:{type(exc).__name__}"
                writer.writerow(["second_reaudit",tag,description,repr(expected),repr(actual),
                                 "PASS" if actual==expected else "FAIL",pin["git_head"]])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without Python optimization")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gemini",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--previous-only",action="store_true",help=argparse.SUPPRESS)
    args=parser.parse_args()
    pin=json.loads(PIN.read_text())
    if args.previous_only:
        run_prior(args.gemini.resolve(),args.out,pin)
    else:
        run(args.gemini.resolve(),args.out,pin)
