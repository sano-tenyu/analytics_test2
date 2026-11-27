"""2026年MLBレギュラーシーズンのStatcastを日別に取得する（Python 3.9+）。"""
import argparse
import csv
import io
import json
import os
import sys
import tempfile
import time
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

from fetch_game import DATA, download

YEAR = 2026
CACHE = DATA / f"statcast_{YEAR}_daily"
SCHEDULE = "https://statsapi.mlb.com/api/v1/schedule?" + urlencode({
    "sportId": 1, "season": YEAR, "gameType": "R",
    "startDate": f"{YEAR}-01-01", "endDate": f"{YEAR}-12-31",
})
SAVANT = "https://baseballsavant.mlb.com/statcast_search/csv?"
KEY = ("game_date", "game_pk", "at_bat_number", "pitch_number")
REQUIRED = set("""
game_pk game_date game_type home_team away_team at_bat_number pitch_number
inning inning_topbot outs_when_up on_1b on_2b on_3b home_score away_score
bat_score fld_score post_home_score post_away_score post_bat_score post_fld_score
batter pitcher stand p_throws balls strikes events description pitch_type
release_speed plate_x plate_z sz_top sz_bot launch_speed launch_angle
estimated_woba_using_speedangle home_win_exp bat_win_exp delta_home_win_exp
delta_run_exp n_thruorder_pitcher
""".split())


@contextmanager
def atomic_file(path):
    """途中で止まっても、完成済みファイルだけが正式名に残る。"""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="",
                                     dir=path.parent, prefix=".tmp-", delete=False) as f:
        tmp = Path(f.name)
        try:
            yield f
            f.flush()
            os.fsync(f.fileno())
            f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def save_json(path, obj):
    with atomic_file(path) as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


class Client:
    def __init__(self, pause):
        self.pause = pause
        self.last = None

    def get(self, url, parse):
        for attempt in range(1, 5):
            if self.last is not None:
                time.sleep(max(0, self.pause - (time.monotonic() - self.last)))
            try:
                return parse(download(url))
            except (OSError, URLError, ValueError, csv.Error) as exc:
                if isinstance(exc, HTTPError) and exc.code in (400, 401, 403, 404):
                    raise
                if attempt == 4:
                    raise
                delay = self.pause * 2 ** (attempt - 1)
                if isinstance(exc, HTTPError):
                    retry_after = exc.headers.get("Retry-After", "")
                    if retry_after.isdigit():
                        delay = max(delay, int(retry_after))
                print(f"  再試行 {attempt}/3（{delay:g}秒後）: {exc}", flush=True)
                time.sleep(delay)
            finally:
                self.last = time.monotonic()


def expected_games(payload):
    by_date = defaultdict(set)
    games = {}
    for day in payload["dates"]:
        for game in day["games"]:
            if (game["gameType"] == "R"
                    and game["status"]["detailedState"] in {"Final", "Completed Early", "Game Over"}):
                games[game["gamePk"]] = game.get("officialDate") or day["date"]
    if not games:
        raise ValueError("MLB公式日程に終了済みの試合がありません。")
    for pk, day in games.items():
        by_date[day].add(pk)
    return dict(sorted(by_date.items()))


def savant_url(day):
    return SAVANT + urlencode({
        "all": "true", "type": "details", "player_type": "pitcher",
        "game_date_gt": day, "game_date_lt": day, "hfGT": "R|",
    })


def pitch_key(row):
    return (row[KEY[0]], *(int(row[k]) for k in KEY[1:]))


def validate_day(f, day, expected):
    reader = csv.DictReader(f, strict=True)
    fields = reader.fieldnames or []
    missing = REQUIRED.difference(fields)
    if missing or len(fields) != len(set(fields)):
        raise ValueError(f"必須列不足またはヘッダー重複: {sorted(missing)}")
    rows = []
    games = set()
    seen = {}
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError("CSVの列数が一致しません。")
        if row["game_type"] != "R":
            continue
        if row["game_date"] != day:
            raise ValueError(f"取得範囲外の日付: {row['game_date']}")
        key = pitch_key(row)
        if key in seen and seen[key] != row:
            raise ValueError(f"同じ投球キーに異なる内容があります: {key}")
        seen[key] = row
        games.add(key[1])
        rows.append(row)
    if games != expected:
        raise ValueError(f"公式日程と不一致: 不足={sorted(expected-games)} 余分={sorted(games-expected)}")
    return fields, rows


def read_day(path, expected):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return validate_day(f, path.stem, expected)


def fetch_day(client, day, expected, path):
    def parse(raw):
        return validate_day(io.StringIO(raw.decode("utf-8-sig"), newline=""), day, expected)

    fields, rows = client.get(savant_url(day), parse)
    with atomic_file(path) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def export(days, output):
    """列の和集合を作り、1日分ずつ読み込んで季節全体を出力する。"""
    fields = list(KEY)
    for path, _ in days:
        with path.open(encoding="utf-8-sig", newline="") as f:
            for field in next(csv.reader(f)):
                if field not in fields:
                    fields.append(field)
    n = duplicates = 0
    games = set()
    dates = []
    missing = Counter()
    with atomic_file(output) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for path, expected in days:
            _, rows = read_day(path, expected)
            dates.append(path.stem)
            previous = None
            for row in sorted(rows, key=pitch_key):
                key = pitch_key(row)
                if key == previous:
                    duplicates += 1
                    continue
                previous = key
                writer.writerow(row)
                n += 1
                games.add(key[1])
                missing.update(k for k in REQUIRED if row.get(k, "").strip().lower() in ("", "nan"))
    print(f"総行数: {n:,} / 試合数: {len(games):,} / 列数: {len(fields)}")
    print(f"日付範囲: {dates[0]} ～ {dates[-1]}")
    print(f"重複行数: 入力 {duplicates:,}（同一内容を除外）、出力 0")
    print("主要列の欠損率（空欄/NaN、値は変更しません）:")
    for k in sorted(REQUIRED):
        print(f"  {k}: {missing[k]/n:.2%}")
    print(f"保存先: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--test", action="store_true", help="開幕から試合のある3日分")
    mode.add_argument("--full", action="store_true", help="レギュラーシーズン全体")
    parser.add_argument("--wait", type=float, default=3, help="要求間隔（秒、最小3）")
    args = parser.parse_args()
    if not 3 <= args.wait < float("inf"):
        parser.error("--wait は3以上の有限値を指定してください。")
    CACHE.mkdir(parents=True, exist_ok=True)
    client = Client(args.wait)
    schedule_path = CACHE / "schedule.json"
    if schedule_path.exists():
        schedule = json.loads(schedule_path.read_text(encoding="utf-8-sig"))
    else:
        schedule = client.get(SCHEDULE, lambda raw: json.loads(raw))
        expected_games(schedule)
        save_json(schedule_path, schedule)
    expected = expected_games(schedule)
    if args.test:
        expected = dict(list(expected.items())[:3])
    suffix = "_test" if args.test else ""
    failures_path = DATA / f"statcast_{YEAR}{suffix}_failed_dates.json"
    failures = {}
    done = []
    for day, games in expected.items():
        path = CACHE / f"{day}.csv"
        try:
            if path.exists():
                try:
                    read_day(path, games)
                except (OSError, ValueError, csv.Error) as exc:
                    print(f"{day}: キャッシュを検証できず、再取得します: {exc}", flush=True)
                else:
                    print(f"{day}: 保存済み（{len(games)}試合）", flush=True)
                    done.append((path, games))
                    continue
            count = fetch_day(client, day, games, path)
            done.append((path, games))
            print(f"{day}: {count:,}行（{len(games)}試合）を保存", flush=True)
        except (OSError, ValueError, csv.Error) as exc:
            failures[day] = str(exc)
            save_json(failures_path, failures)
            print(f"{day}: 取得失敗: {exc}", file=sys.stderr, flush=True)
    save_json(failures_path, failures)
    print("取得失敗した日付: " + (", ".join(failures) or "なし"))
    if done:
        partial = "_partial" if failures else ""
        output = DATA / f"statcast_{YEAR}_regular_season_raw{suffix}{partial}.csv"
        export(done, output)
    else:
        print("出力可能な日付はありません。")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("中断しました。保存済みの日別CSVは次回再利用します。")
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        sys.exit(f"処理を完了できませんでした: {exc}")
