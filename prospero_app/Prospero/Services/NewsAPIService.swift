//
//  NewsAPIService.swift
//  Prospero
//
//  뉴스 API 서비스. 기존 CryptoAPIService와 동일한 baseURL·에러 처리 패턴을 따른다.
//  엔드포인트: GET /api/news/crypto?date=yyyyMMdd, GET /api/news/macro?date=yyyyMMdd
//
//  주의: 이 라우트는 현재 로컬 prospero_boot(Spring)에만 존재하며,
//        프로덕션 Lambda(API Gateway) 배포는 별도 작업 범위임(next-release-plan.md §4.1).
//        iOS는 배포 완료 시 동일 baseURL에서 바로 동작하도록 계약만 맞춰둔다.
//

import Foundation

/// 뉴스 카테고리 (백엔드 경로 세그먼트와 동일한 문자열).
enum NewsCategory: String, CaseIterable {
    case crypto = "crypto"
    case macro = "macro"
}

class NewsAPIService {
    static let shared = NewsAPIService()

    // CryptoAPIService와 동일한 프로덕션 API Gateway baseURL
    private let baseURL = "https://n84fir7sq6.execute-api.ap-northeast-2.amazonaws.com/prod"

    private init() {}

    /// 지정 카테고리·날짜의 뉴스 목록을 조회한다.
    /// - Parameters:
    ///   - category: crypto 또는 macro
    ///   - date: 조회 날짜(yyyyMMdd)
    /// - Returns: 뉴스 항목 배열(데이터 없음 시 빈 배열)
    func fetchNews(category: NewsCategory, date: String) async throws -> [NewsItem] {
        let urlString = "\(baseURL)/api/news/\(category.rawValue)?date=\(date)"
        print("🌐 뉴스 API URL: \(urlString)")

        guard let url = URL(string: urlString) else {
            print("❌ 잘못된 URL: \(urlString)")
            throw APIError.invalidURL
        }

        let (data, response) = try await URLSession.shared.data(from: url)

        guard let httpResponse = response as? HTTPURLResponse else {
            print("❌ HTTP 응답이 아닙니다")
            throw APIError.invalidResponse
        }

        print("📥 뉴스 HTTP 상태 코드: \(httpResponse.statusCode)")

        guard httpResponse.statusCode == 200 else {
            print("❌ 뉴스 HTTP 에러: \(httpResponse.statusCode)")
            throw APIError.invalidResponse
        }

        // NewsResponse가 방어적 디코딩을 수행 — "데이터 없음"(news가 문자열)이면 빈 배열 반환
        let decoded = try JSONDecoder().decode(NewsResponse.self, from: data)
        print("✅ 뉴스 디코딩 성공 - \(decoded.news.count)건")
        return decoded.news
    }
}
