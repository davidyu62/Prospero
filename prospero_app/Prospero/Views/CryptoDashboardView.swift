//
//  CryptoDashboardView.swift
//  Prospero
//
//  Created on $(date)
//

import SwiftUI
import UIKit

struct CryptoDashboardView: View {
    @EnvironmentObject var theme: ThemeManager
    @State private var dashboardData = CryptoDashboardData.empty
    @State private var selectedTab: TabItem = .crypto
    @State private var isLoading = false
    @State private var isDataLoaded = false               // 첫 실데이터 로드 완료 여부(로드 전 스켈레톤 표시)
    @State private var errorMessage: String?
    @State private var selectedMetric: CryptoMetric?      // 모든 지표 카드 → 통합 상세 시트
    @State private var histories: [String: [Double]] = [:] // 지표 key.rawValue → 30일 실데이터(없으면 '데이터 쌓는 중')
    @State private var historyLoaded = false              // 30일 추세 조회 완료 여부(성공·실패 모두). 완료 전엔 빈 자리
    @State private var historyEndDate: Date? = nil          // 30일 히스토리 마지막 날짜(X축 날짜 표기용)
    @State private var historyDates: [String: [Date]] = [:]  // 지표 key.rawValue → 값과 짝지은 실제 날짜(오래된→최신, X축용). 누락일 제외로 지표마다 다를 수 있음
    @State private var updatedTime: String = ""
    @State private var showAdNotReadyAlert = false
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    
    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }

    // Bitcoin·공포탐욕 카드를 통합 상세 시트(MetricDetailSheet)에 태우기 위한 래퍼.
    // 타이틀은 IndicatorInterpreter.key(forTitle:) 매핑과 일치해야 한다.
    private var bitcoinMetric: CryptoMetric {
        let b = dashboardData.bitcoin
        let f = NumberFormatter()
        f.numberStyle = .decimal
        f.maximumFractionDigits = 2
        f.minimumFractionDigits = 2
        let priceStr = f.string(from: NSNumber(value: b.price)) ?? "\(b.price)"
        return CryptoMetric(
            title: "Bitcoin (BTC)",
            subtitle: "Price",
            value: "$\(priceStr)",
            change: nil,
            changeIsPositive: b.change24h >= 0,
            barProgress: nil,
            rawValue: b.price
        )
    }

    private var fearGreedMetric: CryptoMetric {
        let fg = dashboardData.fearGreed
        return CryptoMetric(
            title: "Fear & Greed Index",
            subtitle: "Market Sentiment",
            value: "\(fg.value)",
            change: nil,
            changeIsPositive: nil,
            barProgress: nil,
            rawValue: Double(fg.value)
        )
    }

    // MARK: - 크립토 탭 콘텐츠

    private var cryptoContent: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                ScreenHeader(
                    theme: theme,
                    trailing: updatedTime.isEmpty ? "" : "\(localization.common("Updated")) \(updatedTime)"
                )

                if isDataLoaded {
                    // 히어로: BTC 가격 (카드 없이 배경 위에 직접)
                    BitcoinHero(data: dashboardData.bitcoin, history: histories["btcPrice"], historyPending: !historyLoaded, theme: theme) {
                        selectedMetric = bitcoinMetric
                    }
                    .padding(.top, 18)

                    // 시그니처: 공포탐욕 기압계
                    FearGreedCard(data: dashboardData.fearGreed, history: histories["fearGreed"], historyPending: !historyLoaded, theme: theme) {
                        selectedMetric = fearGreedMetric
                    }
                    .padding(.top, 28)

                    // 선물 시장 지표
                    SectionTitle(theme: theme, title: kor ? "선물 시장" : "Futures market")
                        .padding(.top, 36)
                        .padding(.bottom, 10)
                    ReadingGroup(theme: theme) {
                        metricRow(dashboardData.openInterest)
                        metricRow(dashboardData.longShortRatio)
                        metricRow(dashboardData.fundingRate)
                    }

                    // 온체인 지표
                    SectionTitle(theme: theme, title: kor ? "온체인" : "On-chain")
                        .padding(.top, 32)
                        .padding(.bottom, 10)
                    ReadingGroup(theme: theme) {
                        metricRow(dashboardData.mvrv)
                        metricRow(dashboardData.activeAddresses)
                    }
                    .padding(.bottom, 28) // 마지막 목록과 탭바 사이 여백
                } else if let error = errorMessage {
                    LoadErrorView(theme: theme, message: error) {
                        Task { await loadCryptoData() }
                    }
                    .padding(.top, 40)
                } else {
                    // 로드 전: 샘플 대신 고정 크기 스켈레톤(깜빡임·리사이즈 방지)
                    DashboardLoadingPlaceholder(theme: theme, cardHeights: [150, 330, 300, 210])
                        .padding(.top, 18)
                }
            }
        }
        .scrollIndicators(.hidden)
    }

    private func metricRow(_ metric: CryptoMetric) -> MetricCard {
        MetricCard(metric: metric, history: history(for: metric), historyPending: !historyLoaded, theme: theme) {
            selectedMetric = metric
        }
    }

    // 지표 카드의 30일 실데이터 조회(없으면 nil → "데이터 쌓는 중")
    private func history(for metric: CryptoMetric) -> [Double]? {
        guard let key = IndicatorInterpreter.key(forTitle: metric.title) else { return nil }
        return histories[key.rawValue]
    }

    // 지표 히스토리와 짝지은 실제 날짜(없으면 nil → 상세 시트가 종료일로 날짜를 파생)
    private func historyDates(for metric: CryptoMetric) -> [Date]? {
        guard let key = IndicatorInterpreter.key(forTitle: metric.title) else { return nil }
        return historyDates[key.rawValue]
    }

    private var kor: Bool { selectedLanguage == "KOR" }

    var body: some View {
        VStack(spacing: 0) {
            // Tab Content
            Group {
                switch selectedTab {
                case .crypto:
                    cryptoContent
                case .macro:
                    MacroDashboardView()
                case .ai:
                    AIView()
                case .settings:
                    SettingsView()
                }
            }
            .frame(maxHeight: .infinity)
            // 상태 표시줄 영역을 배경색으로 덮어 스크롤된 콘텐츠가 시계 아래로 비치지 않게 한다
            .safeAreaInset(edge: .top, spacing: 0) {
                Color.clear
                    .frame(height: 0)
                    .background(theme.appBackground.ignoresSafeArea(edges: .top))
            }

            // Bottom Tab Bar (화면 하단에 고정)
            BottomTabBar(selectedTab: $selectedTab, theme: theme, onAITap: {
                // 광고 노출/전환 시간 동안 AI 데이터를 미리 로드해 진입 시 즉시 표시
                AIView.prefetchIntoCache()
                // AI 탭 진입 시마다 전면 광고 표시(미로드 시 즉시 진입), 광고가 닫히면 AI 탭으로 전환
                InterstitialAdManager.shared.showAd { selectedTab = .ai }
            })
        }
        .background(theme.appBackground.ignoresSafeArea())
        .preferredColorScheme(theme.theme == .dark ? .dark : .light)
        .task {
            // 초기 시간 설정
            let timeFormatter = DateFormatter()
            timeFormatter.dateFormat = "HH:mm"
            updatedTime = timeFormatter.string(from: Date())
            // 앱 시작 시 Crypto 탭이 기본 선택되므로 Crypto 데이터만 로드(세션 내 1회)
            if selectedTab == .crypto && !isDataLoaded {
                await loadCryptoData()
            }
        }
        .onChange(of: selectedTab) { newTab in
            // 탭 재진입 시엔 이미 로드된 데이터를 그대로 유지(재로딩·값 변동 방지). 최초 1회만 로드.
            Task {
                if newTab == .crypto && !isDataLoaded {
                    await loadCryptoData()
                }
            }
        }
        .sheet(item: $selectedMetric) { metric in
            MetricDetailSheet(metric: metric, history: history(for: metric), endDate: historyEndDate, historyDates: historyDates(for: metric), theme: theme)
        }
        .alert(localization.common("Ad Not Ready"), isPresented: $showAdNotReadyAlert) {
            Button(localization.common("OK"), role: .cancel) {}
        } message: {
            Text(localization.common("Ad Loading Message"))
        }
    }
    
    // 30일 범위 데이터를 받아 지표 key별 배열로 저장한다. 실패하면 비워 카드에 '데이터 쌓는 중'을 표시(가짜 추이 없음).
    private func loadHistory(endDate: String) async {
        let fmt0 = DateFormatter()
        fmt0.dateFormat = "yyyyMMdd"
        fmt0.timeZone = TimeZone(identifier: "UTC")
        historyEndDate = fmt0.date(from: endDate)
        do {
            let r = try await CryptoAPIService.shared.fetchCryptoRange(date: endDate, days: 30)
            let allDates = r.dates.map { fmt0.date(from: $0) }
            var h: [String: [Double]] = [:]
            var d: [String: [Date]] = [:]
            // 수집 누락일은 백엔드에 0으로 저장되므로 skipZero면 그 날을 값·날짜 모두에서 뺀다.
            // (펀딩비처럼 0이 정상 값일 수 있는 지표는 skipZero: false)
            func put(_ key: IndicatorInterpreter.Key, _ arr: [Double], skipZero: Bool = true) {
                var values: [Double] = []
                var dates: [Date] = []
                for (i, v) in arr.enumerated() where !(skipZero && v == 0) {
                    values.append(v)
                    if i < allDates.count, let date = allDates[i] { dates.append(date) }
                }
                guard values.count >= 2 else { return }  // 최소 2점 이상만 사용
                h[key.rawValue] = values
                if dates.count == values.count { d[key.rawValue] = dates }  // 짝이 맞을 때만 X축 날짜 사용
            }
            put(.btcPrice, r.btcPrices)
            put(.fearGreed, r.fearGreedIndices)
            put(.openInterest, r.openInterests)
            put(.longShortRatio, r.longShortRatios)
            put(.mvrv, r.mvrvs)
            put(.fundingRate, r.fundingRates.map { $0 * 100 }, skipZero: false)  // 카드 rawValue와 동일한 퍼센트 단위
            put(.activeAddresses, r.activeAddresses)
            histories = h
            historyDates = d
            if let last = allDates.compactMap({ $0 }).last { historyEndDate = last }
            print("✅ 30일 범위 데이터 로드 완료 - \(r.dates.count)일")
        } catch {
            print("⚠️ 30일 범위 데이터 로드 실패 → '데이터 쌓는 중' 표시: \(error)")
            histories = [:]
            historyDates = [:]
        }
        historyLoaded = true
    }

    private func loadCryptoData() async {
        isLoading = true
        errorMessage = nil

        // 수집기는 매일 UTC 04:00에 실행되어 그날(UTC 기준) 데이터를 DynamoDB에 저장함.
        // UTC 04:05 전이면 당일 데이터가 아직 없으므로 어제 요청, 04:05 이후면 오늘 요청.
        let utc = TimeZone(identifier: "UTC")!
        var utcCalendar = Calendar(identifier: .gregorian)
        utcCalendar.timeZone = utc
        let formatter = DateFormatter()
        formatter.dateFormat = "yyyyMMdd"
        formatter.timeZone = utc

        let now = Date()
        let utcHour = utcCalendar.component(.hour, from: now)
        let utcMinute = utcCalendar.component(.minute, from: now)

        // 수집기(UTC 04:00)와 AI 분석(UTC 04:05) 완료 전이면 전날 요청
        let requestDate: String
        if utcHour < 4 || (utcHour == 4 && utcMinute < 5) {
            let yesterday = utcCalendar.date(byAdding: .day, value: -1, to: now)!
            requestDate = formatter.string(from: yesterday)
        } else {
            requestDate = formatter.string(from: now)
        }

        print("🔄 API 호출 시작 - UTC 기준 날짜: \(requestDate), UTC 시간: \(utcHour):\(String(format: "%02d", utcMinute))")
        
        do {
            let response = try await CryptoAPIService.shared.fetchCryptoDataWithPrevious(date: requestDate)
            
            print("✅ API 응답 받음 - requestDate: \(response.requestDate), previousDate: \(response.previousDate)")
            print("📊 requestData: \(response.data.requestDate != nil ? "있음" : "없음")")
            print("📊 previousData: \(response.data.previousDate != nil ? "있음" : "없음")")
            
            // requestDate 데이터가 없으면 previousDate를 메인으로 사용 (폴백)
            let mainData = response.data.requestDate ?? response.data.previousDate
            let prevData = response.data.requestDate != nil ? response.data.previousDate : nil
            let displayDate = response.data.requestDate != nil ? response.requestDate : response.previousDate

            if let data = mainData {
                print("📈 데이터 파싱 시작 (메인: \(displayDate))")
                let previousData = prevData

                let btcPrice = data.btcPrice ?? 0.0
                let btcChange24h = calculatePercentageChange(
                    current: data.btcPrice ?? 0.0,
                    previous: previousData?.btcPrice ?? 0.0
                )
                let fearGreedValue = data.fearGreedIndex ?? 50
                let fearGreedLabel = getFearGreedLabel(fearGreedValue)
                let openInterestValue = data.openInterest ?? 0.0
                let openInterestChange = calculatePercentageChange(
                    current: data.openInterest ?? 0.0,
                    previous: previousData?.openInterest ?? 0.0
                )
                let longShortRatioValue = data.longShortRatio ?? 0.0
                let longShortRatioChange = calculatePercentageChange(
                    current: data.longShortRatio ?? 0.0,
                    previous: previousData?.longShortRatio ?? 0.0
                )
                let mvrvValue = data.mvrv ?? 1.0
                let fundingRateValue = data.fundingRate ?? -0.015  // v3.0 신규
                let fundingRateChange = (previousData?.fundingRate ?? -0.015) - fundingRateValue  // v3.0 신규
                let activeAddressesValue = data.activeAddresses ?? 750000  // v3.0 신규
                let activeAddressesChange = calculatePercentageChange(
                    current: Double(data.activeAddresses ?? 750000),
                    previous: Double(previousData?.activeAddresses ?? 750000)
                )  // v3.0 신규

                updatedTime = formatDateString(displayDate)
                dashboardData = CryptoDashboardData(
                    bitcoin: BitcoinData(
                        price: btcPrice,
                        change24h: btcChange24h,
                        high24h: 0,
                        low24h: 0,
                        volume24h: 0,
                        dominance: 0,
                        updatedAt: ""
                    ),
                    fearGreed: FearGreedData(value: fearGreedValue, label: fearGreedLabel),
                    openInterest: CryptoMetric(
                        title: "Open Interest",
                        subtitle: "Futures Market",
                        value: formatOpenInterest(openInterestValue),
                        change: formatChange(openInterestChange),
                        changeIsPositive: openInterestChange >= 0,
                        barProgress: min(max(openInterestValue / 150000.0, 0.0), 1.0),
                        rawValue: openInterestValue
                    ),
                    longShortRatio: CryptoMetric(
                        title: "Long/Short Ratio",
                        subtitle: "Market Sentiment",
                        value: String(format: "%.2f", longShortRatioValue),
                        change: formatChange(longShortRatioChange),
                        changeIsPositive: longShortRatioChange >= 0,
                        barProgress: longShortRatioValue / (1.0 + longShortRatioValue),
                        rawValue: longShortRatioValue
                    ),
                    mvrv: CryptoMetric(
                        title: "MVRV",
                        subtitle: "Market Value/Realized Value",
                        value: String(format: "%.4f", mvrvValue),
                        change: nil,
                        changeIsPositive: nil,
                        barProgress: min(max((mvrvValue - 0.5) / 2.0, 0.0), 1.0),
                        rawValue: mvrvValue
                    ),
                    fundingRate: CryptoMetric(
                        title: "Funding Rate",
                        subtitle: "Futures Market",
                        value: String(format: "%.4f%%", fundingRateValue * 100),
                        change: fundingRateChange != 0 ? String(format: "%+.4f%%", fundingRateChange * 100) : nil,
                        changeIsPositive: fundingRateChange < 0,
                        barProgress: nil,
                        rawValue: fundingRateValue * 100
                    ),
                    activeAddresses: CryptoMetric(
                        title: "Active Addresses",
                        subtitle: "Network Activity",
                        value: formatNumber(Int64(activeAddressesValue)),
                        change: formatChange(activeAddressesChange),
                        changeIsPositive: activeAddressesChange >= 0,
                        barProgress: nil,
                        rawValue: Double(activeAddressesValue)
                    )
                )
                print("✅ 데이터 업데이트 완료 - \(displayDate)")
                isDataLoaded = true   // 실데이터 표시 시작(스켈레톤 종료)

                // 30일 추세 실데이터 로드(실패 시 "데이터 쌓는 중" 표시)
                await loadHistory(endDate: displayDate)
            } else {
                print("⚠️ requestDate·previousDate 모두 nil. 데이터 없음.")
                updatedTime = ""
                dashboardData = CryptoDashboardData(
                    bitcoin: BitcoinData(price: 0.0, change24h: 0.0, high24h: 0.0, low24h: 0.0, volume24h: 0.0, dominance: 0.0, updatedAt: ""),
                    fearGreed: FearGreedData(value: 0, label: "No data"),
                    openInterest: CryptoMetric(title: "Open Interest", subtitle: "Futures Market", value: "0.00M BTC", change: nil, changeIsPositive: nil, barProgress: nil),
                    longShortRatio: CryptoMetric(
                        title: "Long/Short Ratio",
                        subtitle: "Market Sentiment",
                        value: "0.00",
                        change: nil,
                        changeIsPositive: nil,
                        barProgress: nil
                    ),
                    mvrv: CryptoMetric(
                        title: "MVRV",
                        subtitle: "Market Value/Realized Value",
                        value: "0.0000",
                        change: nil,
                        changeIsPositive: nil,
                        barProgress: nil
                    ),
                    fundingRate: CryptoMetric(title: "Funding Rate", subtitle: "Futures Market", value: "0.0000%", change: nil, changeIsPositive: nil, barProgress: nil),
                    activeAddresses: CryptoMetric(title: "Active Addresses", subtitle: "Network Activity", value: "0", change: nil, changeIsPositive: nil, barProgress: nil)
                )
            }
        } catch {
            print("❌ API 호출 실패: \(error)")
            print("   에러 타입: \(type(of: error))")
            if let urlError = error as? URLError {
                print("   URL 에러 코드: \(urlError.code.rawValue)")
                print("   URL 에러 설명: \(urlError.localizedDescription)")
            }
            
            // API 호출 실패 시 데이터를 0으로 설정
            dashboardData = CryptoDashboardData(
                            bitcoin: BitcoinData(
                                price: 0.0,
                                change24h: 0.0,
                                high24h: 0.0,
                                low24h: 0.0,
                                volume24h: 0.0,
                                dominance: 0.0,
                                updatedAt: ""
                            ),
                fearGreed: FearGreedData(
                    value: 0,
                    label: "No data"
                ),
                openInterest: CryptoMetric(
                    title: "Open Interest",
                    subtitle: "Futures Market",
                    value: "0.00M BTC",
                    change: nil,
                    changeIsPositive: nil,
                    barProgress: nil
                ),
                longShortRatio: CryptoMetric(
                    title: "Long/Short Ratio",
                    subtitle: "Market Sentiment",
                    value: "0.00",
                    change: nil,
                    changeIsPositive: nil,
                    barProgress: nil
                ),
                mvrv: CryptoMetric(
                    title: "MVRV",
                    subtitle: "Market Value/Realized Value",
                    value: "0.0000",
                    change: nil,
                    changeIsPositive: nil,
                    barProgress: nil
                ),
                fundingRate: CryptoMetric(title: "Funding Rate", subtitle: "Futures Market", value: "0.0000%", change: nil, changeIsPositive: nil, barProgress: nil),
                activeAddresses: CryptoMetric(title: "Active Addresses", subtitle: "Network Activity", value: "0", change: nil, changeIsPositive: nil, barProgress: nil)
            )
            
            errorMessage = "데이터를 불러올 수 없습니다: \(error.localizedDescription)"
        }
        
        isLoading = false
    }
    
    private func calculatePercentageChange(current: Double, previous: Double) -> Double {
        guard previous != 0 else { return 0 }
        return ((current - previous) / previous) * 100
    }
    
    private func formatDateString(_ dateString: String) -> String {
        // yyyyMMdd 형식의 날짜를 "December 31, 2023" 형식으로 변환
        let inputFormatter = DateFormatter()
        inputFormatter.dateFormat = "yyyyMMdd"
        
        guard let date = inputFormatter.date(from: dateString) else {
            return dateString
        }
        
        let outputFormatter = DateFormatter()
        outputFormatter.dateFormat = "MMMM d, yyyy"
        outputFormatter.locale = Locale(identifier: "en_US_POSIX")
        
        return outputFormatter.string(from: date)
    }
    
    private func formatChange(_ change: Double) -> String {
        let sign = change >= 0 ? "▲" : "▼"
        return "\(sign) \(String(format: "%.2f", abs(change)))%"
    }
    
    private func formatNumber(_ number: Int64) -> String {
        let formatter = NumberFormatter()
        formatter.numberStyle = .decimal
        formatter.groupingSeparator = ","
        return formatter.string(from: NSNumber(value: number)) ?? "\(number)"
    }
    
    private func formatOpenInterest(_ value: Double) -> String {
        if value >= 1.0 {
            return String(format: "%.2fM BTC", value)
        } else {
            return String(format: "%.2f BTC", value * 1000000)
        }
    }
    
    private func getFearGreedLabel(_ value: Int) -> String {
        switch value {
        case 0...24:
            return "Extreme Fear"
        case 25...44:
            return "Fear"
        case 45...55:
            return "Neutral"
        case 56...75:
            return "Greed"
        case 76...100:
            return "Extreme Greed"
        default:
            return "Neutral"
        }
    }
}

// MARK: - Bitcoin Hero
/// BTC 가격 히어로. 카드 없이 배경 위에 큰 세리프 숫자로 놓는다. 센트는 작게 내려 정수부를 강조.
struct BitcoinHero: View {
    let data: BitcoinData
    var history: [Double]? = nil   // 30일 가격 실데이터(없으면 '데이터 쌓는 중')
    var historyPending: Bool = false
    @ObservedObject var theme: ThemeManager
    let action: () -> Void
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    private var kor: Bool { selectedLanguage == "KOR" }

    // 실데이터만 사용 (없으면 nil → '데이터 쌓는 중')
    private var priceHistory: [Double]? {
        guard let history, history.count >= 2 else { return nil }
        return history
    }

    private var priceParts: (whole: String, cents: String) {
        let f = NumberFormatter()
        f.numberStyle = .decimal
        f.groupingSeparator = ","
        f.maximumFractionDigits = 2
        f.minimumFractionDigits = 2
        let s = f.string(from: NSNumber(value: data.price)) ?? "\(data.price)"
        let parts = s.split(separator: ".", maxSplits: 1)
        return (String(parts.first ?? ""), parts.count > 1 ? "." + parts[1] : "")
    }

    private var changeColor: Color {
        if data.change24h > 0 { return theme.bull }
        if data.change24h < 0 { return theme.bear }
        return theme.secondaryText
    }

    var body: some View {
        Button(action: action) {
            VStack(alignment: .leading, spacing: 6) {
                Text(kor ? "비트코인" : "Bitcoin")
                    .font(PFont.label)
                    .foregroundColor(theme.secondaryText)

                HStack(alignment: .firstTextBaseline, spacing: 0) {
                    Text("$")
                        .font(PFont.reading(28))
                        .foregroundColor(theme.secondaryText)
                        .padding(.trailing, 2)
                    Text(priceParts.whole)
                        .font(PFont.reading(52))
                        .foregroundColor(theme.primaryText)
                    Text(priceParts.cents)
                        .font(PFont.reading(24))
                        .foregroundColor(theme.secondaryText)
                }
                .lineLimit(1)
                .minimumScaleFactor(0.6)

                HStack(spacing: 6) {
                    Image(systemName: data.change24h >= 0 ? "arrowtriangle.up.fill" : "arrowtriangle.down.fill")
                        .font(.system(size: 9))
                    Text("\(String(format: "%.2f", abs(data.change24h)))%")
                        .font(.system(size: 14, weight: .semibold).monospacedDigit())
                    Text(kor ? "전일 대비" : "since previous day")
                        .font(PFont.caption)
                        .foregroundColor(theme.tertiaryText)
                }
                .foregroundColor(changeColor)

                // 30일 가격 추세 (실데이터만)
                Group {
                    if let priceHistory {
                        TrendChartView(values: priceHistory, mode: .spark, height: 64)
                    } else {
                        TrendPlaceholder(theme: theme, height: 64, pending: historyPending)
                    }
                }
                .padding(.top, 14)
                .accessibilityHidden(true)

                HStack {
                    Text(kor ? "30일 전" : "30 days ago")
                    Spacer()
                    Text(kor ? "오늘" : "Today")
                }
                .font(PFont.micro)
                .foregroundColor(theme.tertiaryText)
            }
            .padding(.horizontal, 22)
            .padding(.vertical, 8)
            .contentShape(Rectangle())
        }
        .buttonStyle(PressableStyle(theme: theme))
        .accessibilityElement(children: .combine)
        .accessibilityHint(Text(kor ? "차트와 설명 열기" : "Opens chart and explanation"))
    }
}

// MARK: - Fear & Greed Card
/// 앱의 시그니처: 공포탐욕 지수를 반원 기압계로 보여준다.
struct FearGreedCard: View {
    let data: FearGreedData
    var history: [Double]? = nil   // 30일 지수 실데이터(없으면 '데이터 쌓는 중')
    var historyPending: Bool = false
    @ObservedObject var theme: ThemeManager
    var action: () -> Void = {}
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    private var kor: Bool { selectedLanguage == "KOR" }

    // 실데이터만 사용 (없으면 nil → '데이터 쌓는 중')
    private var indexHistory: [Double]? {
        guard let history, history.count >= 2 else { return nil }
        return history
    }

    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }

    var body: some View {
        let tone = theme.fearGreedColor(data.value)
        let interp = IndicatorInterpreter.interpret(.fearGreed, value: Double(data.value), trend: .flat, language: selectedLanguage)

        Button(action: action) {
            VStack(spacing: 0) {
                HStack {
                    Text(localization.cryptoMetric("Fear & Greed Index"))
                        .font(PFont.sectionTitle)
                        .foregroundColor(theme.primaryText)
                    Spacer()
                    Image(systemName: "chevron.right")
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundColor(theme.tertiaryText)
                }

                BarometerDial(theme: theme, value: Double(data.value), zones: theme.fearGreedZones)
                    .padding(.horizontal, 12)
                    .padding(.top, 18)

                Text("\(data.value)")
                    .font(PFont.reading(56))
                    .foregroundColor(theme.primaryText)
                    .padding(.top, 2)
                Text(localization.cryptoMetric(data.label))
                    .font(.system(size: 17, weight: .semibold))
                    .foregroundColor(tone)

                // 값 연동 1줄 해석
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Image(systemName: interp.sentiment.systemImage)
                        .font(.system(size: 11, weight: .bold))
                        .foregroundColor(tone)
                    Text(interp.text)
                        .font(PFont.label)
                        .foregroundColor(theme.secondaryText)
                        .fixedSize(horizontal: false, vertical: true)
                }
                .multilineTextAlignment(.center)
                .padding(.top, 10)

                // 30일 추세
                VStack(spacing: 6) {
                    Group {
                        if let indexHistory {
                            TrendChartView(values: indexHistory, mode: .spark, yDomainOverride: 0...100)
                        } else {
                            TrendPlaceholder(theme: theme, height: 32, pending: historyPending)
                        }
                    }
                    .accessibilityHidden(true)
                    HStack {
                        Text(kor ? "30일 추세" : "30-day trend")
                        Spacer()
                        Text(kor ? "오늘" : "Today")
                    }
                    .font(PFont.micro)
                    .foregroundColor(theme.tertiaryText)
                }
                .padding(.top, 20)
            }
            .padding(20)
            .contentShape(Rectangle())
        }
        .buttonStyle(PressableStyle(theme: theme, radius: 24))
        .surface(theme, radius: 24)
        .padding(.horizontal, 16)
        .accessibilityElement(children: .combine)
        .accessibilityLabel(Text("\(localization.cryptoMetric("Fear & Greed Index")) \(data.value), \(localization.cryptoMetric(data.label))"))
    }
}

// MARK: - Metric Card
/// 크립토 지표 한 줄 (ReadingRow 기반)
struct MetricCard: View {
    let metric: CryptoMetric
    var history: [Double]? = nil   // 30일 실데이터(없으면 '데이터 쌓는 중')
    var historyPending: Bool = false
    @ObservedObject var theme: ThemeManager
    var action: () -> Void = {}
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }

    var body: some View {
        // 값과 단위 분리 (예: "94762.48M BTC" → "94762.48M" + "BTC")
        let valueParts = metric.value.split(separator: " ", maxSplits: 1)
        let numberPart = String(valueParts.first ?? "")
        let unitPart = valueParts.count > 1 ? String(valueParts.last ?? "") : ""

        ReadingRow(
            theme: theme,
            title: localization.cryptoMetric(metric.title),
            subtitle: localization.cryptoMetric(metric.subtitle),
            value: numberPart,
            unit: unitPart,
            change: metric.change,
            changeColor: metric.changeIsPositive.map { $0 ? theme.bull : theme.bear },
            interpretation: interpretation,
            spark: sparkline,
            sparkPlaceholder: (sparkline == nil && !historyPending) ? HistoryPlaceholder.text(kor: selectedLanguage == "KOR") : nil,
            action: action
        )
    }

    // 값 연동 해석 (rawValue + 전일 대비 추세 기반). 매핑 없는 지표는 nil → 표시 안 함.
    private var interpretation: IndicatorInterpretation? {
        guard let key = IndicatorInterpreter.key(forTitle: metric.title),
              let raw = metric.rawValue else { return nil }
        let trend: TrendDirection = metric.changeIsPositive == nil
            ? .flat
            : (metric.changeIsPositive! ? .up : .down)
        return IndicatorInterpreter.interpret(key, value: raw, trend: trend, language: selectedLanguage)
    }

    // 30일 추세 스파크라인 데이터. 실데이터만 (없으면 nil)
    private var sparkline: [Double]? {
        guard let history, history.count >= 2 else { return nil }
        return history
    }
}

// MARK: - Load Error
/// 데이터 로드 실패 시: 무엇이 잘못됐는지 + 다시 시도
struct LoadErrorView: View {
    @ObservedObject var theme: ThemeManager
    let message: String
    let retry: () -> Void
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    private var kor: Bool { selectedLanguage == "KOR" }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(kor ? "오늘의 지표를 불러오지 못했어요" : "Today's readings didn't load")
                .font(PFont.sectionTitle)
                .foregroundColor(theme.primaryText)
            Text(kor ? "인터넷 연결을 확인한 뒤 다시 시도해 주세요." : "Check your connection, then try again.")
                .font(PFont.body)
                .foregroundColor(theme.secondaryText)
            Text(message)
                .font(PFont.caption)
                .foregroundColor(theme.tertiaryText)
                .padding(.top, 2)
            Button(action: retry) {
                Text(kor ? "다시 시도" : "Try again")
                    .font(.system(size: 15, weight: .semibold))
                    .foregroundColor(theme.appBackground)
                    .padding(.horizontal, 20)
                    .padding(.vertical, 11)
                    .background(Capsule().fill(theme.accent))
            }
            .padding(.top, 8)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 22)
    }
}

// MARK: - Bottom Tab Bar
struct BottomTabBar: View {
    @Binding var selectedTab: TabItem
    @ObservedObject var theme: ThemeManager
    var onAITap: (() -> Void)? = nil
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }

    var body: some View {
        HStack(spacing: 0) {
            ForEach(TabItem.allCases, id: \.self) { tab in
                let isSelected = selectedTab == tab
                Button(action: {
                    if tab == .ai, let onAITap = onAITap {
                        onAITap()
                    } else {
                        selectedTab = tab
                    }
                }) {
                    VStack(spacing: 4) {
                        Image(systemName: iconForTab(tab))
                            .font(.system(size: 20, weight: isSelected ? .semibold : .regular))
                            .symbolVariant(isSelected ? .fill : .none)
                            .frame(height: 24)
                        Text(localization.dashboard(tab.rawValue))
                            .font(.system(size: 11, weight: isSelected ? .semibold : .medium))
                    }
                    .foregroundColor(isSelected ? theme.accent : theme.tertiaryText)
                    .frame(maxWidth: .infinity)
                    .padding(.top, 10)
                    .padding(.bottom, 4)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(isSelected ? .isSelected : [])
            }
        }
        .padding(.horizontal, 12)
        .background(
            theme.tabBarBackground
                .overlay(alignment: .top) {
                    Rectangle().fill(theme.hairline).frame(height: 0.5)
                }
                .ignoresSafeArea(edges: .bottom)
        )
    }

    private func iconForTab(_ tab: TabItem) -> String {
        switch tab {
        case .crypto: return "bitcoinsign.circle"
        case .macro: return "globe.americas"
        case .ai: return "gauge.with.needle"
        case .settings: return "gearshape"
        }
    }
}

// MARK: - New Addresses Info Sheet
struct NewAddressesInfoSheet: View {
    @Environment(\.dismiss) var dismiss
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    
    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }
    
    var body: some View {
        NavigationView {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    // Header Icon
                    HStack {
                        Spacer()
                        Circle()
                            .fill(Color.blue.opacity(0.2))
                            .frame(width: 80, height: 80)
                            .overlay(
                                Image(systemName: "person.badge.plus")
                                    .font(.system(size: 40, weight: .bold))
                                    .foregroundColor(.blue)
                            )
                        Spacer()
                    }
                    .padding(.top, 20)
                    
                    // Title
                    Text(localization.cryptoMetric("New Addresses"))
                        .font(.system(size: 28, weight: .bold))
                        .foregroundColor(.primary)
                        .multilineTextAlignment(.center)
                        .frame(maxWidth: .infinity)
                    
                    // Description
                    VStack(alignment: .leading, spacing: 16) {
                        Text(localization.infoSheet("What are New Addresses?"))
                            .font(.system(size: 20, weight: .semibold))
                            .foregroundColor(.primary)
                        
                        Text(localization.infoSheet("New Addresses represents the number of unique Bitcoin addresses that received BTC for the first time in the last 24 hours. This metric helps gauge network growth and adoption."))
                            .font(.system(size: 16))
                            .foregroundColor(.secondary)
                            .lineSpacing(4)
                        
                        Text(localization.infoSheet("Key Points"))
                            .font(.system(size: 20, weight: .semibold))
                            .foregroundColor(.primary)
                            .padding(.top, 8)
                        
                        VStack(alignment: .leading, spacing: 12) {
                            InfoRow(icon: "chart.line.uptrend.xyaxis", title: localization.infoSheet("Network Growth"), description: localization.infoSheet("Indicates increasing Bitcoin adoption"))
                            InfoRow(icon: "person.2.fill", title: localization.infoSheet("User Activity"), description: localization.infoSheet("Shows new participants entering the market"))
                            InfoRow(icon: "arrow.up.right.circle.fill", title: localization.infoSheet("Market Sentiment"), description: localization.infoSheet("High numbers suggest positive sentiment"))
                        }
                        
                        Text(localization.infoSheet("How It Works"))
                            .font(.system(size: 20, weight: .semibold))
                            .foregroundColor(.primary)
                            .padding(.top, 8)
                        
                        Text(localization.infoSheet("When someone receives Bitcoin for the first time, a new address is created. Tracking these addresses helps measure the expansion of the Bitcoin network and can indicate growing interest in cryptocurrency. A rising number of new addresses typically suggests increased adoption and network growth."))
                            .font(.system(size: 16))
                            .foregroundColor(.secondary)
                            .lineSpacing(4)
                    }
                    .padding(.horizontal, 20)
                }
                .padding(.bottom, 40)
            }
            .background(Color(.systemBackground))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .navigationBarTrailing) {
                    Button(localization.common("Done")) {
                        dismiss()
                    }
                    .foregroundColor(.blue)
                }
            }
        }
    }
}

// MARK: - Info Row
struct InfoRow: View {
    let icon: String
    let title: String
    let description: String

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: icon)
                .font(.system(size: 20))
                .foregroundColor(.orange)
                .frame(width: 24)

            VStack(alignment: .leading, spacing: 4) {
                Text(title)
                    .font(.system(size: 16, weight: .semibold))
                    .foregroundColor(.primary)

                Text(description)
                    .font(.system(size: 14))
                    .foregroundColor(.secondary)
            }

            Spacer()
        }
    }
}

#Preview {
    CryptoDashboardView()
        .environmentObject(ThemeManager.shared)
}

