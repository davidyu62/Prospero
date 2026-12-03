#!/usr/bin/env python3
"""
Prospero_collector - 로컬 실행 스크립트
Lambda 없이 직접 실행 (로컬 개발/테스트용)

개발 테이블(_DEV)에만 저장한다. 운영 데이터는 절대 업데이트하지 않는다 (운영 옵션 없음).
운영 Lambda(prospero-collector)는 이 파일을 쓰지 않으므로 운영 동작은 그대로다.

사용법:
  python run_local.py 20261202                 # 수집 → 개발 테이블 저장
  python run_local.py 20261202 --dry-run       # 수집만, 저장 안 함
"""

import argparse
import os
import sys
from datetime import datetime

# 프로젝트 루트를 path에 추가
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# .env 로드 (python-dotenv 있으면)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from crypto_collector import get_crypto_data
from macro_collector import get_macro_data
from dynamodb_writer import save_data, get_table_names

# 개발 테이블 고정 (.env보다 우선)
DEV_TABLES = {"DYNAMODB_CRYPTO_TABLE": "TB_CRYPTO_DATA_DEV", "DYNAMODB_MACRO_TABLE": "TB_MACRO_DATA_DEV"}


def _parse_args():
    parser = argparse.ArgumentParser(description="Prospero collector 로컬 실행")
    parser.add_argument("date", nargs="?", default=datetime.now().strftime("%Y%m%d"), help="yyyyMMdd (기본: 오늘)")
    parser.add_argument("--dry-run", action="store_true", help="수집만 하고 저장하지 않음")
    args = parser.parse_args()
    try:
        datetime.strptime(args.date, "%Y%m%d")
    except ValueError:
        parser.error("날짜는 yyyyMMdd 형식이어야 합니다")
    return args


def main():
    args = _parse_args()
    date_str = args.date
    os.environ.update(DEV_TABLES)
    crypto_table, macro_table = get_table_names()
    if not (crypto_table.endswith("_DEV") and macro_table.endswith("_DEV")):
        raise SystemExit(f"[중단] 저장 대상이 개발 테이블이 아닙니다: {crypto_table}, {macro_table}")

    print(f"[INFO] Prospero_collector 로컬 실행 - 날짜: {date_str}")
    print(f"[INFO] 저장 대상: 개발 DB ({crypto_table}, {macro_table}){' - dry-run, 저장 안 함' if args.dry_run else ''}")

    # FRED API 키
    fred_key = os.environ.get("FRED_API_KEY", "")
    if not fred_key:
        print("[WARN] FRED_API_KEY 환경변수가 없습니다. 매크로 데이터는 조회되지 않습니다.")

    # 1. 크립토 데이터 조회
    crypto_data = get_crypto_data(date_str)
    print(f"[INFO] 크립토 데이터: {crypto_data}")

    # 2. 매크로 데이터 조회
    macro_data = get_macro_data(date_str, fred_key)
    print(f"[INFO] 매크로 데이터: {macro_data}")

    # 3. DynamoDB 저장
    if args.dry_run:
        print("[INFO] dry-run: 저장을 건너뜁니다.")
        return
    result = save_data(date_str, crypto_data, macro_data)
    print(f"[INFO] 저장 결과: {result}")


if __name__ == "__main__":
    main()
