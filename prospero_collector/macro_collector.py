"""
Prospero_collector - Macro data collector
매크로 경제 데이터 조회 (FRED API)
"""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

import requests

FRED_SERIES = {
    "interestRate": "FEDFUNDS",              # 미국 금리
    "treasury10y": "DGS10",                  # 10년물 국채 금리
    "cpi": "CPIAUCSL",                       # CPI
    "m2": "M2SL",                            # M2 통화량
    "unemployment": "UNRATE",                # 실업률
    "dollarIndex": "DTWEXBGS",               # 연준 광의 달러지수 (Broad, 2006.01=100). ICE DXY와 단위가 다름 (약 1.17배)
    "vix": "VIXCLS",                         # VIX 지수
    "oilPrice": "DCOILWTICO",                # WTI 유가
    "yieldSpread": "T10Y2Y",                 # 10년-2년 금리 스프레드
    "breakEvenInflation": "T10YIE",          # 10년 기대 인플레이션
}

# 단위 변환이 필요한 시리즈: {저장 필드명: (series_id, FRED units 파라미터)}
# CPIAUCSL은 지수 레벨(약 330)이므로, 점수 계산에는 전년 동월 대비 상승률(%)을 따로 저장한다.
# 기존 "cpi" 필드(지수 레벨)는 앱이 사용 중이므로 그대로 둔다.
FRED_SERIES_WITH_UNITS = {
    "cpiYoY": ("CPIAUCSL", "pc1"),           # CPI 전년비 상승률 (%)
}

# 휴일·월별 시리즈 fallback 조회 범위 (월별 CPI는 발표 지연으로 최신 관측일이 60일보다 오래될 수 있음)
FALLBACK_LOOKBACK_DAYS = 120


def get_macro_data(date: str, fred_api_key: str) -> Optional[dict]:
    """
    매크로 데이터 조회
    date: yyyyMMdd 형식
    fred_api_key: FRED API 키
    Returns: {interestRate, treasury10y, cpi, m2, unemployment, dollarIndex, vix, oilPrice, yieldSpread, breakEvenInflation}
    """
    if not fred_api_key:
        print("[WARN] FRED API 키가 없습니다.")
        return None

    try:
        formatted_date = f"{date[:4]}-{date[4:6]}-{date[6:8]}"

        result = {}
        for attr_name, series_id in FRED_SERIES.items():
            value = _get_fred_data(series_id, formatted_date, fred_api_key)
            if value is not None:
                quantized = value.quantize(Decimal("0.01"))
                result[attr_name] = quantized
                print(f"[INFO] {attr_name} ({series_id}) 조회 성공: {value} → {quantized}")
            else:
                print(f"[WARN] {attr_name} ({series_id}): 데이터 없음")

        for attr_name, (series_id, units) in FRED_SERIES_WITH_UNITS.items():
            value = _get_fred_data(series_id, formatted_date, fred_api_key, units=units)
            if value is not None:
                quantized = value.quantize(Decimal("0.01"))
                result[attr_name] = quantized
                print(f"[INFO] {attr_name} ({series_id}, units={units}) 조회 성공: {value} → {quantized}")
            else:
                print(f"[WARN] {attr_name} ({series_id}, units={units}): 데이터 없음")

        print(f"\n[INFO] 매크로 데이터 수집 결과: {result}\n")
        return result if result else None
    except Exception as e:
        print(f"[ERROR] Macro 데이터 조회 실패: {e}")
        return None


def _get_fred_data(series_id: str, date: str, api_key: str, units: str = "lin") -> Optional[Decimal]:
    """
    FRED API에서 데이터 조회
    - 해당 날짜 데이터가 있으면 사용 (휴일/주말이면 없을 수 있음)
    - 없으면 최근 FALLBACK_LOOKBACK_DAYS일 범위에서 최신 관측값 사용 (fallback)
    - units: FRED 단위 변환 (lin=원값, pc1=전년 대비 %)
    """
    try:
        # 1) 먼저 해당 날짜만 조회
        value = _fetch_fred_single_date(series_id, date, api_key, units)
        if value is not None:
            return value

        # 2) fallback: 최근 범위에서 최신 값 조회 (주말/휴일·월별 시리즈 대응)
        start = (datetime.strptime(date, "%Y-%m-%d") - timedelta(days=FALLBACK_LOOKBACK_DAYS)).strftime("%Y-%m-%d")
        value = _fetch_fred_date_range(series_id, start, date, api_key, units)
        return value

    except Exception as e:
        print(f"[WARN] FRED 데이터 조회 실패 ({series_id}): {e}")
        return None


def _fetch_fred_single_date(series_id: str, date: str, api_key: str, units: str = "lin") -> Optional[Decimal]:
    """해당 날짜 데이터만 조회"""
    url = (
        f"https://api.stlouisfed.org/fred/series/observations"
        f"?series_id={series_id}&api_key={api_key}&file_type=json&units={units}"
        f"&observation_start={date}&observation_end={date}"
        f"&sort_order=desc&limit=1"
    )
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    data = r.json()
    observations = data.get("observations", [])
    if not observations:
        return None
    return _parse_observation(observations[0])


def _fetch_fred_date_range(series_id: str, start: str, end: str, api_key: str, units: str = "lin") -> Optional[Decimal]:
    """날짜 범위에서 값이 있는 최신 관측값 조회 (주말/휴일 시 이전 영업일 데이터)

    최신 관측값이 '.'(결측)일 수 있다. 예: 2025년 10월 CPI가 셧다운으로 발표되지 않아
    2026년 10월 CPI 전년비(pc1)는 계산 불가('.'). 이때는 그 이전의 값 있는 관측값을 쓴다.
    """
    url = (
        f"https://api.stlouisfed.org/fred/series/observations"
        f"?series_id={series_id}&api_key={api_key}&file_type=json&units={units}"
        f"&observation_start={start}&observation_end={end}"
        f"&sort_order=desc&limit=10"
    )
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    data = r.json()
    for obs in data.get("observations", []):
        value = _parse_observation(obs)
        if value is not None:
            return value
    return None


def _parse_observation(obs: dict) -> Optional[Decimal]:
    value_str = obs.get("value")
    if not value_str or value_str == "." or not str(value_str).strip():
        return None
    try:
        return Decimal(str(value_str))
    except Exception:
        return None
