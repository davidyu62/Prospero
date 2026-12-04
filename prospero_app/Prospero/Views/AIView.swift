//
//  AIView.swift
//  Prospero
//
//  AI 데이터 분석 화면 (Crypto + Macro 데이터 기반 투자 점수 분석)

import SwiftUI
import StoreKit

/// AI 탭도 탭 전환 시 뷰가 재생성되므로, 마지막 조회 결과를 세션 캐시에 보관해
/// 재진입 시 스피너 없이 즉시 복원한다(Macro 탭과 동일한 패턴).
enum AIDashboardCache {
    static var analysisByDate: [String: AIAnalysisResponse] = [:]
    static var scoreByDate: [String: Double] = [:]
    static var availableDates: [String] = []
    static var selectedDate: String = ""
}

struct AIView: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    @State private var analysis: AIAnalysisResponse? = AIDashboardCache.analysisByDate[AIDashboardCache.selectedDate]
    @State private var isLoading = AIDashboardCache.analysisByDate[AIDashboardCache.selectedDate] == nil  // 캐시 있으면 스피너 없이 시작
    @State private var errorMessage: String?

    // AI 탭 최근 7일 조회 (세션 캐시에서 복원)
    @State private var selectedDate: String = AIDashboardCache.selectedDate          // 선택된 날짜 (yyyyMMdd)
    @State private var availableDates: [String] = AIDashboardCache.availableDates    // 최근 7일 (오래된→최신)
    @State private var analysisCache: [String: AIAnalysisResponse] = AIDashboardCache.analysisByDate  // 날짜별 세션 캐시
    @State private var scoreByDate: [String: Double] = AIDashboardCache.scoreByDate  // 7일 점수 미니바용
    @State private var reviewChecked = false                                          // 이 화면에서 리뷰 요청 판단을 했는지
    @Environment(\.requestReview) private var requestReview

    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }

    private var kor: Bool { selectedLanguage == "KOR" }

    /// 헤더 우측: 선택한 날짜의 분석임을 표시
    private var headerLine: String {
        guard let d = AIDateFormat.date(from: selectedDate) else { return "" }
        let f = DateFormatter()
        f.timeZone = TimeZone(identifier: "UTC")
        f.locale = Locale(identifier: kor ? "ko_KR" : "en_US")
        f.dateFormat = kor ? "M월 d일 분석" : "'Analysis for' MMM d"
        return f.string(from: d)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                ScreenHeader(theme: theme, trailing: headerLine)

                // 최근 7일 점수 막대 — 날짜 선택을 겸한다
                if !availableDates.isEmpty {
                    AIScoreTrendCard(
                        dates: availableDates,
                        scoreByDate: scoreByDate,
                        selectedDate: selectedDate,
                        onSelect: { date in
                            guard date != selectedDate else { return }
                            Task { await loadData(for: date) }
                        }
                    )
                    .padding(.top, 14)
                }

                // Content
                if isLoading {
                    VStack(spacing: 14) {
                        ProgressView()
                            .tint(theme.accent)
                        Text(localization.ai("Analyzing data..."))
                            .font(PFont.label)
                            .foregroundColor(theme.secondaryText)
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 80)
                } else if let error = errorMessage {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(error)
                            .font(PFont.sectionTitle)
                            .foregroundColor(theme.primaryText)
                        Text(kor ? "위에서 다른 날짜를 골라 보세요. 분석은 매일 오후 1시 5분(KST)에 준비돼요."
                                 : "Pick another day above. Each day's analysis is ready at 04:05 UTC.")
                            .font(PFont.body)
                            .foregroundColor(theme.secondaryText)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    .padding(.horizontal, 22)
                    .padding(.vertical, 48)
                } else if let analysis = analysis {
                    // 메인 점수 기압계 + 종합 해석
                    AIMainScoreCard(analysis: analysis)
                        .padding(.top, 20)

                    // 점수 구성 (v6 데이터일 때만)
                    if analysis.hasCycleBreakdown {
                        SectionTitle(theme: theme, title: kor ? "점수 구성" : "What makes the score")
                            .padding(.top, 36)
                            .padding(.bottom, 10)
                        AIScoreBreakdownCard(analysis: analysis)
                    }

                    // 분석 상세
                    SectionTitle(theme: theme, title: kor ? "판단 근거" : "Why this signal")
                        .padding(.top, 36)
                        .padding(.bottom, 10)
                    AICrossIndicatorAnalysisCard(analysis: analysis)

                    // 투자 유의사항 (면책 고지)
                    InvestmentDisclaimerNote()
                        .padding(.top, 28)
                }
            }
            .padding(.bottom, 28) // 마지막 표면과 탭바 사이 여백
        }
        .scrollIndicators(.hidden)
        // 인앱 리뷰: 브리핑을 본 뒤 3초 후, 서로 다른 3일 이상 본 사용자에게 버전당 한 번
        .task(id: analysis != nil) {
            guard analysis != nil, !reviewChecked else { return }
            reviewChecked = true
            try? await Task.sleep(for: .seconds(3))
            guard !Task.isCancelled, analysis != nil else { return }
            if ReviewRequestManager.recordAIViewAndShouldRequest() {
                requestReview()
            }
        }
        .background(theme.appBackground.ignoresSafeArea())
        .task {
            // 날짜 목록(캐시 없을 때만 계산)
            if availableDates.isEmpty {
                availableDates = Self.recentDates(count: 7)
                AIDashboardCache.availableDates = availableDates
            }
            // 선택 날짜 분석이 아직 없으면 로드(최초 진입 또는 캐시 미스). 캐시 복원 시엔 스킵→즉시 표시.
            if analysis == nil {
                let target = selectedDate.isEmpty ? (availableDates.last ?? "") : selectedDate
                await loadData(for: target)
            }
            // 7일 점수 미니바 — 항상 호출(내부에서 캐시에 없는 날짜만 조회, 완비 시 no-op).
            // 클릭 없이 진입 즉시 7일 전체 점수가 채워지도록.
            await preloadTrendScores()
        }
    }

    /// 선택 날짜의 AI 분석 로드(세션 캐시 우선). 광고는 탭 진입 시에만 노출되므로 날짜 전환엔 광고 없음.
    private func loadData(for date: String) async {
        selectedDate = date
        AIDashboardCache.selectedDate = date

        // 세션 캐시 히트 → 네트워크 없이 즉시 표시
        if let cached = analysisCache[date] {
            analysis = cached
            errorMessage = nil
            isLoading = false
            return
        }

        isLoading = true
        errorMessage = nil
        analysis = nil

        do {
            let result = try await AIAnalysisAPIService.shared.fetchAnalysisOnly(for: date)
            analysisCache[date] = result
            scoreByDate[date] = result.totalScore
            AIDashboardCache.analysisByDate[date] = result   // 재진입 복원용
            AIDashboardCache.scoreByDate[date] = result.totalScore
            // 응답 도착 시점에도 여전히 이 날짜가 선택돼 있을 때만 반영(빠른 연속 전환 대비)
            if selectedDate == date {
                analysis = result
                isLoading = false
            }
        } catch {
            if selectedDate == date {
                errorMessage = localization.ai("No analysis available")
                isLoading = false
            }
        }
    }

    /// 7일 점수 미니바를 위해 나머지 날짜 점수를 병렬 선로드(실패 날짜는 미니바에서 빈 막대).
    /// 응답이 도착할 때마다 @State를 갱신하면 막대가 하나씩 툭툭 나타나(버퍼 걸린 느낌) 므로,
    /// 루프에서는 로컬에만 모으고 그룹 완료 후 한 번에 반영해 막대가 동시에 채워지도록 한다.
    private func preloadTrendScores() async {
        var loaded: [String: AIAnalysisResponse] = [:]
        await withTaskGroup(of: (String, AIAnalysisResponse?).self) { group in
            for date in availableDates where analysisCache[date] == nil {
                group.addTask {
                    let result = try? await AIAnalysisAPIService.shared.fetchAnalysisOnly(for: date)
                    return (date, result)
                }
            }
            // 루프에서는 수집만 — @State 갱신 없음(리렌더 미발생)
            for await (date, result) in group {
                if let result = result { loaded[date] = result }
            }
        }
        guard !loaded.isEmpty else { return }

        // 정적 세션 캐시는 리렌더와 무관 → 개별 반영 무방(재진입 복원용)
        for (date, result) in loaded {
            AIDashboardCache.analysisByDate[date] = result
            AIDashboardCache.scoreByDate[date] = result.totalScore
        }
        // @State는 그룹 완료 후 한 번에 → 단일 리렌더로 막대 동시 표시
        analysisCache.merge(loaded) { _, new in new }
        var scores = scoreByDate
        for (date, result) in loaded { scores[date] = result.totalScore }
        scoreByDate = scores
    }

    /// AI 데이터를 미리 세션 캐시에 적재한다(광고 노출 중 호출).
    /// AIView 진입 시 캐시에서 즉시 복원되어 추가 로딩 없이 바로 표시된다.
    @MainActor
    static func prefetchIntoCache() {
        Task { @MainActor in
            let dates = recentDates(count: 7)
            if AIDashboardCache.availableDates.isEmpty {
                AIDashboardCache.availableDates = dates
            }
            guard let latest = dates.last else { return }
            if AIDashboardCache.selectedDate.isEmpty {
                AIDashboardCache.selectedDate = latest   // 기본 선택 = 최신 가용일
            }
            // 7일 전체를 병렬로 미리 조회(이미 캐시에 있는 날짜는 스킵)
            await withTaskGroup(of: (String, AIAnalysisResponse?).self) { group in
                for d in dates where AIDashboardCache.analysisByDate[d] == nil {
                    group.addTask {
                        (d, try? await AIAnalysisAPIService.shared.fetchAnalysisOnly(for: d))
                    }
                }
                for await (d, result) in group {
                    if let result = result {
                        AIDashboardCache.analysisByDate[d] = result
                        AIDashboardCache.scoreByDate[d] = result.totalScore
                    }
                }
            }
        }
    }

    /// 최근 N일(오래된→최신). 수집기 UTC 04:00 실행 + 분석 UTC 04:05 완료를 반영해 최신 가용일 계산.
    static func recentDates(count: Int) -> [String] {
        let utc = TimeZone(identifier: "UTC")!
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = utc
        let formatter = DateFormatter()
        formatter.dateFormat = "yyyyMMdd"
        formatter.timeZone = utc

        let now = Date()
        let hour = cal.component(.hour, from: now)
        let minute = cal.component(.minute, from: now)
        // AI 분석 완료(UTC 04:05) 전이면 전날이 최신 가용일
        let latest: Date
        if hour < 4 || (hour == 4 && minute < 5) {
            latest = cal.date(byAdding: .day, value: -1, to: now) ?? now
        } else {
            latest = now
        }

        return (0..<count)
            .compactMap { cal.date(byAdding: .day, value: -$0, to: latest) }
            .map { formatter.string(from: $0) }
            .reversed()
    }
}

// MARK: - 날짜 표시 유틸
enum AIDateFormat {
    /// yyyyMMdd → Date (UTC 기준)
    static func date(from yyyymmdd: String) -> Date? {
        let f = DateFormatter()
        f.dateFormat = "yyyyMMdd"
        f.timeZone = TimeZone(identifier: "UTC")
        return f.date(from: yyyymmdd)
    }

    /// 월/일 (예: "6/30")
    static func monthDay(_ yyyymmdd: String) -> String {
        guard let d = date(from: yyyymmdd) else { return yyyymmdd }
        let f = DateFormatter()
        f.dateFormat = "M/d"
        f.timeZone = TimeZone(identifier: "UTC")
        return f.string(from: d)
    }

    /// 요일 약어 (언어별)
    static func weekday(_ yyyymmdd: String, language: String) -> String {
        guard let d = date(from: yyyymmdd) else { return "" }
        let f = DateFormatter()
        f.timeZone = TimeZone(identifier: "UTC")
        f.locale = Locale(identifier: language == "KOR" ? "ko_KR" : "en_US")
        f.dateFormat = language == "KOR" ? "EEE" : "EEE"
        return f.string(from: d)
    }
}

// MARK: - 7일 점수 추이 (날짜 선택 겸용)
struct AIScoreTrendCard: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    let dates: [String]            // 오래된→최신
    let scoreByDate: [String: Double]
    let selectedDate: String
    let onSelect: (String) -> Void

    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }

    private let barHeight: CGFloat = 64

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(localization.ai("7-Day Score Trend"))
                .font(PFont.label)
                .foregroundColor(theme.secondaryText)

            HStack(alignment: .bottom, spacing: 6) {
                ForEach(dates, id: \.self) { date in
                    let score = scoreByDate[date]
                    let isSelected = date == selectedDate
                    let isLatest = date == dates.last

                    Button {
                        onSelect(date)
                    } label: {
                        VStack(spacing: 6) {
                            Text(score.map { String(format: "%.0f", $0) } ?? "–")
                                .font(PFont.reading(13, weight: isSelected ? .semibold : .regular))
                                .foregroundColor(isSelected ? theme.primaryText : theme.tertiaryText)

                            // 막대 (높이 ∝ 점수/100)
                            ZStack(alignment: .bottom) {
                                RoundedRectangle(cornerRadius: 3, style: .continuous)
                                    .fill(theme.cardIconBackground)
                                if let score {
                                    RoundedRectangle(cornerRadius: 3, style: .continuous)
                                        .fill(theme.signalColor(forScore: score).opacity(isSelected ? 1 : 0.45))
                                        .frame(height: max(4, barHeight * CGFloat(score / 100)))
                                }
                            }
                            .frame(width: 18, height: barHeight)

                            VStack(spacing: 1) {
                                Text(isLatest ? localization.ai("Today") : AIDateFormat.weekday(date, language: selectedLanguage))
                                    .font(.system(size: 11, weight: isSelected ? .semibold : .regular))
                                    .foregroundColor(isSelected ? theme.primaryText : theme.secondaryText)
                                Text(AIDateFormat.monthDay(date))
                                    .font(.system(size: 10).monospacedDigit())
                                    .foregroundColor(theme.tertiaryText)
                            }

                            // 선택 표시 — 황동 밑줄
                            Capsule()
                                .fill(isSelected ? theme.accent : Color.clear)
                                .frame(width: 20, height: 3)
                        }
                        .frame(maxWidth: .infinity)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(Text("\(AIDateFormat.monthDay(date)), \(score.map { String(format: "%.0f", $0) } ?? "-")"))
                    .accessibilityAddTraits(isSelected ? .isSelected : [])
                }
            }
        }
        .padding(.horizontal, 16)
        .padding(.top, 16)
        .padding(.bottom, 10)
        .surface(theme)
        .padding(.horizontal, 16)
    }
}

// MARK: - 메인 점수 카드 (기압계)
struct AIMainScoreCard: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    let analysis: AIAnalysisResponse

    private var kor: Bool { selectedLanguage == "KOR" }

    private var legend: [(name: String, range: String, color: Color)] {
        [(kor ? "강력매도" : "Strong sell", "0–21", theme.bear),
         (kor ? "부분매도" : "Part sell", "22–37", theme.caution),
         (kor ? "보유" : "Hold", "38–57", theme.calm),
         (kor ? "매수" : "Buy", "58–74", theme.bull.opacity(0.75)),
         (kor ? "강력매수" : "Strong buy", "75–100", theme.bull)]
    }

    var body: some View {
        let tone = theme.signalColor(forKey: analysis.signalColor)

        VStack(spacing: 0) {
            HStack {
                Text(kor ? "AI 투자 점수" : "AI score")
                    .font(PFont.sectionTitle)
                    .foregroundColor(theme.primaryText)
                Spacer()
            }

            BarometerDial(theme: theme, value: analysis.totalScore, zones: theme.signalZones)
                .padding(.horizontal, 12)
                .padding(.top, 18)

            HStack(alignment: .firstTextBaseline, spacing: 2) {
                Text(String(format: "%.0f", analysis.totalScore))
                    .font(PFont.reading(56))
                    .foregroundColor(theme.primaryText)
                Text("/100")
                    .font(PFont.reading(17))
                    .foregroundColor(theme.tertiaryText)
            }
            .padding(.top, 2)
            .accessibilityElement(children: .combine)

            Text(analysis.signalType)
                .font(.system(size: 17, weight: .semibold))
                .foregroundColor(tone)

            // 신호 범례 — 다이얼 구간과 같은 순서
            HStack(alignment: .top, spacing: 4) {
                ForEach(legend, id: \.name) { item in
                    VStack(spacing: 4) {
                        Capsule().fill(item.color).frame(height: 3)
                        Text(item.name)
                            .font(.system(size: 10.5, weight: .medium))
                            .foregroundColor(theme.secondaryText)
                            .lineLimit(1)
                            .minimumScaleFactor(0.8)
                        Text(item.range)
                            .font(.system(size: 10).monospacedDigit())
                            .foregroundColor(theme.tertiaryText)
                    }
                    .frame(maxWidth: .infinity)
                }
            }
            .padding(.top, 20)

            Rectangle()
                .fill(theme.hairline)
                .frame(height: 0.5)
                .padding(.vertical, 18)

            // 결론 한 줄 (v5.1). 구버전 데이터는 headline이 없어 기존 종합 해석 문단으로 폴백
            if let headline = analysis.headline(kor: kor) {
                Text(headline)
                    .font(.system(size: 19, weight: .semibold))
                    .foregroundColor(theme.primaryText)
                    .lineSpacing(3)
                    .multilineTextAlignment(.center)
                    .frame(maxWidth: .infinity)
                    .fixedSize(horizontal: false, vertical: true)
            } else {
                Text(kor ? analysis.crossIndicatorAnalysis : analysis.crossIndicatorAnalysisEn)
                    .font(PFont.body)
                    .foregroundColor(theme.primaryText)
                    .lineSpacing(5)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(20)
        .surface(theme, radius: 24)
        .padding(.horizontal, 16)
    }
}

// MARK: - 점수 구성 카드 (v6: 사이클 위치 중심)
struct AIScoreBreakdownCard: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    let analysis: AIAnalysisResponse

    private var kor: Bool { selectedLanguage == "KOR" }

    private struct Row: Identifiable {
        let id: String
        let name: String
        let weight: String
        let score: Double
        let detail: String
    }

    private var rows: [Row] {
        let m = analysis.cycleMetrics
        var valuation = ""
        if let v = m?.mvrv, let p = m?.mvrvPercentile {
            valuation = kor ? String(format: "MVRV %.2f · 최근 4년 중 하위 %.0f%%", v, p)
                            : String(format: "MVRV %.2f · bottom %.0f%% of the last 4 years", v, p)
        }
        var sentiment = ""
        if let f = m?.fearGreed90d {
            sentiment = kor ? String(format: "공포탐욕 90일 평균 %.0f", f)
                            : String(format: "Fear & Greed 90-day average %.0f", f)
        }
        var price = ""
        if let x = m?.mayerMultiple, let p = m?.mayerPercentile {
            price = kor ? String(format: "200일선의 %.2f배 · 최근 4년 중 하위 %.0f%%", x, p)
                        : String(format: "%.2f× the 200-day average · bottom %.0f%% of 4 years", x, p)
        }
        return [
            Row(id: "mvrv", name: kor ? "가치 (MVRV)" : "Valuation (MVRV)", weight: "60%",
                score: analysis.mvrvPositionScore ?? 0, detail: valuation),
            Row(id: "sentiment", name: kor ? "심리" : "Sentiment", weight: "25%",
                score: analysis.sentimentScore ?? 0, detail: sentiment),
            Row(id: "price", name: kor ? "가격 위치" : "Price position", weight: "15%",
                score: analysis.pricePositionScore ?? 0, detail: price),
        ]
    }

    /// 요소 점수 색: 60 이상 매수 쪽, 40 이하 매도 쪽, 그 사이 중립
    private func tone(_ score: Double) -> Color {
        score >= 60 ? theme.bull : (score <= 40 ? theme.bear : theme.calm)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            ForEach(rows) { row in
                VStack(alignment: .leading, spacing: 7) {
                    HStack(alignment: .firstTextBaseline) {
                        Text(row.name)
                            .font(.system(size: 15, weight: .semibold))
                            .foregroundColor(theme.primaryText)
                        Text(row.weight)
                            .font(.system(size: 12, weight: .medium).monospacedDigit())
                            .foregroundColor(theme.tertiaryText)
                        Spacer()
                        Text(String(format: "%.0f", row.score))
                            .font(.system(size: 15, weight: .semibold).monospacedDigit())
                            .foregroundColor(tone(row.score))
                    }
                    GeometryReader { geo in
                        ZStack(alignment: .leading) {
                            Capsule().fill(theme.hairline)
                            Capsule().fill(tone(row.score))
                                .frame(width: geo.size.width * CGFloat(min(max(row.score, 0), 100) / 100))
                        }
                    }
                    .frame(height: 5)
                    if !row.detail.isEmpty {
                        Text(row.detail)
                            .font(.system(size: 12.5))
                            .foregroundColor(theme.secondaryText)
                    }
                }
                .accessibilityElement(children: .combine)
            }

            Rectangle()
                .fill(theme.hairline)
                .frame(height: 0.5)

            if let macro = analysis.macroDirectionScore {
                HStack(alignment: .firstTextBaseline) {
                    Text(kor ? "매크로 흐름 보정" : "Macro trend adjustment")
                        .font(.system(size: 14, weight: .medium))
                        .foregroundColor(theme.primaryText)
                    Spacer()
                    Text(String(format: "%+.1f", macro))
                        .font(.system(size: 14, weight: .semibold).monospacedDigit())
                        .foregroundColor(macro > 0 ? theme.bull : (macro < 0 ? theme.bear : theme.secondaryText))
                }
            }

            Text(kor ? "점수가 높을수록 중장기로 싸고 공포가 큰 구간이에요. 롱숏비율·펀딩비 같은 단기 지표는 점수에 넣지 않고 판단 근거에서 설명해요."
                     : "A higher score means BTC is cheap and fearful on a multi-month view. Short-term signals such as long/short ratio and funding are explained below, not scored.")
                .font(.system(size: 12.5))
                .foregroundColor(theme.tertiaryText)
                .lineSpacing(3)
                .fixedSize(horizontal: false, vertical: true)
        }
        .padding(20)
        .surface(theme, radius: 24)
        .padding(.horizontal, 16)
    }
}

// MARK: - 지표 그룹
struct IndicatorGroup: View {
    let title: String
    let indicators: [(String, Double, Double)]
    let theme: ThemeManager

    var body: some View {
        VStack(spacing: 12) {
            HStack {
                Text(title)
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundColor(theme.secondaryText)

                Spacer()
            }

            VStack(spacing: 10) {
                ForEach(indicators, id: \.0) { label, score, maxScore in
                    HStack(spacing: 12) {
                        Text(label)
                            .font(.system(size: 12, weight: .medium))
                            .foregroundColor(theme.secondaryText)
                            .frame(width: 70, alignment: .leading)

                        GeometryReader { geometry in
                            ZStack(alignment: .leading) {
                                RoundedRectangle(cornerRadius: 3)
                                    .fill(theme.cardIconBackground)

                                RoundedRectangle(cornerRadius: 3)
                                    .fill(theme.primaryGradient)
                                    .frame(width: geometry.size.width * (score / maxScore))
                            }
                        }
                        .frame(height: 6)

                        Text(String(format: "%.1f", score))
                            .font(.system(size: 11, weight: .semibold))
                            .foregroundColor(theme.primaryText)
                            .frame(width: 40, alignment: .trailing)
                    }
                }
            }
        }
    }
}

// MARK: - 점수 Pill
struct ScorePill: View {
    let label: String
    let score: Double
    let maxScore: Double
    let color: Color

    var body: some View {
        VStack(spacing: 6) {
            Text(label)
                .font(.system(size: 11, weight: .medium))
                .foregroundColor(.gray)

            HStack(spacing: 4) {
                Text(String(format: "%.0f", score))
                    .font(.system(size: 16, weight: .bold))
                    .foregroundColor(color)

                Text("/\(Int(maxScore))")
                    .font(.system(size: 12, weight: .medium))
                    .foregroundColor(.gray)
            }
        }
        .frame(maxWidth: .infinity)
        .padding(10)
        .background(
            RoundedRectangle(cornerRadius: 8)
                .fill(color.opacity(0.1))
        )
    }
}

// MARK: - 판단 근거 카드
struct AICrossIndicatorAnalysisCard: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    let analysis: AIAnalysisResponse

    private var kor: Bool { selectedLanguage == "KOR" }

    @State private var showDetail = false

    /// 새 리포트(v5.1) 여부 — headline이 있으면 근거를 먼저, 상세 분석은 접어서 보여준다
    private var isV51: Bool { analysis.headline(kor: kor) != nil }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if !isV51 {
                // 구버전 데이터: 기존 순서 유지 (종합 해석은 위 카드에 이미 표시)
                section(kor ? "신호 근거" : "Signal rationale") {
                    paragraph(kor ? analysis.signalRationale : analysis.signalRationaleEn)
                }
                rule
            }
            section(kor ? "매수 쪽 근거" : "Reasons to buy") {
                factors(kor ? analysis.bullishFactors : analysis.bullishFactorsEn,
                        icon: "arrow.up.right", color: theme.bull,
                        empty: kor ? "오늘은 매수 쪽 근거가 없어요." : "No reasons to buy today.")
            }
            rule
            section(kor ? "조심할 점" : "Reasons for caution") {
                factors(kor ? analysis.bearishFactors : analysis.bearishFactorsEn,
                        icon: "exclamationmark.triangle", color: theme.bear,
                        empty: kor ? "오늘은 조심할 점이 없어요." : "Nothing to watch out for today.")
            }
            if let watch = analysis.watchPoint(kor: kor) {
                rule
                section(kor ? "지켜볼 것" : "What to watch") {
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Image(systemName: "eye")
                            .font(.system(size: 11, weight: .bold))
                            .foregroundColor(theme.accent)
                        paragraph(watch)
                    }
                }
            }
            rule
            section(kor ? "신뢰도" : "Confidence", badge: confidenceBadge) {
                paragraph(kor ? analysis.confidenceReason : analysis.confidenceReasonEn)
            }
            if isV51 {
                rule
                detailSection
            }
        }
        .surface(theme)
        .padding(.horizontal, 16)
    }

    /// 상세 분석 (접기) — 점수 이유와 지표 간 관계
    private var detailSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            Button {
                withAnimation(.easeInOut(duration: 0.2)) { showDetail.toggle() }
            } label: {
                HStack {
                    Text(kor ? "상세 분석" : "Detailed analysis")
                        .font(PFont.label)
                        .foregroundColor(theme.secondaryText)
                    Spacer()
                    Image(systemName: "chevron.down")
                        .font(.system(size: 12, weight: .semibold))
                        .foregroundColor(theme.tertiaryText)
                        .rotationEffect(.degrees(showDetail ? 180 : 0))
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityHint(kor ? "눌러서 펼치거나 접기" : "Tap to expand or collapse")

            if showDetail {
                paragraph(kor ? analysis.signalRationale : analysis.signalRationaleEn)
                paragraph(kor ? analysis.crossIndicatorAnalysis : analysis.crossIndicatorAnalysisEn)
                    .foregroundColor(theme.secondaryText)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 18)
        .padding(.vertical, 16)
    }

    private var rule: some View {
        Rectangle().fill(theme.hairline).frame(height: 0.5).padding(.leading, 18)
    }

    private func section<C: View>(_ title: String, badge: AnyView? = nil, @ViewBuilder content: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) {
                Text(title)
                    .font(PFont.label)
                    .foregroundColor(theme.secondaryText)
                if let badge { badge }
            }
            content()
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 18)
        .padding(.vertical, 16)
    }

    private func paragraph(_ text: String) -> some View {
        Text(text)
            .font(PFont.body)
            .foregroundColor(theme.primaryText)
            .lineSpacing(4)
            .fixedSize(horizontal: false, vertical: true)
    }

    private func factors(_ list: [String], icon: String, color: Color, empty: String) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            if list.isEmpty {
                Text(empty)
                    .font(PFont.body)
                    .foregroundColor(theme.tertiaryText)
            } else {
                ForEach(list, id: \.self) { factor in
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Image(systemName: icon)
                            .font(.system(size: 11, weight: .bold))
                            .foregroundColor(color)
                        Text(factor)
                            .font(PFont.body)
                            .foregroundColor(theme.primaryText)
                            .lineSpacing(3)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        }
    }

    /// 신뢰도 라벨(High/Medium/Low)을 색 점과 함께 표시
    private var confidenceBadge: AnyView {
        let label = analysis.confidenceLabel
        let color: Color
        let text: String
        switch label {
        case "High": color = theme.bull; text = kor ? "높음" : "High"
        case "Medium": color = theme.calm; text = kor ? "보통" : "Medium"
        case "Low": color = theme.bear; text = kor ? "낮음" : "Low"
        default: color = theme.tertiaryText; text = label
        }
        return AnyView(
            HStack(spacing: 4) {
                Circle().fill(color).frame(width: 6, height: 6)
                Text(text)
                    .font(PFont.micro)
                    .foregroundColor(theme.primaryText)
            }
            .padding(.horizontal, 8)
            .padding(.vertical, 3)
            .background(Capsule().fill(theme.cardIconBackground))
        )
    }
}

#Preview {
    AIView()
        .environmentObject(ThemeManager.shared)
}

// MARK: - v5.1 리포트 필드 헬퍼
extension AIAnalysisResponse {
    /// 결론 한 줄. 비어 있으면 nil (구버전 데이터)
    func headline(kor: Bool) -> String? {
        let v = (kor ? headline : headlineEn)?.trimmingCharacters(in: .whitespacesAndNewlines)
        return (v?.isEmpty ?? true) ? nil : v
    }

    /// 지켜볼 것. 비어 있으면 nil
    func watchPoint(kor: Bool) -> String? {
        let v = (kor ? watchPoint : watchPointEn)?.trimmingCharacters(in: .whitespacesAndNewlines)
        return (v?.isEmpty ?? true) ? nil : v
    }
}
