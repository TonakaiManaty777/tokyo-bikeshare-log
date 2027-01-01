"""ドコモ・バイクシェア(東京)の空き状況を1回分記録する。標準ライブラリだけで動く。

出典: 株式会社ドコモ・バイクシェア / 公共交通オープンデータ協議会 (CC BY 4.0)
"""
import csv, gzip, io, json, os, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = os.environ.get("GBFS_BASE", "https://api-public.odpt.org/api/v4/gbfs/docomo-cycle-tokyo")
OUT = Path(os.environ.get("OUT_DIR", "data"))
WAIT = float(os.environ.get("RETRY_WAIT", "20"))
JST = timezone(timedelta(hours=9))


def fetch(name):
    """3回まで試し、ポートの一覧を返す。中身が空なら失敗とみなす。"""
    for i in range(3):
        try:
            req = urllib.request.Request(f"{BASE}/{name}.json", headers={"User-Agent": "bikeshare-recorder/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                body = json.load(r)
            stations = body["data"]["stations"]
            if not stations:
                raise ValueError("ポートが0件")
            return body, stations
        except Exception as e:
            print(f"{name} 取得失敗 {i + 1}回目: {e}", file=sys.stderr)
            if i < 2:
                time.sleep(WAIT)
    sys.exit(f"{name} を取得できませんでした。今回は記録しません。")


def first(d, *keys):
    """値がない場合は空欄にする(0と混同しないため)。"""
    for k in keys:
        if d.get(k) is not None:
            return d[k]
    return ""


def flag(v):
    return "" if v == "" else int(bool(v))


def main():
    now = datetime.now(JST)
    body, stations = fetch("station_status")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["station_id", "bikes", "docks", "renting", "returning", "last_reported"])
    for s in sorted(stations, key=lambda s: str(s["station_id"])):
        w.writerow([s["station_id"], first(s, "num_bikes_available", "num_vehicles_available"),
                    first(s, "num_docks_available"), flag(first(s, "is_renting")),
                    flag(first(s, "is_returning")), first(s, "last_reported")])
    path = OUT / "status" / now.strftime("%Y/%m/%d/%H%M.csv.gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(buf.getvalue().encode(), mtime=0))
    print(f"{path}: {len(stations)}ポートを記録 (提供側の更新時刻 {body.get('last_updated')})")

    # ポートの名前と位置は1日1回だけ保存
    info = OUT / "stations" / now.strftime("%Y-%m-%d.json.gz")
    if not info.exists():
        _, st = fetch("station_information")
        info.parent.mkdir(parents=True, exist_ok=True)
        info.write_bytes(gzip.compress(json.dumps(st, ensure_ascii=False).encode(), mtime=0))
        print(f"{info}: {len(st)}ポートの名前と位置を保存")


if __name__ == "__main__":
    main()
