# Prospero Boot

암호화폐·거시경제 시장 지표를 개별 조회하는 Spring Boot REST 서비스

## 개요

Binance, CoinMetrics, FRED API에서 지표를 가져와 `/api/indicators` 아래 엔드포인트로 제공합니다.

## 시스템 요구사항

- Java 17 이상
- Maven 3.6 이상
- FRED API 키 (거시경제 지표용)

## 빌드 및 실행

```bash
cd prospero_boot
export FRED_API_KEY=your_fred_api_key   # application.yml이 ${FRED_API_KEY:}로 참조
mvn spring-boot:run
```

빌드 후 실행:

```bash
mvn clean package
java -jar target/prospero-boot-1.0.0.jar
```

환경변수 예시는 [.env.example](.env.example)을 참고하세요. 실제 키는 저장소에 커밋하지 않습니다.

## API 엔드포인트

`date`는 선택 파라미터(yyyyMMdd)이며, 생략하면 오늘 기준으로 조회합니다.

| 엔드포인트 | 지표 | 출처 | `date` |
|---|---|---|---|
| `GET /api/indicators/funding-rate` | 펀딩비 (실시간) | Binance | — |
| `GET /api/indicators/active-addresses` | 활성 주소 수 | CoinMetrics | 선택 |
| `GET /api/indicators/mvrv` | MVRV | CoinMetrics | 선택 |
| `GET /api/indicators/vix` | VIX 변동성 지수 | FRED | 선택 |
| `GET /api/indicators/oil` | WTI 유가 | FRED | 선택 |
| `GET /api/indicators/yield-spread` | 장단기 금리차 (T10Y2Y) | FRED | 선택 |
| `GET /api/indicators/breakeven-inflation` | 10년 기대인플레이션 | FRED | 선택 |

요청 예시는 [api.http](api.http)에 있습니다.

```bash
curl "http://localhost:8080/api/indicators/mvrv?date=20260502"
```

## 프로젝트 구조

```
prospero_boot/
├── src/
│   ├── main/
│   │   ├── java/com/prospero/
│   │   │   ├── ProsperoBootApplication.java          # 메인 클래스
│   │   │   ├── controller/
│   │   │   │   └── MarketIndicatorController.java    # /api/indicators REST 컨트롤러
│   │   │   ├── service/
│   │   │   │   ├── BinanceService.java               # 펀딩비
│   │   │   │   ├── CoinMetricsService.java           # 활성 주소, MVRV
│   │   │   │   └── FredService.java                  # VIX, 유가, 금리차, 기대인플레이션
│   │   │   └── dto/
│   │   │       ├── CryptoIndicatorResponse.java
│   │   │       └── MacroIndicatorResponse.java
│   │   └── resources/
│   │       └── application.yml                       # 설정 (키는 환경변수 주입)
│   └── test/
│       └── java/com/prospero/
├── api.http                                          # 요청 예시
├── .env.example                                      # 환경변수 예시
└── pom.xml
```

## 의존성

- Spring Boot 3.2.0 (Web)
- Lombok
- Jackson

## 테스트

```bash
mvn test
```

## 라이선스

MIT
