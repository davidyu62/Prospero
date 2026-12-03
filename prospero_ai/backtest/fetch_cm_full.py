"""CoinMetrics BTC 가격·MVRV 전체 이력 (2011~) → data/cm_full.json"""
import os as _os
DATA = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "data") + "/"
AI_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.makedirs(DATA, exist_ok=True)
import json
import requests

cm, url = [], "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
params = {"assets": "btc", "metrics": "PriceUSD,CapMVRVCur", "frequency": "1d", "start_time": "2011-01-01T00:00:00Z", "page_size": 10000}
while url:
    r = requests.get(url, params=params, timeout=60)
    r.raise_for_status()
    j = r.json()
    cm += j["data"]
    url, params = j.get("next_page_url"), None
d = {x["time"][:10]: {"p": float(x["PriceUSD"]), "m": float(x["CapMVRVCur"])} for x in cm if x.get("PriceUSD") and x.get("CapMVRVCur")}
json.dump(d, open(DATA + "cm_full.json", "w"))
print(len(d), min(d), max(d))
