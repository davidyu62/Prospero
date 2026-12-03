//
//  InvestmentScore.swift
//  Prospero
//
//  투자 점수 데이터 모델 (계산은 백엔드 Lambda에서 수행)

import Foundation

// MARK: - 지표별 설명 (한국어)
struct IndicatorExplanations: Codable {
    let btcTrend: String
    let fearGreed: String
    let longShort: String
    let openInterest: String
    let mvrv: String
    let interestRate: String
    let treasury10y: String
    let m2: String
    let dollarIndex: String
    let unemployment: String
    let cpi: String
    let interaction: String
    // v3.0 신규
    let fundingRate: String
    let activeAddresses: String
    let vix: String
    let oilPrice: String
    let yieldSpread: String
    let breakEvenInflation: String

    enum CodingKeys: String, CodingKey {
        case btcTrend = "btc_trend"
        case fearGreed = "fear_greed"
        case longShort = "long_short"
        case openInterest = "open_interest"
        case mvrv
        case interestRate = "interest_rate"
        case treasury10y = "treasury10y"
        case m2
        case dollarIndex = "dollar_index"
        case unemployment
        case cpi
        case interaction
        // v3.0 신규
        case fundingRate = "funding_rate"
        case activeAddresses = "active_addresses"
        case vix
        case oilPrice = "oil_price"
        case yieldSpread = "yield_spread"
        case breakEvenInflation = "break_even_inflation"
    }
}

// MARK: - 지표별 설명 (영어)
struct IndicatorExplanationsEn: Codable {
    let btcTrend: String
    let fearGreed: String
    let longShort: String
    let openInterest: String
    let mvrv: String
    let interestRate: String
    let treasury10y: String
    let m2: String
    let dollarIndex: String
    let unemployment: String
    let cpi: String
    let interaction: String
    // v3.0 신규
    let fundingRate: String
    let activeAddresses: String
    let vix: String
    let oilPrice: String
    let yieldSpread: String
    let breakEvenInflation: String

    enum CodingKeys: String, CodingKey {
        case btcTrend = "btc_trend"
        case fearGreed = "fear_greed"
        case longShort = "long_short"
        case openInterest = "open_interest"
        case mvrv
        case interestRate = "interest_rate"
        case treasury10y = "treasury10y"
        case m2
        case dollarIndex = "dollar_index"
        case unemployment
        case cpi
        case interaction
        // v3.0 신규
        case fundingRate = "funding_rate"
        case activeAddresses = "active_addresses"
        case vix
        case oilPrice = "oil_price"
        case yieldSpread = "yield_spread"
        case breakEvenInflation = "break_even_inflation"
    }
}

// MARK: - AI 분석 응답 모델 (v5.0 - 연결 해석 분석)
struct AIAnalysisResponse: Codable {
    let date: String
    let totalScore: Double
    let signalType: String
    let signalColor: String
    let confidenceLabel: String
    let btcTrendScore: Double
    let fearGreedScore: Double
    let longShortScore: Double
    let openInterestScore: Double
    let mvrvScore: Double
    let interestRateScore: Double
    let treasury10yScore: Double
    let m2Score: Double
    let dollarIndexScore: Double
    let unemploymentScore: Double
    let cpiScore: Double
    let interactionScore: Double

    // v3.0 신규 점수 필드 (옵셔널로 하위 호환성 유지)
    let fundingRateScore: Double?
    let activeAddressesScore: Double?
    let vixScore: Double?
    let oilPriceScore: Double?
    let yieldSpreadScore: Double?
    let breakEvenInflationScore: Double?

    // v5.1: 결론 한 줄 + 지켜볼 것 (구버전 데이터·백엔드는 없음 → 옵셔널)
    let headline: String?
    let headlineEn: String?
    let watchPoint: String?
    let watchPointEn: String?

    // v5.0: 연결 해석 분석 (한국어)
    let crossIndicatorAnalysis: String
    let signalRationale: String
    let bullishFactors: [String]
    let bearishFactors: [String]
    let confidenceReason: String

    // v5.0: 연결 해석 분석 (영어)
    let crossIndicatorAnalysisEn: String
    let signalRationaleEn: String
    let bullishFactorsEn: [String]
    let bearishFactorsEn: [String]
    let confidenceReasonEn: String

    // 기존 필드
    let indicatorExplanations: IndicatorExplanations
    let indicatorExplanationsEn: IndicatorExplanationsEn

    // v6 점수 공식 (사이클 위치 중심). 구 데이터·구 백엔드는 없음 → 옵셔널
    let formulaVersion: String?
    let legacyTotalScore: Double?
    let cycleScore: Double?
    let mvrvPositionScore: Double?
    let sentimentScore: Double?
    let pricePositionScore: Double?
    let macroDirectionScore: Double?
    let cycleMetrics: CycleMetrics?

    /// v6 점수 구성을 보여줄 수 있는지 (구성 요소가 모두 있을 때만)
    var hasCycleBreakdown: Bool {
        formulaVersion == "v6" && cycleScore != nil && mvrvPositionScore != nil
            && sentimentScore != nil && pricePositionScore != nil
    }

    enum CodingKeys: String, CodingKey {
        case date
        case totalScore = "total_score"
        case signalType = "signal_type"
        case signalColor = "signal_color"
        case confidenceLabel = "confidence_label"
        case btcTrendScore = "btc_trend_score"
        case fearGreedScore = "fear_greed_score"
        case longShortScore = "long_short_score"
        case openInterestScore = "open_interest_score"
        case mvrvScore = "mvrv_score"
        case interestRateScore = "interest_rate_score"
        case treasury10yScore = "treasury10y_score"
        case m2Score = "m2_score"
        case dollarIndexScore = "dollar_index_score"
        case unemploymentScore = "unemployment_score"
        case cpiScore = "cpi_score"
        case interactionScore = "interaction_score"

        // v3.0 신규
        case fundingRateScore = "funding_rate_score"
        case activeAddressesScore = "active_addresses_score"
        case vixScore = "vix_score"
        case oilPriceScore = "oil_price_score"
        case yieldSpreadScore = "yield_spread_score"
        case breakEvenInflationScore = "break_even_inflation_score"

        // v5.1
        case headline
        case headlineEn = "headline_en"
        case watchPoint = "watch_point"
        case watchPointEn = "watch_point_en"

        // v5.0
        case crossIndicatorAnalysis = "cross_indicator_analysis"
        case signalRationale = "signal_rationale"
        case bullishFactors = "bullish_factors"
        case bearishFactors = "bearish_factors"
        case confidenceReason = "confidence_reason"

        case crossIndicatorAnalysisEn = "cross_indicator_analysis_en"
        case signalRationaleEn = "signal_rationale_en"
        case bullishFactorsEn = "bullish_factors_en"
        case bearishFactorsEn = "bearish_factors_en"
        case confidenceReasonEn = "confidence_reason_en"

        case indicatorExplanations = "indicator_explanations"
        case indicatorExplanationsEn = "indicator_explanations_en"

        // v6
        case formulaVersion = "formula_version"
        case legacyTotalScore = "legacy_total_score"
        case cycleScore = "cycle_score"
        case mvrvPositionScore = "mvrv_position_score"
        case sentimentScore = "sentiment_score"
        case pricePositionScore = "price_position_score"
        case macroDirectionScore = "macro_direction_score"
        case cycleMetrics = "cycle_metrics"
    }
}

// MARK: - v6 점수 구성의 원본 지표값 (모두 옵셔널: 일부만 있어도 디코딩 실패하지 않게)
struct CycleMetrics: Codable {
    let mvrv: Double?
    let mvrvPercentile: Double?
    let mayerMultiple: Double?
    let mayerPercentile: Double?
    let fearGreed90d: Double?
    let rateChange6m: Double?
    let m2Growth6m: Double?
    let dollarChange3m: Double?

    enum CodingKeys: String, CodingKey {
        case mvrv
        case mvrvPercentile = "mvrv_percentile"
        case mayerMultiple = "mayer_multiple"
        case mayerPercentile = "mayer_percentile"
        case fearGreed90d = "fear_greed_90d"
        case rateChange6m = "rate_change_6m"
        case m2Growth6m = "m2_growth_6m"
        case dollarChange3m = "dollar_change_3m"
    }
}
