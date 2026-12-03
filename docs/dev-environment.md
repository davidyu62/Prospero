# 개발 환경 (운영 DB 유지)

> **원칙: 운영 데이터는 절대 업데이트하지 않는다.** 로컬 도구는 개발 테이블(`_DEV`)에만 쓴다.
> 운영 테이블에는 운영 Lambda가 매일 새 날짜 데이터를 쓰는 것만 허용된다.

운영 환경은 그대로 두고, 로컬에서만 개발 backend와 개발 DB를 쓰는 구성입니다.

## 구성

| | 운영 (변경 없음) | 개발 (로컬) |
|---|---|---|
| 앱 | Release 빌드 (TestFlight·App Store) | Debug 빌드 (Xcode 실행) |
| API | API Gateway `.../prod` → Lambda `prospero-retrieval` | `prospero_backend/dev_server.py` (http://127.0.0.1:8080) |
| 수집기 | Lambda `prospero-collector` (매일) | `prospero_collector/run_local.py` (수동) |
| DB | `TB_CRYPTO_DATA`, `TB_MACRO_DATA`, `TB_AI_INSIGHT` | `TB_CRYPTO_DATA_DEV`, `TB_MACRO_DATA_DEV`, `TB_AI_INSIGHT_DEV` |

- 앱 주소 분기: `prospero_app/Prospero/Services/APIConfig.swift` (`#if DEBUG`)
- 운영 Lambda에는 테이블 환경변수가 없으므로 코드 기본값(운영 테이블)을 그대로 쓴다.
- `dev_server.py`, `run_local.py`는 deploy.sh 패키징 목록에 없어서 운영에 배포되지 않는다.
- 개발용 API Gateway/Lambda를 따로 두지 않은 이유: davidyu 계정에 apigateway 권한이 없음.

## 1. 개발 DB 만들기 / 다시 맞추기 (운영 → 개발 복사)

운영 테이블은 읽기만 하고, `_DEV`로 끝나는 테이블에만 쓴다.

```bash
python dev_env/clone_prod_to_dev.py                 # 미리보기
python dev_env/clone_prod_to_dev.py --apply         # 없으면 생성 + 전체 복사 (같은 키는 덮어씀)
python dev_env/clone_prod_to_dev.py --apply --reset # 개발 테이블을 비우고 운영과 똑같이 다시 복사
python dev_env/clone_prod_to_dev.py --apply --tables TB_AI_INSIGHT   # 일부만
```

## 2. 개발 backend 실행

```bash
cd prospero_backend
python dev_server.py                  # 시뮬레이터용 (127.0.0.1:8080)
python dev_server.py --host 0.0.0.0   # 같은 Wi-Fi 실기기용
curl "http://127.0.0.1:8080/api/ai-analysis/date?date=20261202"
```

응답 헤더에 `X-Prospero-Env: dev`가 붙는다. 서버 로그에 `TB_*_DEV`로 조회한 기록이 찍힌다.

## 3. 앱을 개발 환경으로 실행

1. `dev_server.py`를 먼저 띄운다.
2. Xcode에서 Debug로 실행(⌘R)하면 시뮬레이터가 `http://127.0.0.1:8080`을 호출한다.
3. 실기기 Debug 실행: Scheme > Run > Arguments > Environment Variables에
   `PROSPERO_API_BASE_URL = http://<Mac IP>:8080` 추가, 서버는 `--host 0.0.0.0`.
4. Archive(Release)는 항상 운영 API를 쓴다.

## 4. 개발 수집기 실행

```bash
cd prospero_collector
export FRED_API_KEY=...                    # 매크로 수집 시 필요
python run_local.py 20261203               # 수집 → 개발 테이블 저장 (기본)
python run_local.py 20261203 --dry-run     # 수집만 (운영 저장 옵션 없음)
```

## 5. AI 분석 / CPI 백필을 개발 DB로

이 둘은 테이블 이름을 환경변수로 받는다.

```bash
# AI: 개발 데이터로 분석, 개발 테이블에 저장
cd prospero_ai
DYNAMODB_CRYPTO_TABLE=TB_CRYPTO_DATA_DEV DYNAMODB_MACRO_TABLE=TB_MACRO_DATA_DEV \
DYNAMODB_AI_TABLE=TB_AI_INSIGHT_DEV python run_local.py 20261203

# CPI 전년비 백필 리허설
cd prospero_collector
DYNAMODB_MACRO_TABLE=TB_MACRO_DATA_DEV python backfill_cpi_yoy.py --apply
```

주의: `prospero_ai/.env`에 `DYNAMODB_*_TABLE`이 운영 값으로 있으면 python-dotenv는 기존 환경변수를
덮어쓰지 않으므로, 위처럼 명령 앞에 지정한 값이 우선한다.

운영 쓰기 차단: AI `run_local.py`는 저장 대상이 `_DEV`가 아니면 저장하지 않고, `backfill_cpi_yoy.py`·`recompute_recent.py`·
수집기 `run_local.py`는 개발 테이블 외에는 쓰지 않는다. 운영 과거 행의 CPI 전년비는 채우지 않으며, 수집기 배포 이후 새 날짜부터 쌓인다.
