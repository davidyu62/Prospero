//
//  ThemeManager.swift
//  Prospero
//
//  앱 테마 관리 - Dark / Light
//

import SwiftUI
import Combine

enum AppTheme: String, CaseIterable {
    case dark = "dark"
    case light = "light"
    
    var displayName: String {
        switch self {
        case .dark: return "Dark"
        case .light: return "Light"
        }
    }
    
    var displayNameKOR: String {
        switch self {
        case .dark: return "다크"
        case .light: return "라이트"
        }
    }
}

@MainActor
final class ThemeManager: ObservableObject {
    static let shared = ThemeManager()

    @AppStorage("appTheme") var theme: AppTheme = .dark {
        didSet { objectWillChange.send() }
    }

    private init() {}

    // MARK: - Background Colors
    var appBackground: Color {
        switch theme {
        case .dark: return .darkBackground
        case .light: return .lightBackground
        }
    }

    var cardBackground: Color {
        switch theme {
        case .dark: return .darkCardBackground
        case .light: return .lightCardBackground
        }
    }

    var cardIconBackground: Color {
        switch theme {
        case .dark: return .darkAccentBackground
        case .light: return .lightAccentBackground
        }
    }

    // MARK: - Text Colors
    var primaryText: Color {
        switch theme {
        case .dark: return .darkPrimaryText
        case .light: return .lightPrimaryText
        }
    }

    var secondaryText: Color {
        switch theme {
        case .dark: return .darkSecondaryText
        case .light: return .lightSecondaryText
        }
    }

    var tertiaryText: Color {
        switch theme {
        case .dark: return .darkTertiaryText
        case .light: return .lightTertiaryText
        }
    }

    var quaternaryText: Color {
        switch theme {
        case .dark: return .darkDisabledText
        case .light: return .lightDisabledText
        }
    }

    /// Fear & Greed indicator dot, tab bar unselected - needs contrast on both themes
    var indicatorColor: Color {
        switch theme {
        case .dark: return .white
        case .light: return .white
        }
    }

    /// Tab bar / bottom nav background
    var tabBarBackground: Color {
        switch theme {
        case .dark: return .darkBackground
        case .light: return .lightBackground
        }
    }

    // MARK: - Lines & Accent

    /// 표면 테두리·행 구분선
    var hairline: Color {
        switch theme {
        case .dark: return .darkHairline
        case .light: return .lightHairline
        }
    }

    /// Brass — 기압계 바늘·선택 상태
    var accent: Color {
        switch theme {
        case .dark: return .accentColor
        case .light: return .accentColorLight
        }
    }

    // MARK: - Signal Colors (텍스트 대비를 위해 테마별로 조정)

    var bull: Color { theme == .dark ? Color(hex: 0x5DBB8F) : Color(hex: 0x2B7F59) }
    var bear: Color { theme == .dark ? Color(hex: 0xE2604F) : Color(hex: 0xB93D2C) }
    var caution: Color { theme == .dark ? Color(hex: 0xEC8D3F) : Color(hex: 0xB45E17) }
    var calm: Color { theme == .dark ? Color(hex: 0xCDBF98) : Color(hex: 0x857547) }

    /// 행을 눌렀을 때 배경
    var pressedBackground: Color {
        switch theme {
        case .dark: return Color.white.opacity(0.05)
        case .light: return Color.black.opacity(0.04)
        }
    }

    // MARK: - Gradient (레거시 — 새 디자인은 그라데이션을 쓰지 않음)
    var primaryGradient: LinearGradient {
        LinearGradient(colors: [accent, accent], startPoint: .leading, endPoint: .trailing)
    }

    // MARK: - Component Styling
    /// 새 디자인은 그림자 대신 헤어라인으로 표면을 구분한다.
    var cardShadow: Color { .clear }

    var cardBorderColor: Color { hairline }

    /// 표면 코너 반지름 (계층별: 다이얼 24 · 목록 20 · 내부 칩 10)
    var cardCornerRadius: CGFloat { 20 }

    /// 버튼 코너 반지름
    var buttonCornerRadius: CGFloat { 12 }

    /// 기본 간격
    var standardSpacing: CGFloat { 16 }
}
