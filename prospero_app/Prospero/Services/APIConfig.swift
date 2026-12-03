//
//  APIConfig.swift
//  Prospero
//
//  API 서버 주소 설정.
//  - Release (TestFlight·App Store): 운영 API Gateway → 운영 Lambda → 운영 DB
//  - Debug (Xcode 로컬 실행): 로컬 개발 backend(prospero_backend/dev_server.py) → 개발 DB(_DEV)
//
//  실기기 Debug 실행 시에는 Mac의 IP로 바꿔야 한다:
//  Xcode Scheme > Run > Arguments > Environment Variables에
//  PROSPERO_API_BASE_URL = http://<Mac IP>:8080 추가 (dev_server.py는 --host 0.0.0.0으로 실행)
//

import Foundation

enum APIConfig {
    /// 운영 API (Release 빌드)
    static let productionBaseURL = "https://n84fir7sq6.execute-api.ap-northeast-2.amazonaws.com/prod"

    #if DEBUG
    /// 로컬 개발 backend 기본 주소 (Debug 빌드, 시뮬레이터). Release 바이너리에는 포함되지 않음
    static let developmentBaseURL = "http://127.0.0.1:8080"
    #endif

    /// 현재 빌드에서 사용할 API 주소
    static var baseURL: String {
        #if DEBUG
        return ProcessInfo.processInfo.environment["PROSPERO_API_BASE_URL"] ?? developmentBaseURL
        #else
        return productionBaseURL
        #endif
    }
}
