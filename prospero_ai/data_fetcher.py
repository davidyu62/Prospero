#
# data_fetcher.py
# Prospero AI
#
# DynamoDB에서 최근 30일치 암호화폐 및 거시경제 데이터를 조회

import boto3
import json
import os
from datetime import datetime, timedelta
from typing import Dict, Optional

def _to_float_or_none(value) -> Optional[float]:
    """숫자로 변환, 값이 없거나 변환 불가면 None"""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# 크립토 지표 유효 범위 (범위 밖 값은 수집 오류로 보고 결측 처리)
# 예: 2026.03.26 이전 openInterest는 0.08 같은 다른 단위로 저장돼 변화율이 왜곡됨
VALID_RANGES = {
    "openInterest": (1_000, 10_000_000),        # BTC 수량 (정상 약 10만)
    "mvrv": (0.1, 10.0),
    "fundingRate": (-0.01, 0.01),               # 8시간 펀딩비 (decimal)
    "activeAddresses": (10_000, 10_000_000),
}

# 당일 값이 없을 때 이전 값을 대신 쓰는 최대 기간 (이보다 오래되면 결측 → 중립 점수)
MAX_STALE_DAYS = 7


def _valid_value(row: Dict, field: str) -> Optional[float]:
    """행에서 지표값을 읽어 유효 범위 안이면 float, 아니면 None"""
    v = _to_float_or_none(row.get(field))
    if v is None:
        return None
    lo, hi = VALID_RANGES.get(field, (float("-inf"), float("inf")))
    return v if lo <= v <= hi else None


def _latest_valid(rows_by_date: Dict, sorted_dates: list, field: str, max_stale_days: int = MAX_STALE_DAYS) -> Optional[float]:
    """최신 날짜부터 거슬러 올라가며 max_stale_days일 안의 첫 유효값 (sorted_dates는 최신순)"""
    if not sorted_dates:
        return None
    newest = datetime.strptime(sorted_dates[0], "%Y%m%d")
    for d in sorted_dates:
        if (newest - datetime.strptime(d, "%Y%m%d")).days > max_stale_days:
            break
        v = _valid_value(rows_by_date[d], field)
        if v is not None:
            return v
    return None


def _valid_mean(rows_by_date: Dict, field: str) -> Optional[float]:
    """기간 내 유효값 평균, 하나도 없으면 None"""
    vals = [v for v in (_valid_value(r, field) for r in rows_by_date.values()) if v is not None]
    return sum(vals) / len(vals) if vals else None


class DataFetcher:
    def __init__(self, region: str = "ap-northeast-2"):
        self.dynamodb = boto3.client("dynamodb", region_name=region)
        self.crypto_table = os.getenv("DYNAMODB_CRYPTO_TABLE", "TB_CRYPTO_DATA")
        self.macro_table = os.getenv("DYNAMODB_MACRO_TABLE", "TB_MACRO_DATA")

    def generate_date_list(self, end_date: str, days: int = 30) -> list:
        """
        날짜 문자열(yyyyMMdd)에서 역순으로 N일치 날짜 생성
        예: "20250304"에서 시작하면 ["20250304", "20250303", ..., "20250226"]
        """
        end = datetime.strptime(end_date, "%Y%m%d")
        dates = []
        for i in range(days):
            date_obj = end - timedelta(days=i)
            dates.append(date_obj.strftime("%Y%m%d"))
        return dates

    def fetch_crypto_data(self, dates: list) -> Dict[str, Dict]:
        """
        TB_CRYPTO_DATA에서 여러 날짜의 데이터를 개별 Query로 조회

        Returns: {date: {btcPrice, fearGreedIndex, ...}}
        """
        crypto_data = {}

        for date in dates:
            try:
                # Query 시도: date 파티션 키로 조회 (최신 1건)
                response = self.dynamodb.query(
                    TableName=self.crypto_table,
                    KeyConditionExpression="#date = :date",
                    ExpressionAttributeNames={"#date": "date"},
                    ExpressionAttributeValues={":date": {"S": date}},
                    ScanIndexForward=False,  # 최신순
                    Limit=1
                )

                items = response.get("Items", [])
                if items:
                    item = items[0]
                    date_str = item["date"]["S"]
                    crypto_data[date_str] = self._parse_dynamodb_item(item)
                else:
                    # Scan 폴백: Query가 결과를 못 찾으면 Scan으로 date 필터
                    response = self.dynamodb.scan(
                        TableName=self.crypto_table,
                        FilterExpression="#date = :date",
                        ExpressionAttributeNames={"#date": "date"},
                        ExpressionAttributeValues={":date": {"S": date}},
                        Limit=100
                    )

                    items = response.get("Items", [])
                    if items:
                        # timestamps 기준 최신 1건
                        latest = max(items, key=lambda x: x.get("timestamps", {}).get("S", ""))
                        date_str = latest["date"]["S"]
                        crypto_data[date_str] = self._parse_dynamodb_item(latest)

            except Exception as e:
                print(f"⚠️  {date} 크립토 데이터 조회 실패: {e}")
                # 한 날짜 실패해도 계속 진행
                continue

        print(f"📊 크립토 데이터 조회: {len(crypto_data)}개 항목 반환")
        return crypto_data

    def fetch_macro_data(self, dates: list) -> Dict[str, Dict]:
        """
        TB_MACRO_DATA에서 여러 날짜의 데이터를 개별 Query로 조회

        Returns: {date: {interestRate, cpi, ...}}
        """
        macro_data = {}

        for date in dates:
            try:
                # Query 시도: date 파티션 키로 조회 (최신 1건)
                response = self.dynamodb.query(
                    TableName=self.macro_table,
                    KeyConditionExpression="#date = :date",
                    ExpressionAttributeNames={"#date": "date"},
                    ExpressionAttributeValues={":date": {"S": date}},
                    ScanIndexForward=False,  # 최신순
                    Limit=1
                )

                items = response.get("Items", [])
                if items:
                    item = items[0]
                    date_str = item["date"]["S"]
                    macro_data[date_str] = self._parse_dynamodb_item(item)
                else:
                    # Scan 폴백: Query가 결과를 못 찾으면 Scan으로 date 필터
                    response = self.dynamodb.scan(
                        TableName=self.macro_table,
                        FilterExpression="#date = :date",
                        ExpressionAttributeNames={"#date": "date"},
                        ExpressionAttributeValues={":date": {"S": date}},
                        Limit=100
                    )

                    items = response.get("Items", [])
                    if items:
                        # timestamps 기준 최신 1건
                        latest = max(items, key=lambda x: x.get("timestamps", {}).get("S", ""))
                        date_str = latest["date"]["S"]
                        macro_data[date_str] = self._parse_dynamodb_item(latest)

            except Exception as e:
                print(f"⚠️  {date} 거시경제 데이터 조회 실패: {e}")
                # 한 날짜 실패해도 계속 진행
                continue

        print(f"📊 거시경제 데이터 조회: {len(macro_data)}개 항목 반환")
        return macro_data

    def _parse_dynamodb_item(self, item: Dict) -> Dict:
        """
        DynamoDB 형식 {S, N, NULL, BOOL, M, L, SS, NS, BS} → Python dict 변환
        """
        result = {}
        for key, value in item.items():
            if "S" in value:
                result[key] = value["S"]
            elif "N" in value:
                num_str = value["N"]
                # 정수인지 실수인지 판단
                if "." in num_str:
                    result[key] = float(num_str)
                else:
                    result[key] = int(num_str)
            elif "NULL" in value:
                result[key] = None
            elif "BOOL" in value:
                result[key] = value["BOOL"]
            elif "M" in value:
                # Map 타입 재귀 처리
                result[key] = self._parse_dynamodb_item(value["M"])
            elif "L" in value:
                # List 타입 처리
                result[key] = [self._parse_dynamodb_item({"v": item})["v"] for item in value["L"]]
            elif "SS" in value:
                # String Set
                result[key] = set(value["SS"])
            elif "NS" in value:
                # Number Set
                result[key] = {float(n) if "." in n else int(n) for n in value["NS"]}
            elif "BS" in value:
                # Binary Set
                result[key] = set(value["BS"])
        return result

    def get_30day_data(self, date_str: str) -> Dict[str, any]:
        """
        주어진 날짜 기준 최근 30일치 크립토 및 거시경제 데이터 조회

        Args:
            date_str: "yyyyMMdd" 형식의 날짜 문자열

        Returns:
            {
                "date": "20250304",
                "crypto": {date: {...}, ...},
                "macro": {date: {...}, ...}
            }
        """
        dates = self.generate_date_list(date_str, days=30)
        print(f"🔍 조회 대상 날짜: {dates}")

        crypto_data = self.fetch_crypto_data(dates)
        macro_data = self.fetch_macro_data(dates)

        # 크립토 데이터 검증
        if not crypto_data:
            raise ValueError(f"❌ TB_CRYPTO_DATA 조회 실패: 30일치 데이터 중 하나도 없음")

        # 매크로 데이터 검증
        if not macro_data:
            raise ValueError(f"❌ TB_MACRO_DATA 조회 실패: 30일치 데이터 중 하나도 없음")

        # 두 테이블의 조회된 날짜 비교
        crypto_dates = set(crypto_data.keys())
        macro_dates = set(macro_data.keys())

        missing_crypto_dates = set(dates) - crypto_dates
        missing_macro_dates = set(dates) - macro_dates

        if missing_crypto_dates:
            print(f"⚠️  TB_CRYPTO_DATA 누락 날짜: {missing_crypto_dates}")
        if missing_macro_dates:
            print(f"⚠️  TB_MACRO_DATA 누락 날짜: {missing_macro_dates}")

        # 최소 데이터 요구: 30일 중 최소 20일 이상 필요
        min_required_days = 20
        if len(crypto_dates) < min_required_days:
            raise ValueError(f"❌ TB_CRYPTO_DATA 불충분: {len(crypto_dates)}일/30일 (최소 {min_required_days}일 필요)")

        if len(macro_dates) < min_required_days:
            raise ValueError(f"❌ TB_MACRO_DATA 불충분: {len(macro_dates)}일/30일 (최소 {min_required_days}일 필요)")

        return {
            "date": date_str,
            "crypto": crypto_data,
            "macro": macro_data
        }

    def format_for_analyzer(self, data: Dict) -> Dict:
        """
        score_analyzer가 기대하는 current/30d_ago 형식으로 변환

        TB_CRYPTO_DATA 필드명(camelCase) → score_analyzer 필드명(snake_case) 변환
        btcPrice → btc_change30d/btc_change7d 변화율 계산
        fearGreedIndex → fear_greed_current + fear_greed_avg30d 계산
        openInterest → oi_change30d 계산
        """
        crypto_data = data["crypto"]  # {date: {...}}
        macro_data = data["macro"]    # {date: {...}}

        sorted_dates = sorted(crypto_data.keys(), reverse=True)
        sorted_macro_dates = sorted(macro_data.keys(), reverse=True)

        # current: 가장 최신 날짜
        crypto_current_raw = crypto_data[sorted_dates[0]]

        # 30일 전: 30번째 인덱스 또는 가장 오래된 데이터
        crypto_30d_raw = crypto_data[sorted_dates[min(29, len(sorted_dates) - 1)]]

        # 7일 전
        crypto_7d_raw = crypto_data[sorted_dates[min(7, len(sorted_dates) - 1)]]

        # BTC 변화율 계산
        btc_current = float(crypto_current_raw.get("btcPrice", 0) or 0)
        btc_30d = float(crypto_30d_raw.get("btcPrice", 0) or 0)
        btc_7d = float(crypto_7d_raw.get("btcPrice", 0) or 0)
        btc_change30d = round((btc_current - btc_30d) / btc_30d * 100, 2) if btc_30d else 0
        btc_change7d = round((btc_current - btc_7d) / btc_7d * 100, 2) if btc_7d else 0

        # Fear & Greed 30일 평균
        fear_greed_values = [
            float(v["fearGreedIndex"]) for v in crypto_data.values()
            if v.get("fearGreedIndex") is not None
        ]
        fear_greed_avg30d = round(sum(fear_greed_values) / len(fear_greed_values), 2) if fear_greed_values else 50

        # OI 변화율: 유효값끼리만 비교. 현재값은 최근 7일, 30일 전 값은 가장 오래된 7일 안에서 찾고 없으면 None(중립)
        oi_current = _latest_valid(crypto_data, sorted_dates, "openInterest")
        oldest = datetime.strptime(sorted_dates[-1], "%Y%m%d")
        oi_30d = next(
            (v for d in reversed(sorted_dates)
             if (datetime.strptime(d, "%Y%m%d") - oldest).days <= MAX_STALE_DAYS
             for v in [_valid_value(crypto_data[d], "openInterest")] if v is not None),
            None,
        )
        oi_change30d = round((oi_current - oi_30d) / oi_30d * 100, 2) if oi_current and oi_30d else None

        # Macro: current / 30d_ago
        macro_current_raw = macro_data[sorted_macro_dates[0]]
        macro_30d_raw = macro_data[sorted_macro_dates[min(29, len(sorted_macro_dates) - 1)]]

        # MVRV: 결측이면 최근 7일 안의 마지막 값, 그것도 없으면 None(중립 점수). 예전 기본값 1.0은 '저평가'로 읽혀 매수 쪽으로 치우쳤음
        mvrv_current = _latest_valid(crypto_data, sorted_dates, "mvrv")
        mvrv_avg30d = _valid_mean(crypto_data, "mvrv")
        mvrv_avg30d = round(mvrv_avg30d, 4) if mvrv_avg30d is not None else None

        # 펀딩비: 결측이면 최근 7일 안의 마지막 값, 없으면 None(중립)
        funding_rate = _latest_valid(crypto_data, sorted_dates, "fundingRate")

        # 활성 주소: 결측이면 최근 7일 안의 마지막 값, 없으면 None(중립). 예전 기본값 750,000은 실제 평균과 비교돼 임의 점수가 나왔음
        active_addresses_current = _latest_valid(crypto_data, sorted_dates, "activeAddresses")
        active_addresses_avg30d = _valid_mean(crypto_data, "activeAddresses")
        active_addresses_avg30d = round(active_addresses_avg30d, 0) if active_addresses_avg30d is not None else None

        return {
            "crypto": {
                "current": {
                    "btcPrice": btc_current,
                    "btc_change30d": btc_change30d,
                    "btc_change7d": btc_change7d,
                    "fear_greed_current": float(crypto_current_raw.get("fearGreedIndex", 50) or 50),
                    "fear_greed_avg30d": fear_greed_avg30d,
                    "long_short_ratio": float(crypto_current_raw.get("longShortRatio", 1.0) or 1.0),
                    "oi_change30d": oi_change30d,                 # None = 유효한 OI 없음
                    "mvrv_current": mvrv_current,                 # None = 결측
                    "mvrv_avg30d": mvrv_avg30d,
                    "funding_rate": funding_rate,                 # None = 결측
                    "active_addresses_current": int(active_addresses_current) if active_addresses_current is not None else None,
                    "active_addresses_avg30d": active_addresses_avg30d,
                },
                "30d_ago": {
                    "btcPrice": btc_30d,
                }
            },
            "macro": {
                "current": {
                    "interest_rate_current": float(macro_current_raw.get("interestRate", 3.0) or 3.0),
                    "treasury10y": float(macro_current_raw.get("treasury10y", 4.0) or 4.0),
                    "m2": float(macro_current_raw.get("m2", 22000) or 22000),
                    "dxy_current": float(macro_current_raw.get("dollarIndex", 120) or 120),
                    "dxy_30d_ago": float(macro_30d_raw.get("dollarIndex", 120) or 120),
                    "unemployment_current": float(macro_current_raw.get("unemployment", 4.0) or 4.0),
                    # cpi 필드는 지수 레벨(약 330)이라 점수에 쓰지 않는다. 전년비 상승률(cpiYoY)만 사용, 없으면 None
                    "cpi_yoy": _to_float_or_none(macro_current_raw.get("cpiYoY")),
                    "vix": float(macro_current_raw.get("vix", 20.0) or 20.0),  # NEW
                    "oil_price": float(macro_current_raw.get("oilPrice", 70.0) or 70.0),  # NEW
                    "yield_spread": float(macro_current_raw.get("yieldSpread", 0.5) or 0.5),  # NEW
                    "break_even_inflation": float(macro_current_raw.get("breakEvenInflation", 2.3) or 2.3),  # NEW
                },
                "30d_ago": {
                    "interest_rate": float(macro_30d_raw.get("interestRate", 3.0) or 3.0),
                    "m2": float(macro_30d_raw.get("m2", 22000) or 22000),
                    "dxy": float(macro_30d_raw.get("dollarIndex", 120) or 120),
                    "unemployment": float(macro_30d_raw.get("unemployment", 4.0) or 4.0),
                }
            }
        }

    def format_for_llm(self, data: Dict) -> Dict[str, str]:
        """
        LLM(ChatGPT)에 전달할 형식으로 데이터 포맷팅
        JSON 문자열로 변환하여 프롬프트에 주입 가능하게
        """
        crypto_data = data.get("crypto", {})
        macro_data = data.get("macro", {})

        # 핵심 필드 누락 시 경고만 출력하고 skip (분석은 계속 진행)
        required_crypto_fields = [
            "btcPrice", "fearGreedIndex", "longShortRatio", "openInterest",
            "fundingRate", "activeAddresses"  # v3.0 신규
        ]
        required_macro_fields = [
            "interestRate", "treasury10y", "cpi", "m2", "unemployment", "dollarIndex",
            "vix", "oilPrice", "yieldSpread", "breakEvenInflation"  # v3.0 신규
        ]

        for date, crypto_item in crypto_data.items():
            missing_fields = [f for f in required_crypto_fields if f not in crypto_item or crypto_item[f] is None]
            if missing_fields:
                print(f"⚠️  TB_CRYPTO_DATA 필드 누락 ({date}): {missing_fields} - 기본값으로 진행")

        for date, macro_item in macro_data.items():
            missing_fields = [f for f in required_macro_fields if f not in macro_item or macro_item[f] is None]
            if missing_fields:
                print(f"⚠️  TB_MACRO_DATA 필드 누락 ({date}): {missing_fields} - 기본값으로 진행")

        crypto_str = json.dumps(crypto_data, indent=2, ensure_ascii=False)
        macro_str = json.dumps(macro_data, indent=2, ensure_ascii=False)

        print(f"✅ 데이터 검증 완료: 크립토 {len(crypto_data)}일, 매크로 {len(macro_data)}일")

        return {
            "crypto_data_json": crypto_str,
            "macro_data_json": macro_str
        }
