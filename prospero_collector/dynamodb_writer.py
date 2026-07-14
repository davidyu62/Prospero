"""
Prospero_collector - DynamoDB writer
TB_CRYPTO_DATA, TB_MACRO_DATA에 PutItem
"""

import os
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

import boto3


def get_table_names() -> tuple[str, str]:
    """환경변수에서 테이블 이름 조회"""
    crypto = os.environ.get("DYNAMODB_CRYPTO_TABLE", "TB_CRYPTO_DATA")
    macro = os.environ.get("DYNAMODB_MACRO_TABLE", "TB_MACRO_DATA")
    return crypto, macro


def get_news_table_name() -> str:
    """환경변수에서 뉴스 테이블 이름 조회"""
    return os.environ.get("DYNAMODB_NEWS_TABLE", "TB_NEWS_DATA")


def save_crypto_data(date: str, crypto_data: dict) -> bool:
    """TB_CRYPTO_DATA에 저장"""
    crypto_table, _ = get_table_names()
    item = _build_crypto_item(date, crypto_data)
    return _put_item(crypto_table, item)


def save_macro_data(date: str, macro_data: dict) -> bool:
    """TB_MACRO_DATA에 저장"""
    _, macro_table = get_table_names()
    item = _build_macro_item(date, macro_data)
    return _put_item(macro_table, item)


def save_news_data(date: str, category: str, items: list) -> bool:
    """
    TB_NEWS_DATA에 뉴스 데이터 저장
    PK=category("crypto"|"macro"), SK=date(yyyyMMdd), 속성 items=[뉴스 배열]
    """
    news_table = get_news_table_name()
    item = _build_news_item(date, category, items)
    return _put_item(news_table, item)


def save_data(date: str, crypto_data: Optional[dict], macro_data: Optional[dict],
              news_data: Optional[dict] = None) -> dict:
    """
    크립토/매크로/뉴스 데이터를 DynamoDB에 저장
    news_data: {"crypto": [...] 또는 None, "macro": [...] 또는 None} (선택)
    Returns: {crypto_saved, macro_saved, crypto_news_saved, macro_news_saved}
    """
    result = {
        "crypto_saved": False,
        "macro_saved": False,
        "crypto_news_saved": False,
        "macro_news_saved": False,
    }

    if crypto_data:
        result["crypto_saved"] = save_crypto_data(date, crypto_data)
    else:
        print("[INFO] 크립토 데이터가 없어 저장하지 않습니다.")

    if macro_data:
        result["macro_saved"] = save_macro_data(date, macro_data)
    else:
        print("[INFO] 매크로 데이터가 없어 저장하지 않습니다.")

    if news_data:
        crypto_news = news_data.get("crypto")
        if crypto_news:
            result["crypto_news_saved"] = save_news_data(date, "crypto", crypto_news)
        else:
            print("[INFO] 크립토 뉴스가 없어 저장하지 않습니다.")

        macro_news = news_data.get("macro")
        if macro_news:
            result["macro_news_saved"] = save_news_data(date, "macro", macro_news)
        else:
            print("[INFO] 매크로 뉴스가 없어 저장하지 않습니다.")

    return result


def _build_timestamp() -> str:
    """ISO 형식 타임스탬프 (yyyy-MM-ddTHH:mm:ss)"""
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _decimal_to_dynamo(value: Any) -> Any:
    """Python Decimal/number를 DynamoDB 형식으로 변환"""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (int, float)):
        return str(value)
    return value


def _build_crypto_item(date: str, data: dict) -> dict:
    """CryptoData를 DynamoDB 아이템으로 변환"""
    item = {
        "date": {"S": date},
        "timestamps": {"S": _build_timestamp()},
    }

    print(f"[DEBUG] _build_crypto_item 입력 데이터: {list(data.keys())}")
    for key, value in data.items():
        if value is not None:
            converted = _decimal_to_dynamo(value)
            item[key] = {"N": converted}
            if key in ['fundingRate', 'activeAddresses']:
                print(f"[DEBUG]   {key}: {value} → {{'N': '{converted}'}}")

    return item


def _build_macro_item(date: str, data: dict) -> dict:
    """MacroData를 DynamoDB 아이템으로 변환"""
    item = {
        "date": {"S": date},
        "timestamps": {"S": _build_timestamp()},
    }

    for key, value in data.items():
        if value is not None:
            item[key] = {"N": _decimal_to_dynamo(value)}

    return item


def _build_news_item(date: str, category: str, items: list) -> dict:
    """
    뉴스 데이터를 DynamoDB 아이템으로 변환.
    PK=category, SK=date, items=[뉴스 배열](List of Map).
    각 뉴스 필드는 문자열(S)로 저장, 값이 None이면 NULL 타입으로 저장.
    """
    news_list = []
    for news in items:
        news_map = {}
        for key in ("uuid", "title", "description", "url", "source",
                    "published_at", "sentiment_score"):
            value = news.get(key)
            if value is None:
                news_map[key] = {"NULL": True}
            elif key == "sentiment_score":
                # 감성 점수는 수치형(현재는 항상 None이라 이 분기는 미사용)
                news_map[key] = {"N": _decimal_to_dynamo(value)}
            else:
                news_map[key] = {"S": str(value)}
        news_list.append({"M": news_map})

    return {
        "category": {"S": category},
        "date": {"S": date},
        "timestamps": {"S": _build_timestamp()},
        "count": {"N": str(len(items))},
        "items": {"L": news_list},
    }


def _put_item(table_name: str, item: dict) -> bool:
    """DynamoDB PutItem 실행"""
    try:
        # 디버그: 저장할 아이템 내용 로깅
        print(f"[DEBUG] {table_name} 저장 전 아이템 필드: {list(item.keys())}")

        # 수치형 필드들 상세 로깅
        if table_name == "TB_CRYPTO_DATA":
            for key in ['fundingRate', 'activeAddresses']:
                if key in item:
                    print(f"[DEBUG]   {key}: {item[key]}")
                else:
                    print(f"[DEBUG]   {key}: 없음")

        client = boto3.client("dynamodb")
        response = client.put_item(TableName=table_name, Item=item)
        print(f"[INFO] {table_name} 저장 완료: {item.get('date', {}).get('S', '')} (ResponseMetadata: {response.get('ResponseMetadata', {}).get('HTTPStatusCode')})")
        return True
    except Exception as e:
        print(f"[ERROR] DynamoDB 저장 실패 ({table_name}): {e}")
        import traceback
        traceback.print_exc()
        return False
