//
//  ReviewRequestManager.swift
//  Prospero
//
//  인앱 리뷰 요청 시점 판단.
//  AI 분석(브리핑)을 서로 다른 날 3일 이상 본 사용자에게, 앱 버전당 한 번만 요청한다.
//  실제 표시 여부·빈도는 iOS가 다시 제한한다 (연 3회 이내).
//

import Foundation

enum ReviewRequestManager {
    private static let daysKey = "review_ai_view_days"            // AI 분석을 본 날짜(yyyy-MM-dd) 목록
    private static let requestedVersionKey = "review_requested_version"
    static let requiredDays = 3

    /// AI 분석을 본 날을 기록하고, 지금 리뷰를 요청할 때면 true (true를 돌려주면 이 버전에서는 다시 요청하지 않음)
    static func recordAIViewAndShouldRequest(now: Date = Date(), defaults: UserDefaults = .standard) -> Bool {
        let fmt = DateFormatter()
        fmt.calendar = Calendar(identifier: .gregorian)
        fmt.dateFormat = "yyyy-MM-dd"
        var days = Set(defaults.stringArray(forKey: daysKey) ?? [])
        days.insert(fmt.string(from: now))
        defaults.set(Array(days.sorted().suffix(30)), forKey: daysKey)

        let version = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "unknown"
        guard days.count >= requiredDays, defaults.string(forKey: requestedVersionKey) != version else {
            return false
        }
        defaults.set(version, forKey: requestedVersionKey)
        return true
    }
}
