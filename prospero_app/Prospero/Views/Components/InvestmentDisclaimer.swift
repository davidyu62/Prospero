//
//  InvestmentDisclaimer.swift
//  Prospero
//
//  투자 유의사항(면책 고지). 점수·신호·AI 분석은 참고 정보이며 투자 권유·자문이 아니고,
//  투자 판단과 결과의 책임은 이용자에게 있음을 안내한다.
//  - InvestmentDisclaimerNote: 화면 하단 짧은 문구 + '자세히' (AI 탭)
//  - InvestmentDisclaimerSheet: 전체 고지 (설정 > 투자 유의사항, '자세히')
//

import SwiftUI

enum InvestmentDisclaimerText {
    static func short(kor: Bool) -> String {
        kor ? "점수와 분석은 공개 데이터로 자동 생성한 참고 정보이며, 투자 권유나 자문이 아니에요. 투자 판단과 그 결과의 책임은 본인에게 있어요."
            : "Scores and analysis are generated automatically from public data for information only. They are not investment advice, and you are responsible for your own investment decisions."
    }

    static func title(kor: Bool) -> String { kor ? "투자 유의사항" : "Investment disclaimer" }

    /// 전체 고지 (제목, 본문) 목록
    static func sections(kor: Bool) -> [(String, String)] {
        if kor {
            return [
                ("정보 제공 목적",
                 "Prospero가 보여주는 점수, 신호(매수·관망·매도 등), AI 분석은 시장 지표의 상태를 정해진 계산식으로 요약한 참고 정보예요. 특정 자산의 매수·매도를 권유하거나 투자 자문을 제공하는 것이 아니에요."),
                ("자동 생성 정보",
                 "지표는 Binance, alternative.me, CoinMetrics, 미국 연준 경제 데이터(FRED) 등 공개 데이터를 가져와 자동으로 계산하고, 설명 문장은 AI가 작성해요. 데이터 지연·누락·오류나 AI 문장의 오류가 있을 수 있어요."),
                ("과거는 미래를 보장하지 않아요",
                 "점수 계산식은 과거 데이터로 검증했지만, 과거의 결과가 앞으로의 수익을 보장하지 않아요."),
                ("투자 위험",
                 "가상자산은 가격 변동이 매우 크고, 투자 원금의 전부를 잃을 수 있어요. 감당할 수 있는 범위에서만 투자하세요."),
                ("투자 책임",
                 "모든 투자 판단과 그 결과의 책임은 이용자 본인에게 있어요. Prospero와 개발자는 이 앱의 정보를 이용해 생긴 손실에 책임지지 않아요. 필요하면 자격 있는 전문가와 상담하세요."),
            ]
        }
        return [
            ("For information only",
             "Prospero's scores, signals (buy, hold, sell, and so on) and AI analysis summarize market indicators with a fixed formula. They are not a recommendation to buy or sell any asset and are not investment advice."),
            ("Generated automatically",
             "Indicators are calculated automatically from public data such as Binance, alternative.me, CoinMetrics and the Federal Reserve Economic Data (FRED), and the explanations are written by AI. Data can be delayed, missing or wrong, and AI text can contain errors."),
            ("Past results don't guarantee the future",
             "The scoring formula was tested on historical data, but past results do not guarantee future returns."),
            ("Investment risk",
             "Crypto assets are highly volatile and you can lose all of the money you invest. Only invest what you can afford to lose."),
            ("Your responsibility",
             "You are solely responsible for your investment decisions and their results. Prospero and its developer are not liable for any loss arising from use of this app. Consult a qualified professional if needed."),
        ]
    }
}

/// 화면 하단 짧은 면책 문구 + '자세히'
struct InvestmentDisclaimerNote: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    @State private var showFull = false

    private var kor: Bool { selectedLanguage == "KOR" }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(InvestmentDisclaimerText.short(kor: kor))
                .font(PFont.caption)
                .foregroundColor(theme.tertiaryText)
                .lineSpacing(3)
                .fixedSize(horizontal: false, vertical: true)
            Button(kor ? "투자 유의사항 자세히" : "Read the full disclaimer") { showFull = true }
                .font(.system(size: 12.5, weight: .medium))
                .foregroundColor(theme.secondaryText)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 22)
        .sheet(isPresented: $showFull) {
            InvestmentDisclaimerSheet()
                .environmentObject(theme)
        }
    }
}

/// 전체 면책 고지
struct InvestmentDisclaimerSheet: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    @Environment(\.dismiss) private var dismiss

    private var kor: Bool { selectedLanguage == "KOR" }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    ForEach(InvestmentDisclaimerText.sections(kor: kor), id: \.0) { title, body in
                        VStack(alignment: .leading, spacing: 7) {
                            Text(title)
                                .font(.system(size: 16, weight: .semibold))
                                .foregroundColor(theme.primaryText)
                            Text(body)
                                .font(PFont.body)
                                .foregroundColor(theme.secondaryText)
                                .lineSpacing(4)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                }
                .padding(22)
            }
            .background(theme.appBackground.ignoresSafeArea())
            .navigationTitle(InvestmentDisclaimerText.title(kor: kor))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button(kor ? "닫기" : "Done") { dismiss() }
                }
            }
        }
    }
}
