"""2차 후보 비교 + 신호 기준·적중률 (design.py의 feat 재사용)"""
import os as _os
DATA = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data") + "/"
AI_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.makedirs(DATA, exist_ok=True)
import json
import sys
from collections import Counter
from statistics import mean, median

sys.argv = ["x"]
exec(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "design.py")).read().split("CONFIGS = {")[0])

CANDS = {
    "B 기준안 (MVRV%50·메이어%30·FG20)": {"core": {"mvrv_pct": .5, "mayer_pct": .3, "fg90": .2}},
    "K MVRV%60·FG25·메이어%15": {"core": {"mvrv_pct": .6, "fg90": .25, "mayer_pct": .15}},
    "L K + 매크로±5": {"core": {"mvrv_pct": .6, "fg90": .25, "mayer_pct": .15}, "macro": 5},
    "M K + 매크로±5 + 과열게이트": {"core": {"mvrv_pct": .6, "fg90": .25, "mayer_pct": .15}, "macro": 5, "gate": 30},
    "N MVRV%45·MVRV고정15·FG25·메이어%15 + 매크로±5 + 게이트": {"core": {"mvrv_pct": .45, "mvrv_fixed": .15, "fg90": .25, "mayer_pct": .15}, "macro": 5, "gate": 30},
}
TRAIN, TEST = ("2018-04-01", "2022-12-31"), ("2023-01-01", "2025-12-02")
sc_all = {}
print(f"{'구성':52s} | 학습 365일 상관 / 180일 | 검증 365일 상관 / 180일")
for name, c in CANDS.items():
    sc = make(c)
    sc_all[name] = sc
    print(f"{name:52s} | {evaluate(sc, *TRAIN)[0]:+.2f} / {evaluate(sc, *TRAIN, h=180)[0]:+.2f}        | {evaluate(sc, *TEST)[0]:+.2f} / {evaluate(sc, *TEST, h=180)[0]:+.2f}")

# 신호 기준: 환경변수 THRESHOLDS="75,58,38,22" 로 바꿔 비교 가능 (기본 80/60/40/20)
_t = [float(x) for x in _os.environ.get("THRESHOLDS", "80,60,40,20").split(",")]
THR = [(_t[0], "Strong Buy"), (_t[1], "Buy"), (_t[2], "Hold"), (_t[3], "Partial Sell"), (-1, "Strong Sell")]
print(f"신호 기준: {_t}")


def sig(s):
    return next(n for t, n in THR if s >= t)


def signal_report(sc, lo, hi, label):
    ds = [d for d in sc if lo <= d <= hi]
    c = Counter(sig(sc[d]) for d in ds)
    print(f"\n  [{label}] {ds[0]}~{ds[-1]} ({len(ds)}일)")
    for _, n in THR:
        g = [d for d in ds if sig(sc[d]) == n]
        v = [feat[d]["f365"] for d in g if feat[d]["f365"] is not None]
        if not g:
            print(f"    {n:12s}    0일")
            continue
        extra = f"| 1년 후 중앙 {median(v):+5.0f}% 상승확률 {sum(x > 0 for x in v)/len(v)*100:3.0f}% (n={len(v)})" if v else "| 1년 후 아직 없음"
        print(f"    {n:12s} {len(g):4d}일 ({len(g)/len(ds)*100:4.1f}%) {extra}")


v0 = {r["date"][:4] + "-" + r["date"][4:6] + "-" + r["date"][6:]: r["final"] for r in json.load(open(B + "rows_long.json"))}
v0 = {d: s for d, s in v0.items() if d in feat}
V0THR = [(75, "Strong Buy"), (58, "Buy"), (38, "Hold"), (22, "Partial Sell"), (-1, "Strong Sell")]

for name in ["M K + 매크로±5 + 과열게이트"]:
    print(f"\n=== 신호 리포트: {name} (기준 80/60/40/20) ===")
    signal_report(sc_all[name], *TRAIN, "학습")
    signal_report(sc_all[name], *TEST, "검증")
    signal_report(sc_all[name], "2026-01-01", "2026-12-31", "2026 (1년 후 미확정)")

print("\n=== 비교: 현재 운영 공식 (기준 75/58/38/22) ===")
for lo, hi, label in [(*TRAIN, "학습"), (*TEST, "검증")]:
    ds = [d for d in v0 if lo <= d <= hi]
    print(f"  [{label}]")
    for t, n in V0THR:
        g = [d for d in ds if next(nn for tt, nn in V0THR if v0[d] >= tt) == n]
        v = [feat[d]["f365"] for d in g if feat[d]["f365"] is not None]
        print(f"    {n:12s} {len(g):4d}일 ({len(g)/len(ds)*100:4.1f}%)" + (f" | 1년 후 중앙 {median(v):+5.0f}% 상승확률 {sum(x > 0 for x in v)/len(v)*100:3.0f}%" if v else ""))

# 매크로 방향이 신호를 바꾼 사례 (철학: '올랐어도 여력 있으면 매수')
sc = sc_all["M K + 매크로±5 + 과열게이트"]
base = sc_all["K MVRV%60·FG25·메이어%15"]
flip = [d for d in sc if sig(sc[d]) != sig(base[d])]
print(f"\n매크로 보정으로 신호가 바뀐 날: {len(flip)}일 / {len(sc)}일, 예: " +
      ", ".join(f"{d} {sig(base[d])}→{sig(sc[d])}" for d in flip[::max(1, len(flip)//6)][:6]))

# 연도별 신호
print("\n[연도별 신호 분포 - 후보 M]")
by = {}
for d in sorted(sc):
    by.setdefault(d[:4], []).append(d)
for y, g in by.items():
    c = Counter(sig(sc[d]) for d in g)
    print(f"  {y}: BTC {feat[g[0]]['btc']:>7.0f}→{feat[g[-1]]['btc']:>7.0f} | 평균 {mean(sc[d] for d in g):4.1f} | " +
          " ".join(f"{n}:{c.get(n,0)}" for _, n in THR))
json.dump({d: sc[d] for d in sc}, open(B + "cand_M.json", "w"))
