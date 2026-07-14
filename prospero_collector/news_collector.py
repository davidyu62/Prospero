"""
Prospero_collector - News data collector
뉴스 데이터 수집 (NewsAPI - newsapi.org)

- prospero_boot의 CryptoNewsService/MacroNewsService 쿼리·도메인 필터를 그대로 이식.
- 하루 2회 호출(crypto 쿼리 / macro 쿼리), 각 상위 10건을 정규화.
- 정규화 필드: uuid / title / description / url / source / published_at / sentiment_score
  (sentiment_score는 현재 NewsAPI 경로에서 항상 None — 후속 릴리즈용 자리)
"""

from datetime import datetime, timedelta
from typing import Optional

import requests

NEWSAPI_URL = "https://newsapi.org/v2/everything"

# 크립토 뉴스 쿼리·도메인 (boot CryptoNewsService와 동일)
CRYPTO_QUERY = (
    '"Bitcoin price" OR "BTC price" OR "crypto regulation" OR "Bitcoin ETF" '
    'OR "stablecoin" OR "SEC crypto" OR "CBDC" OR "crypto market"'
)
CRYPTO_DOMAINS = "coindesk.com,cointelegraph.com,decrypt.co"

# 매크로 뉴스 쿼리·도메인 (boot MacroNewsService와 동일)
MACRO_QUERY = (
    '"Federal Reserve" OR "rate decision" OR "inflation data" OR "CPI report" '
    'OR "jobs report" OR FOMC OR "treasury yield" OR "monetary policy"'
)
MACRO_DOMAINS = (
    "reuters.com,bloomberg.com,wsj.com,cnbc.com,marketwatch.com,"
    "ft.com,apnews.com,businessinsider.com"
)

# 카테고리별 설정 매핑
_CATEGORY_CONFIG = {
    "crypto": {"query": CRYPTO_QUERY, "domains": CRYPTO_DOMAINS},
    "macro": {"query": MACRO_QUERY, "domains": MACRO_DOMAINS},
}


def get_crypto_news(date: str, api_key: str) -> Optional[list]:
    """
    크립토 뉴스 조회 (상위 10건)
    date: yyyyMMdd 형식 (해당 날짜 하루)
    Returns: [뉴스 dict, ...] 또는 None
    """
    return _fetch_news("crypto", date, api_key)


def get_macro_news(date: str, api_key: str) -> Optional[list]:
    """
    매크로 뉴스 조회 (상위 10건)
    date: yyyyMMdd 형식 (해당 날짜 하루)
    Returns: [뉴스 dict, ...] 또는 None
    """
    return _fetch_news("macro", date, api_key)


def get_news_data(date: str, api_key: str) -> dict:
    """
    크립토/매크로 뉴스를 하루 2회 호출로 수집.
    date: yyyyMMdd 형식
    Returns: {"crypto": [뉴스 dict, ...] 또는 None, "macro": [...] 또는 None}
    """
    if not api_key:
        print("[WARN] NewsAPI 키가 없습니다. 뉴스 데이터는 조회되지 않습니다.")
        return {"crypto": None, "macro": None}

    crypto_news = get_crypto_news(date, api_key)
    print(f"[INFO] 크립토 뉴스 조회 완료: {len(crypto_news) if crypto_news else 0}건")

    macro_news = get_macro_news(date, api_key)
    print(f"[INFO] 매크로 뉴스 조회 완료: {len(macro_news) if macro_news else 0}건")

    return {"crypto": crypto_news, "macro": macro_news}


def _fetch_news(category: str, date: str, api_key: str) -> Optional[list]:
    """
    NewsAPI /v2/everything 호출 후 정규화된 뉴스 리스트 반환.
    category: "crypto" | "macro"
    """
    if not api_key:
        print(f"[WARN] NewsAPI 키가 없어 {category} 뉴스를 조회할 수 없습니다.")
        return None

    config = _CATEGORY_CONFIG.get(category)
    if not config:
        print(f"[WARN] 알 수 없는 뉴스 카테고리: {category}")
        return None

    try:
        # 날짜 범위: 지정일 하루 (from=해당일 00:00, to=다음날 00:00)
        # boot 구현과 동일하게 [targetDate, targetDate+1) 범위를 조회.
        target_date = _parse_date(date)
        from_str = target_date.strftime("%Y-%m-%d")
        to_str = (target_date + timedelta(days=1)).strftime("%Y-%m-%d")

        params = {
            "q": config["query"],
            "domains": config["domains"],
            "language": "en",
            "sortBy": "publishedAt",
            "from": from_str,
            "to": to_str,
            "pageSize": "10",
            "apiKey": api_key,
        }

        r = requests.get(NEWSAPI_URL, params=params, timeout=15)
        r.raise_for_status()
        data = r.json()

        if data.get("status") != "ok":
            error_msg = data.get("message", "API 요청 실패")
            print(f"[ERROR] NewsAPI 에러 ({category}): {error_msg}")
            return None

        articles = data.get("articles", [])
        news_list = []
        for item in articles:
            normalized = _normalize_article(item)
            if normalized is not None:
                news_list.append(normalized)

        if not news_list:
            print(f"[WARN] NewsAPI에서 {category} 뉴스를 찾을 수 없음")
            return None

        print(f"[INFO] NewsAPI에서 {len(news_list)}개의 {category} 뉴스 조회 성공")
        return news_list

    except requests.exceptions.HTTPError as e:
        print(f"[ERROR] NewsAPI HTTP 에러 ({category}): {e}")
        return None
    except Exception as e:
        print(f"[ERROR] NewsAPI 조회 중 오류 발생 ({category}): {e}")
        return None


def _normalize_article(item: dict) -> Optional[dict]:
    """
    NewsAPI article JSON을 iOS/백엔드 계약 필드로 정규화.
    title/url이 없으면 표시 불가하므로 제외(None 반환).
    """
    try:
        title = item.get("title")
        url = item.get("url")
        if not title or not url:
            return None

        source = None
        source_obj = item.get("source")
        if isinstance(source_obj, dict):
            source = source_obj.get("name")

        return {
            "uuid": None,                               # NewsAPI 경로에서는 항상 None
            "title": title,
            "description": item.get("description"),
            "url": url,
            "source": source,
            "published_at": item.get("publishedAt"),
            "sentiment_score": None,                    # 현재 미지원 (후속 릴리즈용)
        }
    except Exception as e:
        print(f"[WARN] 뉴스 항목 파싱 실패: {e}")
        return None


def _parse_date(date_str: str) -> datetime:
    """yyyyMMdd 파싱, 실패 시 오늘 날짜"""
    if not date_str:
        return datetime.now()
    try:
        return datetime.strptime(date_str, "%Y%m%d")
    except ValueError:
        print(f"[WARN] 날짜 파싱 실패: {date_str}, 오늘 날짜로 설정")
        return datetime.now()
