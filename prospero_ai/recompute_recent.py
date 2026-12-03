#!/usr/bin/env python3
"""
최근 N일 AI 분석을 v6 공식으로 다시 만들기 (점수 + LLM 리포트 전체)

v6 전환 시 앱의 7일 점수 추이가 기존 공식 점수와 섞여 끊기지 않도록, 전환 직전 최근 날짜들을 다시 계산한다.
날짜마다 운영 파이프라인(lambda_function과 같은 순서)을 그대로 실행하고 TB_AI_INSIGHT에 덮어쓴다.

기본 대상은 개발 테이블(_DEV). 운영에 쓰려면 --target prod 를 명시해야 한다.

사용법:
  python recompute_recent.py --days 30                    # 미리보기: 대상 날짜만 출력
  python recompute_recent.py --days 30 --apply            # 개발 테이블에 기록 (LLM 호출 N회)
  python recompute_recent.py --days 30 --apply --target prod --end 20270301
"""

import argparse
import os
import sys
import time
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

TARGET_TABLES = {
    "dev": {"DYNAMODB_CRYPTO_TABLE": "TB_CRYPTO_DATA_DEV", "DYNAMODB_MACRO_TABLE": "TB_MACRO_DATA_DEV",
            "DYNAMODB_AI_TABLE": "TB_AI_INSIGHT_DEV"},
    "prod": {"DYNAMODB_CRYPTO_TABLE": "TB_CRYPTO_DATA", "DYNAMODB_MACRO_TABLE": "TB_MACRO_DATA",
             "DYNAMODB_AI_TABLE": "TB_AI_INSIGHT"},
}


def main():
    parser = argparse.ArgumentParser(description="최근 N일 AI 분석을 v6로 재계산")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--end", default=datetime.now(timezone.utc).strftime("%Y%m%d"), help="마지막 날짜 yyyyMMdd (기본: 오늘 UTC)")
    parser.add_argument("--target", choices=list(TARGET_TABLES), default="dev")
    parser.add_argument("--apply", action="store_true", help="실제로 계산·저장 (없으면 미리보기)")
    args = parser.parse_args()

    # .env보다 우선하도록 import 전에 테이블·공식 지정
    os.environ.update(TARGET_TABLES[args.target])
    os.environ["SCORE_FORMULA"] = "v6"

    from data_fetcher import DataFetcher
    from score_analyzer import ScoreAnalyzer
    from result_writer import ResultWriter
    from cycle_score import resolve_cycle_data

    end = datetime.strptime(args.end, "%Y%m%d")
    dates = [(end - timedelta(days=i)).strftime("%Y%m%d") for i in range(args.days - 1, -1, -1)]
    print(f"대상: {args.target} ({os.environ['DYNAMODB_AI_TABLE']}) | {dates[0]} ~ {dates[-1]} ({len(dates)}일)")
    if not args.apply:
        print("미리보기입니다. --apply 로 실행하세요. (날짜마다 LLM 1회 호출)")
        return

    fetcher, analyzer, writer = DataFetcher(), ScoreAnalyzer(), ResultWriter()
    ok, failed = [], []
    for d in dates:
        t0 = time.time()
        try:
            raw = fetcher.get_30day_data(d)
            fmt_llm = fetcher.format_for_llm(raw)
            score_data = fetcher.format_for_analyzer(raw)
            cycle_data, version = resolve_cycle_data(fetcher, d, "v6")
            if version != "v6":
                raise RuntimeError("v6 계산 실패 (외부 데이터 조회 오류) — 이 날짜는 건너뜀")
            result = analyzer.analyze(date=d, crypto_data_json=fmt_llm["crypto_data_json"],
                                      macro_data_json=fmt_llm["macro_data_json"], score_data=score_data,
                                      cycle_data=cycle_data, formula_version=version)
            writer.write_analysis(d, result)
            ok.append((d, result["total_score"], result["signal_type"], result["legacy_total_score"]))
            print(f"✅ {d}: v6 {result['total_score']} {result['signal_type']} (기존 {result['legacy_total_score']}) {time.time() - t0:.0f}초")
        except Exception as e:
            failed.append((d, str(e)))
            print(f"❌ {d}: {e}")

    print(f"\n완료: 성공 {len(ok)}일, 실패 {len(failed)}일")
    for d, e in failed:
        print(f"  실패 {d}: {e}")


if __name__ == "__main__":
    main()
