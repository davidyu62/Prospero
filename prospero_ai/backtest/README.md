# 점수 공식 백테스트

운영 소스를 바꾸지 않고 점수 공식을 과거 데이터로 검증하는 스크립트 모음. DB에는 쓰지 않는다.
내려받은 데이터는 `data/`에 저장되고 git에서 제외된다.

## 준비

```bash
cd ~/engn001/git/Prospero && source .venv/bin/activate
source ~/.bash_profile          # FRED_API_KEY
cd prospero_ai/backtest
```

## 1. DB 기간 백테스트 (2026.02~, 17개 지표 전체)

```bash
python load_db.py        # 개발 DB(_DEV) 읽기 → data/db.json
python backtest_db.py    # 현재 운영 공식을 날짜별 재계산, 이후 30/60/90일 수익률과 비교
```

## 2. 장기 백테스트 (2018~, 공개 데이터)

```bash
python fetch_long.py     # CoinMetrics·alternative.me·Binance 펀딩비·FRED → data/long_raw.json
python backtest_long.py  # 현재 운영 공식 (롱숏·OI는 과거 데이터가 없어 고정) → data/rows_long.json
```

## 3. v6 설계 비교

```bash
python fetch_cm_full.py  # BTC 가격·MVRV 2011~ (4년 백분위 계산용) → data/cm_full.json
python design.py         # 1차 후보 10개: 학습(2018~2022) / 검증(2023~2025) 상관, 고점·저점 점수
python design2.py        # 2차 후보 + 신호 기준별 1년 후 성과, 연도별 신호 (기본 80/60/40/20)
THRESHOLDS=75,58,38,22 python design2.py   # 현재 앱 기준으로 비교
python verify_doc.py     # 설계 문서 숫자 검산 (최종안 M 고점·저점, 연도별 신호, 사이클별 MVRV 고점)
```

결과 해석과 v6 설계는 [docs/score-v6-design.md](../../docs/score-v6-design.md) 참고.
