"""Python 3.9+: MLBの1試合を保存し、2回表を抽出する。"""
import argparse
import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
GAME_PK = 823244
DATE = '2026-03-25'
FEED_URL = f'https://statsapi.mlb.com/api/v1.1/game/{GAME_PK}/feed/live'
STATCAST_URL = 'https://baseballsavant.mlb.com/statcast_search/csv?' + urlencode({
    'all': 'true', 'type': 'details', 'player_type': 'pitcher',
    'game_date_gt': DATE, 'game_date_lt': DATE,
})


def download(url):
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urlopen(request, timeout=120) as response:
        return response.read()


def write_csv(name, rows, fields=None):
    if not rows:
        raise ValueError(f'{name}: データが0行です。取得元や抽出条件を確認してください。')
    with (DATA / name).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f'{name}: {len(rows)}行')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true', help='保存済みの元データで再実行')
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)
    feed_path = DATA / 'mlb_feed_823244.json'
    raw_path = DATA / 'statcast_day_raw.csv'
    if not args.offline:
        print('MLB公式データを取得中…')
        feed_bytes = download(FEED_URL)
        feed = json.loads(feed_bytes)
        if feed.get('gamePk') != GAME_PK:
            raise ValueError('対象試合と異なります。')
        feed_path.write_bytes(feed_bytes)
        print('Statcastデータを取得中（数十秒かかる場合があります）…')
        raw_bytes = download(STATCAST_URL)
        parsed = list(csv.DictReader(io.StringIO(raw_bytes.decode('utf-8-sig'))))
        if not any(r.get('game_pk') == str(GAME_PK) for r in parsed):
            raise ValueError('Statcastに対象試合がありません。空CSVは作成しません。')
        raw_path.write_bytes(raw_bytes)
        (DATA / 'provenance.json').write_text(json.dumps({
            'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
            'game_pk': GAME_PK, 'official_date': DATE,
            'mlb_url': FEED_URL, 'statcast_url': STATCAST_URL,
        }, indent=2), encoding='utf-8')
    feed = json.loads(feed_path.read_text(encoding='utf-8'))
    gd = feed['gameData']
    if (feed['gamePk'] != GAME_PK or gd['datetime']['officialDate'] != DATE
            or gd['teams']['away']['id'] != 147 or gd['teams']['home']['id'] != 137):
        raise ValueError('試合ID・日付・対戦チームが一致しません。')
    with raw_path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        pitches = [r for r in reader if r.get('game_pk') == str(GAME_PK)]
    required = {'game_pk', 'inning', 'inning_topbot', 'at_bat_number', 'pitch_number'}
    if not required.issubset(fields or []):
        raise ValueError('Statcastの列構成を確認してください。')
    pitches.sort(key=lambda r: (int(r['at_bat_number']), int(r['pitch_number'])))
    top2 = [r for r in pitches if r['inning'] == '2' and r['inning_topbot'] == 'Top']
    write_csv('game_823244_pitches.csv', pitches, fields)
    write_csv('top2_pitches.csv', top2, fields)

    # 打席単位の公式結果。盗塁・交代等の全イベント一覧ではない。
    plays = sorted(feed['liveData']['plays']['allPlays'], key=lambda p: p['atBatIndex'])
    rows = []
    away, home = 0, 0
    for p in plays:
        result, about, matchup = p['result'], p['about'], p['matchup']
        row = dict(at_bat_number=p['atBatIndex'] + 1,
                   inning=about['inning'], inning_topbot='Top' if about['isTopInning'] else 'Bot',
                   batter=matchup['batter']['fullName'], pitcher=matchup['pitcher']['fullName'],
                   event=result['eventType'], description=result['description'],
                   away_score_before=away, home_score_before=home,
                   away_score_after=result['awayScore'], home_score_after=result['homeScore'],
                   runs_during_pa=result['awayScore']-away+result['homeScore']-home,
                   outs_after=p['count']['outs'])
        rows.append(row)
        away, home = result['awayScore'], result['homeScore']
    pa2 = [r for r in rows if r['inning'] == 2 and r['inning_topbot'] == 'Top']
    write_csv('game_823244_plate_appearances.csv', rows)
    write_csv('top2_plate_appearances.csv', pa2)
    if (away, home) != (7, 0) or sum(r['runs_during_pa'] for r in pa2) != 5:
        raise ValueError('想定する最終スコア7-0／2回表5点と一致しません。')
    for r in pa2:
        print(f"{r['at_bat_number']:2} {r['batter']:22} {r['event']:12} "
              f"{r['away_score_after']}-{r['home_score_after']}")
    print(f'保存先: {DATA}')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        raise SystemExit(f'処理を完了できませんでした: {exc}')
