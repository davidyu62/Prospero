"""v6 점수 공식 설계 연구 (운영 소스 수정 없음)
학습: 2018-04 ~ 2022-12 / 검증: 2023-01 ~ 2025-12 (365일 후 수익률이 있는 마지막 구간까지)
구성요소는 0~1 (1 = 매수 유리)
"""
import os as _os
DATA = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data") + "/"
AI_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.makedirs(DATA, exist_ok=True)
import bisect
import json
from datetime import datetime, timedelta
from statistics import mean, median

B = DATA
cm = json.load(open(B + "cm_full.json"))
raw = json.load(open(B + "long_raw.json"))
fng = raw["fng"]
funding = raw["funding"]

LAG = {"interestRate": 35, "m2": 35}
fred = {}
for n in ["interestRate", "m2", "dollarIndex"]:
    pts = sorted((datetime.strptime(d, "%Y-%m-%d") + timedelta(days=LAG.get(n, 0)), v) for d, v in raw["fred"][n])
    fred[n] = ([p[0] for p in pts], [p[1] for p in pts])


def asof(n, day):
    xs, vs = fred[n]
    i = bisect.bisect_right(xs, day) - 1
    return vs[i] if i >= 0 else None


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def pct_rank(window, x):
    s = sorted(window)
    return bisect.bisect_left(s, x) / len(s)


days = sorted(cm)
P = [cm[d]["p"] for d in days]
M = [cm[d]["m"] for d in days]
pos = {d: i for i, d in enumerate(days)}
W4 = 1460  # 4년

# 200일 이동평균 (누적합)
cs = [0.0]
for p in P:
    cs.append(cs[-1] + p)
mayer = [None] * len(P)
for i in range(199, len(P)):
    mayer[i] = P[i] / ((cs[i + 1] - cs[i - 199]) / 200)

feat = {}
for i, d in enumerate(days):
    if d < "2018-04-01" or mayer[i] is None or i < W4:
        continue
    fgw = [fng[x] for x in days[i - 89:i + 1] if x in fng]
    if len(fgw) < 60:
        continue
    t = datetime.strptime(d, "%Y-%m-%d")
    r_now, r_6m = asof("interestRate", t), asof("interestRate", t - timedelta(days=182))
    m_now, m_6m = asof("m2", t), asof("m2", t - timedelta(days=182))
    dx_now, dx_3m = asof("dollarIndex", t), asof("dollarIndex", t - timedelta(days=91))
    if None in (r_now, r_6m, m_now, m_6m, dx_now, dx_3m):
        continue
    mw = M[i - W4:i]
    yw = [x for x in mayer[i - W4:i] if x is not None]
    chg30 = (P[i] / P[i - 30] - 1) * 100
    fr = funding.get(d)
    f = {
        "mvrv_fixed": 1 - clamp((M[i] - 0.8) / (3.5 - 0.8)),
        "mvrv_pct": 1 - pct_rank(mw, M[i]),
        "mayer_fixed": 1 - clamp((mayer[i] - 0.6) / (2.0 - 0.6)),
        "mayer_pct": 1 - pct_rank(yw, mayer[i]),
        "fg90": 1 - clamp((mean(fgw) - 10) / 80),
        # 단기 보정 (-1~+1)
        "t_trend": -clamp(chg30 / 30, -1, 1),
        "t_fund": (-clamp((fr * 100 - 0.01) / 0.04, -1, 1)) if fr is not None else 0.0,   # 0.01%가 평상시
        # 매크로 방향 (-1~+1): 금리 인하 / M2 증가 / 달러 약세면 +
        "macro": mean([clamp((r_6m - r_now) / 1.0, -1, 1),
                       clamp(((m_now / m_6m - 1) * 100 - 2.0) / 3.0, -1, 1),   # 6개월 +2%가 평상시
                       clamp((dx_3m - dx_now) / dx_3m * 100 / 4.0, -1, 1)]),
        "btc": P[i], "mvrv": M[i], "mayer": mayer[i],
    }
    for h in (180, 365):
        j = i + h
        f[f"f{h}"] = (P[j] / P[i] - 1) * 100 if j < len(P) else None
    feat[d] = f


def make(cfg):
    """cfg: 사이클 가중치 dict + 단기 보정 점수 + 매크로 점수 + 과열 게이트"""
    out = {}
    for d, f in feat.items():
        core = 100 * sum(w * f[k] for k, w in cfg["core"].items())
        tact = cfg.get("tact", 0) * mean([f["t_trend"], f["t_fund"]])
        mac = cfg.get("macro", 0) * f["macro"]
        if cfg.get("gate") and core < cfg["gate"] and mac > 0:
            mac = 0.0                                   # 과열 구간에서는 매크로 호재로 점수를 올리지 않음
        out[d] = clamp(core + tact + mac, 0, 100)
    return out


def corr(x, y):
    mx, my = mean(x), mean(y)
    sx = sum((a - mx) ** 2 for a in x) ** .5
    sy = sum((b - my) ** 2 for b in y) ** .5
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def evaluate(scores, lo, hi, h=365):
    ds = [d for d in scores if lo <= d <= hi and feat[d][f"f{h}"] is not None]
    x = [scores[d] for d in ds]
    y = [feat[d][f"f{h}"] for d in ds]
    p = sorted(zip(x, y))
    q1 = [b for _, b in p[:len(p) // 5]]
    q5 = [b for _, b in p[-len(p) // 5:]]
    return corr(x, y), sum(v < 0 for v in q1) / len(q1), sum(v < 0 for v in q5) / len(q5), median(q1), median(q5)


CONFIGS = {
    "A 고정MVRV50+고정메이어30+FG20": {"core": {"mvrv_fixed": .5, "mayer_fixed": .3, "fg90": .2}},
    "B 백분위MVRV50+백분위메이어30+FG20": {"core": {"mvrv_pct": .5, "mayer_pct": .3, "fg90": .2}},
    "C 고정·백분위 MVRV 반반": {"core": {"mvrv_fixed": .25, "mvrv_pct": .25, "mayer_pct": .3, "fg90": .2}},
    "D B + 매크로±10": {"core": {"mvrv_pct": .5, "mayer_pct": .3, "fg90": .2}, "macro": 10},
    "E B + 매크로±10 + 단기±5": {"core": {"mvrv_pct": .5, "mayer_pct": .3, "fg90": .2}, "macro": 10, "tact": 5},
    "F E + 과열 게이트(핵심<30)": {"core": {"mvrv_pct": .5, "mayer_pct": .3, "fg90": .2}, "macro": 10, "tact": 5, "gate": 30},
    "G C + 매크로±10 + 단기±5 + 게이트": {"core": {"mvrv_fixed": .25, "mvrv_pct": .25, "mayer_pct": .3, "fg90": .2}, "macro": 10, "tact": 5, "gate": 30},
    "H MVRV 백분위만": {"core": {"mvrv_pct": 1.0}},
    "I 메이어 백분위만": {"core": {"mayer_pct": 1.0}},
    "J FG90만": {"core": {"fg90": 1.0}},
}

v0 = {r["date"][:4] + "-" + r["date"][4:6] + "-" + r["date"][6:]: r["final"] for r in json.load(open(B + "rows_long.json"))}
TRAIN, TEST = ("2018-04-01", "2022-12-31"), ("2023-01-01", "2025-12-02")
print(f"{'구성':38s} | {'학습 상관':>8s} 손실확률(하위→상위 20%) | {'검증 상관':>8s} 손실확률(하위→상위 20%)")
rows = [("V0 현재 운영 공식", {d: v for d, v in v0.items() if d in feat})] + [(k, make(c)) for k, c in CONFIGS.items()]
results = {}
for name, sc in rows:
    tr, te = evaluate(sc, *TRAIN), evaluate(sc, *TEST)
    results[name] = sc
    print(f"{name:38s} | {tr[0]:+8.2f} {tr[1]*100:3.0f}% → {tr[2]*100:3.0f}%          | {te[0]:+8.2f} {te[1]*100:3.0f}% → {te[2]*100:3.0f}%")

EV = [("2018-12-15", "저점 2018"), ("2019-06-26", "고점 2019"), ("2020-03-12", "저점 코로나"), ("2021-04-14", "고점 2021.04"),
      ("2021-11-09", "고점 2021.11"), ("2022-06-18", "저점 2022.06"), ("2022-11-21", "저점 2022.11"), ("2023-06-15", "2023 축적기"),
      ("2024-03-13", "고점 2024.03"), ("2024-12-17", "고점 2024.12"), ("2025-10-06", "고점 2025.10"), ("2026-06-30", "저점 2026.06"),
      ("2026-09-28", "고점 2026.09"), ("2026-12-02", "현재")]
names = ["V0 현재 운영 공식", "A 고정MVRV50+고정메이어30+FG20", "B 백분위MVRV50+백분위메이어30+FG20", "F E + 과열 게이트(핵심<30)", "G C + 매크로±10 + 단기±5 + 게이트"]
print("\n[사이클 고점·저점 점수]  " + " / ".join(n.split()[0] for n in names))
for d, lab in EV:
    if d in feat:
        print(f"  {d} {lab:12s} BTC {feat[d]['btc']:>8.0f} MVRV {feat[d]['mvrv']:.2f} 메이어 {feat[d]['mayer']:.2f} | " +
              " / ".join(f"{results[n].get(d, float('nan')):5.1f}" for n in names))

json.dump({"feat": feat, "F": results["F E + 과열 게이트(핵심<30)"], "G": results["G C + 매크로±10 + 단기±5 + 게이트"]},
          open(B + "design_out.json", "w"))
