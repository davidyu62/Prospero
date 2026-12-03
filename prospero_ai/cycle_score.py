#
# cycle_score.py - 투자 점수 v6 (사이클 위치 중심)
# 설계·백테스트 근거: docs/score-v6-design.md
#
# 최종 점수 = clamp(핵심 + 매크로 방향 보정, 0, 100)
#   핵심 = 100 × (0.60 × MVRV 위치 + 0.25 × 심리 + 0.15 × 가격 위치)
#     MVRV 위치: 1 − (오늘 MVRV의 직전 4년 백분위)
#     심리:      1 − (공포탐욕 90일 평균 − 10) / 80
#     가격 위치: 1 − (메이어 배수(가격/200일 이동평균)의 직전 4년 백분위)
#   매크로 방향 보정 = ±5 × 평균(금리 6개월 변화, M2 6개월 증가율, 달러 3개월 변화)
#   과열 게이트: 핵심 < 30 이면 매크로 보정의 '+'는 0
#
# 공식 선택: 환경변수 SCORE_FORMULA (기본 v5 = 기존 공식, v6 = 이 공식)
#

import bisect
import os
from datetime import datetime, timedelta, timezone
from statistics import mean
from typing import Dict, List, Optional, Tuple

import requests

FORMULA_ENV = "SCORE_FORMULA"
DEFAULT_FORMULA = "v5"   # 3월 릴리즈 전환 시 "v6"로 변경

WEIGHTS = {"mvrv_position": 0.60, "sentiment": 0.25, "price_position": 0.15}
MACRO_POINTS = 5.0
OVERHEAT_GATE = 30.0
LOOKBACK_DAYS = 1460          # 백분위 기준 기간 (4년)
MA_DAYS = 200                 # 메이어 배수 이동평균
FEAR_GREED_DAYS = 90
FEAR_GREED_MIN_DAYS = 60
MAX_HISTORY_LAG_DAYS = 3      # CoinMetrics 최신 값이 이보다 오래되면 실패로 봄

COINMETRICS_URL = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
FEAR_GREED_URL = "https://api.alternative.me/fng/"


def selected_formula() -> str:
    """현재 사용할 점수 공식 (v5 / v6)"""
    v = os.getenv(FORMULA_ENV, DEFAULT_FORMULA).strip().lower()
    return v if v in ("v5", "v6") else DEFAULT_FORMULA


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _pct_rank(window: List[float], x: float) -> float:
    """window 안에서 x보다 작은 값의 비율 (0~1)"""
    s = sorted(window)
    return bisect.bisect_left(s, x) / len(s)


# ============================================================================
# 데이터 조회
# ============================================================================

def fetch_btc_history(end_date: str) -> List[Tuple[str, float, float]]:
    """CoinMetrics BTC (날짜, 가격, MVRV) — end_date(yyyyMMdd) 이하, 오래된 순"""
    end = datetime.strptime(end_date, "%Y%m%d")
    start = end - timedelta(days=LOOKBACK_DAYS + MA_DAYS + 40)
    rows, url = [], COINMETRICS_URL
    params = {
        "assets": "btc", "metrics": "PriceUSD,CapMVRVCur", "frequency": "1d",
        "start_time": start.strftime("%Y-%m-%dT00:00:00Z"),
        "end_time": end.strftime("%Y-%m-%dT23:59:59Z"),
        "page_size": 10000,
    }
    while url:
        r = requests.get(url, params=params, timeout=30)
        r.raise_for_status()
        j = r.json()
        for x in j.get("data", []):
            if x.get("PriceUSD") and x.get("CapMVRVCur"):
                rows.append((x["time"][:10].replace("-", ""), float(x["PriceUSD"]), float(x["CapMVRVCur"])))
        url, params = j.get("next_page_url"), None
    return sorted(r for r in rows if r[0] <= end_date)


def fetch_fear_greed(end_date: str) -> List[Tuple[str, int]]:
    """alternative.me 공포탐욕 (날짜, 값) — end_date 이하 최근 90일, 오래된 순"""
    end = datetime.strptime(end_date, "%Y%m%d").replace(tzinfo=timezone.utc)
    limit = max(0, (datetime.now(timezone.utc) - end).days) + FEAR_GREED_DAYS + 10
    r = requests.get(FEAR_GREED_URL, params={"limit": limit, "format": "json"}, timeout=30)
    r.raise_for_status()
    out = []
    for x in r.json().get("data", []):
        d = datetime.fromtimestamp(int(x["timestamp"]), timezone.utc)
        if end - timedelta(days=FEAR_GREED_DAYS) < d <= end + timedelta(hours=23, minutes=59):
            out.append((d.strftime("%Y%m%d"), int(x["value"])))
    return sorted(set(out))


def fetch_macro_points(fetcher, end_date: str) -> Dict[str, Optional[dict]]:
    """DB 매크로 값: 현재, 91일 전, 182일 전 (각 기준일부터 최대 7일 이전까지 중 가장 가까운 날)"""
    end = datetime.strptime(end_date, "%Y%m%d")
    out = {}
    for label, back in (("now", 0), ("3m", 91), ("6m", 182)):
        dates = [(end - timedelta(days=back + k)).strftime("%Y%m%d") for k in range(8)]
        found = fetcher.fetch_macro_data(dates)
        out[label] = found[max(found)] if found else None
    return out


# ============================================================================
# 계산
# ============================================================================

def _macro_direction(macro: Dict[str, Optional[dict]]) -> Tuple[Optional[float], Dict]:
    """매크로 방향 (-1~+1) — 금리 인하 / M2 증가 가속 / 달러 약세면 +. 계산 가능한 항목만 평균"""
    now, m3, m6 = macro.get("now"), macro.get("3m"), macro.get("6m")
    parts, detail = [], {}

    def num(row, key):
        try:
            return float(row.get(key)) if row and row.get(key) is not None else None
        except (TypeError, ValueError):
            return None

    r_now, r_6m = num(now, "interestRate"), num(m6, "interestRate")
    if r_now is not None and r_6m is not None:
        detail["rate_change_6m"] = round(r_now - r_6m, 2)
        parts.append(_clamp((r_6m - r_now) / 1.0, -1, 1))
    m_now, m_6m = num(now, "m2"), num(m6, "m2")
    if m_now and m_6m:
        growth = (m_now / m_6m - 1) * 100
        detail["m2_growth_6m"] = round(growth, 2)
        parts.append(_clamp((growth - 2.0) / 3.0, -1, 1))          # 6개월 +2%가 평상시
    d_now, d_3m = num(now, "dollarIndex"), num(m3, "dollarIndex")
    if d_now and d_3m:
        change = (d_now / d_3m - 1) * 100
        detail["dollar_change_3m"] = round(change, 2)
        parts.append(_clamp(-change / 4.0, -1, 1))
    return (mean(parts) if parts else None), detail


def compute_cycle_score(history: List[Tuple[str, float, float]], fear_greed: List[Tuple[str, int]],
                        macro: Dict[str, Optional[dict]], end_date: str) -> Dict:
    """v6 점수 계산. 필수 데이터(가격·MVRV 이력, 공포탐욕 90일)가 부족하면 ValueError"""
    need = LOOKBACK_DAYS + MA_DAYS
    if len(history) < need:
        raise ValueError(f"BTC 이력 부족: {len(history)}일 (필요 {need}일)")
    last_date = history[-1][0]
    lag = (datetime.strptime(end_date, "%Y%m%d") - datetime.strptime(last_date, "%Y%m%d")).days
    if lag > MAX_HISTORY_LAG_DAYS:
        raise ValueError(f"BTC 이력 최신일이 너무 오래됨: {last_date} (기준 {end_date})")
    if len(fear_greed) < FEAR_GREED_MIN_DAYS:
        raise ValueError(f"공포탐욕 90일 데이터 부족: {len(fear_greed)}일")

    prices = [p for _, p, _ in history]
    mvrvs = [m for _, _, m in history]
    i = len(history) - 1

    # 메이어 배수 (가격 / 200일 이동평균)
    cs = [0.0]
    for p in prices:
        cs.append(cs[-1] + p)

    def mayer(k):
        return prices[k] / ((cs[k + 1] - cs[k + 1 - MA_DAYS]) / MA_DAYS)

    mvrv_pct = _pct_rank(mvrvs[i - LOOKBACK_DAYS:i], mvrvs[i])
    mayer_now = mayer(i)
    mayer_pct = _pct_rank([mayer(k) for k in range(i - LOOKBACK_DAYS, i)], mayer_now)
    fg90 = mean(v for _, v in fear_greed)

    comp = {
        "mvrv_position": 1 - mvrv_pct,
        "sentiment": 1 - _clamp((fg90 - 10) / 80),
        "price_position": 1 - mayer_pct,
    }
    core = 100 * sum(WEIGHTS[k] * comp[k] for k in WEIGHTS)

    macro_dir, macro_detail = _macro_direction(macro)
    macro_adj = MACRO_POINTS * macro_dir if macro_dir is not None else 0.0
    gate = core < OVERHEAT_GATE and macro_adj > 0
    if gate:
        macro_adj = 0.0
    total = round(_clamp(core + macro_adj, 0, 100), 1)

    return {
        "formula_version": "v6",
        "total_score": total,
        "cycle_score": round(core, 1),
        "mvrv_position_score": round(comp["mvrv_position"] * 100, 1),
        "sentiment_score": round(comp["sentiment"] * 100, 1),
        "price_position_score": round(comp["price_position"] * 100, 1),
        "macro_direction_score": round(macro_adj, 2),
        "overheat_gate_applied": gate,
        "metrics": {
            "as_of": last_date,
            "mvrv": round(mvrvs[i], 3),
            "mvrv_percentile": round(mvrv_pct * 100, 1),
            "mayer_multiple": round(mayer_now, 3),
            "mayer_percentile": round(mayer_pct * 100, 1),
            "fear_greed_90d": round(fg90, 1),
            "fear_greed_days": len(fear_greed),
            "macro_available": macro_dir is not None,
            **macro_detail,
        },
    }


def confidence_v6(cycle: Dict, signal_score: float) -> Dict:
    """핵심 3요소가 신호 방향과 같은 쪽인지로 신뢰도 판정"""
    direction = "bullish" if signal_score >= 58 else "bearish" if signal_score < 38 else "neutral"

    def side(v):
        return "bullish" if v >= 60 else "bearish" if v <= 40 else "neutral"

    sides = [side(cycle[k]) for k in ("mvrv_position_score", "sentiment_score", "price_position_score")]
    aligned = sum(s == direction for s in sides)
    label = "High" if aligned == 3 else "Medium" if aligned == 2 else "Low"
    return {"label": label, "aligned_count": aligned, "conflicted_count": 3 - aligned}


def build_cycle_score(fetcher, end_date: str) -> Dict:
    """외부 데이터 조회 + v6 계산. 실패하면 예외"""
    history = fetch_btc_history(end_date)
    fear_greed = fetch_fear_greed(end_date)
    macro = fetch_macro_points(fetcher, end_date)
    return compute_cycle_score(history, fear_greed, macro, end_date)


def resolve_cycle_data(fetcher, end_date: str, formula: Optional[str] = None) -> Tuple[Optional[Dict], str]:
    """선택된 공식에 따라 (v6 데이터 또는 None, 공식 버전) 반환 (Lambda·run_local 공용)

    v6인데 외부 데이터 조회·계산이 실패하면 기존 공식으로 계산하고 'v5-fallback'으로 표시한다.
    """
    formula = formula or selected_formula()
    if formula != "v6":
        return None, "v5"
    try:
        data = build_cycle_score(fetcher, end_date)
        print(f"🧭 점수 공식 v6: 총점 {data['total_score']} (핵심 {data['cycle_score']}, 매크로 {data['macro_direction_score']:+.2f})")
        return data, "v6"
    except Exception as e:
        print(f"⚠️  v6 점수 계산 실패 → 기존 공식(v5)으로 계산: {e}")
        return None, "v5-fallback"
