# Prospero 다음 릴리즈 기능 분석·설계 문서

> 작성: 2026-07-14 · 설계: fable 모델(코드베이스 탐색 기반) · 상태: 분석·설계 완료(구현 미착수)

## 1. 현재 구현 상태 (코드 확인 결과)

### 1.1 iOS 앱 구조 — 확인된 사실

- **탭 구조**: `TabView`가 아닌 커스텀 `BottomTabBar`로 Crypto / Macro / AI / Settings 4개 탭을 전환. 루트는 `CryptoDashboardView`가 겸함 (`prospero_app/Prospero/ProsperoApp.swift:28`, `prospero_app/Prospero/Views/CryptoDashboardView.swift:78-178`).
- **Crypto 탭**: BTC 가격, 공포탐욕지수 + 5개 지표 카드(Open Interest, Long/Short, MVRV, Funding Rate, Active Addresses). 카드 탭 → `MetricDetailSheet`, 30일 히스토리 차트는 `/api/crypto-data/db/range` 실데이터 (`CryptoDashboardView.swift:118-155, 226-255`).
- **Macro 탭**: 10개 지표(기준금리, 10Y 국채, CPI, M2, 실업률, DXY + v3.0의 VIX, 유가, 장단기 스프레드, BEI) (`prospero_app/Prospero/Models/MacroDashboardData.swift:22-32`).
- **AI 탭**: v5.0 완성 상태 — 7일 날짜 셀렉터, 7일 점수 추이 미니바, 총점/신호 카드, 신호 범례, 연결 해석 분석 카드(강세/약세 요인, 신뢰도 근거, 한/영 이중언어) (`prospero_app/Prospero/Views/AIView.swift:106-129`, `prospero_app/Prospero/Models/InvestmentScore.swift:100-188`).
- **광고**: AI 탭 진입 시 2시간 간격 리워드 광고 게이팅 (`CryptoDashboardView.swift:182-194`, `prospero_app/Prospero/Services/RewardedAdManager.swift:50-55`). **배너 광고 컴포넌트(`BannerAdView`)는 존재하지만 실제 화면 어디에도 배치되어 있지 않음**(프리뷰에서만 참조).
- **설정**: 테마(다크/라이트)와 언어(ENG/KOR) 2개뿐 (`prospero_app/Prospero/Views/SettingsView.swift:53-67`).
- **API 호출**: 3개 서비스 모두 API Gateway 프로덕션 URL 하드코딩 — `https://n84fir7sq6.execute-api.ap-northeast-2.amazonaws.com/prod` (`CryptoAPIService.swift:13`, `MacroAPIService.swift:13`, `AIAnalysisAPIService.swift:12`). 문서(`docs/architecture.md:100-103`)는 "DEBUG 빌드는 localhost:8080"이라고 하지만 **실제 코드에는 그런 분기가 없음** (문서-코드 불일치).

### 1.2 백엔드 — 확인된 사실

- **프로덕션 경로**: iOS → API Gateway → `prospero-retrieval` Lambda(`prospero_backend/api_handler.py`). 라우트: crypto/macro의 today·date·date-with-previous·7days·range, ai-analysis/date (`api_handler.py:76-226`).
- **prospero_boot(Spring)는 프로덕션에 배포되어 있지 않은 로컬/개발용 백엔드**입니다. iOS 앱이 호출하는 코드가 없습니다.
- **수집기**: 매일 EventBridge cron으로 crypto 8개 필드 + macro 10개 필드 수집 → DynamoDB (`prospero_collector/crypto_collector.py:17`, `macro_collector.py:31`, `docs/architecture.md:64-69`).

### 1.3 진행 중인 뉴스 백엔드 — 확인된 사실 (미커밋)

- 엔드포인트: `GET /api/news/macro?date=`, `GET /api/news/crypto?date=` (`prospero_boot/.../controller/NewsController.java:23-71`).
- **실제 소스는 cryptonews-api.com이 아니라 newsapi.org입니다** (`CryptoNewsService.java:22`, `MacroNewsService.java:22`). 단, `MacroNewsDto.RawNewsItem`의 `entities[].sentiment_score` 구조(`MacroNewsDto.java:31-66`)는 이전에 다른 소스(marketaux 계열로 추정 — **추측**)를 붙였던 흔적으로 보이며, 현재 NewsAPI 경로에서는 `sentimentScore`가 항상 `null`로 채워짐 (`CryptoNewsService.java:101`).
- 동작: 요청마다 NewsAPI를 **실시간 프록시 호출**(캐싱·DB 저장 없음). 날짜 미지정 시 최근 3일, 지정 시 해당일 하루, 상위 10건. 크립토는 coindesk/cointelegraph/decrypt 도메인, 매크로는 reuters/bloomberg/wsj 등 8개 도메인 필터 (`CryptoNewsService.java:56-66`, `MacroNewsService.java:57-67`).
- 키는 `NEWSAPI_API_KEY` 환경변수 (`application.yml` diff 확인).

### 1.4 릴리즈 관점의 구조적 공백 (핵심 발견)

**뉴스 기능은 현재 "프로덕션으로 가는 길"이 없습니다.** iOS는 API Gateway(prospero_backend Lambda)만 호출하는데, 뉴스는 prospero_boot(로컬 Spring)에만 있습니다. 릴리즈하려면 (a) Lambda로 포팅하거나 (b) 수집기→DynamoDB 캐시 경로를 만들어야 합니다. 또한 **davidyu 계정은 Lambda 갱신·API Gateway 변경 권한이 없어** 배포 시 권한 협조가 필요합니다 (확인된 제약).

또 하나: NewsAPI **무료(Developer) 플랜은 상용 앱 사용 불가, 100 req/일, 기사 24시간 지연** 제약이 있는 것으로 알려져 있습니다 (**외부 지식 — 계약 플랜 확인 필요**). 요청당 실시간 프록시 구조로 앱에 노출하면 DAU가 조금만 나와도 한도 초과 + 약관 위반 리스크가 있습니다. → 서버측 1일 1~2회 수집·캐시 구조가 사실상 필수.

---

## 2. 다음 릴리즈 기능 아이디어 (7개)

| # | 아이디어 | 무엇/왜 | 변경 범위 | 난이도/규모 | 리스크·의존성 |
|---|---|---|---|---|---|
| **A** | **뉴스 탭 (진행 중 기능 완성)** | 일일 크립토/매크로 뉴스 피드. "오늘 지표가 왜 이런가"의 맥락 제공. 데이터 파이프라인·날짜 셀렉터 패턴 전부 재활용 | collector + backend + iOS (boot 코드는 프로토타입으로 재활용) | **중** — collector 함수 1개, Lambda 라우트 2개, iOS View/Service/Model 각 1개 | NewsAPI 플랜/약관, davidyu Lambda 배포 권한, 뉴스 재배포 저작권(제목+요약+원문 링크는 일반적으로 안전 — **추측**, 헤드라인은 영어만) |
| **B** | **홈 화면 위젯 (WidgetKit)** | AI 총점·신호 + BTC 가격을 홈 화면에. 일 1회 갱신 데이터 특성과 위젯 타임라인이 완벽히 맞음. 앱 오픈 리텐션 유도 | iOS만 (기존 API 그대로) | **중** — Widget Extension 타깃 추가, TimelineProvider, 소형/중형 2종 | 서명·타깃 추가로 프로젝트 설정 변경, 위젯에는 광고 불가(수익 없음), API 인증 없음(공개 GET이라 문제 없음 — 확인됨) |
| **C** | **일일 시그널 로컬 알림** | "오늘 신호: 매수(72.5)" 매일 알림. 서버 푸시 없이 `BGAppRefreshTask`+로컬 알림으로 구현 | iOS만 | **하~중** | iOS 백그라운드 실행 비보장(알림 누락 가능), 알림 권한 UX. APNs 서버 푸시는 인프라 신설이라 이번엔 과함 |
| **D** | **차트 기간 확장 + 지표 상세 강화** | 상세 시트에서 30일→90일/1년 전환, 두 지표 오버레이 비교. `range` API가 이미 `days` 파라미터 지원 (`api_handler.py:207-226`) | iOS 위주 (backend는 기간 상한 확인만) | **하~중** | DynamoDB 조회량 증가(7days가 Query×7 구조면 90일은 느릴 수 있음 — `ENDPOINTS.md:491` 기준 **추측**, range 구현 확인 필요) |
| **E** | **뉴스 감성 → AI 분석 연동 (v6)** | 뉴스 감성점수를 AI 점수·해석에 반영, "오늘의 근거 뉴스 3건"을 AI 탭에 표시 | collector + AI 점수 파이프라인 + iOS | **상** | 감성점수 소스 필요(NewsAPI엔 없음 — DTO의 sentiment 구조는 준비만 된 상태), 점수 모델 재검증 필요, A 완료가 선행조건 |
| **F** | **알트코인(ETH 등) 지원** | BTC 단일 → 멀티에셋. 시장 확장성 큼 | 전 컴포넌트 (collector 수집원, DynamoDB 스키마, backend, iOS 전면) | **상** — 사실상 구조 개편 | 파티션 키가 `crypto_id`라 스키마는 준비됨(`architecture.md:61`)이나 앱·점수 모델 전체가 BTC 전제. 릴리즈 1개 범위 초과 |
| **G** | **배너 광고 실배치 + 광고 정책 정리** | 이미 만들어진 `BannerAdView`를 대시보드 하단에 배치해 미사용 자산 수익화 | iOS만 | **하** | 뉴스 화면과 함께 넣을 경우 AdMob 콘텐츠 정책·UX 저하 주의. 리워드 게이팅과의 이중 노출 밸런스 |

---

## 3. 우선순위 및 추천

### 다음 릴리즈 추천: **A(뉴스 탭) + B(위젯) + (여유 시) C(로컬 알림)**

**근거:**
1. **A는 이미 절반 진행된 기능** — 백엔드 프로토타입·API 계약(DTO)이 있고, 미커밋 상태로 방치하면 부패합니다. 앱의 "일일 숫자 대시보드"에 유일하게 빠진 '맥락(왜)'을 채우는 기능이라 사용자 가치가 명확합니다.
2. **B는 이 앱의 데이터 특성(일 1회 갱신)과 가장 궁합이 좋은 기능** — 타임라인 1일 1회면 충분해 서버 부하 0, 백엔드 변경 0. 일일 재방문(광고 노출 기회)을 늘리는 간접 수익 효과.
3. **C는 B와 코드 기반(백그라운드 fetch, 점수 요약 포맷)을 공유**해 한계비용이 낮습니다.
4. D는 좋은 후보지만 A·B보다 차별성이 약하고, E·F는 규모상 다음-다음 릴리즈(E는 A의 후속) 몫입니다.

---

## 4. 고수준 설계

### 4.1 뉴스 기능 릴리즈 마무리 (A) — 필수 포함

#### 아키텍처 결정: "실시간 프록시" → "수집·캐시" 전환

현 prospero_boot 구현(요청당 NewsAPI 호출)은 프로덕션에 부적합합니다(§1.4의 한도·약관·경로 부재). 기존 아키텍처 패턴을 그대로 따릅니다:

```
[1일 1회, EventBridge 기존 cron]
prospero_collector
  └─ news_collector.py (신규)
       ├─ NewsAPI 호출 ×2 (crypto 쿼리 / macro 쿼리 — boot의 쿼리·도메인 필터를 그대로 이식)
       └─ DynamoDB TB_NEWS_DATA 저장 (PK: category("crypto"|"macro"), SK: date(yyyyMMdd), items: [최대 10건])

[조회]
prospero_backend api_handler.py
  ├─ GET /api/news/crypto?date=yyyyMMdd  → TB_NEWS_DATA GetItem
  └─ GET /api/news/macro?date=yyyyMMdd   → TB_NEWS_DATA GetItem

[iOS]
NewsAPIService → NewsResponse 모델 → NewsView(신규 탭)
```

- NewsAPI 호출이 **하루 2회로 고정** → 무료 한도 안에서도 여유, 응답 지연·장애가 앱에 전파되지 않음.
- 응답 JSON은 boot의 `MacroNewsDto` 필드(uuid, title, description, url, source, published_at, sentiment_score)를 그대로 계약으로 사용 — 나중에 E(감성 연동)로 갈 때 `sentiment_score` 자리가 이미 있음.
- prospero_boot의 NewsController/Service는 **로컬 개발·검증용으로 커밋하되**, 프로덕션 소스는 Lambda임을 `ENDPOINTS.md`/`architecture.md`에 명시.

#### iOS 설계

- **탭**: `TabItem` enum에 `.news` 추가 (Crypto / Macro / **News** / AI / Settings 5탭). `CryptoDashboardView.swift:78`의 switch에 케이스 추가. 광고 게이팅 없음(AI 탭만 유지).
- **신규 파일**:
  - `Models/NewsResponse.swift` — `NewsItem: Codable, Identifiable` (uuid/title/description/url/source/publishedAt/sentimentScore?)
  - `Services/NewsAPIService.swift` — 기존 `CryptoAPIService` 패턴 복제(같은 baseURL), `fetchNews(category:date:)`
  - `Views/NewsView.swift` — 상단 Crypto/Macro 세그먼트 + 기존 `AIDateSelectorView` 패턴의 최근 7일 날짜 셀렉터 재사용 + 뉴스 카드 리스트(제목, 소스 배지, 상대시간, 요약 2줄)
- **데이터 흐름**: 날짜 계산은 기존 USD 04:00 기준 로직(`CryptoDashboardView.swift:207-238` 참조)을 공용 유틸로 추출해 재사용. 탭 재진입 캐시는 `AIDashboardCache` 패턴(`AIView.swift:11-16`) 동일 적용.
- **기사 열람**: 탭 → `SFSafariViewController`(원문 링크). 재배포 논란 최소화 + App Store 심사에 유리.
- **로컬라이제이션**: 헤드라인은 영어 원문 유지, UI 크롬(탭명·상대시간·빈 상태 문구)만 KOR/ENG. KOR 모드에서 "영문 기사" 뱃지 표시(번역은 후속 릴리즈 옵션).

#### 단계적 순서

1. boot 뉴스 코드 정리·커밋(로컬 검증용, `api.http` 포함) — 이미 작성된 diff 활용
2. `news_collector.py` + `dynamodb_writer` 확장, `run_local.py`로 로컬 검증 (davidyu는 DynamoDB 쓰기 권한 있음 — 직접 데이터 적재 테스트 가능)
3. TB_NEWS_DATA 생성 + `api_handler.py` 라우트 2개 추가 → **Lambda 배포·API Gateway 리소스 추가는 권한 보유자 협조 필요** (일정 리스크로 명시)
4. iOS 모델→서비스→뷰 순서로 구현, 백엔드 배포 전에는 boot(localhost)로 개발
5. 빈 데이터(수집 실패일) 처리: 컨트롤러의 "데이터 없음" 응답 형태(`NewsController.java:30-36` — news 필드가 문자열/배열 혼용)는 **iOS 디코딩을 깨뜨리므로 계약 정리 필요**: 항상 `{"news": [], "count": 0}` 배열로 통일할 것을 권고.

### 4.2 홈 화면 위젯 (B)

- **타깃**: `ProsperoWidget` Extension 추가(`project.pbxproj` 변경 — 이번 릴리즈 유일한 프로젝트 구조 변경).
- **종류**: 소형(AI 총점 + 신호색 + 신호명), 중형(총점 + BTC 가격/등락 + 공포탐욕).
- **TimelineProvider**: 기존 공개 GET(`/api/ai-analysis/date`, `/api/crypto-data/db/date-with-previous`)을 직접 호출. USD 04:00 데이터 생성 주기에 맞춰 다음 갱신 시각 설정(하루 2~3회 폴백 포함). 날짜 계산 유틸은 A에서 추출한 공용 코드 재사용.
- **주의**: 위젯은 광고 게이팅 밖이므로 AI "총점·신호"까지만 노출하고 상세 해석은 앱 유도 — 리워드 광고 모델과의 충돌 최소화. `signal_type`이 한글 문자열("강한 매수" 등, `ENDPOINTS.md:426`)이므로 위젯에서도 언어 설정 공유 필요 → App Group으로 `selectedLanguage` 공유.

### 4.3 일일 시그널 로컬 알림 (C, 여유 시)

- 설정 탭에 "일일 시그널 알림" 토글 추가(현재 설정이 2줄뿐이라 확장 여지 충분).
- `BGAppRefreshTask`로 최신 `ai-analysis` 조회 → `UNUserNotificationCenter` 로컬 알림. 실행 비보장이므로 "전일 데이터라도 표시" 폴백.
- APNs 서버 푸시는 인프라(토큰 저장, 발송 Lambda) 신설이 필요해 이번 릴리즈에서 제외 권고.

---

## 5. 릴리즈 체크리스트 (추천안 기준)

| 항목 | 담당 영역 | 비고 |
|---|---|---|
| NewsAPI 유료 플랜 여부 확인 | 외부 계약 | 무료 플랜은 상용 사용 불가 가능성 (**확인 필요**) |
| TB_NEWS_DATA 생성, collector IAM에 PutItem 추가 | AWS | davidyu 권한으로 테이블·데이터는 가능, **Lambda/APIGW는 협조 필요** |
| 뉴스 응답 계약 통일(빈 배열) | boot+backend | `NewsController.java:31-35` 혼용 타입 수정 |
| App Store: 뉴스 출처 표기, 투자 자문 아님 고지 유지 | iOS | 기존 AI 탭 면책 문구와 동일 수위 |
| 문서 갱신: `architecture.md`에 뉴스 파이프라인·boot의 역할(로컬 전용) 명시 | docs | 현재 문서-코드 불일치(localhost 분기)도 함께 정정 권고 |

---

## 6. 뉴스 기능 구현 현황 (feat/news-feature)

### 6.1 구현 완료 (코드)

**iOS** — 빌드 성공 확인
- `prospero_app/Prospero/Models/NewsResponse.swift` (신규) — `NewsItem`/`NewsResponse`, 방어적 디코딩
- `prospero_app/Prospero/Services/NewsAPIService.swift` (신규) — `fetchNews(category:date:)`
- `prospero_app/Prospero/Views/NewsView.swift` (신규) — 세그먼트+날짜셀렉터+카드리스트+Safari
- `Models/CryptoDashboardData.swift`, `Views/CryptoDashboardView.swift`, `Utils/Localization.swift` — 탭(.news) 통합·한글 라벨

**collector** (prospero_collector) — py_compile 통과
- `news_collector.py` (신규) — NewsAPI(newsapi.org) crypto/macro 쿼리·도메인 필터, `get_news_data(date, key)`
- `dynamodb_writer.py` — `save_news_data`, `_build_news_item`, `save_data`에 news_data 통합
- `lambda_function.py` — 뉴스 수집 연결, SSM에서 NewsAPI 키 조회(`/prospero/newsapi-api-key`)
- `run_local.py` — `--news-only` 드라이런 플래그
- `.env.example` — `NEWSAPI_API_KEY`, `DYNAMODB_NEWS_TABLE=TB_NEWS_DATA`

**backend** (prospero_backend) — py_compile 통과
- `api_handler.py` — `/api/news/crypto`, `/api/news/macro` 라우트, 항상 `{"news":[...],"count":N}` 반환
- `dynamodb_reader.py` — `get_news_by_date`, `get_latest_news`, `_item_to_news_list`

**boot** (prospero_boot, 로컬 개발용) — crypto/macro 모두 "데이터 없음" 시 `{"news":[],"count":0}` 빈 배열로 계약 통일 (mvn 미설치로 이 환경에서 컴파일 검증 불가)

### 6.2 TB_NEWS_DATA 스키마

| 속성 | 타입 | 설명 |
|---|---|---|
| category (PK) | S | "crypto" \| "macro" |
| date (SK) | S | yyyyMMdd |
| items | L(list of M) | 뉴스 배열, 항목: uuid/title/description/url/source/published_at/sentiment_score |

필드명은 iOS `NewsResponse`(published_at·sentiment_score는 snake_case)와 정확히 일치 확인됨.

### 6.3 남은 수동 작업 체크리스트 (배포 권한 필요)

- [ ] DynamoDB `TB_NEWS_DATA` 테이블 생성 (PK=category:S, SK=date:S) — davidyu 권한 가능
- [ ] collector Lambda IAM 롤에 `TB_NEWS_DATA` PutItem 권한 추가
- [ ] SSM 파라미터 `/prospero/newsapi-api-key`에 NewsAPI 키 저장
- [ ] `prospero-collector` Lambda 재배포 (뉴스 수집 포함) — **배포 권한 협조 필요**
- [ ] `prospero-retrieval` Lambda 재배포 + API Gateway에 `/api/news/{crypto,macro}` 리소스 추가 — **배포 권한 협조 필요**
- [ ] NewsAPI 상용 플랜/약관 확인 (무료 플랜 상용 불가 가능성)
- [ ] 로컬 검증: `cd prospero_collector && python run_local.py <date> --news-only` (NEWSAPI_API_KEY 설정 후)

---

**요약**: 다음 릴리즈 = "뉴스 탭(수집·캐시 구조로 완성) + 홈 위젯 (+ 로컬 알림)". 뉴스는 이미 절반 온 기능을 프로덕션 경로(collector→DynamoDB→Lambda)에 태워 마무리하고, 위젯은 백엔드 무변경으로 일일 재방문을 만드는 조합입니다. 가장 큰 일정 리스크는 코드가 아니라 **Lambda/API Gateway 배포 권한과 NewsAPI 라이선스** 두 가지입니다.
