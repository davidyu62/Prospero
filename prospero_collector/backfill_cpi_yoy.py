"""
[개발 DB 전용] TB_MACRO_DATA_DEV 과거 행에 cpiYoY(CPI 전년비 상승률, %)를 채우는 스크립트.

수집기 v3.1부터 cpiYoY를 매일 저장하지만, 그 이전 행에는 값이 없다.
개발 환경의 앱 CPI 그래프·백테스트를 위해 과거 값을 채운다.

운영 데이터는 절대 업데이트하지 않는다: 쓰기 대상은 이름이 '_DEV'로 끝나는 테이블만 허용한다.
(운영은 수집기 배포 이후 새 날짜부터 cpiYoY가 쌓인다)

발표 지연 반영:
  CPI는 다음 달 중순에 발표된다. 미래 데이터를 쓰지 않도록
  '관측월 1일 + RELEASE_LAG_DAYS일 <= 행 날짜'인 관측값 중 가장 최신 값을 쓴다.

사용법:
  export FRED_API_KEY=...
  python backfill_cpi_yoy.py            # 미리보기 (DB에 쓰지 않음)
  python backfill_cpi_yoy.py --apply    # cpiYoY가 없는 행에만 기록
"""

import argparse
import os
from datetime import datetime, timedelta
from decimal import Decimal

import boto3
import requests

RELEASE_LAG_DAYS = 45
REGION = "ap-northeast-2"


def fetch_cpi_yoy(api_key: str) -> list[tuple[datetime, Decimal]]:
    """FRED CPIAUCSL 전년비(%) 월별 시계열, 오래된 순"""
    r = requests.get(
        "https://api.stlouisfed.org/fred/series/observations",
        params={
            "series_id": "CPIAUCSL",
            "api_key": api_key,
            "file_type": "json",
            "units": "pc1",
            "observation_start": "2023-01-01",
        },
        timeout=30,
    )
    r.raise_for_status()
    out = []
    for obs in r.json().get("observations", []):
        if obs.get("value") in (None, "", "."):
            continue
        out.append((datetime.strptime(obs["date"], "%Y-%m-%d"), Decimal(obs["value"]).quantize(Decimal("0.01"))))
    return out


def value_for(row_date: str, series: list[tuple[datetime, Decimal]]):
    """행 날짜 시점에 발표되어 있었을 최신 CPI 전년비"""
    d = datetime.strptime(row_date, "%Y%m%d")
    available = [(obs_date, v) for obs_date, v in series if obs_date + timedelta(days=RELEASE_LAG_DAYS) <= d]
    return available[-1] if available else (None, None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="DB에 실제로 기록")
    args = parser.parse_args()

    api_key = os.environ.get("FRED_API_KEY")
    if not api_key:
        raise SystemExit("FRED_API_KEY 환경변수가 필요합니다.")

    table_name = os.environ.get("DYNAMODB_MACRO_TABLE", "TB_MACRO_DATA_DEV")
    if args.apply and not table_name.endswith("_DEV"):
        raise SystemExit(f"[중단] 운영 테이블에는 쓰지 않습니다: {table_name} (개발 테이블 TB_MACRO_DATA_DEV만 허용)")
    client = boto3.client("dynamodb", region_name=REGION)
    key_names = [k["AttributeName"] for k in client.describe_table(TableName=table_name)["Table"]["KeySchema"]]

    series = fetch_cpi_yoy(api_key)
    print(f"FRED CPI 전년비 {len(series)}개월 조회 ({series[0][0]:%Y-%m} ~ {series[-1][0]:%Y-%m})")

    items, kw = [], {"TableName": table_name}
    while True:
        resp = client.scan(**kw)
        items += resp["Items"]
        if "LastEvaluatedKey" not in resp:
            break
        kw["ExclusiveStartKey"] = resp["LastEvaluatedKey"]

    todo = [it for it in items if "cpiYoY" not in it]
    print(f"전체 {len(items)}행 중 cpiYoY 없는 행 {len(todo)}개")

    written = skipped = 0
    for it in sorted(todo, key=lambda x: x["date"]["S"]):
        row_date = it["date"]["S"]
        obs_date, value = value_for(row_date, series)
        if value is None:
            skipped += 1
            continue
        print(f"  {row_date}: cpiYoY={value}% (관측월 {obs_date:%Y-%m})")
        if args.apply:
            client.update_item(
                TableName=table_name,
                Key={k: it[k] for k in key_names},
                UpdateExpression="SET cpiYoY = :v",
                ConditionExpression="attribute_not_exists(cpiYoY)",
                ExpressionAttributeValues={":v": {"N": str(value)}},
            )
            written += 1

    mode = "기록" if args.apply else "미리보기 (--apply로 실제 기록)"
    print(f"\n{mode}: 대상 {len(todo) - skipped}행, 건너뜀 {skipped}행, 기록 {written}행")


if __name__ == "__main__":
    main()
