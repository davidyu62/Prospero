//
//  NewsResponse.swift
//  Prospero
//
//  뉴스 탭 데이터 모델.
//  백엔드(NewsController) 응답 JSON 계약에 정확히 매칭한다.
//
//  응답 예시 (데이터 있음):
//  {
//    "news": [
//      {
//        "uuid": null,
//        "title": "...",
//        "description": "...",
//        "url": "https://...",
//        "source": "CoinDesk",
//        "published_at": "2026-07-14T12:34:56Z",
//        "sentiment_score": null
//      }
//    ],
//    "count": 10
//  }
//
//  응답 예시 (데이터 없음 — 주의: news 필드가 배열이 아닌 "문자열"로 옴):
//  { "news": "데이터 없음", "count": 0, "note": "해당 날짜의 뉴스 데이터가 없습니다" }
//
//  → NewsController가 "데이터 없음"일 때 news를 문자열로 반환하므로,
//    iOS는 방어적 디코딩으로 배열이 아니면 빈 배열로 처리한다.
//

import Foundation

/// 개별 뉴스 항목. 백엔드 MacroNewsDto 필드와 1:1 매칭.
/// 필드 누락/타입 불일치에도 앱이 죽지 않도록 전 필드를 방어적으로 디코딩한다.
struct NewsItem: Codable, Identifiable {
    let uuid: String?          // 현재 NewsAPI 경로에서는 항상 null
    let title: String          // 기사 헤드라인(영어 원문 유지)
    let description: String?   // 요약(없을 수 있음)
    let url: String            // 원문 링크
    let source: String?        // 출처명(예: "CoinDesk")
    let publishedAt: String?   // ISO8601 발행 시각(예: "2026-07-14T12:34:56Z")
    let sentimentScore: Double? // 감성 점수(현재 null, 후속 릴리즈용)

    /// Identifiable용 안정 ID. uuid가 null이므로 url을 우선 사용.
    var id: String { uuid ?? url }

    enum CodingKeys: String, CodingKey {
        case uuid
        case title
        case description
        case url
        case source
        case publishedAt = "published_at"
        case sentimentScore = "sentiment_score"
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        // decode(try?)로 각 필드를 방어적으로 처리 — 누락/타입 불일치 시 nil 또는 빈 문자열
        uuid = try? c.decode(String.self, forKey: .uuid)
        title = (try? c.decode(String.self, forKey: .title)) ?? ""
        description = try? c.decode(String.self, forKey: .description)
        url = (try? c.decode(String.self, forKey: .url)) ?? ""
        source = try? c.decode(String.self, forKey: .source)
        publishedAt = try? c.decode(String.self, forKey: .publishedAt)
        sentimentScore = try? c.decode(Double.self, forKey: .sentimentScore)
    }

    /// 프리뷰/테스트용 직접 생성자
    init(uuid: String?, title: String, description: String?, url: String,
         source: String?, publishedAt: String?, sentimentScore: Double?) {
        self.uuid = uuid
        self.title = title
        self.description = description
        self.url = url
        self.source = source
        self.publishedAt = publishedAt
        self.sentimentScore = sentimentScore
    }
}

/// 뉴스 컨테이너 응답 모델.
/// news 필드가 배열이 아닌 문자열("데이터 없음")로 와도 빈 배열로 안전하게 처리한다.
struct NewsResponse: Decodable {
    let news: [NewsItem]
    let count: Int

    enum CodingKeys: String, CodingKey {
        case news
        case count
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        // news: 배열이면 디코딩, 문자열/누락/타입 불일치면 빈 배열
        if let items = try? c.decode([NewsItem].self, forKey: .news) {
            // url·title이 비어있는 항목은 표시 불가하므로 제외
            news = items.filter { !$0.url.isEmpty && !$0.title.isEmpty }
        } else {
            news = []
        }
        count = (try? c.decode(Int.self, forKey: .count)) ?? news.count
    }
}
