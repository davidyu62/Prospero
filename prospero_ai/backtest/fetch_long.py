"""B. 장기 백테스트용 공개 과거 데이터 수집 (운영 수집기와 같은 출처, DB 쓰기 없음)"""
import os as _os
DATA = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data") + "/"
AI_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.makedirs(DATA, exist_ok=True)
import json
import os
import time
from datetime import datetime, timezone

import requests

OUT = DATA + "long_raw.json"
START = "2017-10-01"
raw = {}

# 1) CoinMetrics: 가격, MVRV, 활성주소
cm, url = [], "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
params = {"assets": "btc", "metrics": "PriceUSD,CapMVRVCur,AdrActCnt", "frequency": "1d",
          "start_time": f"{START}T00:00:00Z", "page_size": 10000}
while url:
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    j = r.json()
    cm += j["data"]
    url, params = j.get("next_page_url"), None
raw["cm"] = {x["time"][:10]: x for x in cm}
print("coinmetrics", len(raw["cm"]))

# 2) alternative.me 공포탐욕 전체
j = requests.get("https://api.alternative.me/fng/?limit=0&format=json", timeout=60).json()
raw["fng"] = {datetime.fromtimestamp(int(x["timestamp"]), timezone.utc).strftime("%Y-%m-%d"): int(x["value"]) for x in j["data"]}
print("fng", len(raw["fng"]), min(raw["fng"]))

# 3) Binance 펀딩비 이력 (8시간 단위 → 날짜별 마지막 값)
fund, start = {}, int(datetime(2019, 9, 1, tzinfo=timezone.utc).timestamp() * 1000)
while True:
    r = requests.get("https://fapi.binance.com/fapi/v1/fundingRate",
                     params={"symbol": "BTCUSDT", "startTime": start, "limit": 1000}, timeout=30)
    r.raise_for_status()
    rows = r.json()
    if not rows:
        break
    for x in rows:
        fund[datetime.fromtimestamp(x["fundingTime"] / 1000, timezone.utc).strftime("%Y-%m-%d")] = float(x["fundingRate"])
    start = rows[-1]["fundingTime"] + 1
    if len(rows) < 1000:
        break
    time.sleep(0.2)
raw["funding"] = fund
print("funding", len(fund), min(fund))

# 4) FRED (운영 수집기와 같은 시리즈)
key = os.environ["FRED_API_KEY"]
series = {"interestRate": ("FEDFUNDS", "lin"), "treasury10y": ("DGS10", "lin"), "cpiYoY": ("CPIAUCSL", "pc1"),
          "m2": ("M2SL", "lin"), "unemployment": ("UNRATE", "lin"), "dollarIndex": ("DTWEXBGS", "lin"),
          "vix": ("VIXCLS", "lin"), "oilPrice": ("DCOILWTICO", "lin"), "yieldSpread": ("T10Y2Y", "lin"),
          "breakEvenInflation": ("T10YIE", "lin")}
raw["fred"] = {}
for name, (sid, units) in series.items():
    r = requests.get("https://api.stlouisfed.org/fred/series/observations",
                     params={"series_id": sid, "api_key": key, "file_type": "json", "units": units,
                             "observation_start": "2016-06-01"}, timeout=60)
    r.raise_for_status()
    raw["fred"][name] = [(o["date"], float(o["value"])) for o in r.json()["observations"] if o["value"] not in ("", ".")]
    print("fred", name, len(raw["fred"][name]))

json.dump(raw, open(OUT, "w"))
