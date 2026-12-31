"""Re-run the pinned cases and audit ordinary synthetic v5 inputs on the host."""
import argparse
import csv
import hashlib
import importlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "config/K_N5_Independent_Remediation_III_Snapshot.json"
CONTRACT = "output/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"
ORIGINAL_RUNNERS = {
    "phase_kn5_independent_measurement_audit.py": "frozen_script_sha256",
    "phase_kn5_independent_remediation_reaudit.py": "first_reaudit_runner_sha256",
    "phase_kn5_independent_remediation_reaudit_ii.py": "second_reaudit_runner_sha256",
}


def verified_bytes(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Source differs: {path.name}")
    return data


def write_fixture(path, changes=None, extra_gameinfo=False, only_fields=None):
    row = dict(gid="TEST-G0001", pn=1, inning=1, top_bot=0, vis_home=0, batteam="AWAY",
               pitteam="HOME", score_v=0, score_h=0, batter="TEST-B", pitcher="TEST-P",
               pitches="B", nump=1, pa=1, outs_pre=0, outs_post=1, runs=0,
               gametype="regular", pbp="full")
    if changes:
        row.update(changes)
    if only_fields:
        row = {key:row[key] for key in only_fields}
    stream=io.StringIO(newline="")
    writer=csv.DictWriter(stream,fieldnames=list(row))
    writer.writeheader()
    writer.writerow(row)
    with ZipFile(path,"x") as archive:
        archive.writestr(ZipInfo("2023plays.csv"),stream.getvalue())
        if extra_gameinfo:
            archive.writestr(ZipInfo("2023gameinfo.csv"),"gid,suspend,p_pre\nTEST-G0001,,0.5\n")
    return path


def observations(args, output):
    result=subprocess.run(args,capture_output=True,text=True,check=False)
    reason=None
    try:
        error=json.loads(result.stderr)
        if set(error)=={"status","reason"} and error["status"]=="DENIED":
            reason=error["reason"]
    except (TypeError,ValueError):
        pass
    return (result.returncode,reason,not bool(result.stdout),"Traceback" in result.stderr,
            tuple(sorted(item.suffix for item in output.iterdir())) if output.is_dir() else ())


def synthetic_checks(cli, source, scratch):
    contract=source/CONTRACT

    def invoke(asset, output, *, stage="blind_qa_1", mode="synthetic", root=None):
        return observations([sys.executable,"-B",str(cli.__file__),"--zip",str(asset),"--year","2023",
                             "--output-dir",str(output),"--mode",mode,"--qa-stage",stage,
                             "--allowed-root",str(root or asset.parent),"--contract",str(contract)],output)

    def area(name):
        directory=scratch/name
        directory.mkdir()
        return directory

    def audit_interruption():
        here=area("audit_interruption")
        asset=write_fixture(here/"unique_fixture.zip")
        dest=here/"release"
        prior_writer=cli._write_atomic_exclusive

        def storage_write(path, content):
            if path.suffix==".jsonl":
                raise OSError("synthetic storage failure")
            prior_writer(path,content)

        with patch.object(cli,"_write_atomic_exclusive",side_effect=storage_write):
            try:
                cli.run_blind_qa_cli(asset,2023,dest,contract_path=contract,allowed_root=here)
            except OSError:
                pass
        ledger=here/".blind_qa_release_ledger.txt"
        after_failure=tuple(sorted(p.name for p in dest.iterdir())), ledger.read_text().splitlines()
        cli.run_blind_qa_cli(asset,2023,dest,contract_path=contract,allowed_root=here)
        return after_failure[0], len(after_failure[1]), len(list(dest.iterdir())), len(ledger.read_text().splitlines())

    def raw_then_projection():
        here=area("header_projection")
        asset=write_fixture(here/"fixture.zip",{"p_pre":".35","u_exposure":".1","fixture_note":"synthetic"})
        observed_fields=[]
        real_reader=cli.csv.DictReader

        class ObserveRows(real_reader):
            def __next__(self):
                row=super().__next__()
                observed_fields.append({"p_pre","u_exposure","fixture_note"} <= row.keys())
                return row

        try:
            with patch.object(cli.csv,"DictReader",ObserveRows):
                plays,_=cli.load_retrosheet_zip_rows(asset,2023,allowed_root=here)
        except cli.ContractStop:
            return "REJECTED_BEFORE_ROWS" if not observed_fields else "REJECTED_AFTER_ROWS"
        return "ACCEPTED",any(observed_fields),any("p_pre" in row for row in plays)

    def metadata_projection():
        here=area("metadata_schema")
        asset=write_fixture(here/"fixture.zip",extra_gameinfo=True)
        try:
            _,meta=cli.load_retrosheet_zip_rows(asset,2023,allowed_root=here)
        except cli.ContractStop:
            return "METADATA_REFUSED_OR_SCOPED"
        return "FIELD_RETAINED" if any("p_pre" in row for row in meta.values()) else "METADATA_REFUSED_OR_SCOPED"

    def repeat_ordinary_request():
        here=area("durable_release")
        asset=write_fixture(here/"fixture.zip")
        copy=here/"same_approved_copy.zip"
        shutil.copyfile(asset,copy)
        first=invoke(asset,here/"first")
        following=invoke(copy,here/"second")
        count=len((here/".blind_qa_release_ledger.txt").read_text().splitlines())
        return first[0],following,count

    def ordinary_input(name, changes=None, stage="blind_qa_1", only_fields=None):
        here=area(name)
        return invoke(write_fixture(here/"fixture.zip",changes,only_fields=only_fields),here/"output",stage=stage)

    def no_read_unapproved():
        here=area("default_unapproved")
        with patch.object(cli,"load_retrosheet_zip_rows") as reads,              patch.object(cli,"build_ic02a_opportunities") as build,              patch.object(cli.sys,"stderr",io.StringIO()) as stderr:
            exit_status=cli.main(["--zip",str(here/"not_opened.zip"),"--year","2023",
                                  "--output-dir",str(here/"output"),"--mode","production",
                                  "--qa-stage","blind_qa_2","--contract",str(contract)])
        return (exit_status,json.loads(stderr.getvalue())["reason"],reads.call_count,build.call_count,
                (here/"output").exists())

    read_denied=(1,"READ_DENIED",True,False,())
    p_denied=(1,"MISSING_AUTHENTICATED_P_PRE",True,False,())
    missing={"p_pre":"","pa_start_date":"2023-04-01","p_available_date":"2023-03-31"}
    return [
        ("III01","R22代替：同じ欠損入力の終了1・正確なREAD_DENIED・ファイル無し",read_denied,
         lambda:ordinary_input("r22_replacement",only_fields=("gid","gametype"))),
        ("III02","R23代替：新規入力で監査書込失敗・非公開・台帳未記録・そのまま再試行",((),0,2,1),audit_interruption),
        ("III03","QA-1はp/U/未登録列を行解釈前のヘッダーで拒否","REJECTED_BEFORE_ROWS",raw_then_projection),
        ("III04","QA-1 gameinfoにも禁止列が残らない","METADATA_REFUSED_OR_SCOPED",metadata_projection),
        ("III05","通常の非有限numpは構造化停止し集計無し",read_denied,
         lambda:ordinary_input("infinite_pitch_count",{"nump":"inf"})),
        ("III06","固定台帳で同一バイト・別プロセス・別名・別出力の通常の再申請を拒否",
         (0,(1,"DUPLICATE_RELEASE_DENIED",True,False,()),1),repeat_ordinary_request),
        ("III07","QA-2全件p欠損は終了1・正確な理由・出力無し",p_denied,
         lambda:ordinary_input("blank_p",missing,"blind_qa_2")),
        ("III08","QA-2全件利用可能日欠損は終了1・正確な理由・出力無し",p_denied,
         lambda:ordinary_input("blank_date",dict(missing,p_pre=".4",p_available_date=""),"blind_qa_2")),
        ("III09","QA-2未来pは終了1・正確な理由・出力無し",p_denied,
         lambda:ordinary_input("future_p",dict(missing,p_pre=".4",p_available_date="2023-04-02"),"blind_qa_2")),
        ("III10","QA-2非有限pは終了1・正確な理由・出力無し",p_denied,
         lambda:ordinary_input("nonfinite_p",dict(missing,p_pre="inf"),"blind_qa_2")),
        ("III11","未承認QA-2本番入口はファイル読込・U処理前に停止",
         (1,"PRODUCTION_MODE_UNAPPROVED",0,0,False),no_read_unapproved),
    ]


def run(gemini,out,pin):
    with TemporaryDirectory(prefix="kn5-reaudit-iii-") as temporary:
        scratch=Path(temporary)
        source=scratch/"source"
        for name,digest in pin["paths"].items():
            p=source/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(verified_bytes(gemini/name,digest))
        frozen=scratch/"frozen_runner"
        (frozen/"scripts").mkdir(parents=True)
        (frozen/"config").mkdir()
        for name,key in ORIGINAL_RUNNERS.items():
            (frozen/"scripts"/name).write_bytes(verified_bytes(ROOT/"scripts"/name,pin[key]))
        # The unchanged runner resolves the previous snapshot filename relative to itself.
        (frozen/"config/K_N5_Independent_Remediation_II_Snapshot.json").write_bytes(PIN.read_bytes())
        pre=scratch/"previous.csv"
        subprocess.run([sys.executable,"-B",str(frozen/"scripts/phase_kn5_independent_remediation_reaudit_ii.py"),
                        "--gemini",str(source),"--out",str(pre)],check=True)
        sys.path.insert(0,str(source))
        cli=importlib.import_module("src.g_blind_qa.retrosheet_cli")
        if not Path(cli.__file__).is_relative_to(source):
            raise ValueError("Wrong audited code")
        with pre.open(encoding="utf-8") as previous, out.open("x",encoding="utf-8",newline="") as result:
            writer=csv.writer(result)
            writer.writerows(csv.reader(previous))
            for identifier,description,expected,callback in synthetic_checks(cli,source,scratch):
                try:
                    actual=callback()
                except Exception as error:
                    actual=f"raised:{type(error).__name__}"
                writer.writerow(["third_reaudit",identifier,description,repr(expected),repr(actual),
                                 "PASS" if expected==actual else "FAIL",pin["git_head"]])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gemini",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    run(args.gemini.resolve(),args.out,json.loads(PIN.read_text()))
