"""
개발용 backend 로컬 서버.

운영 Lambda(prospero-retrieval)와 같은 api_handler.lambda_handler를 그대로 실행하되,
조회 테이블을 개발 테이블(_DEV)로 고정한다. 운영 Lambda·API Gateway·운영 테이블은 건드리지 않는다.
(deploy.sh는 api_handler.py, dynamodb_reader.py만 패키징하므로 이 파일은 운영에 배포되지 않는다)

앱 Debug 빌드는 기본으로 http://127.0.0.1:8080 을 호출한다 (APIConfig.swift).

사용법 (prospero_backend 폴더에서):
  python dev_server.py                 # 127.0.0.1:8080, 개발 테이블
  python dev_server.py --port 9000
  python dev_server.py --host 0.0.0.0  # 같은 Wi-Fi의 실기기에서 접속할 때

호출 예:
  curl "http://127.0.0.1:8080/api/ai-analysis/date?date=20261202"
"""

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

# 개발 테이블 고정 (api_handler import 전에 설정)
DEV_TABLES = {
    "DYNAMODB_CRYPTO_TABLE": "TB_CRYPTO_DATA_DEV",
    "DYNAMODB_MACRO_TABLE": "TB_MACRO_DATA_DEV",
    "DYNAMODB_AI_TABLE": "TB_AI_INSIGHT_DEV",
}
os.environ.update(DEV_TABLES)
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-northeast-2")

import api_handler  # noqa: E402


class Handler(BaseHTTPRequestHandler):
    def _handle(self, method: str) -> None:
        url = urlsplit(self.path)
        event = {
            "httpMethod": method,
            "path": url.path,
            "queryStringParameters": dict(parse_qsl(url.query)) or None,
        }
        result = api_handler.lambda_handler(event, None)
        body = result.get("body", "")
        payload = body.encode("utf-8") if isinstance(body, str) else json.dumps(body).encode("utf-8")

        self.send_response(result.get("statusCode", 200))
        for k, v in (result.get("headers") or {}).items():
            self.send_header(k, v)
        self.send_header("X-Prospero-Env", "dev")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self._handle("GET")

    def do_OPTIONS(self):
        self._handle("OPTIONS")


def main():
    parser = argparse.ArgumentParser(description="Prospero 개발 backend 로컬 서버")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()

    print(f"[DEV] Prospero backend: http://{args.host}:{args.port}")
    for k, v in DEV_TABLES.items():
        print(f"[DEV]   {k}={v}")
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
