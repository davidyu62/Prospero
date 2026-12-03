//
//  ProsperoUI.swift
//  Prospero
//
//  "시장 기압계" 디자인 시스템 공용 컴포넌트.
//  - PFont: 타입 스케일. 숫자(지표 값)만 New York 세리프 + 고정폭 숫자로 "계기 눈금"처럼 읽히게 한다.
//  - surface(): 그림자 없이 헤어라인으로 구분되는 표면
//  - ScreenHeader / SectionTitle: 탭 공통 헤더·섹션 제목
//  - ReadingRow / ReadingGroup: 지표 목록 행(카드 반복 대신 그룹 목록)
//  - BarometerDial: 공포탐욕 지수·AI 점수 공용 반원 다이얼 (앱의 시그니처 요소)
//

import SwiftUI

// MARK: - 타입 스케일

enum PFont {
    /// 지표 값 — 세리프 + 고정폭 숫자
    static func reading(_ size: CGFloat, weight: Font.Weight = .regular) -> Font {
        .system(size: size, weight: weight, design: .serif).monospacedDigit()
    }
    static let logo = Font.custom("Snell Roundhand", size: 30)
    static let sectionTitle = Font.system(size: 17, weight: .semibold)
    static let rowTitle = Font.system(size: 16, weight: .medium)
    static let body = Font.system(size: 15)
    static let label = Font.system(size: 13, weight: .medium)
    static let caption = Font.system(size: 12)
    static let micro = Font.system(size: 11, weight: .medium)
}

// MARK: - 표면

struct SurfaceModifier: ViewModifier {
    @ObservedObject var theme: ThemeManager
    var radius: CGFloat

    func body(content: Content) -> some View {
        content
            .background(
                RoundedRectangle(cornerRadius: radius, style: .continuous)
                    .fill(theme.cardBackground)
            )
            .overlay(
                RoundedRectangle(cornerRadius: radius, style: .continuous)
                    .strokeBorder(theme.hairline, lineWidth: 0.5)
            )
    }
}

extension View {
    /// 헤어라인 테두리 표면
    func surface(_ theme: ThemeManager, radius: CGFloat = 20) -> some View {
        modifier(SurfaceModifier(theme: theme, radius: radius))
    }
}

/// 눌림 피드백만 주는 버튼 스타일 (행·히어로 공용)
struct PressableStyle: ButtonStyle {
    @ObservedObject var theme: ThemeManager
    var radius: CGFloat = 0

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .background(
                RoundedRectangle(cornerRadius: radius, style: .continuous)
                    .fill(configuration.isPressed ? theme.pressedBackground : Color.clear)
            )
            .animation(.easeOut(duration: 0.12), value: configuration.isPressed)
    }
}

// MARK: - 헤더

/// 탭 공통 헤더: 로고(좌) + 기준 시각(우, 로고 베이스라인 정렬)
struct ScreenHeader: View {
    @ObservedObject var theme: ThemeManager
    var trailing: String = ""

    var body: some View {
        HStack(alignment: .lastTextBaseline) {
            Text("Prospero")
                .font(PFont.logo)
                .foregroundColor(theme.primaryText)
                .accessibilityAddTraits(.isHeader)
            Spacer(minLength: 12)
            if !trailing.isEmpty {
                Text(trailing)
                    .font(PFont.caption)
                    .foregroundColor(theme.secondaryText)
                    .lineLimit(1)
                    .minimumScaleFactor(0.85)
            }
        }
        .padding(.horizontal, 22)
        .padding(.top, 14)
        .padding(.bottom, 8)
    }
}

/// 섹션 제목 (+ 선택적 보조 설명)
struct SectionTitle: View {
    @ObservedObject var theme: ThemeManager
    let title: String
    var note: String? = nil

    var body: some View {
        HStack(alignment: .firstTextBaseline) {
            Text(title)
                .font(PFont.sectionTitle)
                .foregroundColor(theme.primaryText)
                .accessibilityAddTraits(.isHeader)
            Spacer()
            if let note {
                Text(note)
                    .font(PFont.caption)
                    .foregroundColor(theme.tertiaryText)
            }
        }
        .padding(.horizontal, 22)
    }
}

// MARK: - 지표 행

/// 지표 한 줄. 이름·부제(좌) / 세리프 값·변화(우) / 해석 + 30일 미니 추세(아래)
struct ReadingRow: View {
    @ObservedObject var theme: ThemeManager
    let title: String
    let subtitle: String
    let value: String
    var unit: String = ""
    var change: String? = nil
    var changeColor: Color? = nil
    /// 값 옆 상태 점 (매크로 지표의 적정 범위 판단)
    var statusColor: Color? = nil
    var interpretation: IndicatorInterpretation? = nil
    var spark: [Double]? = nil
    /// 추세 실데이터가 없을 때 스파크 자리에 보일 문구 (nil이면 비워 둠: 불러오는 중)
    var sparkPlaceholder: String? = nil
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            VStack(alignment: .leading, spacing: 10) {
                HStack(alignment: .firstTextBaseline, spacing: 12) {
                    VStack(alignment: .leading, spacing: 3) {
                        Text(title)
                            .font(PFont.rowTitle)
                            .foregroundColor(theme.primaryText)
                        Text(subtitle)
                            .font(PFont.caption)
                            .foregroundColor(theme.tertiaryText)
                    }

                    Spacer(minLength: 8)

                    VStack(alignment: .trailing, spacing: 3) {
                        HStack(alignment: .firstTextBaseline, spacing: 6) {
                            if let statusColor {
                                Circle()
                                    .fill(statusColor)
                                    .frame(width: 7, height: 7)
                                    .alignmentGuide(.firstTextBaseline) { d in d[.bottom] + 1 }
                            }
                            Text(value)
                                .font(PFont.reading(22))
                                .foregroundColor(theme.primaryText)
                                .lineLimit(1)
                                .minimumScaleFactor(0.7)
                        }
                        HStack(spacing: 6) {
                            if !unit.isEmpty {
                                Text(unit)
                                    .font(PFont.micro)
                                    .foregroundColor(theme.tertiaryText)
                            }
                            if let change {
                                Text(change)
                                    .font(PFont.micro)
                                    .foregroundColor(changeColor ?? theme.secondaryText)
                            }
                        }
                    }
                }

                if interpretation != nil || spark != nil || sparkPlaceholder != nil {
                    HStack(alignment: .center, spacing: 14) {
                        if let interp = interpretation {
                            HStack(alignment: .firstTextBaseline, spacing: 6) {
                                Image(systemName: interp.sentiment.systemImage)
                                    .font(.system(size: 11, weight: .bold))
                                    .foregroundColor(sentimentColor(interp.sentiment))
                                Text(interp.text)
                                    .font(PFont.label)
                                    .foregroundColor(theme.secondaryText)
                                    .fixedSize(horizontal: false, vertical: true)
                                    .multilineTextAlignment(.leading)
                            }
                        }
                        Spacer(minLength: 0)
                        if let spark, spark.count >= 2 {
                            TrendChartView(values: spark, mode: .spark, height: 26)
                                .frame(width: 84)
                                .accessibilityHidden(true)
                        } else if let sparkPlaceholder {
                            Text(sparkPlaceholder)
                                .font(PFont.micro)
                                .foregroundColor(theme.tertiaryText)
                                .lineLimit(1)
                                .frame(width: 84, height: 26, alignment: .trailing)
                        }
                    }
                }
            }
            .padding(.horizontal, 18)
            .padding(.vertical, 16)
            .contentShape(Rectangle())
        }
        .buttonStyle(PressableStyle(theme: theme))
        .accessibilityElement(children: .combine)
        .accessibilityHint(Text("Opens chart and explanation"))
    }

    private func sentimentColor(_ s: IndicatorSentiment) -> Color {
        switch s {
        case .bullish: return theme.bull
        case .bearish: return theme.bear
        case .warning: return theme.caution
        case .neutral: return theme.secondaryText
        }
    }
}

/// 행들을 하나의 표면으로 묶고 사이에 들여쓴 구분선을 넣는다.
struct ReadingGroup<Content: View>: View {
    @ObservedObject var theme: ThemeManager
    @ViewBuilder let content: Content

    var body: some View {
        VStack(spacing: 0) {
            Group(subviews: content) { subviews in
                ForEach(Array(subviews.enumerated()), id: \.offset) { index, subview in
                    if index > 0 {
                        Rectangle()
                            .fill(theme.hairline)
                            .frame(height: 0.5)
                            .padding(.leading, 18)
                    }
                    subview
                }
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
        .surface(theme)
        .padding(.horizontal, 16)
    }
}

// MARK: - 기압계 다이얼

/// 다이얼의 한 구간 (0~100 스케일)
struct DialZone {
    let range: ClosedRange<Double>
    let color: Color
}

/// 반원 기압계. 구간 띠 + 눈금 + 황동 바늘.
/// 화면 진입 시 바늘이 0에서 값까지 한 번 돌아간다(동작 줄이기 설정 시 생략).
struct BarometerDial: View {
    @ObservedObject var theme: ThemeManager
    let value: Double            // 0...100
    let zones: [DialZone]

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var shown: Double = 0

    private var clamped: Double { min(max(value, 0), 100) }

    var body: some View {
        GeometryReader { geo in
            let w = geo.size.width
            let r = min(w / 2 - 6, geo.size.height - 14)
            let c = CGPoint(x: w / 2, y: r + 6)

            ZStack {
                // 구간 띠 — 현재 값이 속한 구간만 진하게
                ForEach(Array(zones.enumerated()), id: \.offset) { _, zone in
                    let active = zone.range.contains(clamped)
                    Path { p in
                        p.addArc(center: c, radius: r - 5,
                                 startAngle: angle(zone.range.lowerBound + (zone.range.lowerBound == 0 ? 0 : 0.6)),
                                 endAngle: angle(zone.range.upperBound),
                                 clockwise: false)
                    }
                    .stroke(zone.color.opacity(active ? 1 : 0.28),
                            style: StrokeStyle(lineWidth: 9, lineCap: .butt))
                }

                // 눈금 (5 단위, 25마다 긴 눈금)
                Canvas { ctx, _ in
                    for i in 0...20 {
                        let v = Double(i) * 5
                        let major = i % 5 == 0
                        let a = angle(v).radians
                        let outer = r - 15
                        let inner = outer - (major ? 9 : 5)
                        var p = Path()
                        p.move(to: CGPoint(x: c.x + cos(a) * outer, y: c.y + sin(a) * outer))
                        p.addLine(to: CGPoint(x: c.x + cos(a) * inner, y: c.y + sin(a) * inner))
                        ctx.stroke(p, with: .color(major ? theme.secondaryText : theme.tertiaryText.opacity(0.7)),
                                   lineWidth: major ? 1.2 : 0.8)
                    }
                }

                // 눈금 숫자
                ForEach([0, 25, 50, 75, 100], id: \.self) { v in
                    let a = angle(Double(v)).radians
                    let lr = r - 36
                    Text("\(v)")
                        .font(.system(size: 10, weight: .medium, design: .serif).monospacedDigit())
                        .foregroundColor(theme.tertiaryText)
                        .position(x: c.x + cos(a) * lr, y: c.y + sin(a) * lr)
                }

                // 바늘
                Capsule()
                    .fill(theme.accent)
                    .frame(width: 3, height: r - 50)   // 눈금 숫자(r-36) 안쪽에서 멈춰 숫자를 가리지 않게
                    .offset(y: -(r - 50) / 2)
                    .rotationEffect(.degrees(shown / 100 * 180 - 90), anchor: .center)
                    .position(c)
                    .frame(width: w, height: geo.size.height)

                // 허브
                Circle()
                    .fill(theme.accent)
                    .frame(width: 14, height: 14)
                    .overlay(Circle().fill(theme.cardBackground).frame(width: 5, height: 5))
                    .position(c)
            }
        }
        .aspectRatio(2 / 1.08, contentMode: .fit)
        .accessibilityHidden(true)
        .onAppear {
            if reduceMotion {
                shown = clamped
            } else {
                withAnimation(.spring(duration: 1.1, bounce: 0.18).delay(0.15)) { shown = clamped }
            }
        }
        .onChange(of: value) { _, _ in
            if reduceMotion { shown = clamped } else {
                withAnimation(.spring(duration: 0.6, bounce: 0.15)) { shown = clamped }
            }
        }
    }

    /// 0 → 왼쪽(180°), 100 → 오른쪽(360°)
    private func angle(_ v: Double) -> Angle { .degrees(180 + v / 100 * 180) }
}

// MARK: - 신호 색 (공포탐욕·AI 점수 공용)

extension ThemeManager {
    /// 공포탐욕 지수 구간 (0-24 극공포 / 25-44 공포 / 45-55 중립 / 56-75 탐욕 / 76-100 극탐욕)
    var fearGreedZones: [DialZone] {
        [DialZone(range: 0...24, color: bear),
         DialZone(range: 24...44, color: caution),
         DialZone(range: 44...55, color: calm),
         DialZone(range: 55...75, color: bull.opacity(0.75)),
         DialZone(range: 75...100, color: bull)]
    }

    func fearGreedColor(_ value: Int) -> Color {
        switch value {
        case ..<25: return bear
        case 25..<45: return caution
        case 45...55: return calm
        case 56...75: return bull.opacity(0.85)
        default: return bull
        }
    }

    /// AI 점수 구간 (0-21 강력매도 / 22-37 부분매도 / 38-57 보유 / 58-74 매수 / 75-100 강력매수)
    var signalZones: [DialZone] {
        [DialZone(range: 0...21.5, color: bear),
         DialZone(range: 21.5...37.5, color: caution),
         DialZone(range: 37.5...57.5, color: calm),
         DialZone(range: 57.5...74.5, color: bull.opacity(0.75)),
         DialZone(range: 74.5...100, color: bull)]
    }

    func signalColor(forScore score: Double) -> Color {
        switch score {
        case 75...: return bull
        case 58..<75: return bull.opacity(0.85)
        case 38..<58: return calm
        case 22..<38: return caution
        default: return bear
        }
    }

    func signalColor(forKey key: String) -> Color {
        switch key {
        case "strong_buy": return bull
        case "buy": return bull.opacity(0.85)
        case "hold": return calm
        case "partial_sell": return caution
        case "strong_sell": return bear
        default: return secondaryText
        }
    }
}

// MARK: - 해석 성향 아이콘 (이모지 대신 SF Symbol — 팔레트 색을 따르도록)

extension IndicatorSentiment {
    var systemImage: String {
        switch self {
        case .bullish: return "arrow.up.right"
        case .bearish: return "arrow.down.right"
        case .warning: return "exclamationmark.triangle.fill"
        case .neutral: return "arrow.right"
        }
    }
}

// MARK: - 추세 데이터 없음 표시
/// 추세 실데이터가 없을 때 쓰는 문구. 가짜(예시) 추이는 그리지 않는다.
enum HistoryPlaceholder {
    static func text(kor: Bool) -> String { kor ? "데이터 쌓는 중" : "Collecting data" }
    static func detail(kor: Bool) -> String {
        kor ? "추세 데이터를 쌓는 중이에요. 며칠 뒤 다시 확인해 주세요."
            : "We're still collecting trend data. Check back in a few days."
    }
}

/// 큰 추세 그래프 자리 표시. 불러오는 중이면 빈 자리, 불러왔는데 없으면 '데이터 쌓는 중'.
struct TrendPlaceholder: View {
    @ObservedObject var theme: ThemeManager
    let height: CGFloat
    let pending: Bool
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"

    var body: some View {
        ZStack {
            if !pending {
                Text(HistoryPlaceholder.text(kor: selectedLanguage == "KOR"))
                    .font(PFont.micro)
                    .foregroundColor(theme.tertiaryText)
            }
        }
        .frame(maxWidth: .infinity, minHeight: height, maxHeight: height)
    }
}
