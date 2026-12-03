"""A. DB 백테스트: 현재 운영 공식을 날짜별로 재계산하고 이후 BTC 수익률과 비교 (소스 수정 없음, LLM 호출 없음)"""
import os as _os
DATA = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data") + "/"
AI_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.makedirs(DATA, exist_ok=True)
import json
import sys
from datetime import datetime, timedelta
from statistics import mean, median

sys.path.insert(0, AI_DIR)
import score_analyzer as sa  # noqa: E402
from data_fetcher import DataFetcher  # noqa: E402

db = json.load(open(DATA + "db.json"))
crypto, macro, ai = db["crypto"], db["macro"], db["ai"]
fmt = DataFetcher.format_for_analyzer  # self 미사용 → 그대로 호출

MACRO_KEYS = ["interest_rate_score", "treasury10y_score", "m2_score", "dollar_index_score", "unemployment_score",
              "cpi_score", "vix_score", "oil_price_score", "yield_spread_score", "break_even_inflation_score"]
CRYPTO_KEYS = ["btc_trend_score", "fear_greed_score", "long_short_score", "open_interest_score", "mvrv_score",
               "funding_rate_score", "active_addresses_score"]


def d2s(d):
    return d.strftime("%Y%m%d")


def score_for(date):
    """운영 analyze()의 1~8단계를 그대로 재현"""
    end = datetime.strptime(date, "%Y%m%d")
    dates = [d2s(end - timedelta(days=i)) for i in range(30)]
    c = {d: crypto[d] for d in dates if d in crypto}
    m = {d: macro[d] for d in dates if d in macro}
    if len(c) < 20 or len(m) < 20 or date not in crypto:
        return None
    f = fmt(None, {"date": date, "crypto": c, "macro": m})
    ind = sa.ScoreAnalyzer.calculate_indicator_scores(None, f["crypto"], f["macro"])
    cc, mc = f["crypto"]["current"], f["macro"]["current"]
    reg = sa.detect_regime(cc, mc)
    adj = sa.REGIME_ADJUSTMENTS_MAX.get(reg["regime"], 0) * reg["strength"]
    inter = sa.calculate_interaction_score(cc.get("btc_change30d", 0), {k: ind[k] for k in MACRO_KEYS})
    crypto_raw = sum(ind[k] for k in CRYPTO_KEYS)
    macro_raw = sum(ind[k] for k in MACRO_KEYS)
    final = round(min(100, max(0, crypto_raw + macro_raw + adj + inter)), 1)
    sig = sa.ScoreAnalyzer._determine_signal(None, final)[0]
    return {"date": date, "final": final, "crypto": crypto_raw, "macro": macro_raw, "adj": round(adj, 2),
            "inter": inter, "regime": reg["regime"], "signal": sig, "ind": ind,
            "btc": crypto[date]["btcPrice"], "chg30": cc["btc_change30d"], "fg": cc["fear_greed_current"],
            "ls": cc["long_short_ratio"], "oi30": cc["oi_change30d"]}


def fwd(date, days):
    """date 이후 days일(±3일 내 가장 가까운 날) BTC 수익률 %"""
    base = crypto[date]["btcPrice"]
    t = datetime.strptime(date, "%Y%m%d") + timedelta(days=days)
    for k in [0, 1, -1, 2, -2, 3, -3]:
        d = d2s(t + timedelta(days=k))
        if d in crypto:
            return (crypto[d]["btcPrice"] / base - 1) * 100
    return None


rows = [r for r in (score_for(d) for d in sorted(crypto)) if r]
for r in rows:
    for h in (30, 60, 90):
        r[f"f{h}"] = fwd(r["date"], h)
    r["stored"] = ai.get(r["date"], {}).get("total_score")
json.dump(rows, open(DATA + "rows_db.json", "w"), default=str)

print(f"재계산 {len(rows)}일 ({rows[0]['date']}~{rows[-1]['date']}), BTC {rows[0]['btc']:.0f} → {rows[-1]['btc']:.0f}")
fs = [r["final"] for r in rows]
print(f"총점 분포: 최소 {min(fs)} / 중앙 {median(fs)} / 최대 {max(fs)}")

print("\n[신호별 분포와 이후 수익률 평균]")
for s in ["Strong Buy", "Buy", "Hold", "Partial Sell", "Strong Sell"]:
    g = [r for r in rows if r["signal"] == s]
    if not g:
        print(f"  {s:12s} 0일")
        continue
    line = f"  {s:12s} {len(g):3d}일"
    for h in (30, 60, 90):
        v = [r[f'f{h}'] for r in g if r[f'f{h}'] is not None]
        line += f" | {h}일 후 {mean(v):+6.1f}% (n={len(v)})" if v else f" | {h}일 후 없음"
    print(line)


def corr(x, y):
    mx, my = mean(x), mean(y)
    sx = sum((a - mx) ** 2 for a in x) ** .5
    sy = sum((b - my) ** 2 for b in y) ** .5
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else float("nan")


print("\n[점수와 이후 수익률 상관계수] (+면 점수가 높을수록 이후 수익률이 높음 = 의도대로)")
for key in ["final", "crypto", "macro"]:
    line = f"  {key:7s}"
    for h in (30, 60, 90):
        p = [(r[key], r[f'f{h}']) for r in rows if r[f'f{h}'] is not None]
        line += f" | {h}일 {corr([a for a, _ in p], [b for _, b in p]):+.2f} (n={len(p)})"
    print(line)
print("  지표별 (90일 후):")
for k in CRYPTO_KEYS + MACRO_KEYS:
    p = [(r["ind"][k], r["f90"]) for r in rows if r["f90"] is not None]
    xs = [a for a, _ in p]
    print(f"    {k:28s} {corr(xs, [b for _, b in p]):+.2f}  평균 {mean(xs):5.2f}  최소 {min(xs):5.2f} 최대 {max(xs):5.2f}")

print("\n[지표별 점수 활용도] 만점 대비 평균, 0점인 날 비율")
MAX = {"btc_trend_score": 10, "fear_greed_score": 18, "long_short_score": 14, "open_interest_score": 8, "mvrv_score": 4,
       "funding_rate_score": 4, "active_addresses_score": 2, "interest_rate_score": 8, "treasury10y_score": 5,
       "m2_score": 6, "dollar_index_score": 5, "unemployment_score": 3, "cpi_score": 2, "vix_score": 4,
       "oil_price_score": 2, "yield_spread_score": 3, "break_even_inflation_score": 2}
for k, mx in MAX.items():
    xs = [r["ind"][k] for r in rows]
    print(f"  {k:28s} 만점 {mx:2d} | 평균 {mean(xs):5.2f} ({mean(xs) / mx * 100:4.0f}%) | 0점 {sum(x == 0 for x in xs) / len(xs) * 100:4.0f}% | 서로 다른 값 {len(set(xs))}개")

print("\n[국면 분포]")
from collections import Counter  # noqa: E402
print(" ", Counter(r["regime"] for r in rows))

print("\n[저장된 운영 점수와 재계산 차이] (달러·CPI 수정 전후)")
p = [(r["stored"], r["final"]) for r in rows if r["stored"] is not None]
print(f"  비교 {len(p)}일, 평균 운영 {mean(a for a, _ in p):.1f} → 재계산 {mean(b for _, b in p):.1f}, 최대 차이 {max(abs(a - b) for a, b in p):.1f}")

print("\n[월별 요약]")
by_m = {}
for r in rows:
    by_m.setdefault(r["date"][:6], []).append(r)
for mth, g in sorted(by_m.items()):
    print(f"  {mth}: BTC {g[0]['btc']:>7.0f}→{g[-1]['btc']:>7.0f} | 점수 평균 {mean(x['final'] for x in g):4.1f} (최소 {min(x['final'] for x in g)}, 최대 {max(x['final'] for x in g)}) | 공포탐욕 평균 {mean(x['fg'] for x in g):4.1f} | 롱숏 평균 {mean(x['ls'] for x in g):.2f} | 신호 {Counter(x['signal'] for x in g).most_common(2)}")
