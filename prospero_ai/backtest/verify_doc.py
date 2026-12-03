"""설계 문서 숫자 검산: 최종안 M의 고점·저점 점수, 연도별 신호(75/58/38/22), 사이클별 MVRV 고점"""
import json
import os
from collections import Counter

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data") + "/"
M = json.load(open(DATA + "cand_M.json"))
F = json.load(open(DATA + "design_out.json"))["feat"]
cm = json.load(open(DATA + "cm_full.json"))

THR = [(75, "Strong Buy"), (58, "Buy"), (38, "Hold"), (22, "Partial Sell"), (-1, "Strong Sell")]


def sig(s):
    return next(n for t, n in THR if s >= t)


print("[고점·저점 - 최종안 M]")
for d in ["2018-12-15", "2019-06-26", "2020-03-12", "2021-04-14", "2021-11-09", "2022-06-18", "2022-11-21",
          "2023-06-15", "2024-03-13", "2024-12-17", "2025-10-06", "2026-06-30", "2026-09-28", "2026-12-02"]:
    print(f"  {d} BTC {F[d]['btc']:>8.0f} | M {M[d]:5.1f} {sig(M[d])}")

print("\n[연도별 신호 - 최종안 M, 기준 75/58/38/22]")
by = {}
for d in sorted(M):
    by.setdefault(d[:4], []).append(d)
for y, g in by.items():
    c = Counter(sig(M[d]) for d in g)
    print(f"  {y}: " + " ".join(f"{n}:{c.get(n, 0)}" for _, n in THR))

print("\n[사이클별 MVRV 최고치]")
for a, b in [("2013-01-01", "2014-06-30"), ("2017-01-01", "2018-06-30"), ("2021-01-01", "2022-06-30"), ("2024-01-01", "2026-12-31")]:
    d = max((x for x in cm if a <= x <= b), key=lambda x: cm[x]["m"])
    print(f"  {a[:4]}~: {cm[d]['m']:.2f} ({d})")
