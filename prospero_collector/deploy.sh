#!/bin/bash
# Prospero_collector Lambda 배포용 zip 생성 스크립트
# (업로드는 AWS 콘솔 또는 권한 있는 계정의 aws lambda update-function-code로 직접)
#
# 주의: Lambda Python 런타임에는 requests가 없다. 의존성을 zip에 넣지 않으면
#       운영 수집이 ImportError로 멈춘다 (이전 스크립트는 설치 줄이 주석 처리돼 있었음).
set -e
cd "$(dirname "$0")"

echo "=== Prospero_collector 압축 중 ==="

# 1. 빌드 폴더 정리
rm -rf build
mkdir -p build

# 2. 의존성 설치 (Lambda: python3.11, x86_64)
pip3 install -r requirements-lambda.txt --target build/ \
  --platform manylinux2014_x86_64 \
  --python-version 3.11 \
  --only-binary=:all: \
  --quiet

# 3. 소스 복사
cp lambda_function.py crypto_collector.py macro_collector.py dynamodb_writer.py build/

# 4. zip 생성 (이전 zip 삭제 후)
rm -f prospero_collector.zip
cd build
zip -r -q ../prospero_collector.zip .
cd ..
rm -rf build

# 5. 패키지 확인: requests가 들어 있어야 한다
if ! unzip -l prospero_collector.zip | grep -q "requests/__init__.py"; then
  echo "❌ zip에 requests가 없습니다. 배포하지 마세요."
  exit 1
fi
echo "=== prospero_collector.zip 생성 완료 ($(du -h prospero_collector.zip | cut -f1)) ==="
