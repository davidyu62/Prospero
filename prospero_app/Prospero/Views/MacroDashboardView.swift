//
//  MacroDashboardView.swift
//  Prospero
//
//  Created on $(date)
//

import SwiftUI
import UIKit

/// Macro 탭은 탭 전환 시 뷰가 재생성되므로, 마지막 실데이터를 세션 캐시에 보관해
/// 재진입 시 샘플/스켈레톤 없이 즉시 복원한다(백그라운드에서 조용히 갱신).
enum MacroDashboardCache {
    static var data: MacroDashboardData?
    static var histories: [String: [Double]] = [:]
    static var historyLoaded = false
    static var historyDates: [Date] = []
    static var historyEndDate: Date?
    static var updatedTime: String = ""
}

struct MacroDashboardView: View {
    @EnvironmentObject var theme: ThemeManager
    @State private var dashboardData = MacroDashboardCache.data ?? .empty
    @State private var isDataLoaded = MacroDashboardCache.data != nil   // 캐시 있으면 즉시 표시
    @State private var isLoading = false
    @State private var errorMessage: String?
    @State private var selectedMacroMetric: MacroMetric?   // 모든 지표 카드 → 통합 상세 시트
    @State private var histories: [String: [Double]] = MacroDashboardCache.histories // 지표 key.rawValue → 실데이터(없으면 '데이터 쌓는 중')
    @State private var historyLoaded = MacroDashboardCache.historyLoaded             // 추세 조회 완료 여부(성공·실패 모두). 완료 전엔 빈 자리
    @State private var historyEndDate: Date? = MacroDashboardCache.historyEndDate     // 히스토리 마지막 날짜(X축 날짜 표기용)
    @State private var historyDates: [Date] = MacroDashboardCache.historyDates        // 6개월 월별 실제 날짜(오래된→최신)
    @State private var updatedTime: String = MacroDashboardCache.updatedTime
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    
    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }
    
    private var kor: Bool { selectedLanguage == "KOR" }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                ScreenHeader(
                    theme: theme,
                    trailing: updatedTime.isEmpty ? "" : "\(localization.common("Updated")) \(updatedTime)"
                )

                if isDataLoaded {
                    // 금리
                    SectionTitle(theme: theme, title: kor ? "금리" : "Rates")
                        .padding(.top, 22)
                        .padding(.bottom, 10)
                    ReadingGroup(theme: theme) {
                        row(dashboardData.interestRate, colorForInterestRate(dashboardData.interestRate.value))
                        row(dashboardData.treasury10y, colorForTreasury(dashboardData.treasury10y.value))
                        row(dashboardData.yieldSpread, colorForYieldSpread(dashboardData.yieldSpread.value))
                    }

                    // 물가
                    SectionTitle(theme: theme, title: kor ? "물가" : "Inflation")
                        .padding(.top, 32)
                        .padding(.bottom, 10)
                    ReadingGroup(theme: theme) {
                        row(dashboardData.cpi, colorForCPI(dashboardData.cpi.value))
                        row(dashboardData.breakEvenInflation, colorForBreakEvenInflation(dashboardData.breakEvenInflation.value))
                        row(dashboardData.oilPrice, colorForOilPrice(dashboardData.oilPrice.value))
                    }

                    // 경기·위험
                    SectionTitle(theme: theme, title: kor ? "경기와 위험" : "Economy and risk")
                        .padding(.top, 32)
                        .padding(.bottom, 10)
                    ReadingGroup(theme: theme) {
                        row(dashboardData.m2, colorForM2(dashboardData.m2.value))
                        row(dashboardData.unemployment, colorForUnemployment(dashboardData.unemployment.value))
                        row(dashboardData.dollarIndex, colorForDollarIndex(dashboardData.dollarIndex.value))
                        row(dashboardData.vix, colorForVix(dashboardData.vix.value))
                    }

                    // 상태 점 범례
                    HStack(spacing: 14) {
                        legendDot(theme.bull, kor ? "적정 범위" : "In healthy range")
                        legendDot(theme.caution, kor ? "주의" : "Watch")
                        legendDot(theme.bear, kor ? "벗어남" : "Out of range")
                    }
                    .padding(.horizontal, 22)
                    .padding(.top, 14)
                    .padding(.bottom, 28) // 마지막 목록과 탭바 사이 여백
                } else if let error = errorMessage {
                    LoadErrorView(theme: theme, message: error) {
                        Task { await loadMacroData() }
                    }
                    .padding(.top, 40)
                } else {
                    // 로드 전: 샘플 대신 고정 크기 스켈레톤(깜빡임·리사이즈 방지)
                    DashboardLoadingPlaceholder(theme: theme, cardHeights: [300, 300, 400])
                        .padding(.top, 52)
                }
            }
        }
        .scrollIndicators(.hidden)
        .background(theme.appBackground.ignoresSafeArea())
        .onAppear {
            // 최초 진입(캐시 없음)에만 로드. 재진입 시엔 캐시 복원값을 그대로 유지(재로딩·값 변동 방지).
            if !isDataLoaded {
                Task {
                    await loadMacroData()
                }
            }
        }
        .sheet(item: $selectedMacroMetric) { metric in
            MetricDetailSheet(metric: metric, history: history(for: metric), isMacro: true, endDate: historyEndDate, historyDates: historyDates.isEmpty ? nil : historyDates, theme: theme)
        }
    }
    
    private func row(_ metric: MacroMetric, _ status: Color) -> MacroMetricCard {
        MacroMetricCard(metric: metric, valueColor: status, history: history(for: metric), historyPending: !historyLoaded, theme: theme) {
            selectedMacroMetric = metric
        }
    }

    private func legendDot(_ color: Color, _ label: String) -> some View {
        HStack(spacing: 5) {
            Circle().fill(color).frame(width: 7, height: 7)
            Text(label)
                .font(PFont.micro)
                .foregroundColor(theme.tertiaryText)
        }
    }

    // 지표 카드의 실데이터 조회(없으면 nil → '데이터 쌓는 중')
    private func history(for metric: MacroMetric) -> [Double]? {
        guard let key = IndicatorInterpreter.key(forTitle: metric.title) else { return nil }
        return histories[key.rawValue]
    }

    // 최근 6개월 '각 달 1일' 데이터를 받아 지표 key별 배열로 저장한다. 실패하면 비워 카드에 '데이터 쌓는 중' 표시.
    private func loadMacroHistory(endDate: String) async {
        // 실패 시에도 X축 기준일이 남도록 요청 종료일을 먼저 설정
        let fmt0 = DateFormatter()
        fmt0.dateFormat = "yyyyMMdd"
        fmt0.timeZone = TimeZone(identifier: "UTC")
        historyEndDate = fmt0.date(from: endDate)
        do {
            let r = try await MacroAPIService.shared.fetchMacroRange(date: endDate, months: 6)  // 최근 6개월(월 단위 그래프)
            var h: [String: [Double]] = [:]
            func put(_ key: IndicatorInterpreter.Key, _ arr: [Double]) {
                if arr.count >= 2 { h[key.rawValue] = arr }
            }
            put(.interestRate, r.interestRates)
            put(.treasury10y, r.treasury10ys)
            // CPI는 전년비 상승률(%)만 그린다. 하루라도 값이 없으면 날짜 축이 어긋나므로 그리지 않음 → '데이터 쌓는 중'
            if let yoys = r.cpiYoYs, yoys.count == r.dates.count, !yoys.contains(where: { $0 == nil }) {
                put(.cpi, yoys.compactMap { $0 })
            }
            put(.m2, r.m2s)
            put(.unemployment, r.unemployments)
            put(.dollarIndex, r.dollarIndices)
            put(.vix, r.vixs)
            put(.oilPrice, r.oilPrices)
            put(.yieldSpread, r.yieldSpreads)
            put(.breakEvenInflation, r.breakEvenInflations)
            histories = h
            historyDates = r.dates.compactMap { fmt0.date(from: $0) }
            if let last = historyDates.last { historyEndDate = last }
            print("✅ Macro 6개월 월별 데이터 로드 완료 - \(r.dates.count)개월")
        } catch {
            print("⚠️ Macro 6개월 월별 데이터 로드 실패 → '데이터 쌓는 중' 표시: \(error)")
            histories = [:]
            historyDates = []
        }
    }

    private func loadMacroData() async {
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

        print("🔄 Macro API 호출 시작 - UTC 기준 날짜: \(requestDate), UTC 시간: \(utcHour):\(String(format: "%02d", utcMinute))")
        
        do {
            let response = try await MacroAPIService.shared.fetchMacroDataWithPrevious(date: requestDate)
            
            print("✅ Macro API 응답 받음 - requestDate: \(response.requestDate), previousDate: \(response.previousDate)")
            print("📊 requestData: \(response.data.requestDate != nil ? "있음" : "없음")")
            print("📊 previousData: \(response.data.previousDate != nil ? "있음" : "없음")")
            
            // requestDate가 없으면 previousDate를 메인으로 사용 (폴백)
            let mainData = response.data.requestDate ?? response.data.previousDate
            let prevData = response.data.requestDate != nil ? response.data.previousDate : nil
            let displayDate = response.data.requestDate != nil ? response.requestDate : response.previousDate

            if let data = mainData {
                print("📈 Macro 데이터 파싱 시작 (메인: \(displayDate))")
                let previousData = prevData

                updatedTime = formatDateString(displayDate)
                let interestRateValue = data.interestRate ?? 0.0
                let interestRateChange = calculatePercentageChange(current: data.interestRate ?? 0.0, previous: previousData?.interestRate ?? 0.0)
                let treasury10yValue = data.treasury10y ?? 0.0
                let treasury10yChange = calculatePercentageChange(current: data.treasury10y ?? 0.0, previous: previousData?.treasury10y ?? 0.0)
                // CPI: 지수 레벨(data.cpi)이 아니라 전년비 상승률(cpiYoY)을 표시. 변화는 %p 차이
                let cpiYoY = data.cpiYoY
                let cpiYoYChange: Double? = {
                    guard let cur = data.cpiYoY, let prev = previousData?.cpiYoY else { return nil }
                    return cur - prev
                }()
                let m2Value = data.m2 ?? 0.0
                let m2Change = calculatePercentageChange(current: data.m2 ?? 0.0, previous: previousData?.m2 ?? 0.0)
                let unemploymentValue = data.unemployment ?? 0.0
                let unemploymentChange = calculatePercentageChange(current: data.unemployment ?? 0.0, previous: previousData?.unemployment ?? 0.0)
                let dollarIndexValue = data.dollarIndex ?? 0.0
                let dollarIndexChange = calculatePercentageChange(current: data.dollarIndex ?? 0.0, previous: previousData?.dollarIndex ?? 0.0)
                let vixValue = data.vix ?? 20.0  // v3.0 신규
                let vixChange = calculatePercentageChange(current: data.vix ?? 20.0, previous: previousData?.vix ?? 20.0)  // v3.0 신규
                let oilPriceValue = data.oilPrice ?? 70.0  // v3.0 신규
                let oilPriceChange = calculatePercentageChange(current: data.oilPrice ?? 70.0, previous: previousData?.oilPrice ?? 70.0)  // v3.0 신규
                let yieldSpreadValue = data.yieldSpread ?? 0.5  // v3.0 신규
                let yieldSpreadChange = (data.yieldSpread ?? 0.5) - (previousData?.yieldSpread ?? 0.5)  // v3.0 신규
                let breakEvenInflationValue = data.breakEvenInflation ?? 2.3  // v3.0 신규
                let breakEvenInflationChange = (data.breakEvenInflation ?? 2.3) - (previousData?.breakEvenInflation ?? 2.3)  // v3.0 신규

                dashboardData = MacroDashboardData(
                    interestRate: MacroMetric(title: "Interest Rate", subtitle: "Federal Funds Rate", value: String(format: "%.2f%%", interestRateValue), change: formatChange(interestRateChange), changeIsPositive: interestRateChange >= 0, rawValue: interestRateValue),
                    treasury10y: MacroMetric(title: "10Y Treasury", subtitle: "Yield", value: String(format: "%.2f%%", treasury10yValue), change: formatChange(treasury10yChange), changeIsPositive: treasury10yChange >= 0, rawValue: treasury10yValue),
                    cpi: MacroMetric(title: "CPI", subtitle: "YoY", value: cpiYoY.map { String(format: "%.2f%%", $0) } ?? "—", change: cpiYoYChange.flatMap { $0 != 0 ? String(format: "%+.2f%%p", $0) : nil }, changeIsPositive: cpiYoYChange.map { $0 <= 0 }, rawValue: cpiYoY),  // 물가 하락 = 좋음
                    m2: MacroMetric(title: "M2 Money Supply", subtitle: "Billions USD", value: formatM2(m2Value), change: formatChange(m2Change), changeIsPositive: m2Change >= 0, rawValue: m2Value),
                    unemployment: MacroMetric(title: "Unemployment", subtitle: "Rate", value: String(format: "%.2f%%", unemploymentValue), change: formatChange(unemploymentChange), changeIsPositive: unemploymentChange >= 0, rawValue: unemploymentValue),
                    dollarIndex: MacroMetric(title: "Dollar Index", subtitle: "Fed Broad Index", value: String(format: "%.2f", dollarIndexValue), change: formatChange(dollarIndexChange), changeIsPositive: dollarIndexChange >= 0, rawValue: dollarIndexValue),
                    vix: MacroMetric(title: "VIX", subtitle: "Volatility Index", value: String(format: "%.2f", vixValue), change: formatChange(vixChange), changeIsPositive: vixChange <= 0, rawValue: vixValue),  // v3.0 신규: 음수(하락) = 좋음
                    oilPrice: MacroMetric(title: "Oil Price", subtitle: "WTI Crude", value: String(format: "$%.2f", oilPriceValue), change: formatChange(oilPriceChange), changeIsPositive: oilPriceChange >= 0, rawValue: oilPriceValue),  // v3.0 신규
                    yieldSpread: MacroMetric(title: "Yield Spread", subtitle: "T10Y2Y", value: String(format: "%+.2f%%", yieldSpreadValue), change: yieldSpreadChange != 0 ? String(format: "%+.2f%%", yieldSpreadChange) : nil, changeIsPositive: yieldSpreadChange >= 0, rawValue: yieldSpreadValue),  // v3.0 신규
                    breakEvenInflation: MacroMetric(title: "Break-Even Inflation", subtitle: "10Y BE", value: String(format: "%.2f%%", breakEvenInflationValue), change: breakEvenInflationChange != 0 ? String(format: "%+.2f%%", breakEvenInflationChange) : nil, changeIsPositive: breakEvenInflationChange <= 0, rawValue: breakEvenInflationValue)  // v3.0 신규: 2% 근처가 최적
                )
                print("✅ Macro 데이터 업데이트 완료 - \(displayDate)")
                isDataLoaded = true   // 실데이터 표시 시작(스켈레톤 종료)

                // 추세 실데이터 로드(실패 시 '데이터 쌓는 중' 표시, 가짜 추이 없음)
                await loadMacroHistory(endDate: displayDate)
                historyLoaded = true

                // 재진입 시 즉시 복원용 세션 캐시 갱신
                MacroDashboardCache.data = dashboardData
                MacroDashboardCache.histories = histories
                MacroDashboardCache.historyLoaded = true
                MacroDashboardCache.historyDates = historyDates
                MacroDashboardCache.historyEndDate = historyEndDate
                MacroDashboardCache.updatedTime = updatedTime
            } else {
                print("⚠️ requestDate·previousDate 모두 nil. 데이터 없음.")
                updatedTime = ""
                dashboardData = MacroDashboardData(
                    interestRate: MacroMetric(title: "Interest Rate", subtitle: "Federal Funds Rate", value: "0.00%", change: nil, changeIsPositive: nil),
                    treasury10y: MacroMetric(title: "10Y Treasury", subtitle: "Yield", value: "0.00%", change: nil, changeIsPositive: nil),
                    cpi: MacroMetric(title: "CPI", subtitle: "YoY", value: "0.00%", change: nil, changeIsPositive: nil),
                    m2: MacroMetric(title: "M2 Money Supply", subtitle: "Billions USD", value: "0", change: nil, changeIsPositive: nil),
                    unemployment: MacroMetric(title: "Unemployment", subtitle: "Rate", value: "0.00%", change: nil, changeIsPositive: nil),
                    dollarIndex: MacroMetric(title: "Dollar Index", subtitle: "Fed Broad Index", value: "0.00", change: nil, changeIsPositive: nil),
                    vix: MacroMetric(title: "VIX", subtitle: "Volatility Index", value: "0.00", change: nil, changeIsPositive: nil),  // v3.0 신규
                    oilPrice: MacroMetric(title: "Oil Price", subtitle: "WTI Crude", value: "$0.00", change: nil, changeIsPositive: nil),  // v3.0 신규
                    yieldSpread: MacroMetric(title: "Yield Spread", subtitle: "T10Y2Y", value: "+0.00%", change: nil, changeIsPositive: nil),  // v3.0 신규
                    breakEvenInflation: MacroMetric(title: "Break-Even Inflation", subtitle: "10Y BE", value: "0.00%", change: nil, changeIsPositive: nil)  // v3.0 신규
                )
            }
        } catch {
            print("❌ Macro API 호출 실패: \(error)")
            print("   에러 타입: \(type(of: error))")
            if let urlError = error as? URLError {
                print("   URL 에러 코드: \(urlError.code.rawValue)")
                print("   URL 에러 설명: \(urlError.localizedDescription)")
            }
            
            // API 호출 실패 시 데이터를 0으로 설정
            dashboardData = MacroDashboardData(
                interestRate: MacroMetric(
                    title: "Interest Rate",
                    subtitle: "Federal Funds Rate",
                    value: "0.00%",
                    change: nil,
                    changeIsPositive: nil
                ),
                treasury10y: MacroMetric(
                    title: "10Y Treasury",
                    subtitle: "Yield",
                    value: "0.00%",
                    change: nil,
                    changeIsPositive: nil
                ),
                cpi: MacroMetric(
                    title: "CPI",
                    subtitle: "YoY",
                    value: "0.00%",
                    change: nil,
                    changeIsPositive: nil
                ),
                m2: MacroMetric(
                    title: "M2 Money Supply",
                    subtitle: "Billions USD",
                    value: "0",
                    change: nil,
                    changeIsPositive: nil
                ),
                unemployment: MacroMetric(
                    title: "Unemployment",
                    subtitle: "Rate",
                    value: "0.00%",
                    change: nil,
                    changeIsPositive: nil
                ),
                dollarIndex: MacroMetric(
                    title: "Dollar Index",
                    subtitle: "Fed Broad Index",
                    value: "0.00",
                    change: nil,
                    changeIsPositive: nil
                ),
                vix: MacroMetric(
                    title: "VIX",
                    subtitle: "Volatility Index",
                    value: "0.00",
                    change: nil,
                    changeIsPositive: nil
                ),
                oilPrice: MacroMetric(
                    title: "Oil Price",
                    subtitle: "WTI Crude",
                    value: "$0.00",
                    change: nil,
                    changeIsPositive: nil
                ),
                yieldSpread: MacroMetric(
                    title: "Yield Spread",
                    subtitle: "T10Y2Y",
                    value: "+0.00%",
                    change: nil,
                    changeIsPositive: nil
                ),
                breakEvenInflation: MacroMetric(
                    title: "Break-Even Inflation",
                    subtitle: "10Y BE",
                    value: "0.00%",
                    change: nil,
                    changeIsPositive: nil
                )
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

    private func formatM2(_ value: Double) -> String {
        let formatter = NumberFormatter()
        formatter.numberStyle = .decimal
        formatter.groupingSeparator = ","
        formatter.maximumFractionDigits = 0
        return formatter.string(from: NSNumber(value: value)) ?? "\(Int(value))"
    }

    // MARK: - Color Helper Functions

    /// ColorUtility의 정적 상태색을 테마별 신호색으로 바꾼다(라이트 테마 대비 확보).
    private func themed(_ c: Color) -> Color {
        if c == .successColor { return theme.bull }
        if c == .warningColor { return theme.caution }
        if c == .dangerColor { return theme.bear }
        return theme.secondaryText
    }

    private func colorForInterestRate(_ valueString: String) -> Color {
        guard let value = Double(valueString.replacingOccurrences(of: "%", with: "")) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForInterestRate(value))
    }

    private func colorForTreasury(_ valueString: String) -> Color {
        guard let value = Double(valueString.replacingOccurrences(of: "%", with: "")) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForTreasury(value))
    }

    private func colorForCPI(_ valueString: String) -> Color {
        guard let value = Double(valueString.replacingOccurrences(of: "%", with: "")) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForCPI(value))
    }

    private func colorForM2(_ valueString: String) -> Color {
        // M2는 변화율이 들어오므로, 양수/음수로 판단
        let cleanValue = valueString.replacingOccurrences(of: ",", with: "")
        guard let value = Double(cleanValue) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForM2(value))
    }

    private func colorForUnemployment(_ valueString: String) -> Color {
        guard let value = Double(valueString.replacingOccurrences(of: "%", with: "")) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForUnemployment(value))
    }

    private func colorForDollarIndex(_ valueString: String) -> Color {
        guard let value = Double(valueString) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForDollarIndex(value))
    }

    // v3.0 신규 색상 함수들
    private func colorForVix(_ valueString: String) -> Color {
        guard let value = Double(valueString) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForVix(value))
    }

    private func colorForOilPrice(_ valueString: String) -> Color {
        let cleanValue = valueString.replacingOccurrences(of: "$", with: "")
        guard let value = Double(cleanValue) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForOilPrice(value))
    }

    private func colorForYieldSpread(_ valueString: String) -> Color {
        let cleanValue = valueString.replacingOccurrences(of: "%", with: "").trimmingCharacters(in: CharacterSet(charactersIn: "+"))
        guard let value = Double(cleanValue) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForYieldSpread(value))
    }

    private func colorForBreakEvenInflation(_ valueString: String) -> Color {
        guard let value = Double(valueString.replacingOccurrences(of: "%", with: "")) else {
            return theme.secondaryText
        }
        return themed(ColorUtility.colorForBreakEvenInflation(value))
    }
}

// MARK: - Macro Metric Card
/// 매크로 지표 한 줄 (ReadingRow 기반). valueColor는 값 옆 상태 점으로 표시.
struct MacroMetricCard: View {
    let metric: MacroMetric
    let valueColor: Color
    var history: [Double]? = nil   // 실데이터(없으면 '데이터 쌓는 중')
    var historyPending: Bool = false
    @ObservedObject var theme: ThemeManager
    var action: () -> Void = {}
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }

    // 값 연동 해석 (rawValue + 전일 대비 추세). 매핑 없거나 rawValue 없으면 nil.
    private var interpretation: IndicatorInterpretation? {
        guard let key = IndicatorInterpreter.key(forTitle: metric.title),
              let raw = metric.rawValue else { return nil }
        let trend: TrendDirection = metric.changeIsPositive == nil
            ? .flat
            : (metric.changeIsPositive! ? .up : .down)
        return IndicatorInterpreter.interpret(key, value: raw, trend: trend, language: selectedLanguage)
    }

    // 스파크라인 (실데이터만, 없으면 nil)
    private var sparkline: [Double]? {
        guard let history, history.count >= 2 else { return nil }
        return history
    }

    var body: some View {
        ReadingRow(
            theme: theme,
            title: localization.macroMetric(metric.title),
            subtitle: localization.macroMetric(metric.subtitle),
            value: metric.value,
            statusColor: valueColor,
            interpretation: interpretation,
            spark: sparkline,
            sparkPlaceholder: (sparkline == nil && !historyPending) ? HistoryPlaceholder.text(kor: selectedLanguage == "KOR") : nil,
            action: action
        )
    }
}

// MARK: - Macro Info Row
struct MacroInfoRow: View {
    let icon: String
    let title: String
    let description: String
    
    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: icon)
                .font(.system(size: 20))
                .foregroundColor(.blue)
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
    MacroDashboardView()
        .environmentObject(ThemeManager.shared)
}
