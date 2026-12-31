"""Re-run the unchanged audit suites and check synthetic Remediation-IV defenses."""
import argparse
import csv
import hashlib
import importlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "config/K_N5_Independent_Remediation_IV_Snapshot.json"
CONTRACT = "output/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"
RUNNERS = {
    "phase_kn5_independent_measurement_audit.py": "frozen_script_sha256",
    "phase_kn5_independent_remediation_reaudit.py": "first_reaudit_runner_sha256",
    "phase_kn5_independent_remediation_reaudit_ii.py": "second_reaudit_runner_sha256",
    "phase_kn5_independent_remediation_reaudit_iii.py": "third_reaudit_runner_sha256",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"Pinned code differs: {path.name}")
    return data


def fixture(path, *, row_update=None, gameinfo=None):
    rows=[]
    for serial,(side,bat,pit) in enumerate(((0,"AWAY","HOME"),(1,"HOME","AWAY")),1):
        row=dict(gid="TEST-G0001",pn=serial,inning=1,top_bot=side,batteam=bat,pitteam=pit,
                 score_v=0,score_h=0,outs_pre=0,outs_post=3,pitches="B",nump=1,
                 pa=1,gametype="regular",batter="TEST-B",pitcher="TEST-P")
        row.update(row_update or {})
        rows.append(row)
    stream=io.StringIO(newline="")
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    with ZipFile(path,"x") as z:
        z.writestr(ZipInfo("2023plays.csv"),stream.getvalue())
        if gameinfo is not None:
            z.writestr(ZipInfo("2023gameinfo.csv"),gameinfo)
    return path


def response(run, output):
    reason=None
    try:
        parsed=json.loads(run.stderr)
        if set(parsed)=={"status","reason"} and parsed["status"]=="DENIED":
            reason=parsed["reason"]
    except (TypeError,ValueError):
        pass
    return run.returncode,reason,not bool(run.stdout),"Traceback" in run.stderr,output.exists()


def cases(cli,aggregator,builder,scratch,source):
    contract=source/CONTRACT

    def area(label):
        here=scratch/label
        here.mkdir()
        return here

    def cli_cmd(asset, dest):
        return [sys.executable,"-B",str(cli.__file__),"--zip",str(asset),"--year","2023",
                "--qa-stage","blind_qa_1","--mode","synthetic","--allowed-root",str(asset.parent),
                "--contract",str(contract),"--output-dir",str(dest)]

    def denied(callback):
        try:
            callback()
        except cli.ContractStop as e:
            return str(e)
        return "ACCEPTED"

    def no_read_when_off():
        here=area("lock")
        for stage in ("blind_qa_1","blind_qa_2"):
            with patch.object(cli,"_load_retrosheet_zip_rows_with_sha") as load,                  patch.object(cli,"_verify_approval_binding") as approval,                  patch.object(cli,"_reserve_release_key") as ledger,                  patch.object(builder,"build_ic02a_opportunities") as fit:
                reason=denied(lambda:cli.run_blind_qa_cli(here/"absent.zip",2023,here/"out",
                              mode="production",qa_stage=stage,contract_path=contract))
                result=(reason,load.call_count,approval.call_count,ledger.call_count,fit.call_count)
            if result!=("PRODUCTION_MODE_UNAPPROVED",0,0,0,0):
                return result
        return "BOTH_STOPPED_BEFORE_READ"

    def typed_input(label, changes=None, metadata=None):
        here=area(label)
        asset=fixture(here/"fixture.zip",row_update=changes,gameinfo=metadata)
        dest=here/"out"
        return response(subprocess.run(cli_cmd(asset,dest),capture_output=True,text=True),dest)

    def sha_binding():
        here=area("hash")
        asset=fixture(here/"fixture.zip")
        expected=digest(asset.read_bytes())
        with patch.object(cli,"_open_verified_regular_file",wraps=cli._open_verified_regular_file) as read:
            plays,_,actual=cli._load_retrosheet_zip_rows_with_sha(asset,2023,allowed_root=here)
        return len(plays),actual==expected,read.call_count

    def legacy_replacement():
        here=area("legacy_replacement")
        asset=fixture(here/"clean.zip")
        with patch.object(cli,"build_ic02a_opportunities",wraps=cli.build_ic02a_opportunities) as qa2,              patch.object(cli,"summarize_support_blinded",wraps=cli.summarize_support_blinded) as support:
            report=cli.run_blind_qa_cli(asset,2023,here/"out",contract_path=contract,allowed_root=here)
        return report["qa_mode"],report["first_pitch_recovery"],qa2.call_count,support.call_count

    def fixed_parallel():
        here=area("parallel")
        asset=fixture(here/"fixture.zip")
        targets=[here/"standard1",here/"standard2"]
        workers=[subprocess.Popen(cli_cmd(asset,d),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                 for d in targets]
        observed=[]
        for process,dest in zip(workers,targets):
            stdout,stderr=process.communicate(timeout=15)
            observed.append(response(subprocess.CompletedProcess([],process.returncode,stdout,stderr),dest))
        ledger=(here/".blind_qa_release_ledger.txt").read_text().splitlines()
        return sorted(observed),len(ledger),all(row.startswith("COMMITTED:") for row in ledger)

    def pending_persists():
        here=area("pending")
        ledger=here/"synthetic_ledger"
        cli._reserve_release_key(ledger,"synthetic-fixture-key")
        second=denied(lambda:cli._reserve_release_key(ledger,"synthetic-fixture-key"))
        before=ledger.read_text().split(":",1)[0]
        cli._finalize_release_key(ledger,"synthetic-fixture-key",committed=True)
        after=ledger.read_text().split(":",1)[0]
        return before,second,after

    def standard_archive_refusal():
        here=area("archive")
        asset=fixture(here/"fixture.zip")
        with ZipFile(asset,"a") as z:
            z.writestr(ZipInfo("fixture_notes.txt"),"Synthetic description.")
        return denied(lambda:cli.load_retrosheet_zip_rows(asset,2023,allowed_root=here))

    def scoped_path():
        here=area("scoped")
        source=fixture(here/"normal.zip")
        return denied(lambda:cli._load_retrosheet_zip_rows_with_sha(
            source,2023,allowed_root=area("other_scope")))

    return [
        ("IV01","凍結未承認契約のQA-1とQA-2はZIP読取・公開予約・QA-2処理前に停止",
         "BOTH_STOPPED_BEFORE_READ",no_read_when_off),
        ("IV02","M28/II01代替：pなし正規合成でQA-1成功・小標本の率抑止・QA-2計算ゼロ",
         ("blind_qa_1",None,0,0),legacy_replacement),
        ("IV03","II02代替：pを含むヘッダーを構造化拒否し出力なし",
         (1,"FORBIDDEN_QA1_COLUMN",True,False,False),
         lambda:typed_input("forbidden_field",{"p_pre":".4"})),
        ("IV04","通常整数の値域外 outs_post は入力段階で拒否",
         (1,"READ_DENIED",True,False,False),lambda:typed_input("outs_range",{"outs_post":4})),
        ("IV05","gameinfoに必須のgidがない表は拒否",
         (1,"READ_DENIED",True,False,False),lambda:typed_input("missing_metadata_id",metadata="innings\n9\n")),
        ("IV06","単一FDから読み取った解析バイトのSHAを返す",(2,True,1),sha_binding),
        ("IV07","通常の別プロセス同時申請は固定台帳で成功1・拒否1・COMMITTED1",
         ([(0,None,False,False,True),(1,"DUPLICATE_RELEASE_DENIED",True,False,False)],1,True),fixed_parallel),
        ("IV08","通常のPENDINGを同じ台帳で再予約せずCOMMITTEDに確定",
         ("PENDING","DUPLICATE_RELEASE_DENIED","COMMITTED"),pending_persists),
        ("IV09","未登録ZIP文書を拒否","UNREGISTERED_ARCHIVE_MEMBER",standard_archive_refusal),
        ("IV10","指定された合成入力区画外を拒否","INPUT_OUTSIDE_ALLOWED_ROOT",scoped_path),
        ("IV11","許可される件数帯幅10から外れる区間を公開スキーマで拒否","OUTPUT_SCHEMA_DENIED",
         lambda:denied(lambda:aggregator.validate_whitelisted_output(
             {"season":2023,"qa_mode":"blind_qa_1","annual_games":{"lower":20,"upper":21}}))),
    ]


def main(gemini,out):
    pin=json.loads(PIN.read_text())
    with TemporaryDirectory(prefix="kn5-reaudit-iv-") as temp:
        scratch=Path(temp)
        source=scratch/"source"
        for name,hex_digest in pin["paths"].items():
            leaf=source/name
            leaf.parent.mkdir(parents=True,exist_ok=True)
            leaf.write_bytes(verified(gemini/name,hex_digest))
        frozen=scratch/"frozen"
        (frozen/"scripts").mkdir(parents=True)
        (frozen/"config").mkdir()
        for name,key in RUNNERS.items():
            (frozen/"scripts"/name).write_bytes(verified(ROOT/"scripts"/name,pin[key]))
        (frozen/"config/K_N5_Independent_Remediation_III_Snapshot.json").write_bytes(PIN.read_bytes())
        previous=scratch/"previous.csv"
        subprocess.run([sys.executable,"-B",str(frozen/"scripts/phase_kn5_independent_remediation_reaudit_iii.py"),
                        "--gemini",str(source),"--out",str(previous)],check=True)
        sys.path.insert(0,str(source))
        cli,agg,builder=[importlib.import_module(f"src.g_blind_qa.{name}")
                         for name in ("retrosheet_cli","qa_aggregator","ic02a_builder")]
        assert all(Path(mod.__file__).is_relative_to(source) for mod in (cli,agg,builder))
        with previous.open(encoding="utf-8") as old,out.open("x",encoding="utf-8",newline="") as result:
            writer=csv.writer(result)
            writer.writerows(csv.reader(old))
            for key,desc,expected,callback in cases(cli,agg,builder,scratch,source):
                try:
                    actual=callback()
                except Exception as error:
                    actual=f"raised:{type(error).__name__}"
                writer.writerow(["fourth_reaudit",key,desc,repr(expected),repr(actual),
                                 "PASS" if expected==actual else "FAIL",pin["git_head"]])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gemini",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    main(args.gemini.resolve(),args.out)
