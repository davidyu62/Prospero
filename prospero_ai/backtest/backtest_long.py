"""B. 장기 백테스트 (2018~2026): 운영 공식 그대로, 롱숏비율·OI는 과거 데이터가 없어 고정
- 롱숏비율: DB 평균 점수(3.7점)가 나오도록 1.29로 고정
- OI: 변화 0으로 고정 → 4.0점
- 월별 지표는 발표 지연 반영 (금리·M2·실업률 35일, CPI 45일)
"""
import os as _os
DATA = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data") + "/"
AI_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.makedirs(DATA, exist_ok=True)
import bisect
import json
import sys
from collections import Counter
from datetime import datetime, timedelta
from statistics import mean, median

sys.path.insert(0, AI_DIR)
import score_analyzer as sa  # noqa: E402
from data_fetcher import DataFetcher  # noqa: E402

B = DATA
raw = json.load(open(B + "long_raw.json"))
LAG = {"interestRate": 35, "m2": 35, "unemployment": 35, "cpiYoY": 45}
MACRO_KEYS = ["interest_rate_score", "treasury10y_score", "m2_score", "dollar_index_score", "unemployment_score",
              "cpi_score", "vix_score", "oil_price_score", "yield_spread_score", "break_even_inflation_score"]
CRYPTO_KEYS = ["btc_trend_score", "fear_greed_score", "long_short_score", "open_interest_score", "mvrv_score",
               "funding_rate_score", "active_addresses_score"]

# FRED: 날짜별 as-of 조회 준비
fred = {}
for name, obs in raw["fred"].items():
    lag = LAG.get(name, 0)
    pts = sorted((datetime.strptime(d, "%Y-%m-%d") + timedelta(days=lag), v) for d, v in obs)
    fred[name] = ([p[0] for p in pts], [p[1] for p in pts])


def asof(name, day):
    xs, vs = fred[name]
    i = bisect.bisect_right(xs, day) - 1
    return vs[i] if i >= 0 else None


def key(d):
    return d.strftime("%Y%m%d")


crypto, macro = {}, {}
day, end = datetime(2018, 2, 1), datetime.strptime(max(raw["cm"]), "%Y-%m-%d")
while day <= end:
    iso = day.strftime("%Y-%m-%d")
    cm = raw["cm"].get(iso, {})
    if cm.get("PriceUSD") and iso in raw["fng"]:
        crypto[key(day)] = {
            "btcPrice": float(cm["PriceUSD"]), "fearGreedIndex": raw["fng"][iso], "longShortRatio": 1.29,
            "openInterest": 100000.0,
            "mvrv": float(cm["CapMVRVCur"]) if cm.get("CapMVRVCur") else None,
            "fundingRate": raw["funding"].get(iso),
            "activeAddresses": float(cm["AdrActCnt"]) if cm.get("AdrActCnt") else None,
        }
    m = {n: asof(n, day) for n in fred}
    if all(v is not None for k, v in m.items() if k != "cpiYoY"):
        macro[key(day)] = m
    day += timedelta(days=1)

fmt = DataFetcher.format_for_analyzer


def score_for(date):
    end = datetime.strptime(date, "%Y%m%d")
    dates = [key(end - timedelta(days=i)) for i in range(30)]
    c = {d: {k: v for k, v in crypto[d].items() if v is not None} for d in dates if d in crypto}
    m = {d: macro[d] for d in dates if d in macro}
    if len(c) < 20 or len(m) < 20 or date not in crypto:
        return None
    f = fmt(None, {"date": date, "crypto": c, "macro": m})
    ind = sa.ScoreAnalyzer.calculate_indicator_scores(None, f["crypto"], f["macro"])
    cc, mc = f["crypto"]["current"], f["macro"]["current"]
    reg = sa.detect_regime(cc, mc)
    adj = sa.REGIME_ADJUSTMENTS_MAX.get(reg["regime"], 0) * reg["strength"]
    inter = sa.calculate_interaction_score(cc.get("btc_change30d", 0), {k: ind[k] for k in MACRO_KEYS})
    cr, mr = sum(ind[k] for k in CRYPTO_KEYS), sum(ind[k] for k in MACRO_KEYS)
    final = round(min(100, max(0, cr + mr + adj + inter)), 1)
    return {"date": date, "final": final, "crypto": cr, "macro": mr, "adj": adj, "inter": inter,
            "regime": reg["regime"], "signal": sa.ScoreAnalyzer._determine_signal(None, final)[0], "ind": ind,
            "btc": crypto[date]["btcPrice"], "fg": crypto[date]["fearGreedIndex"], "mvrv": cc["mvrv_current"],
            "chg30": cc["btc_change30d"]}


rows = [r for r in (score_for(d) for d in sorted(crypto)) if r]
price = {d: v["btcPrice"] for d, v in crypto.items()}
for r in rows:
    t = datetime.strptime(r["date"], "%Y%m%d")
    for h in (90, 180, 365):
        p = price.get(key(t + timedelta(days=h)))
        r[f"f{h}"] = (p / r["btc"] - 1) * 100 if p else None
json.dump(rows, open(B + "rows_long.json", "w"), default=str)


def corr(x, y):
    mx, my = mean(x), mean(y)
    sx = sum((a - mx) ** 2 for a in x) ** .5
    sy = sum((b - my) ** 2 for b in y) ** .5
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else float("nan")


print(f"기간 {rows[0]['date']}~{rows[-1]['date']} ({len(rows)}일)")
fs = [r["final"] for r in rows]
print(f"총점 분포: 최소 {min(fs)} / 10% {sorted(fs)[len(fs)//10]} / 중앙 {median(fs)} / 90% {sorted(fs)[len(fs)*9//10]} / 최대 {max(fs)}")
print("\n[신호별 일수와 이후 수익률 평균/중앙값]")
for s in ["Strong Buy", "Buy", "Hold", "Partial Sell", "Strong Sell"]:
    g = [r for r in rows if r["signal"] == s]
    line = f"  {s:12s} {len(g):4d}일 ({len(g)/len(rows)*100:4.1f}%)"
    for h in (90, 180, 365):
        v = [r[f'f{h}'] for r in g if r[f'f{h}'] is not None]
        line += f" | {h}일 평균 {mean(v):+6.0f}% 중앙 {median(v):+5.0f}%" if v else f" | {h}일 없음"
    print(line)

print("\n[점수 5분위별 365일 후 수익률] (1분위=점수 낮음)")
p = sorted([r for r in rows if r["f365"] is not None], key=lambda r: r["final"])
for q in range(5):
    g = p[q * len(p) // 5:(q + 1) * len(p) // 5]
    v = [r["f365"] for r in g]
    print(f"  {q+1}분위 점수 {g[0]['final']:4.1f}~{g[-1]['final']:4.1f} | 365일 후 평균 {mean(v):+6.0f}% 중앙 {median(v):+5.0f}% | 손실 확률 {sum(x < 0 for x in v)/len(v)*100:3.0f}%")

print("\n[상관계수: 점수 vs 이후 수익률]")
for k in ["final", "crypto", "macro"]:
    line = f"  {k:7s}"
    for h in (90, 180, 365):
        q = [(r[k], r[f'f{h}']) for r in rows if r[f'f{h}'] is not None]
        line += f" | {h}일 {corr([a for a,_ in q],[b for _,b in q]):+.2f}"
    print(line)
print("  지표별 (180일 / 365일):")
for k in CRYPTO_KEYS + MACRO_KEYS:
    out = []
    for h in (180, 365):
        q = [(r["ind"][k], r[f'f{h}']) for r in rows if r[f'f{h}'] is not None]
        out.append(corr([a for a,_ in q],[b for _,b in q]))
    print(f"    {k:28s} {out[0]:+.2f} / {out[1]:+.2f}")

print("\n[실제 사이클 고점·저점의 점수] (환희=고점에서 낮아야, 공포=저점에서 높아야)")
EVENTS = [("2018-12-15", "저점 2018 약세장 바닥"), ("2019-06-26", "고점 2019 반등 고점"), ("2020-03-12", "저점 코로나 폭락"),
          ("2021-04-14", "고점 2021.04"), ("2021-11-09", "고점 2021.11 사상최고"), ("2022-06-18", "저점 2022.06"),
          ("2022-11-21", "저점 2022.11 FTX 바닥"), ("2024-03-13", "고점 2024.03"), ("2024-12-17", "고점 2024.12"),
          ("2025-10-06", "고점 2025.10"), ("2026-06-30", "저점 2026.06 (DB 기간)"), ("2026-09-28", "고점 2026.09 (DB 기간)")]
idx = {r["date"]: r for r in rows}
for iso, label in EVENTS:
    d = iso.replace("-", "")
    # 사건일 ±10일 중 실제 극값 근처 점수 범위
    t = datetime.strptime(d, "%Y%m%d")
    near = [idx[key(t + timedelta(days=k))] for k in range(-10, 11) if key(t + timedelta(days=k)) in idx]
    r = idx.get(d)
    if not r:
        print(f"  {iso} {label}: 데이터 없음")
        continue
    print(f"  {iso} {label:22s} BTC {r['btc']:>8.0f} | 점수 {r['final']:4.1f} {r['signal']:12s} (±10일 {min(x['final'] for x in near):.0f}~{max(x['final'] for x in near):.0f}) | 크립토 {r['crypto']:4.1f} 매크로 {r['macro']:4.1f} 국면 {r['regime']:12s} | FG {r['fg']:3d} MVRV {r['mvrv']:.2f} 30일 {r['chg30']:+5.0f}% | 1년 후 {r['f365']:+.0f}%" if r["f365"] is not None else
          f"  {iso} {label:22s} BTC {r['btc']:>8.0f} | 점수 {r['final']:4.1f} {r['signal']:12s} (±10일 {min(x['final'] for x in near):.0f}~{max(x['final'] for x in near):.0f}) | 크립토 {r['crypto']:4.1f} 매크로 {r['macro']:4.1f} 국면 {r['regime']:12s} | FG {r['fg']:3d} MVRV {r['mvrv']:.2f} 30일 {r['chg30']:+5.0f}%")

print("\n[연도별 신호 분포]")
by_y = {}
for r in rows:
    by_y.setdefault(r["date"][:4], []).append(r)
for y, g in sorted(by_y.items()):
    c = Counter(r["signal"] for r in g)
    print(f"  {y}: BTC {g[0]['btc']:>7.0f}→{g[-1]['btc']:>7.0f} | 점수 평균 {mean(r['final'] for r in g):4.1f} | 매크로 평균 {mean(r['macro'] for r in g):4.1f}/40 | " +
          " ".join(f"{s}:{c.get(s,0)}" for s in ["Strong Buy", "Buy", "Hold", "Partial Sell", "Strong Sell"]))
