//
//  NewsView.swift
//  Prospero
//
//  뉴스 탭 — 일일 크립토/매크로 뉴스 피드.
//  상단 Crypto/Macro 세그먼트 + 최근 7일 날짜 셀렉터(AIView 패턴 재사용) + 뉴스 카드 리스트.
//  카드 탭 시 SFSafariViewController로 원문 링크를 연다.
//  광고 게이팅은 없음(AI 탭만 리워드 광고 유지).
//

import SwiftUI
import SafariServices

/// 뉴스 탭도 탭 전환 시 뷰가 재생성되므로, 조회 결과를 세션 캐시에 보관해
/// 재진입 시 스피너 없이 즉시 복원한다(AIDashboardCache와 동일한 패턴).
/// 키: "\(category)|\(date)"
enum NewsCache {
    static var itemsByKey: [String: [NewsItem]] = [:]
    static var availableDates: [String] = []
    static var selectedCategory: NewsCategory = .crypto
    static var selectedDate: String = ""

    static func key(_ category: NewsCategory, _ date: String) -> String {
        "\(category.rawValue)|\(date)"
    }
}

struct NewsView: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    @State private var category: NewsCategory = NewsCache.selectedCategory
    @State private var selectedDate: String = NewsCache.selectedDate
    @State private var availableDates: [String] = NewsCache.availableDates

    @State private var items: [NewsItem] = []
    @State private var isLoading = false
    @State private var errorMessage: String?

    // 날짜별·카테고리별 세션 캐시(재진입/전환 시 즉시 복원)
    @State private var cache: [String: [NewsItem]] = NewsCache.itemsByKey

    // 원문 링크 표시용
    @State private var safariURL: URL?

    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }
    private var isKOR: Bool { selectedLanguage == "KOR" }

    var body: some View {
        ZStack {
            theme.appBackground
                .ignoresSafeArea()

            VStack(spacing: 0) {
                // Header
                HStack(spacing: 12) {
                    Text("Prospero")
                        .font(.custom("Snell Roundhand", size: 28))
                        .foregroundColor(theme.primaryText)
                    Spacer()
                }
                .padding(.horizontal, 20)
                .padding(.vertical, 16)

                // 헤더 아래 구분선
                Rectangle()
                    .fill(Color.white.opacity(0.08))
                    .frame(height: 0.5)

                // Crypto / Macro 세그먼트
                NewsCategorySegment(category: $category) { newCategory in
                    NewsCache.selectedCategory = newCategory
                    Task { await loadNews(category: newCategory, date: selectedDate) }
                }
                .padding(.horizontal, 20)
                .padding(.top, 14)

                // 최근 7일 날짜 셀렉터 (AIView 컴포넌트 재사용)
                if !availableDates.isEmpty {
                    AIDateSelectorView(
                        dates: availableDates,
                        selectedDate: selectedDate,
                        onSelect: { date in
                            guard date != selectedDate else { return }
                            Task { await loadNews(category: category, date: date) }
                        }
                    )
                    .padding(.top, 10)
                }

                // Content
                ScrollView {
                    if isLoading {
                        loadingState
                    } else if let error = errorMessage {
                        errorState(error)
                    } else if items.isEmpty {
                        emptyState
                    } else {
                        LazyVStack(spacing: 12) {
                            ForEach(items) { item in
                                NewsCardView(item: item, isKOR: isKOR)
                                    .onTapGesture {
                                        if let url = URL(string: item.url) {
                                            safariURL = url
                                        }
                                    }
                            }
                        }
                        .padding(.horizontal, 16)
                        .padding(.top, 16)
                        .padding(.bottom, 24)
                    }
                }
            }
        }
        .task {
            // 최초 진입: 날짜 목록·기본 선택 계산(캐시 없을 때만)
            if availableDates.isEmpty {
                availableDates = AIView.recentDates(count: 7)
                NewsCache.availableDates = availableDates
            }
            if selectedDate.isEmpty {
                selectedDate = availableDates.last ?? ""
                NewsCache.selectedDate = selectedDate
            }
            // 캐시 복원 우선, 없으면 로드
            let k = NewsCache.key(category, selectedDate)
            if let cached = cache[k] {
                items = cached
            } else {
                await loadNews(category: category, date: selectedDate)
            }
        }
        .sheet(item: $safariURL) { url in
            SafariView(url: url)
                .ignoresSafeArea()
        }
    }

    // MARK: - 상태 뷰

    private var loadingState: some View {
        VStack(spacing: 16) {
            ProgressView()
                .tint(theme.primaryText)
            Text(isKOR ? "뉴스를 불러오는 중입니다..." : "Loading news...")
                .font(.system(size: 14, weight: .medium))
                .foregroundColor(theme.secondaryText)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 60)
    }

    private func errorState(_ error: String) -> some View {
        VStack(spacing: 12) {
            Image(systemName: "exclamationmark.circle")
                .font(.system(size: 40, weight: .medium))
                .foregroundColor(.red)
            Text(isKOR ? "뉴스를 불러오지 못했습니다" : "Failed to Load News")
                .font(.system(size: 16, weight: .semibold))
                .foregroundColor(theme.primaryText)
            Text(error)
                .font(.system(size: 13, weight: .regular))
                .foregroundColor(theme.secondaryText)
                .multilineTextAlignment(.center)
                .padding(.horizontal, 20)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 60)
    }

    private var emptyState: some View {
        VStack(spacing: 12) {
            Image(systemName: "newspaper")
                .font(.system(size: 40, weight: .medium))
                .foregroundColor(theme.secondaryText)
            Text(isKOR ? "이 날짜의 뉴스가 없습니다" : "No news for this date")
                .font(.system(size: 15, weight: .medium))
                .foregroundColor(theme.secondaryText)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 60)
    }

    // MARK: - 데이터 로드

    /// 카테고리/날짜의 뉴스를 로드한다(세션 캐시 우선).
    private func loadNews(category newCategory: NewsCategory, date: String) async {
        // 선택 상태 갱신
        category = newCategory
        selectedDate = date
        NewsCache.selectedCategory = newCategory
        NewsCache.selectedDate = date

        let k = NewsCache.key(newCategory, date)

        // 세션 캐시 히트 → 네트워크 없이 즉시 표시
        if let cached = cache[k] {
            items = cached
            errorMessage = nil
            isLoading = false
            return
        }

        isLoading = true
        errorMessage = nil
        items = []

        do {
            let result = try await NewsAPIService.shared.fetchNews(category: newCategory, date: date)
            cache[k] = result
            NewsCache.itemsByKey[k] = result   // 재진입 복원용
            // 응답 도착 시점에도 여전히 같은 카테고리·날짜가 선택돼 있을 때만 반영
            if category == newCategory && selectedDate == date {
                items = result
                isLoading = false
            }
        } catch {
            if category == newCategory && selectedDate == date {
                errorMessage = isKOR ? "뉴스를 불러올 수 없습니다" : "Unable to load news"
                isLoading = false
            }
        }
    }
}

// MARK: - Crypto / Macro 세그먼트
struct NewsCategorySegment: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    @Binding var category: NewsCategory
    let onSelect: (NewsCategory) -> Void

    private func label(_ c: NewsCategory) -> String {
        switch c {
        case .crypto: return selectedLanguage == "KOR" ? "암호화폐" : "Crypto"
        case .macro:  return selectedLanguage == "KOR" ? "거시경제" : "Macro"
        }
    }

    var body: some View {
        HStack(spacing: 8) {
            ForEach(NewsCategory.allCases, id: \.self) { c in
                let isSelected = c == category
                Button {
                    guard c != category else { return }
                    onSelect(c)
                } label: {
                    Text(label(c))
                        .font(.system(size: 14, weight: isSelected ? .semibold : .medium))
                        .foregroundColor(isSelected ? .white : theme.secondaryText)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 9)
                        .background(
                            RoundedRectangle(cornerRadius: 10)
                                .fill(isSelected ? Color(red: 1.0, green: 0.65, blue: 0.0) : theme.cardIconBackground)
                        )
                        .overlay(
                            RoundedRectangle(cornerRadius: 10)
                                .stroke(isSelected ? Color.clear : theme.cardBorderColor, lineWidth: 1)
                        )
                }
                .buttonStyle(.plain)
            }
        }
    }
}

// MARK: - 뉴스 카드
struct NewsCardView: View {
    @EnvironmentObject var theme: ThemeManager
    let item: NewsItem
    let isKOR: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            // 소스 배지 + 상대 발행시간
            HStack(spacing: 8) {
                if let source = item.source, !source.isEmpty {
                    Text(source)
                        .font(.system(size: 11, weight: .semibold))
                        .foregroundColor(Color(red: 1.0, green: 0.65, blue: 0.0))
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3)
                        .background(
                            Capsule()
                                .fill(Color(red: 1.0, green: 0.65, blue: 0.0).opacity(0.15))
                        )
                }

                // KOR 모드에서 영문 기사임을 표시
                if isKOR {
                    Text("영문 기사")
                        .font(.system(size: 10, weight: .medium))
                        .foregroundColor(theme.secondaryText)
                        .padding(.horizontal, 6)
                        .padding(.vertical, 3)
                        .background(
                            Capsule()
                                .fill(theme.cardIconBackground)
                        )
                }

                Spacer(minLength: 0)

                Text(NewsDateFormat.relativeTime(item.publishedAt, isKOR: isKOR))
                    .font(.system(size: 11, weight: .regular))
                    .foregroundColor(theme.tertiaryText)
            }

            // 제목(영어 원문 유지)
            Text(item.title)
                .font(.system(size: 15, weight: .semibold))
                .foregroundColor(theme.primaryText)
                .lineLimit(3)
                .fixedSize(horizontal: false, vertical: true)

            // 요약 2줄
            if let description = item.description, !description.isEmpty {
                Text(description)
                    .font(.system(size: 13, weight: .regular))
                    .foregroundColor(theme.secondaryText)
                    .lineLimit(2)
                    .lineSpacing(2)
                    .fixedSize(horizontal: false, vertical: true)
            }

            // 원문 링크 힌트
            HStack(spacing: 4) {
                Image(systemName: "safari")
                    .font(.system(size: 10))
                Text(isKOR ? "원문 보기" : "Read article")
                    .font(.system(size: 11, weight: .medium))
                Spacer()
            }
            .foregroundColor(theme.tertiaryText)
            .padding(.top, 2)
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            RoundedRectangle(cornerRadius: theme.cardCornerRadius)
                .fill(theme.cardBackground)
        )
        .overlay(
            RoundedRectangle(cornerRadius: theme.cardCornerRadius)
                .stroke(theme.cardBorderColor, lineWidth: 1)
        )
        .shadow(color: theme.cardShadow, radius: 12, x: 0, y: 4)
        .contentShape(Rectangle())
    }
}

// MARK: - 발행시각 상대 표시 유틸
enum NewsDateFormat {
    /// ISO8601 문자열(예: "2026-07-14T12:34:56Z") → 상대 시간("3시간 전" / "3h ago").
    /// 파싱 실패 시 빈 문자열.
    static func relativeTime(_ isoString: String?, isKOR: Bool) -> String {
        guard let isoString = isoString, !isoString.isEmpty,
              let date = parseISO(isoString) else { return "" }

        let formatter = RelativeDateTimeFormatter()
        formatter.locale = Locale(identifier: isKOR ? "ko_KR" : "en_US")
        formatter.unitsStyle = .abbreviated
        return formatter.localizedString(for: date, relativeTo: Date())
    }

    /// 분·초 포함/미포함 ISO8601 모두 대응해 파싱.
    private static func parseISO(_ s: String) -> Date? {
        let withFractional = ISO8601DateFormatter()
        withFractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let d = withFractional.date(from: s) { return d }

        let plain = ISO8601DateFormatter()
        plain.formatOptions = [.withInternetDateTime]
        return plain.date(from: s)
    }
}

// MARK: - SFSafariViewController SwiftUI 래퍼
struct SafariView: UIViewControllerRepresentable {
    let url: URL

    func makeUIViewController(context: Context) -> SFSafariViewController {
        SFSafariViewController(url: url)
    }

    func updateUIViewController(_ controller: SFSafariViewController, context: Context) {}
}

// URL을 .sheet(item:)에 바로 쓸 수 있도록 Identifiable 부여
extension URL: @retroactive Identifiable {
    public var id: String { absoluteString }
}

#Preview {
    NewsView()
        .environmentObject(ThemeManager.shared)
}
