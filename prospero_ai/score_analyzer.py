#
# score_analyzer.py - v5.1
# Prospero AI - Python 기반 점수 계산 + LLM 연결 해석 분석
#
# v5.0 개선사항:
# - Cross-indicator analysis (지표 간 관계 분석)
# - Signal rationale (신호 결정 근거)
# - Bullish/Bearish factors (상승/약세 요소 목록)
# - Confidence label + reason (신뢰도 판정)
# - Python 기반 경량 Confidence 계산
# - 향상된 프롬프트 (연결 해석 중심)
#
# v5.1 (리포트 가독성):
# - headline(결론 한 줄), watch_point(지켜볼 것) 필드 추가
# - 해요체·짧은 문장·의미 먼저·용어 풀이 문체 규칙, 근거는 '의미 — 설명 (수치)' 형태
# 모델 교체 (2026-11): gpt-4-turbo 종료 대응 → 기본 gpt-5.4-mini (OPENAI_MODEL로 변경 가능), JSON 모드 적용

import json
import os
import math
from typing import Dict, Optional
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

# ============================================================================
# 상수 및 설정
# ============================================================================

# OpenAI 모델 기본값 (환경변수 OPENAI_MODEL / OPENAI_REASONING_EFFORT로 재정의 가능)
DEFAULT_MODEL = "gpt-5.4-mini"
DEFAULT_REASONING_EFFORT = "low"

# 연준 광의 달러지수(DTWEXBGS) 구간 경계. ICE DXY 95/100/105/110을 약 1.17배로 환산
DOLLAR_BROAD_THRESHOLDS = (111.0, 117.0, 123.0, 129.0)
DOLLAR_BROAD_STRONG = 120.5      # 강달러 판단 (DXY 103 상당)
DOLLAR_BROAD_TREND_STEP = 1.2    # 30일 변화 '의미 있는 상승' 기준 (DXY 1포인트 상당)

# Max adjustment values for regime (더 정교한 강도 기반 조정)
REGIME_ADJUSTMENTS_MAX = {
    "dip_buy": 6.0,          # 역발상 최고 매수 기회
    "trend_follow": 3.0,     # 추세 추종 시장
    "neutral": 0.0,
    "risk_off": -4.0,        # 위험회피 환경
    "euphoria": -6.0         # 고점 경고
}

# LLM System Prompt (연결 해석 중심)
SYSTEM_PROMPT = """당신은 기관투자자 산하 암호화폐 분석 애널리스트입니다.
이미 계산된 투자 점수에 기반하여 **연결된 정성적 분석**을 작성하세요.

[핵심 원칙]
- 점수는 절대 변경하지 마세요 (Python에서 확정됨)
- 지표 간의 관계와 충돌을 분석하세요
- 왜 이 신호(Buy/Hold/Sell)인지 명확히 설명하세요
- 신호를 뒷받침하는 / 반박하는 요소를 구분하세요
- 실제 지표값을 기반으로 작성 (점수 레이블만 아님)

[점수 해석 주의 - 반드시 숙지하세요]
- 일부 점수는 '역발상(contrarian)' 방식입니다. 점수가 높다 ≠ 지표가 "좋은/상승" 방향이라는 뜻이 아닙니다.
- btc_trend_score: **BTC 가격이 하락할수록 점수가 높아집니다** (저가 매수 기회 관점). 따라서 이 점수로 가격 방향을 판단하지 마세요.
  → BTC 상승/하락 여부는 **반드시 아래 [핵심 지표 계산값]의 'BTC 30일/7일 변화율(%)' 부호**로만 판단하세요. 음수=하락, 양수=상승.
- fear_greed_score: 공포(지수가 낮을수록)일수록 점수가 높아집니다.
- long_short_score, mvrv_score, funding_rate_score 등도 역발상/저평가 관점이라 점수가 높을수록 "조건이 매수에 유리"하다는 의미이지 지표값 자체가 상승했다는 뜻이 아닙니다.
- 모든 추세·방향 서술은 점수가 아니라 제공된 [핵심 지표 계산값]의 실제 수치에 근거하세요.

[한글 용어 정의 - 반드시 이 용어를 사용하세요]
- BTC 추세 = BTC 변화율 (30일, 7일)
- 공포탐욕지수 = Fear & Greed Index
- 롱숏비율 = Long/Short Ratio
- 미결제약정 = Open Interest (OI)
  → "OI + 가격" 으로 표현할 때도 있음
  → "개방이자율", "개방 관심도" 같은 잘못된 표현 금지
- MVRV = Market Value to Realized Value (영문 그대로)
- 기준금리 = Interest Rate (Federal Funds Rate)
- 10년물금리 = 10-Year Treasury Yield
  → "10년물 국채수익률", "10년물 국채" 로도 표현 가능
- M2 통화량 = M2 Money Supply
- 달러인덱스 = 연준 광의 달러지수 (Fed Broad Dollar Index). ICE DXY가 아니며 약 120이 보통 수준
  → "달러 인덱스" 로도 표현 가능. "DXY"라고 쓰지 마세요
- CPI는 반드시 [핵심 지표 계산값]의 'CPI 전년비 상승률'만 사용. [원본 데이터]의 cpi 값은 지수 레벨이므로 % 로 쓰지 마세요
- 실업률 = Unemployment Rate
- CPI = Consumer Price Index 전년비 상승률 (인플레이션)
- 펀딩비 = Funding Rate (선물 자금 조달 비율); 음수 = 숏 우위 = 역발상 매수
- 활성주소 = Active Addresses (BTC 네트워크 활성도)
- VIX = Volatility Index (공포지수); 낮을수록 안정
- WTI유가 = Oil Price (USD/배럴); 과도 상승 = 인플레이션 압박
- 금리차 = Yield Spread (T10Y2Y); 역전 = 경기침체 선행 신호
- 기대인플레이션 = Break-Even Inflation (10Y BE); 2% 근처 최적

[분석 패턴 예시]
- 공포탐욕지수 낮음 + BTC 하락 + 미결제약정 감소 => 레버리지 정리/저가 매수 신호
- BTC 상승 + 미결제약정 급증 => 레버리지 과열 (위험 신호)
- BTC 약함 + 거시경제 개선 => 하단 제한적 (상승 베이스)
- BTC 강함 + 고기준금리 + 강달러인덱스 => 랠리 취약성 (유동성 부족)
- 펀딩비 음수 + 공포탐욕지수 낮음 => 레버리지 정리 완료, 강한 역발상 신호
- VIX 급등 + 원유 고가 => 스태그플레이션 우려, 위험자산 회피
- 금리차 역전 + 기대인플레이션 상승 => 연준 딜레마, 긴축 유지 가능성

[독자와 문체 - 가장 중요]
- 독자는 코인 투자 초보자도 포함된 일반 앱 사용자입니다. 휴대폰 화면에서 3초 안에 이해돼야 합니다.
- 한국어는 친근한 해요체로 씁니다. ("~해요", "~예요")
- 결론을 먼저, 근거는 나중에 씁니다.
- 한 문장은 40자 안팎으로 짧게. 한 문장에 숫자는 2개까지만.
- 숫자만 던지지 말고 의미를 먼저 말하세요. ("롱숏비율 3.14" X → "상승에 베팅한 사람이 3배 많아요 (롱숏비율 3.14)" O)
- 전문 용어(미결제약정, 펀딩비, MVRV 등)는 쓰더라도 바로 뒤에 쉬운 말로 풀어 주세요.
- "시사합니다", "제약합니다", "견인" 같은 보고서체 표현은 쓰지 마세요.
- 한국어 필드에서 신호 이름은 한국어로: Strong Buy=강력 매수, Buy=매수, Hold=관망, Partial Sell=부분 매도, Strong Sell=강력 매도.
  지표 약어(OI 등)는 "미결제약정(OI)"처럼 한국어를 먼저 쓰세요.

[응답 구조]
{
  "headline": "결론 한 줄 (30자 이내). 지금 무엇을 하면 좋은지 행동 방향을 담아요. 신호와 반드시 일치. 예: '바닥 신호는 보이지만 아직은 지켜볼 때예요'",
  "headline_en": "One-line conclusion (max 60 chars), action-oriented, consistent with the signal",

  "watch_point": "지켜볼 것 한 문장 (50자 이내). 어떤 변화가 생기면 판단이 바뀌는지. 예: '롱 쏠림이 풀리면 점수가 오를 수 있어요'",
  "watch_point_en": "One sentence (max 90 chars): what change would shift the view",

  "bullish_factors": ["매수 쪽 근거 1 (의미 먼저, 괄호 안에 수치)", "근거 2", "근거 3"],
  "bullish_factors_en": ["bullish factor 1 (meaning first, number in parentheses)", "..."],
  "bearish_factors": ["조심할 근거 1 (의미 먼저, 괄호 안에 수치)", "근거 2"],
  "bearish_factors_en": ["bearish factor 1 (meaning first, number in parentheses)", "..."],

  "signal_rationale": "왜 이 점수인지 2~3문장 (120자 이내). 어느 쪽 근거가 더 무거웠는지",
  "signal_rationale_en": "2-3 sentences (max 220 chars): why this score, which side weighed more",

  "cross_indicator_analysis": "상세 분석 3~4문장 (200자 이내). 지표끼리 어떻게 맞물리는지, 짧은 문장으로",
  "cross_indicator_analysis_en": "Detailed analysis, 3-4 short sentences (max 350 chars)",

  "confidence_reason": "신뢰도 설명 1~2문장 (80자 이내). 예: '17개 지표 중 9개가 같은 방향이라 보통이에요'",
  "confidence_reason_en": "1-2 sentences (max 150 chars)",

  "indicator_explanations": {
    "btc_trend": "현상+의미 2~3문장",
    "fear_greed": "...",
    "long_short": "...",
    "open_interest": "...",
    "mvrv": "...",
    "funding_rate": "...",
    "active_addresses": "...",
    "interest_rate": "...",
    "treasury10y": "...",
    "m2": "...",
    "dollar_index": "...",
    "unemployment": "...",
    "cpi": "...",
    "vix": "...",
    "oil_price": "...",
    "yield_spread": "...",
    "break_even_inflation": "...",
    "interaction": "..."
  },
  "indicator_explanations_en": { ... 동일 17개 ... }
}

[작성 원칙]
- headline: 앱 맨 위에 크게 보이는 가장 중요한 필드. 숫자 없이 쉬운 말로, 행동 방향(사도 좋다 / 나눠서 / 지켜보자 / 줄이자)을 담으세요.
  좋은 예: "바닥 신호는 보이지만 아직은 지켜볼 때예요"
  나쁜 예: "BTC 30일 -22.66% 하락 및 OI 증가로 중립 신호" (숫자 나열, 행동 없음)
- bullish_factors / bearish_factors: 각 항목 40자 안팎, 2~3개. "의미 — 짧은 설명 (지표 수치)" 형태.
  좋은 예: "시장이 극단적 공포예요 — 과거엔 바닥 근처에서 자주 나왔어요 (공포탐욕 19)"
  좋은 예: "상승 베팅이 몰려 있어요 — 더 떨어지면 강제 청산이 이어질 수 있어요 (롱숏비율 3.14)"
  나쁜 예: "OI 30일 +3.35%, 롱숏비율 3.14, 펀딩비 +0.0065%" (숫자 나열)
- signal_rationale: "매수 근거 vs 조심할 근거 중 어느 쪽이 더 무거웠나"를 쉬운 말로.
- cross_indicator_analysis: 접어 두는 상세 분석. 그래도 짧은 문장으로, 한 문장에 숫자 2개까지.
- watch_point: 구체적인 조건으로. ("시장 상황을 지켜봐야 해요" 같은 빈말 금지)
- headline의 행동 방향은 신호에 맞춰 이 표현 중 하나의 뜻을 쓰세요:
  Strong Buy → "적극적으로 사 볼 만해요" / Buy → "나눠서 사 볼 만해요" / Hold → "지금은 지켜볼 때예요"
  Partial Sell → "비중을 줄이는 걸 고려할 때예요" / Strong Sell → "위험 관리가 먼저예요"
- 지표가 "올랐다/내렸다/늘었다/줄었다"는 방향 표현은 [핵심 지표 계산값]에 변화율이나 30일 전 값이 있는 지표에만 쓰세요.
  나머지 지표(10년물금리, VIX, 유가 등)는 현재 수준이 높다/낮다로만 말하세요. 방향을 지어내지 마세요.
"""

HUMAN_TEMPLATE = """{score_header}

[핵심 지표 계산값 - 모든 추세·방향 서술의 1차 근거로 사용하세요]
{key_metrics_block}

[원본 데이터]
암호화폐: {crypto_data_json}
거시경제: {macro_data_json}

[필수 분석 항목] — 시스템 지시의 [독자와 문체]를 모든 한국어 필드에 적용하세요

1. **headline / headline_en**: 결론 한 줄. {signal_type} 신호와 일치, 숫자 없이 행동 방향 포함

2. **watch_point / watch_point_en**: 판단이 바뀔 구체적 조건 한 문장

3. **bullish_factors / bullish_factors_en**: 2~3개, "의미 — 짧은 설명 (수치)" 형태

4. **bearish_factors / bearish_factors_en**: 2~3개, 같은 형태

5. **signal_rationale / signal_rationale_en**: 왜 {total_score}점({signal_type})인지 2~3문장

6. **cross_indicator_analysis / cross_indicator_analysis_en**: 지표 간 관계 상세 분석 3~4문장

7. **confidence_reason / confidence_reason_en**: 신뢰도가 {confidence_label}인 이유 1~2문장, 지표 일치 개수 포함

8. **indicator_explanations (한국어)**: 17개 지표 각각 2~3문장, 쉬운 말로
    - btc_trend, fear_greed, long_short, open_interest, mvrv, funding_rate, active_addresses, interest_rate, treasury10y, m2, dollar_index, unemployment, cpi, vix, oil_price, yield_spread, break_even_inflation, interaction

9. **indicator_explanations_en (English)**: 동일 17개

[중요]
- 모든 설명은 **실제 지표값**으로 근거 제시
- **BTC 추세(상승/하락)는 반드시 [핵심 지표 계산값]의 'BTC 30일/7일 변화율(%)' 부호로 판단** (btc_trend_score로 판단 금지)
- 점수 레이블(High/Low)만 사용하지 말 것
- 빈말 피하기 (예: "변동성이 높다" → "상승 베팅이 몰려 있어요 (롱숏비율 3.1)")
- 각 필드는 정확히 JSON 형식으로 반환
- 빠진 필드 없이 모두 작성"""


# v5 점수 머리말 (기존 공식)
SCORE_HEADER_V5 = """[투자 점수 및 국면]
총점: {total_score}/100 ({signal_type})
기본점수: {base_score:.1f}
시장국면: {regime} (강도: {regime_strength:.2f})

[조정값]
국면조정: {regime_adjustment:+.1f}점
상호작용: {interaction_score:+.1f}점

[지표 점수 (17개)]
{indicator_scores_json}"""

# v6 점수 머리말 (사이클 위치 중심, docs/score-v6-design.md)
SCORE_HEADER_V6 = """[투자 점수 - 중장기 사이클 위치 기준]
총점: {total_score}/100 ({signal_type})
점수 뜻: 높을수록 중장기로 '싸고 공포가 큰 구간'(분할 매수 유리), 낮을수록 '비싸고 환희가 큰 구간'(비중 축소 고려)

[점수 구성]
핵심(사이클 위치) {cycle_score:.1f}점 = MVRV 위치 {mvrv_position_score:.0f} × 60% + 심리 {sentiment_score:.0f} × 25% + 가격 위치 {price_position_score:.0f} × 15%
(각 요소 0~100: 60 이상 = 매수 쪽, 40 이하 = 매도 쪽, 그 사이 = 중립)
- MVRV 위치 {mvrv_position_score:.0f}점 [{mvrv_side}]: MVRV {mvrv:.2f}, 최근 4년 중 {mvrv_percentile:.0f}% 지점 (낮을수록 저평가)
- 심리 {sentiment_score:.0f}점 [{sentiment_side}]: 공포탐욕 **90일 평균** {fear_greed_90d:.0f} (낮을수록 공포). 오늘 하루 값이 아니라 90일 평균입니다
- 가격 위치 {price_position_score:.0f}점 [{price_side}]: 200일 이동평균 대비 {mayer_multiple:.2f}배, 최근 4년 중 {mayer_percentile:.0f}% 지점
- 신호({signal_type})와 같은 방향인 핵심 요소: {aligned_count}/3 → 신뢰도 {confidence_label}
매크로 방향 보정: {macro_direction_score:+.1f}점 ({macro_detail}){gate_note}

[작성 규칙 - v6]
- signal_rationale은 위 점수 구성(MVRV 위치·심리·가격 위치·매크로 방향)으로 설명하세요.
- 롱숏비율·펀딩비·OI·BTC 30일 추세·매크로 지표 수준은 총점에 들어가지 않습니다. '단기 타이밍 참고'로만 설명하세요.
- 각 요소의 방향은 위 [대괄호] 표시를 그대로 따르세요. 공포탐욕 '오늘 값'으로 심리 요소의 방향을 판단하지 마세요.
- confidence_reason은 "핵심 3요소 중 {aligned_count}개가 신호와 같은 방향" 이라는 숫자를 그대로 쓰고, 나머지 요소가 왜 다른지 설명하세요.

[참고 지표 점수 (17개, 총점에 직접 반영되지 않음)]
{indicator_scores_json}"""


def _side_label(score: float) -> str:
    """v6 요소 점수(0~100) → 방향 표시"""
    return "매수 쪽" if score >= 60 else "매도 쪽" if score <= 40 else "중립"


def _format_score_header_v6(cycle: Dict, signal_type: str, aligned_count: int, confidence_label: str,
                            indicator_scores_json: str) -> str:
    """v6 프롬프트 머리말 구성"""
    m = cycle.get("metrics", {})
    parts = []
    if m.get("rate_change_6m") is not None:
        parts.append(f"기준금리 6개월 변화 {m['rate_change_6m']:+.2f}%p")
    if m.get("m2_growth_6m") is not None:
        parts.append(f"M2 6개월 증가율 {m['m2_growth_6m']:+.2f}%")
    if m.get("dollar_change_3m") is not None:
        parts.append(f"달러지수 3개월 변화 {m['dollar_change_3m']:+.2f}%")
    return SCORE_HEADER_V6.format(
        total_score=cycle["total_score"], signal_type=signal_type,
        cycle_score=cycle["cycle_score"], mvrv_position_score=cycle["mvrv_position_score"],
        sentiment_score=cycle["sentiment_score"], price_position_score=cycle["price_position_score"],
        mvrv=m.get("mvrv", 0), mvrv_percentile=m.get("mvrv_percentile", 0),
        fear_greed_90d=m.get("fear_greed_90d", 0), mayer_multiple=m.get("mayer_multiple", 0),
        mayer_percentile=m.get("mayer_percentile", 0),
        macro_direction_score=cycle["macro_direction_score"],
        macro_detail=", ".join(parts) if parts else "매크로 데이터 부족 → 0점",
        gate_note=" — 고평가 구간이라 매크로 호재는 점수에 더하지 않음" if cycle.get("overheat_gate_applied") else "",
        mvrv_side=_side_label(cycle["mvrv_position_score"]), sentiment_side=_side_label(cycle["sentiment_score"]),
        price_side=_side_label(cycle["price_position_score"]),
        aligned_count=aligned_count, confidence_label=confidence_label, indicator_scores_json=indicator_scores_json,
    )


# ============================================================================
# 연속 점수 계산 함수들 (기존 유지)
# ============================================================================

def _score_btc_trend(change30d: float, change7d: float) -> float:
    """BTC 30일 가격 추세 (0~10)"""
    t = -change30d / 20.0
    sigmoid = 1.0 / (1.0 + math.exp(-t))
    score = sigmoid * 10.0

    if change30d < -30 and change7d < -15:
        score = max(0, score - 1.0)

    return round(min(10, max(0, score)), 2)


def _score_fear_greed(current: float, avg30d: float) -> float:
    """공포탐욕지수 (0~18) - v3.0 배점 조정"""
    weighted = current * 0.6 + avg30d * 0.4
    inverted = 100.0 - weighted
    score = (inverted / 100.0) ** 0.8 * 18.0

    return round(min(18, max(0, score)), 2)


def _score_long_short(ratio: float) -> float:
    """롱숏비율 (0~14) - v3.0 배점 조정"""
    score = 14.0 * max(0.0, (1.5 - ratio) / (1.5 - 0.7))
    return round(min(14, max(0, score)), 2)


def _score_open_interest(price_change: float, oi_change: Optional[float]) -> float:
    """OI + 가격 (0~8) - v3.0 배점 조정

    price_change: BTC 30일 가격 변화율(%), oi_change: OI 30일 변화율(%).
    v3.1: 이전에는 price_change 자리에도 OI 변화율이 들어가 가격 방향이 반영되지 않던 버그가 있었다.
    oi_change가 None(유효한 OI 없음)이면 중립 4.0점.
    """
    if oi_change is None:
        return 4.0
    if price_change < 0 and oi_change < 0:
        base = 6.4  # 건강한 정리
    elif price_change > 0 and oi_change < 0:
        base = 4.8  # 숏커버링
    elif price_change > 0 and oi_change > 0:
        base = 4.0  # 레버리지 과열
    elif price_change < 0 and oi_change > 0:
        base = 1.6  # 숏 추가
    else:
        base = 4.0

    if abs(price_change) > 10 and abs(oi_change) > 10:
        base += 0.8 if base > 4 else -0.8

    return round(min(8, max(0, base)), 2)


def _score_interest_rate(rate_current: float, rate_30d_ago: float) -> float:
    """기준금리 (0~8) - v3.0 배점 조정"""
    if rate_current <= 1.0:
        level_score = 7.2
    elif rate_current <= 2.5:
        level_score = 7.2 - (rate_current - 1.0) / 1.5 * 2.4
    elif rate_current <= 4.0:
        level_score = 4.8 - (rate_current - 2.5) / 1.5 * 2.4
    elif rate_current <= 5.0:
        level_score = 2.4 - (rate_current - 4.0) * 1.6
    else:
        level_score = 0.8

    trend_adjustment = 0
    if rate_30d_ago != 0:
        if rate_current < rate_30d_ago:
            trend_adjustment = 0.8
        elif rate_current > rate_30d_ago:
            trend_adjustment = -0.8

    return round(min(8, max(0, level_score + trend_adjustment)), 2)


def _score_treasury10y(treasury10y: float) -> float:
    """10년물 금리 수준 (0~5) - v3.0 spread 조정 제거, 배점 조정"""
    if treasury10y < 3.0:
        level_score = 3.75
    elif treasury10y <= 4.0:
        level_score = 3.75 - (treasury10y - 3.0) / 1.0 * 0.625
    elif treasury10y <= 5.0:
        level_score = 3.125 - (treasury10y - 4.0) / 1.0 * 1.25
    else:
        level_score = 0.625

    return round(min(5, max(0, level_score)), 2)


def _score_m2(m2_current: float, m2_30d_ago: float) -> float:
    """M2 통화량 (0~6) - v3.0 배점 조정"""
    if m2_30d_ago == 0:
        return 3.0

    percent_change = ((m2_current - m2_30d_ago) / m2_30d_ago) * 100

    if percent_change > 1.0:
        score = 6.0
    elif percent_change > 0.3:
        score = 3.0 + (percent_change - 0.3) / 0.7 * 3.0
    elif percent_change >= 0:
        score = 1.5 + percent_change / 0.3 * 1.5
    else:
        score = max(0, 1.5 + percent_change * 1.5)

    return round(min(6, max(0, score)), 2)


def _score_dollar_index(dxy_current: float, dxy_30d_ago: float) -> float:
    """달러인덱스 (0~5) - v3.1: 연준 광의 달러지수(DTWEXBGS) 기준

    수집 데이터는 ICE DXY가 아니라 FRED DTWEXBGS(약 DXY × 1.17)다.
    기존 DXY 기준 구간(95/100/105/110)을 광의 지수 기준으로 환산한다.
    """
    b = DOLLAR_BROAD_THRESHOLDS  # (111, 117, 123, 129) ≈ DXY (95, 100, 105, 110)
    if dxy_current < b[0]:
        level_score = 4.29
    elif dxy_current <= b[1]:
        level_score = 4.29 - (dxy_current - b[0]) / (b[1] - b[0]) * 0.714
    elif dxy_current <= b[2]:
        level_score = 3.57 - (dxy_current - b[1]) / (b[2] - b[1]) * 1.429
    elif dxy_current <= b[3]:
        level_score = 2.14 - (dxy_current - b[2]) / (b[3] - b[2]) * 1.429
    else:
        level_score = 0.0

    trend_adjustment = 0
    if dxy_30d_ago != 0 and dxy_current < dxy_30d_ago:
        trend_adjustment = 0.714
    elif dxy_30d_ago != 0 and dxy_current > dxy_30d_ago:
        trend_adjustment = -0.714

    return round(min(5, max(0, level_score + trend_adjustment)), 2)


def _score_unemployment(unemp_current: float, unemp_30d_ago: float) -> float:
    """실업률 (0~3) - v3.0 배점 조정"""
    change = unemp_current - unemp_30d_ago
    score = 1.875 - change * 2.25

    return round(min(3, max(0, score)), 2)


def _score_mvrv(mvrv_current: Optional[float], mvrv_avg30d: Optional[float]) -> float:
    """MVRV - Market Value to Realized Value (0~4) - v3.0 배점 조정

    v3.1: 결측이면 중립 2.0점 (이전 기본값 1.0은 '저평가'로 읽혀 거의 만점이 나왔음).
    """
    if mvrv_current is None:
        return 2.0
    if mvrv_avg30d is None:
        mvrv_avg30d = mvrv_current
    weighted = mvrv_current * 0.6 + mvrv_avg30d * 0.4

    if weighted <= 1.0:
        score = 4.0  # 저평가 - 매수 신호
    elif weighted <= 1.5:
        score = 4.0 - (weighted - 1.0) / 0.5 * 1.6  # 4.0 ~ 2.4
    elif weighted <= 2.0:
        score = 2.4 - (weighted - 1.5) / 0.5 * 1.6  # 2.4 ~ 0.8
    else:
        score = 0.0  # 고평가 - 매도 신호

    return round(min(4, max(0, score)), 2)


def _score_cpi(cpi_value: Optional[float]) -> float:
    """CPI 전년비 상승률(%) (0~2) - v3.1

    v3.0까지는 CPI 지수 레벨(약 330)이 들어와 항상 2.5%로 대체되는 버그가 있었다.
    이제 cpiYoY(전년비 %)만 받는다. 값이 없거나 비정상이면 중립 1.0점.
    """
    if cpi_value is None or cpi_value < -5 or cpi_value > 20:
        return 1.0

    if cpi_value <= 2.0:
        score = 2.0
    elif cpi_value <= 4.5:
        score = 2.0 - (cpi_value - 2.0) / 2.5 * 2.0
    else:
        score = 0.0

    return round(min(2, max(0, score)), 2)


def _score_funding_rate(funding_rate: Optional[float]) -> float:
    """펀딩비 역발상 점수 (0~4)

    funding_rate: decimal (예: -0.000008 = -0.0008%)
    음수(숏이 롱에게 지불) = 역발상 매수 신호 = 높은 점수
    결측(None)이면 중립 2.0점
    """
    if funding_rate is None:
        return 2.0
    rate_pct = funding_rate * 100

    if rate_pct <= -0.05:
        score = 4.0
    elif rate_pct <= -0.01:
        score = 3.0 + ((-rate_pct - 0.01) / 0.04)
    elif rate_pct < 0:
        score = 2.5 + ((-rate_pct) / 0.01) * 0.5
    elif rate_pct == 0:
        score = 2.0
    elif rate_pct <= 0.01:
        score = 2.0 - (rate_pct / 0.01) * 1.0
    elif rate_pct <= 0.05:
        score = 1.0 - ((rate_pct - 0.01) / 0.04)
    else:
        score = 0.0

    return round(min(4, max(0, score)), 2)


def _score_active_addresses(current: Optional[int], avg30d: Optional[float]) -> float:
    """활성 주소 수 점수 (0~2)

    30일 평균 대비 변화율로 평가
    증가 = 네트워크 활성도 상승 = 긍정적
    결측(None)이면 중립 1.0점
    """
    if current is None or avg30d is None or avg30d <= 0:
        return 1.0

    change_pct = (current - avg30d) / avg30d * 100

    if change_pct >= 10:
        score = 2.0
    elif change_pct >= 0:
        score = 1.0 + change_pct / 10
    elif change_pct >= -10:
        score = 1.0 - abs(change_pct) / 10 * 0.5
    else:
        score = max(0, 0.5 - (abs(change_pct) - 10) / 10 * 0.5)

    return round(min(2, max(0, score)), 2)


def _score_vix(vix: float) -> float:
    """VIX 변동성지수 점수 (0~4)

    낮을수록 위험자산(크립토) 우호 환경
    """
    if vix <= 15:
        score = 4.0
    elif vix <= 20:
        score = 4.0 - (vix - 15) / 5 * 1.0
    elif vix <= 25:
        score = 3.0 - (vix - 20) / 5 * 1.0
    elif vix <= 30:
        score = 2.0 - (vix - 25) / 5 * 1.5
    elif vix <= 40:
        score = 0.5 - (vix - 30) / 10 * 0.5
    else:
        score = 0.0

    return round(min(4, max(0, score)), 2)


def _score_oil_price(oil_price: float) -> float:
    """WTI 원유가격 점수 (0~2)

    적정가(60~80 USD): 경기 건강 신호
    과도하게 높음(90+): 인플레이션 압박
    """
    if 60 <= oil_price <= 80:
        score = 2.0
    elif 50 <= oil_price < 60:
        score = 1.5 + (oil_price - 50) / 10 * 0.5
    elif 80 < oil_price <= 90:
        score = 2.0 - (oil_price - 80) / 10 * 0.5
    elif 40 <= oil_price < 50:
        score = 1.0 + (oil_price - 40) / 10 * 0.5
    elif 90 < oil_price <= 100:
        score = 1.5 - (oil_price - 90) / 10 * 0.5
    elif oil_price < 40:
        score = max(0, 1.0 - (40 - oil_price) / 20)
    else:
        score = max(0, 1.0 - (oil_price - 100) / 20)

    return round(min(2, max(0, score)), 2)


def _score_yield_spread(yield_spread: float) -> float:
    """T10Y2Y 금리차 점수 (0~3)

    양수(정상): 경기 확장 기대
    음수(역전): 경기침체 선행 신호
    """
    if yield_spread >= 1.5:
        score = 3.0
    elif yield_spread >= 0.5:
        score = 2.5 + (yield_spread - 0.5) / 1.0 * 0.5
    elif yield_spread >= 0.0:
        score = 1.5 + yield_spread / 0.5 * 1.0
    elif yield_spread >= -0.5:
        score = 1.5 - abs(yield_spread) / 0.5 * 0.5
    elif yield_spread >= -1.5:
        score = 1.0 - (abs(yield_spread) - 0.5) / 1.0 * 0.5
    else:
        score = max(0, 0.5 - (abs(yield_spread) - 1.5) * 0.3)

    return round(min(3, max(0, score)), 2)


def _score_break_even_inflation(bei: float) -> float:
    """기대인플레이션(10Y BE) 점수 (0~2)

    Fed 목표 2% 근처가 최적
    높을수록 긴축 압박
    """
    if 1.8 <= bei <= 2.3:
        score = 2.0
    elif 2.3 < bei <= 2.5:
        score = 2.0 - (bei - 2.3) / 0.2 * 0.5
    elif 1.5 <= bei < 1.8:
        score = 2.0 - (1.8 - bei) / 0.3 * 0.5
    elif 2.5 < bei <= 3.0:
        score = 1.5 - (bei - 2.5) / 0.5 * 1.0
    elif 1.0 <= bei < 1.5:
        score = 1.5 - (1.5 - bei) / 0.5 * 1.0
    elif bei > 3.0:
        score = max(0, 0.5 - (bei - 3.0) * 0.5)
    else:
        score = 0.0

    return round(min(2, max(0, score)), 2)


# ============================================================================
# Regime Detection with Strength (v4.1 개선)
# ============================================================================

def detect_regime(crypto_values: Dict, macro_values: Dict) -> Dict:
    """시장 국면 감지 + 강도 계산

    Returns:
        {
            "regime": "dip_buy" | "trend_follow" | "risk_off" | "euphoria" | "neutral",
            "strength": 0.0~1.0 (확률값)
        }
    """
    btc_change30d = crypto_values.get("btc_change30d", 0)
    fear_greed = crypto_values.get("fear_greed_current", 50)
    oi_change30d = crypto_values.get("oi_change30d")  # None = 유효한 OI 없음 → OI 조건은 건너뜀
    interest_rate = macro_values.get("interest_rate_current", 3.0)
    dxy_current = macro_values.get("dxy_current", 120)
    dxy_30d_ago = macro_values.get("dxy_30d_ago", 120)

    dxy_trend = dxy_current - dxy_30d_ago

    # Dip Buy: BTC 급락 + 극도 공포 + OI 감소 + DXY 안정
    dip_buy_score = 0.0
    if btc_change30d < -15:
        dip_buy_score += 0.3
    if fear_greed < 30:
        dip_buy_score += 0.3
    if oi_change30d is not None and oi_change30d < 0:
        dip_buy_score += 0.2
    if dxy_trend <= DOLLAR_BROAD_TREND_STEP:
        dip_buy_score += 0.2
    dip_buy_strength = min(1.0, dip_buy_score)

    # Euphoria: BTC 급등 + 극도 탐욕 + OI 증가
    euphoria_score = 0.0
    if btc_change30d > 25:
        euphoria_score += 0.35
    if fear_greed > 75:
        euphoria_score += 0.35
    if oi_change30d is not None and oi_change30d > 15:
        euphoria_score += 0.3
    euphoria_strength = min(1.0, euphoria_score)

    # Risk Off: 고금리 + 강달러 + 달러 상승 추세
    risk_off_score = 0.0
    if interest_rate > 4.5:
        risk_off_score += 0.3
    if dxy_current > DOLLAR_BROAD_STRONG:
        risk_off_score += 0.3
    if dxy_trend > DOLLAR_BROAD_TREND_STEP:
        risk_off_score += 0.4
    risk_off_strength = min(1.0, risk_off_score)

    # Trend Follow: BTC 중등 상승 + 공포탐욕 중립 상향
    trend_follow_score = 0.0
    if 5 < btc_change30d < 30:
        trend_follow_score += 0.3
    if 50 <= fear_greed <= 75:
        trend_follow_score += 0.3
    if oi_change30d is not None and 0 <= oi_change30d <= 20:
        trend_follow_score += 0.4
    trend_follow_strength = min(1.0, trend_follow_score)

    # Regime 결정 (가장 높은 score)
    scores = {
        "dip_buy": dip_buy_strength,
        "euphoria": euphoria_strength,
        "risk_off": risk_off_strength,
        "trend_follow": trend_follow_strength,
        "neutral": 0.5  # 기본값
    }

    regime = max(scores, key=scores.get)
    strength = scores[regime]

    # neutral로 갈 조건 (모든 강도가 약함)
    if strength < 0.4:
        regime = "neutral"
        strength = 0.5

    return {"regime": regime, "strength": strength}


def calculate_interaction_score(btc_change30d: float, macro_scores: Dict) -> float:
    """상호작용 점수 (±3) - 축소된 역할

    BTC 방향성 x Macro 환경만 고려
    """
    macro_total = sum(macro_scores.values())
    macro_ratio = (macro_total / 40.0) * 100  # 0~40 범위를 0~100으로

    if btc_change30d < 0 and macro_ratio >= 55:
        interaction = 3.0   # 약세인데 매크로 강함 = 매수 신호
    elif btc_change30d > 0 and macro_ratio >= 55:
        interaction = 1.5   # 강세+매크로 강함 = 약한 추가 상승
    elif 45 <= macro_ratio < 55:
        interaction = 0.5   # 중립 환경
    elif btc_change30d > 0 and macro_ratio < 45:
        interaction = -2.0  # 강세인데 매크로 약함 = 취약
    else:
        interaction = 0.0

    return round(interaction, 2)


def compute_confidence_label(indicator_scores: Dict, final_score: float, regime_strength: float) -> Dict:
    """경량의 Confidence 판정 (High / Medium / Low)

    지표들이 최종 신호 방향과 일치하는 정도를 평가
    Returns: {"label": "High" | "Medium" | "Low", "aligned_count": int, "conflicted_count": int}
    """
    # 신호 방향 판정
    if final_score >= 58:
        signal_direction = "bullish"
    elif final_score >= 38:
        signal_direction = "neutral"
    else:
        signal_direction = "bearish"

    # 각 지표의 방향 판정 (각 지표 max의 절반 기준) - v3.0 신규 지표 포함
    crypto_bullish = [
        indicator_scores.get("btc_trend_score", 5) > 5,
        indicator_scores.get("fear_greed_score", 9) > 9,        # 18/2=9
        indicator_scores.get("long_short_score", 7) > 7,
        indicator_scores.get("open_interest_score", 4) > 4,      # 8/2=4
        indicator_scores.get("funding_rate_score", 2) > 2,       # NEW: 4/2=2
        indicator_scores.get("active_addresses_score", 1) > 1,   # NEW: 2/2=1
    ]

    macro_bullish = [
        indicator_scores.get("interest_rate_score", 4) > 4,      # 8/2=4
        indicator_scores.get("treasury10y_score", 2.5) > 2.5,    # 5/2=2.5
        indicator_scores.get("m2_score", 3) > 3,                 # 6/2=3
        indicator_scores.get("dollar_index_score", 2.5) > 2.5,   # 5/2=2.5
        indicator_scores.get("unemployment_score", 1.5) > 1.5,   # 3/2=1.5
        indicator_scores.get("cpi_score", 1) > 1,                # 2/2=1
        indicator_scores.get("vix_score", 2) > 2,                # NEW: 4/2=2
        indicator_scores.get("oil_price_score", 1) > 1,          # NEW: 2/2=1
        indicator_scores.get("yield_spread_score", 1.5) > 1.5,   # NEW: 3/2=1.5
        indicator_scores.get("break_even_inflation_score", 1) > 1, # NEW: 2/2=1
    ]

    all_bullish = crypto_bullish + macro_bullish
    bullish_count = sum(all_bullish)
    total_indicators = len(all_bullish)
    bearish_count = total_indicators - bullish_count

    # 신호 방향과 지표 일치도 평가
    if signal_direction == "bullish":
        alignment = bullish_count / total_indicators
    elif signal_direction == "bearish":
        alignment = bearish_count / total_indicators
    else:
        alignment = 0.5  # 중립: 일치도 50%

    # Regime strength도 고려 (강도가 약하면 confidence 낮음)
    strength_factor = regime_strength  # 0.0~1.0

    # 최종 confidence
    combined_confidence = (alignment * 0.7 + strength_factor * 0.3)

    if combined_confidence >= 0.65:
        label = "High"
    elif combined_confidence >= 0.45:
        label = "Medium"
    else:
        label = "Low"

    return {
        "label": label,
        "aligned_count": bullish_count if signal_direction == "bullish" else bearish_count,
        "conflicted_count": bearish_count if signal_direction == "bullish" else bullish_count,
        "alignment_ratio": round(alignment, 2),
        "strength_factor": round(strength_factor, 2)
    }


# ============================================================================
# 헬퍼 함수
# ============================================================================

def _ensure_field(obj: Dict, key: str, default_value) -> None:
    """Dict에 필드가 없으면 기본값으로 설정 (In-place)"""
    if key not in obj or obj[key] is None:
        obj[key] = default_value


# ============================================================================
# ScoreAnalyzer 클래스
# ============================================================================

def _is_reasoning_model(model: str) -> bool:
    """추론형 모델(gpt-5*, o1/o3/o4 계열) 여부 판별. 이름에 'chat'이 포함된 모델은 비추론형으로 취급"""
    name = (model or "").lower()
    if "chat" in name:
        return False
    return name.startswith(("gpt-5", "o1", "o3", "o4"))


class ScoreAnalyzer:
    def __init__(self, model: str = None):
        model = model or os.getenv("OPENAI_MODEL", DEFAULT_MODEL)

        llm_kwargs = {
            "model": model,
            "timeout": float(os.getenv("OPENAI_TIMEOUT", "90")),
            "max_retries": 1,
            # JSON 모드: 응답을 항상 JSON 객체로 강제 (프롬프트에 'JSON' 문구 포함 필요)
            "model_kwargs": {"response_format": {"type": "json_object"}},
        }

        reasoning_effort = None
        if _is_reasoning_model(model):
            # 추론형 모델은 temperature 미지원 → reasoning_effort만 전달 (빈 값이면 미전송)
            reasoning_effort = os.getenv("OPENAI_REASONING_EFFORT", DEFAULT_REASONING_EFFORT)
            if reasoning_effort:
                llm_kwargs["reasoning_effort"] = reasoning_effort
        else:
            llm_kwargs["temperature"] = float(os.getenv("OPENAI_TEMPERATURE", "0.7"))

        self.model_name = model
        self.llm = ChatOpenAI(**llm_kwargs)
        print(f"🤖 LLM 모델: {model} (reasoning_effort={reasoning_effort or '미전송'})")

    def analyze(self, date: str, crypto_data_json: str, macro_data_json: str, score_data: Dict = None,
                cycle_data: Optional[Dict] = None, formula_version: str = "v5") -> Dict:
        """종합 분석

        Args:
            score_data: format_for_analyzer()가 반환한 current/30d_ago 형식 데이터.
                        없으면 crypto_data_json을 날짜별 형식으로 직접 파싱 시도.
            cycle_data: cycle_score.build_cycle_score() 결과. 있으면 총점·신호·신뢰도를 v6로 계산
                        (기존 v5 점수는 legacy_total_score와 지표별 점수로 계속 저장 → 1.1 앱 호환)
            formula_version: 저장할 공식 버전 표시 (v5 / v6 / v5-fallback)
        """

        # 1. 점수 계산용 데이터 결정
        if score_data:
            crypto_dict = score_data["crypto"]
            macro_dict = score_data["macro"]
        else:
            crypto_dict = json.loads(crypto_data_json)
            macro_dict = json.loads(macro_data_json)

        # 2. 지표 점수 계산
        indicator_scores = self.calculate_indicator_scores(crypto_dict, macro_dict)

        # 3. 시장 국면 감지 (current 레벨 데이터 전달)
        crypto_current = crypto_dict.get("current", crypto_dict)
        macro_current = macro_dict.get("current", macro_dict)
        regime_result = detect_regime(crypto_current, macro_current)
        regime = regime_result["regime"]
        regime_strength = regime_result["strength"]

        # 4. 조정값 계산 (v3.0 신규 지표 포함)
        regime_adjustment = REGIME_ADJUSTMENTS_MAX.get(regime, 0) * regime_strength
        interaction_score = calculate_interaction_score(
            crypto_current.get("btc_change30d", 0),
            {k: v for k, v in indicator_scores.items() if k.endswith("_score") and k in [
                "interest_rate_score", "treasury10y_score", "m2_score",
                "dollar_index_score", "unemployment_score", "cpi_score",
                "vix_score", "oil_price_score", "yield_spread_score",   # NEW
                "break_even_inflation_score"                             # NEW
            ]}
        )

        # 5. Normalized 점수 계산 (v3.0 신규 지표 포함)
        crypto_score_raw = sum([
            indicator_scores["btc_trend_score"],
            indicator_scores["fear_greed_score"],
            indicator_scores["long_short_score"],
            indicator_scores["open_interest_score"],
            indicator_scores["mvrv_score"],
            indicator_scores["funding_rate_score"],       # NEW
            indicator_scores["active_addresses_score"],   # NEW
        ])
        crypto_score_normalized = (crypto_score_raw / 60.0) * 100  # 0~60 범위를 0~100으로

        macro_score_raw = sum([
            indicator_scores["interest_rate_score"],
            indicator_scores["treasury10y_score"],
            indicator_scores["m2_score"],
            indicator_scores["dollar_index_score"],
            indicator_scores["unemployment_score"],
            indicator_scores["cpi_score"],
            indicator_scores["vix_score"],                    # NEW
            indicator_scores["oil_price_score"],              # NEW
            indicator_scores["yield_spread_score"],           # NEW
            indicator_scores["break_even_inflation_score"],   # NEW
        ])
        macro_score_normalized = (macro_score_raw / 40.0) * 100  # 0~40 범위를 0~100으로

        # 6. Base Score (정규화된 지표의 합)
        base_score_raw = crypto_score_raw + macro_score_raw

        # 7. Final Score
        final_score = base_score_raw + regime_adjustment + interaction_score
        final_score = round(min(100, max(0, final_score)), 1)

        # 8. 신호 결정
        signal_type, signal_color = self._determine_signal(final_score)

        # 9. Confidence 계산 (Python 기반, 경량)
        confidence_result = compute_confidence_label(indicator_scores, final_score, regime_strength)
        confidence_label = confidence_result["label"]

        # 9-1. v6: 총점·신호·신뢰도를 사이클 위치 점수로 교체 (v5 총점은 참고용으로 보관)
        legacy_total_score = final_score
        if cycle_data:
            from cycle_score import confidence_v6
            final_score = cycle_data["total_score"]
            signal_type, signal_color = self._determine_signal(final_score)
            confidence_result = confidence_v6(cycle_data, final_score)
            confidence_label = confidence_result["label"]
            formula_version = "v6"

        # 10. LLM 설명 생성 (연결 해석 중심)
        indicator_scores_json = json.dumps(indicator_scores, indent=2, ensure_ascii=False)
        if cycle_data:
            score_header = _format_score_header_v6(cycle_data, signal_type, confidence_result["aligned_count"],
                                                   confidence_label, indicator_scores_json)
        else:
            score_header = SCORE_HEADER_V5.format(
                total_score=final_score, signal_type=signal_type, base_score=base_score_raw, regime=regime,
                regime_strength=regime_strength, regime_adjustment=regime_adjustment,
                interaction_score=interaction_score, indicator_scores_json=indicator_scores_json)

        # 계산된 핵심 지표값을 LLM에 명시적으로 전달 (점수만으로 방향을 오판하지 않도록)
        key_metrics_block = self._build_key_metrics_block(crypto_current, macro_current)

        human_msg = HUMAN_TEMPLATE.format(
            score_header=score_header,
            total_score=final_score,
            signal_type=signal_type,
            confidence_label=confidence_label,
            key_metrics_block=key_metrics_block,
            crypto_data_json=crypto_data_json,
            macro_data_json=macro_data_json
        )

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=human_msg)
        ]

        response = self.llm.invoke(messages)

        # 출력 토큰 한도 도달로 응답이 잘린 경우 경고 (JSON 파싱 실패 진단용)
        finish_reason = (getattr(response, "response_metadata", None) or {}).get("finish_reason")
        if finish_reason == "length":
            print(f"⚠️  LLM 응답이 토큰 한도로 잘렸습니다 (finish_reason=length, model={self.model_name})")

        llm_response = self._parse_llm_response(response.content, confidence_label)

        # 11. 결과 구성
        result = {
            # 핵심 점수
            "total_score": final_score,
            "base_score": round(base_score_raw, 1),
            "crypto_score": round(crypto_score_raw, 1),
            "macro_score": round(macro_score_raw, 1),
            "crypto_score_normalized": round(crypto_score_normalized, 1),
            "macro_score_normalized": round(macro_score_normalized, 1),

            # 신호 및 신뢰도
            "signal_type": signal_type,
            "signal_color": signal_color,
            "confidence_label": confidence_label,
            "confidence_aligned_count": confidence_result["aligned_count"],
            "confidence_conflicted_count": confidence_result["conflicted_count"],

            # 국면 및 조정
            "regime": regime,
            "regime_strength": round(regime_strength, 2),
            "regime_adjustment": round(regime_adjustment, 1),
            "interaction_score": round(interaction_score, 2),
            "adjustments": {
                "regime_adjustment": round(regime_adjustment, 1),
                "interaction_score": round(interaction_score, 2)
            },

            # 지표 점수
            **indicator_scores,

            # 분석 설명 (v5.0: 연결 해석 중심, analysis_summary 제거)
            # v5.1: 결론 한 줄 + 지켜볼 것 (리포트 가독성 개선)
            "headline": llm_response.get("headline", ""),
            "headline_en": llm_response.get("headline_en", ""),
            "watch_point": llm_response.get("watch_point", ""),
            "watch_point_en": llm_response.get("watch_point_en", ""),

            "cross_indicator_analysis": llm_response.get("cross_indicator_analysis", ""),
            "cross_indicator_analysis_en": llm_response.get("cross_indicator_analysis_en", ""),
            "signal_rationale": llm_response.get("signal_rationale", ""),
            "signal_rationale_en": llm_response.get("signal_rationale_en", ""),
            "bullish_factors": llm_response.get("bullish_factors", []),
            "bullish_factors_en": llm_response.get("bullish_factors_en", []),
            "bearish_factors": llm_response.get("bearish_factors", []),
            "bearish_factors_en": llm_response.get("bearish_factors_en", []),
            "confidence_reason": llm_response.get("confidence_reason", ""),
            "confidence_reason_en": llm_response.get("confidence_reason_en", ""),
            "indicator_explanations": llm_response.get("indicator_explanations", {}),
            "indicator_explanations_en": llm_response.get("indicator_explanations_en", {}),

            # 공식 버전 (v5 / v6 / v5-fallback). v6이면 total_score는 사이클 위치 점수, legacy_total_score는 기존 공식
            "formula_version": formula_version,
            "legacy_total_score": legacy_total_score,
            **({k: cycle_data[k] for k in ("cycle_score", "mvrv_position_score", "sentiment_score",
                                            "price_position_score", "macro_direction_score")} if cycle_data else {}),
            **({"cycle_metrics": cycle_data.get("metrics", {})} if cycle_data else {}),

            # 메타데이터
            "date": date
        }

        # 12. 결과 검증
        self._validate_result(result)

        return result

    def _build_key_metrics_block(self, crypto_current: Dict, macro_current: Dict) -> str:
        """계산된 핵심 지표값을 LLM 프롬프트용 텍스트 블록으로 구성

        점수(역발상 로직 포함)만으로는 LLM이 가격 방향을 오판할 수 있으므로,
        format_for_analyzer()가 계산한 실제 변화율·수치를 명시적으로 전달한다.
        """
        def g(d, k, default):
            v = d.get(k, default)
            return default if v is None else v

        btc_change30d = g(crypto_current, "btc_change30d", 0)
        btc_change7d = g(crypto_current, "btc_change7d", 0)
        oi_change30d = crypto_current.get("oi_change30d")
        mvrv_cur, mvrv_avg = crypto_current.get("mvrv_current"), crypto_current.get("mvrv_avg30d")
        funding = crypto_current.get("funding_rate")
        aa_cur, aa_avg = crypto_current.get("active_addresses_current"), crypto_current.get("active_addresses_avg30d")
        missing = "데이터 없음 (이 지표는 언급하지 마세요)"
        yield_spread = g(macro_current, "yield_spread", 0.5)

        lines = [
            f"BTC 현재가: ${g(crypto_current, 'btcPrice', 0):,.0f}",
            f"BTC 30일 변화율: {btc_change30d:+.2f}%  ← 부호로 상승(+)/하락(-) 판단",
            f"BTC 7일 변화율: {btc_change7d:+.2f}%  ← 부호로 상승(+)/하락(-) 판단",
            f"공포탐욕지수: {g(crypto_current, 'fear_greed_current', 50):.0f} (30일 평균 {g(crypto_current, 'fear_greed_avg30d', 50):.0f})",
            f"롱숏비율: {g(crypto_current, 'long_short_ratio', 1.0):.2f}",
            f"미결제약정(OI) 30일 변화율: {oi_change30d:+.2f}%" if oi_change30d is not None else f"미결제약정(OI) 30일 변화율: {missing}",
            (f"MVRV: {mvrv_cur:.2f} (30일 평균 {(mvrv_avg if mvrv_avg is not None else mvrv_cur):.2f})"
             if mvrv_cur is not None else f"MVRV: {missing}"),
            (f"펀딩비: {funding * 100:+.4f}% (음수=숏 우위=역발상 매수)" if funding is not None else f"펀딩비: {missing}"),
            (f"활성주소: {int(aa_cur):,} (30일 평균 {int(aa_avg):,})"
             if aa_cur is not None and aa_avg is not None else f"활성주소: {missing}"),
            f"기준금리: {g(macro_current, 'interest_rate_current', 3.0):.2f}%",
            f"10년물금리: {g(macro_current, 'treasury10y', 4.0):.2f}%",
            f"달러인덱스(연준 광의 지수, DXY 아님·약 120이 보통 수준): {g(macro_current, 'dxy_current', 120):.2f} (30일 전 {g(macro_current, 'dxy_30d_ago', 120):.2f})",
            (f"CPI 전년비 상승률: {macro_current['cpi_yoy']:.2f}%" if macro_current.get("cpi_yoy") is not None
             else "CPI 전년비 상승률: 데이터 없음 (CPI는 언급하지 마세요)"),
            f"VIX: {g(macro_current, 'vix', 20.0):.2f}",
            f"WTI유가: ${g(macro_current, 'oil_price', 70.0):.2f}",
            f"금리차(T10Y2Y): {yield_spread:+.2f}% (음수=장단기 역전=침체 신호)",
            f"기대인플레이션(10Y BE): {g(macro_current, 'break_even_inflation', 2.3):.2f}%",
        ]
        return "\n".join(lines)

    def calculate_indicator_scores(self, crypto_dict: Dict, macro_dict: Dict) -> Dict:
        """11개 지표 점수 계산"""

        crypto_current = crypto_dict.get("current", {})
        crypto_30d_ago = crypto_dict.get("30d_ago", {})

        macro_current = macro_dict.get("current", {})
        macro_30d_ago = macro_dict.get("30d_ago", {})

        btc_change30d = crypto_current.get("btc_change30d", 0)
        btc_change7d = crypto_current.get("btc_change7d", 0)

        return {
            "date": crypto_dict.get("date", ""),
            "btc_trend_score": _score_btc_trend(btc_change30d, btc_change7d),
            "fear_greed_score": _score_fear_greed(
                crypto_current.get("fear_greed_current", 50),
                crypto_current.get("fear_greed_avg30d", 50)
            ),
            "long_short_score": _score_long_short(
                crypto_current.get("long_short_ratio", 1.0)
            ),
            "open_interest_score": _score_open_interest(
                btc_change30d,                               # 가격 변화 (v3.1 버그 수정: 이전엔 OI 변화율이 들어감)
                crypto_current.get("oi_change30d")           # OI 변화, None이면 중립
            ),
            "interest_rate_score": _score_interest_rate(
                macro_current.get("interest_rate_current", 3.0),
                macro_30d_ago.get("interest_rate", 3.0)
            ),
            "treasury10y_score": _score_treasury10y(
                macro_current.get("treasury10y", 4.0)
            ),
            "m2_score": _score_m2(
                macro_current.get("m2", 22000),
                macro_30d_ago.get("m2", 22000)
            ),
            "dollar_index_score": _score_dollar_index(
                macro_current.get("dxy_current", 120),
                macro_30d_ago.get("dxy", 120)
            ),
            "unemployment_score": _score_unemployment(
                macro_current.get("unemployment_current", 4.0),
                macro_30d_ago.get("unemployment", 4.0)
            ),
            "cpi_score": _score_cpi(
                macro_current.get("cpi_yoy")
            ),
            "mvrv_score": _score_mvrv(
                crypto_current.get("mvrv_current"),          # None이면 중립
                crypto_current.get("mvrv_avg30d")
            ),
            # v3.0 신규 지표 6개
            "funding_rate_score": _score_funding_rate(
                crypto_current.get("funding_rate")           # None이면 중립
            ),
            "active_addresses_score": _score_active_addresses(
                crypto_current.get("active_addresses_current"),   # None이면 중립
                crypto_current.get("active_addresses_avg30d")
            ),
            "vix_score": _score_vix(
                float(macro_current.get("vix", 20.0) or 20.0)
            ),
            "oil_price_score": _score_oil_price(
                float(macro_current.get("oil_price", 70.0) or 70.0)
            ),
            "yield_spread_score": _score_yield_spread(
                float(macro_current.get("yield_spread", 0.5) or 0.5)
            ),
            "break_even_inflation_score": _score_break_even_inflation(
                float(macro_current.get("break_even_inflation", 2.3) or 2.3)
            ),
        }

    def _determine_signal(self, score: float) -> tuple:
        """점수에 따른 신호 결정"""
        if score >= 75:
            return ("Strong Buy", "buy")
        elif score >= 58:
            return ("Buy", "buy")
        elif score >= 38:
            return ("Hold", "hold")
        elif score >= 22:
            return ("Partial Sell", "sell")
        else:
            return ("Strong Sell", "sell")

    def _parse_llm_response(self, raw_response: str, confidence_label: str = "Medium") -> Dict:
        """LLM 응답에서 JSON 추출 (v5.0: 연결 해석 필드 포함)"""
        content = raw_response

        # 마크다운 코드 블록 제거
        if "```json" in content:
            start = content.find("```json") + 7
            end = content.find("```", start)
            if end != -1:
                content = content[start:end].strip()
        elif "```" in content:
            start = content.find("```") + 3
            end = content.find("```", start)
            if end != -1:
                content = content[start:end].strip()

        # JSON 객체 추출
        content = content.strip()
        if "{" in content:
            start = content.find("{")
            end = content.rfind("}")
            if end != -1 and end > start:
                content = content[start:end+1]

        # 파싱
        try:
            parsed = json.loads(content)

            # 필수 17개 지표 (v3.0: 6개 신규 추가)
            required_indicators = [
                "btc_trend", "fear_greed", "long_short", "open_interest", "mvrv",
                "funding_rate", "active_addresses",
                "interest_rate", "treasury10y", "m2", "dollar_index",
                "unemployment", "cpi",
                "vix", "oil_price", "yield_spread", "break_even_inflation",
                "interaction"
            ]

            # v5.0 신규 필드들 보완 (없으면 기본값)
            # v5.1 신규 필드: 없으면 빈 문자열 (앱이 기존 문단으로 폴백)
            _ensure_field(parsed, "headline", "")
            _ensure_field(parsed, "headline_en", "")
            _ensure_field(parsed, "watch_point", "")
            _ensure_field(parsed, "watch_point_en", "")
            _ensure_field(parsed, "cross_indicator_analysis",
                         "주요 지표들 간의 관계를 분석했습니다. 현재 시장은 크립토와 매크로 환경의 상이한 신호를 보이고 있으며, 이로 인해 투자 신호에 제약이 발생하고 있습니다.")
            _ensure_field(parsed, "cross_indicator_analysis_en",
                         "Key indicators show mixed signals. Crypto fundamentals are positive while macro environment remains challenging, limiting upside potential.")
            _ensure_field(parsed, "signal_rationale",
                         "현재 총점 및 국면 강도를 고려한 결과 이 신호가 도출되었습니다. 크립토 지표의 강도와 매크로 환경의 제약을 균형있게 평가했습니다.")
            _ensure_field(parsed, "signal_rationale_en",
                         "This signal reflects the balance between strong crypto indicators and weak macro conditions. The regime strength modulates the signal intensity.")
            _ensure_field(parsed, "bullish_factors", ["상승 요소 1", "상승 요소 2"])
            _ensure_field(parsed, "bullish_factors_en", ["bullish factor 1", "bullish factor 2"])
            _ensure_field(parsed, "bearish_factors", ["약세 요소 1", "약세 요소 2"])
            _ensure_field(parsed, "bearish_factors_en", ["bearish factor 1", "bearish factor 2"])
            _ensure_field(parsed, "confidence_reason", f"신뢰도 {confidence_label} 판정에 대한 이유를 분석했습니다.")
            _ensure_field(parsed, "confidence_reason_en", f"Confidence level assessed as {confidence_label}.")

            # 11개 지표 설명 보완 (한국어)
            if "indicator_explanations" not in parsed:
                parsed["indicator_explanations"] = {}

            for indicator in required_indicators:
                if indicator not in parsed["indicator_explanations"]:
                    parsed["indicator_explanations"][indicator] = f"{indicator} 분석 데이터 (상세 분석 참고)"

            # 11개 지표 설명 보완 (영어)
            if "indicator_explanations_en" not in parsed:
                parsed["indicator_explanations_en"] = {}

            for indicator in required_indicators:
                if indicator not in parsed["indicator_explanations_en"]:
                    parsed["indicator_explanations_en"][indicator] = f"{indicator} analysis (see detailed data)"

            return parsed

        except json.JSONDecodeError as e:
            print(f"⚠️  JSON 파싱 실패: {e}")
            # 진단용: 원본 응답 앞 500자 출력
            print(f"   원본 응답(앞 500자): {str(raw_response)[:500]!r}")

            # 기본값 반환 (v5.0 모든 필드 포함, v3.0 6개 신규 지표 포함)
            required_indicators = [
                "btc_trend", "fear_greed", "long_short", "open_interest", "mvrv",
                "funding_rate", "active_addresses",
                "interest_rate", "treasury10y", "m2", "dollar_index",
                "unemployment", "cpi",
                "vix", "oil_price", "yield_spread", "break_even_inflation",
                "interaction"
            ]

            return {
                "headline": "",
                "headline_en": "",
                "watch_point": "",
                "watch_point_en": "",
                "cross_indicator_analysis": "지표 간 관계 분석을 수행했습니다. (상세 분석은 원본 응답 참고)",
                "cross_indicator_analysis_en": "Indicator relationship analysis performed. (See raw response for details)",
                "signal_rationale": "신호 근거 분석을 수행했습니다. (상세 분석은 원본 응답 참고)",
                "signal_rationale_en": "Signal rationale analysis performed. (See raw response for details)",
                "bullish_factors": ["상세 분석 참고"],
                "bullish_factors_en": ["See detailed analysis"],
                "bearish_factors": ["상세 분석 참고"],
                "bearish_factors_en": ["See detailed analysis"],
                "confidence_reason": f"신뢰도 {confidence_label}로 판정되었습니다. (상세 설명은 원본 응답 참고)",
                "confidence_reason_en": f"Confidence level: {confidence_label}. (See raw response for details)",
                "indicator_explanations": {ind: f"{ind} analysis (see raw response)" for ind in required_indicators},
                "indicator_explanations_en": {ind: f"{ind} analysis (see raw response)" for ind in required_indicators}
            }

    def _validate_result(self, result: Dict) -> None:
        """결과 검증 (v5.0: 연결 해석 필드 포함, analysis_summary 제거)"""
        # 기본 필드 (v3.0: 6개 신규 점수 필드 추가)
        required_keys = [
            "total_score", "signal_type", "signal_color",
            "btc_trend_score", "fear_greed_score", "long_short_score",
            "open_interest_score", "mvrv_score",
            "funding_rate_score", "active_addresses_score",
            "interest_rate_score", "treasury10y_score",
            "m2_score", "dollar_index_score", "unemployment_score", "cpi_score",
            "vix_score", "oil_price_score", "yield_spread_score", "break_even_inflation_score",
            "regime", "regime_strength", "base_score",
            "crypto_score_normalized", "macro_score_normalized",
            "indicator_explanations", "indicator_explanations_en",
            "confidence_label"
        ]

        # v5.0 신규 필드 (analysis_summary 제거)
        v5_keys = [
            "cross_indicator_analysis", "cross_indicator_analysis_en",
            "signal_rationale", "signal_rationale_en",
            "bullish_factors", "bullish_factors_en",
            "bearish_factors", "bearish_factors_en",
            "confidence_reason", "confidence_reason_en"
        ]

        all_required = required_keys + v5_keys

        for key in all_required:
            if key not in result:
                raise ValueError(f"필수 필드 누락: {key}")

        # 범위 검증
        if not (0 <= result["total_score"] <= 100):
            raise ValueError(f"총점 범위 오류: {result['total_score']}")

        valid_signals = ["Strong Buy", "Buy", "Hold", "Partial Sell", "Strong Sell"]
        if result["signal_type"] not in valid_signals:
            raise ValueError(f"잘못된 신호: {result['signal_type']}")

        valid_confidence = ["High", "Medium", "Low"]
        if result["confidence_label"] not in valid_confidence:
            raise ValueError(f"잘못된 신뢰도: {result['confidence_label']}")

        # 리스트 필드 검증
        for list_field in ["bullish_factors", "bullish_factors_en", "bearish_factors", "bearish_factors_en"]:
            if not isinstance(result[list_field], list):
                raise ValueError(f"{list_field}는 리스트여야 합니다")
            if len(result[list_field]) == 0:
                raise ValueError(f"{list_field}은 최소 1개 항목이 필요합니다")
