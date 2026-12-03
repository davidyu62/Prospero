"""개발 DB(운영 복사본 + cpiYoY 백필)를 읽어 날짜별 1행으로 정리해 저장 (읽기 전용)"""
import os as _os
DATA = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data") + "/"
AI_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.makedirs(DATA, exist_ok=True)
import json
import boto3

c = boto3.client("dynamodb", region_name="ap-northeast-2")


def scan(t):
    items, kw = [], {"TableName": t}
    while True:
        r = c.scan(**kw)
        items += r["Items"]
        if "LastEvaluatedKey" not in r:
            return items
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]


def conv(v):
    if "S" in v:
        return v["S"]
    if "N" in v:
        return float(v["N"])
    return None


out = {}
for name, t in [("crypto", "TB_CRYPTO_DATA_DEV"), ("macro", "TB_MACRO_DATA_DEV"), ("ai", "TB_AI_INSIGHT_DEV")]:
    by_date = {}
    for it in scan(t):
        row = {k: conv(v) for k, v in it.items() if conv(v) is not None}
        d = row["date"]
        # 운영 fetcher와 같게: 같은 날짜면 timestamps 최신 1건
        if d not in by_date or row.get("timestamps", "") > by_date[d].get("timestamps", ""):
            by_date[d] = row
    out[name] = by_date
    print(name, len(by_date), min(by_date), max(by_date))

json.dump(out, open(DATA + "db.json", "w"))
