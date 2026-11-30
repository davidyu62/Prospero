//
//  AppColors.swift
//  Prospero
//
//  앱 전역 색상 팔레트 — "시장 기압계(Market barometer)" 디자인.
//  다크: 폭풍 바다(Tempest) 슬레이트 + 황동(Brass) 바늘.
//  라이트: 차트 용지(Chart paper) + 잉크.
//

import SwiftUI

extension Color {
    /// 0xRRGGBB 정수로 색 생성
    init(hex: UInt32, opacity: Double = 1) {
        self.init(
            red: Double((hex >> 16) & 0xFF) / 255,
            green: Double((hex >> 8) & 0xFF) / 255,
            blue: Double(hex & 0xFF) / 255,
            opacity: opacity
        )
    }
}

// MARK: - Dark Theme Colors (Tempest)
extension Color {
    // 다크 테마 배경
    static let darkBackground = Color(hex: 0x12202B)        // Tempest
    static let darkCardBackground = Color(hex: 0x1A2C39)    // Squall
    static let darkAccentBackground = Color(hex: 0x223747)  // Squall 위 눌림/트랙
    static let darkHairline = Color(hex: 0x2B4252)          // Isobar

    // 라이트 테마 배경
    static let lightBackground = Color(hex: 0xEDF1F0)       // Chart paper
    static let lightCardBackground = Color(hex: 0xFAFCFB)
    static let lightAccentBackground = Color(hex: 0xE1E8E7)
    static let lightHairline = Color(hex: 0xD2DBDA)

    // 다크 테마 텍스트
    static let darkPrimaryText = Color(hex: 0xE8EFF1)       // Foam
    static let darkSecondaryText = Color(hex: 0x93A9B5)     // Mist
    static let darkTertiaryText = Color(hex: 0x6F8794)      // Fog
    static let darkDisabledText = Color(hex: 0x4A6170)

    // 라이트 테마 텍스트
    static let lightPrimaryText = Color(hex: 0x13232D)      // Ink
    static let lightSecondaryText = Color(hex: 0x4E6470)
    static let lightTertiaryText = Color(hex: 0x6E828C)
    static let lightDisabledText = Color(hex: 0xB4C2C6)

    // 상태 색상 (테마 공용 중간값 — 텍스트엔 ThemeManager의 테마별 값 사용 권장)
    static let successColor = Color(hex: 0x4DAF82)          // 상승·우호
    static let warningColor = Color(hex: 0xE5843A)          // 주의
    static let dangerColor = Color(hex: 0xDD5A48)           // 하락·위험
    static let calmColor = Color(hex: 0xC4B48A)             // 중립 (형광 노랑 대신 모래색)
    static let accentColor = Color(hex: 0xC8A25C)           // Brass (다크)
    static let accentColorLight = Color(hex: 0x87651F)      // Brass (라이트, 대비 확보)
}
