"""Run independent baseball boundary cases on a pinned COPY of Gemini source."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import io
import json
import math
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from zipfile import ZipFile


PIN = Path(__file__).resolve().parents[1] / "config/K_N5_Independent_Gemini_Source_Snapshot.json"
MODULES = ("retrosheet_parser", "state_sequence", "ic02a_builder", "qa_aggregator", "retrosheet_cli")
CODE_PATHS = {f"src/g_blind_qa/{n}.py" for n in (*MODULES, "__init__", "fixture_session")}
CONTRACT = "output/G_K_N5_Blind_QA_Setup_Input_Output_Contract.json"


def row(order, half, before, after, **changes):
    top_bot = half % 2
    offense, defense = ("AWAY", "HOME") if top_bot == 0 else ("HOME", "AWAY")
    result = dict(gid="TEST-G0001", pn=order, inning=half//2+1, top_bot=top_bot, vis_home=top_bot,
                  outs_pre=before, outs_post=after, score_v=0, score_h=0, runs=0,
                  pitteam=defense, batteam=offense, batter=f"TEST-B{order}", pitcher="TEST-P",
                  pbp="full", pa=1, single=0, double=0, triple=0, hr=0, walk=0, iw=0, hbp=0,
                  pitches="CX", nump=2, p_pre=.3, gametype="regular")
    result.update(changes)
    return result


def game(last_origin_out=3, total_history=5, next_half=3):
    # Initial defense has three outs, second defense contributes remaining PA.
    # Repeated opponent PA that does not produce an out keeps the state legal.
    rows=[]
    serial=1
    for h, number, terminal in [(0,total_history-3,3),(1,3,3),(2,3,last_origin_out),(next_half,3,3)]:
        if number < 0:
            continue
        # The first defensive half contributes 1 or 2 PA only for the h<5
        # boundary test and is represented as an abbreviated record.
        if h==0 and total_history<=4:
            terminal=number
        if h==0 and total_history==5:
            # A two-PA half can finish with a two-out PA.
            before_after=[(0,1),(1,3)]
        elif h==0 and total_history==6:
            before_after=[(0,1),(1,2),(2,3)]
        else:
            before_after=[(min(i,terminal), min(i+1,terminal)) for i in range(number)]
        for b,a in before_after:
            rows.append(row(serial,h,b,a))
            serial+=1
    return rows


def origin(builder, rows):
    found,_=builder.build_ic02a_opportunities(rows,2023)
    return next(r for r in found if r.half_index==2)


def defensive_record(module, n, u):
    return module.SupportLaneRecord(f"TEST-Q{n}",f"TEST-G{n}",2023,0,"HOME",u,True,True,True,True,
                                    True,None,1,0,0,3,0)


def cli_count_payload(cli, scratch):
    """Only a known, in-memory fabricated archive. Runs synthetic mode only."""
    path=scratch/"synthetic_fixture.zip"
    data=game()
    buff=io.StringIO(newline="")
    writer=csv.DictWriter(buff,list(data[0]))
    writer.writeheader()
    writer.writerows(data)
    with ZipFile(path,"w") as archive:
        archive.writestr("2023plays.csv",buff.getvalue())
    out=scratch/"out"
    contract=scratch/CONTRACT
    return cli.run_blind_qa_cli(path,2023,out,mode="synthetic",contract_path=contract)


def cases(parser, state, builder, agg, cli, scratch):
    def add_result(rec):
        return rec.first_physical_code,rec.swing_class

    def blank_actor():
        rec=parser.restore_pa_pitch_sequence([row(1,0,0,1,batter="",pitcher="")])
        return rec.is_pure_pa

    def boundary_carry():
        rows=game()
        idx=next(i for i,r in enumerate(rows) if r["half_index"]==3) if "half_index" in rows[0] else next(i for i,r in enumerate(rows) if r["inning"]==2 and r["top_bot"]==1)
        # Complete the previous half via runner only and start the next PA without a pitch prefix.
        rows[idx-1]["pa"]=0
        rows[idx-1]["pitches"]="SB"
        rows[idx-1]["nump"]=2
        rows[idx]["pitches"]="C"
        rows[idx]["nump"]=1
        _,meas=builder.build_ic02a_opportunities(rows,2023)
        return next(rec.recovery_status for rec in meas if rec.opportunity_id.endswith(":h2:HOME"))

    def p_midnight():
        rows=game()
        for r in rows:
            r.update(pa_start_date="2023-04-01",p_available_date="2023-04-02")
        return origin(builder,rows).history_complete

    def p_nonfinite():
        rows=game()
        rows[0]["p_pre"]=float("nan")
        result=origin(builder,rows)
        return result.history_complete and result.u_exposure is not None and not math.isfinite(result.u_exposure)

    def ghost():
        rows=[row(1,18,0,1),row(2,18,1,2),row(3,18,2,3),row(4,19,0,1,br2_pre="TEST-RUN")]
        found,_=builder.build_ic02a_opportunities(rows,2023)
        return found[0].has_next_offense

    def ineligible_funnel():
        rows=[defensive_record(builder,1,.0)]
        out=agg.summarize_support_blinded(rows,2023)
        return (out.next_offense_present,out.supported_opportunities)

    def ess():
        return round(agg.compute_exposure_info_ess([0.,1.,2.],[("s",)]*3,[1.,1.,4.]),6)

    def expected_ess():
        values=[0.,1.,2.]
        weights=[1.,1.,4.]
        mean=sum(x*w for x,w in zip(values,weights))/sum(weights)
        info=[w*(x-mean)**2 for x,w in zip(values,weights)]
        return round(sum(info)**2/sum(x*x for x in info),6)

    return [
        ("M01","タイマーと牽制の後に実投球",("S","swing"),lambda:add_result(parser.restore_pa_pitch_sequence([row(1,0,0,1,pitches="A1VNS",nump=1)]))),
        ("M02","明示的な累積ドット付き投球列",("C","take"),lambda:add_result(parser.restore_pa_pitch_sequence([row(1,0,0,0,pitches="C",pa=0),row(2,0,0,1,pitches="C.S",nump=2,batter="TEST-B1")]))),
        ("M03","未知投球の後のSwingへ繰り上げない",("U","unknown"),lambda:add_result(parser.restore_pa_pitch_sequence([row(1,0,0,1,pitches="US",nump=2)]))),
        ("M04","不明文字は分類不能","unknown_char",lambda:parser.restore_pa_pitch_sequence([row(1,0,0,1,pitches="?S",nump=2)]).recovery_status),
        ("M05","打者・投手不明では純粋PAを確証しない",False,blank_actor),
        ("M06","同一PA内の明示的な投手交代",True,lambda:parser.restore_pa_pitch_sequence([row(1,0,0,0,pitches="B",pa=0),row(2,0,0,1,pitches="B.C",nump=2,batter="TEST-B1",pitcher="TEST-P2")]).mid_pa_pitcher_sub),
        ("M07","イベント重複を拒否",False,lambda:state.validate_game_sequence([row(1,0,0,1),row(1,0,1,2)])[0]),
        ("M08","順序反転を拒否",False,lambda:state.validate_game_sequence([row(2,0,0,1),row(1,0,1,2)])[0]),
        ("M09","順序断絶は厳格時計で保留",False,lambda:state.validate_game_sequence([row(1,0,0,1),row(3,0,1,2)])[0]),
        ("M10","走塁死の3アウトを別扱い",True,lambda:state.reconstruct_half_innings([row(1,0,0,2),row(2,0,2,3,pa=0)])[0].runner_only_third_out),
        ("M11","前半回の未完了PA行を次の先頭PAに持ち込まない","ok",boundary_carry),
        ("M12","2アウトの終端は主要起点に採用不可",False,lambda:origin(builder,game(last_origin_out=2)).in_state_valid_half),
        ("M13","同じチームの5PAが揃わなければ曝露なし",None,lambda:origin(builder,game(total_history=4)).u_exposure),
        ("M14","5PA内のp欠測、置換なし",None,lambda:origin(builder,[dict(r,p_pre=None) if r["pn"]==1 else r for r in game()]).u_exposure),
        ("M15","中間半回が欠けたら直後攻撃を補填しない",False,lambda:origin(builder,game(next_half=4)).has_next_offense),
        ("M16","延長の置き走者付き先頭を通常回の次攻撃扱いしない",False,ghost),
        ("M17","日付形式の中断記録を中断として認識",True,lambda:state.reconstruct_half_innings(game(),{"suspend":"20230402"})[-1].is_suspended),
        ("M18","試合終了には後続攻撃なし",False,lambda:builder.build_ic02a_opportunities(game(),2023)[0][-1].has_next_offense),
        ("M19","一試合関数でgid混在を拒否",False,lambda:all(r.state_valid for r in state.reconstruct_half_innings([row(1,0,0,1),row(2,0,1,3,gid="TEST-G0002")]))),
        ("M20","半回中の攻守チーム矛盾を拒否",False,lambda:all(r.state_valid for r in state.reconstruct_half_innings([row(1,0,0,1),row(2,0,1,3,batteam="HOME",pitteam="AWAY")]))),
        ("M21","未来にしか利用できないpは履歴無効",False,p_midnight),
        ("M22","非有限pを履歴合格として扱わない",False,p_nonfinite),
        ("M23","PAフラグだけで未知Zを0にしない",None,lambda:builder.compute_pa_on_base_z({"pa":1})),
        ("M24","同じプロセスに渡す測定・曝露のキーが分離",False,lambda:bool(set(builder.SupportLaneRecord.__dataclass_fields__) & set(builder.MeasurementLaneRecord.__dataclass_fields__) & {"opportunity_id","gid"})),
        ("M25","正側に偏るUでも中央値両側と幅で支持評価",True,lambda:agg.summarize_support_blinded([defensive_record(builder,n,.1+.01*n) for n in range(30)],2023).supported_opportunities>0),
        ("M26","重み付きESSの残差化は重み付きセル中心",expected_ess(),ess),
        ("M27","途中交代は純粋PA分類可能数に加えない",0,lambda:agg.summarize_measurement_blinded([builder.MeasurementLaneRecord("TEST-Q1","TEST-G1",2023,"swing","S","mid_pa_sub",None)])["classifiable"]),
        ("M28","小標本の実数率は公開抑止される",None,lambda:cli_count_payload(cli,scratch)["first_pitch_recovery"]),
        ("M29","支持不足でも後続機会を別に保存",(1,0),ineligible_funnel),
    ]


def review(gemini,out):
    frozen=json.loads(PIN.read_text())
    if set(frozen["paths"])!=CODE_PATHS|{CONTRACT}:
        raise ValueError("Unexpected snapshot allowlist")
    with tempfile.TemporaryDirectory(prefix="kn5-measurement-synthetic-") as temporary:
        scratch=Path(temporary)
        for path,digest in frozen["paths"].items():
            data=(gemini/path).read_bytes()
            if hashlib.sha256(data).hexdigest()!=digest:
                raise ValueError(f"Frozen review source changed: {path}")
            dst=scratch/path
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(data)
        sys.path.insert(0,str(scratch))
        loaded=[importlib.import_module(f"src.g_blind_qa.{m}") for m in MODULES]
        for module in loaded:
            if not Path(module.__file__).is_relative_to(scratch):
                raise ValueError("Unexpected audit module provenance")
        with out.open("x",encoding="utf-8",newline="") as stream:
            writer=csv.writer(stream)
            writer.writerow(["id","boundary_condition","expected","observed","status","source_version","scope"])
            for identifier, description, expected, execute in cases(*loaded,scratch):
                try:
                    observed=execute()
                except Exception as exc:
                    observed=f"raised:{type(exc).__name__}"
                writer.writerow([identifier,description,repr(expected),repr(observed),
                                 "PASS" if expected==observed else "FAIL",frozen["git_head"],"fully synthetic only"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gemini",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    review(args.gemini.resolve(),args.out)
