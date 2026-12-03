"""
운영 DynamoDB 테이블을 개발 테이블(_DEV)로 복사하는 스크립트.

- 운영 테이블은 describe/scan으로 읽기만 한다 (운영에 쓰기 없음).
- 쓰기 대상은 이름이 '_DEV'로 끝나는 테이블만 허용한다.
- 개발 테이블이 없으면 운영과 같은 키 구조(온디맨드 과금)로 만든다.
- 같은 키의 행은 덮어쓴다. 운영에 없는 개발 전용 행은 그대로 둔다 (--reset이면 먼저 비움).

사용법 (저장소 루트에서):
  python dev_env/clone_prod_to_dev.py              # 미리보기: 무엇을 만들고 몇 행을 복사할지만 출력
  python dev_env/clone_prod_to_dev.py --apply      # 개발 테이블 생성 + 전체 복사
  python dev_env/clone_prod_to_dev.py --apply --reset   # 개발 테이블을 비우고 다시 복사
  python dev_env/clone_prod_to_dev.py --apply --tables TB_MACRO_DATA   # 일부 테이블만
"""

import argparse
import sys

import boto3

REGION = "ap-northeast-2"

# 운영 테이블 → 개발 테이블
TABLE_MAP = {
    "TB_CRYPTO_DATA": "TB_CRYPTO_DATA_DEV",
    "TB_MACRO_DATA": "TB_MACRO_DATA_DEV",
    "TB_AI_INSIGHT": "TB_AI_INSIGHT_DEV",
}


def _assert_dev(name: str) -> None:
    """개발 테이블이 아니면 즉시 중단 (운영 쓰기 방지)"""
    if not name.endswith("_DEV"):
        raise SystemExit(f"[중단] 쓰기 대상이 개발 테이블이 아닙니다: {name}")


def _table_exists(client, name: str) -> bool:
    try:
        client.describe_table(TableName=name)
        return True
    except client.exceptions.ResourceNotFoundException:
        return False


def _create_dev_table(client, prod_desc: dict, dev_name: str) -> None:
    """운영과 같은 키 구조로 개발 테이블 생성"""
    _assert_dev(dev_name)
    key_attrs = {k["AttributeName"] for k in prod_desc["KeySchema"]}
    client.create_table(
        TableName=dev_name,
        KeySchema=prod_desc["KeySchema"],
        AttributeDefinitions=[a for a in prod_desc["AttributeDefinitions"] if a["AttributeName"] in key_attrs],
        BillingMode="PAY_PER_REQUEST",
        Tags=[{"Key": "env", "Value": "dev"}, {"Key": "project", "Value": "prospero"}],
    )
    client.get_waiter("table_exists").wait(TableName=dev_name)
    print(f"  [생성] {dev_name}")


def _scan_all(client, name: str) -> list:
    """테이블 전체 scan (읽기 전용)"""
    items, kw = [], {"TableName": name}
    while True:
        resp = client.scan(**kw)
        items += resp["Items"]
        if "LastEvaluatedKey" not in resp:
            return items
        kw["ExclusiveStartKey"] = resp["LastEvaluatedKey"]


def _batch_write(client, name: str, requests: list) -> None:
    """25개씩 batch_write, 처리 안 된 요청은 재시도"""
    _assert_dev(name)
    for i in range(0, len(requests), 25):
        pending = {name: requests[i:i + 25]}
        for _ in range(8):
            resp = client.batch_write_item(RequestItems=pending)
            pending = resp.get("UnprocessedItems") or {}
            if not pending:
                break
        if pending:
            raise SystemExit(f"[실패] {name}: 처리되지 않은 요청이 남았습니다")


def clone(client, prod: str, dev: str, apply: bool, reset: bool) -> None:
    _assert_dev(dev)
    prod_desc = client.describe_table(TableName=prod)["Table"]
    key_names = [k["AttributeName"] for k in prod_desc["KeySchema"]]
    items = _scan_all(client, prod)
    exists = _table_exists(client, dev)
    print(f"\n{prod} ({len(items)}행) → {dev} ({'있음' if exists else '없음 → 생성'})")

    if not apply:
        return

    if not exists:
        _create_dev_table(client, prod_desc, dev)
    elif reset:
        old = _scan_all(client, dev)
        _batch_write(client, dev, [{"DeleteRequest": {"Key": {k: it[k] for k in key_names}}} for it in old])
        print(f"  [비움] {dev}: {len(old)}행 삭제")

    _batch_write(client, dev, [{"PutRequest": {"Item": it}} for it in items])
    print(f"  [복사] {len(items)}행 완료")


def main():
    parser = argparse.ArgumentParser(description="운영 DynamoDB → 개발(_DEV) 테이블 복사")
    parser.add_argument("--apply", action="store_true", help="실제로 생성·복사 (없으면 미리보기)")
    parser.add_argument("--reset", action="store_true", help="복사 전에 개발 테이블을 비움")
    parser.add_argument("--tables", nargs="+", choices=list(TABLE_MAP), default=list(TABLE_MAP), help="복사할 운영 테이블")
    args = parser.parse_args()

    client = boto3.client("dynamodb", region_name=REGION)
    print(f"모드: {'실행' if args.apply else '미리보기 (--apply로 실행)'}")
    for prod in args.tables:
        clone(client, prod, TABLE_MAP[prod], args.apply, args.reset)
    print("\n완료")


if __name__ == "__main__":
    sys.exit(main())
