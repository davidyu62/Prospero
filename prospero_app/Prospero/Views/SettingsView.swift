//
//  SettingsView.swift
//  Prospero
//
//  Created on $(date)
//

import SwiftUI
import UIKit

struct SettingsView: View {
    @EnvironmentObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    @State private var showLanguageSelection = false
    @State private var showThemeSelection = false
    @State private var showDisclaimer = false
    @Environment(\.openURL) private var openURL

    // 공개 웹 페이지 (App Store Connect 등록 URL과 동일)
    private let privacyPolicyURL = URL(string: "https://davidyu62.github.io/privacy-policy.html")!
    private let siteURL = URL(string: "https://davidyu62.github.io/")!

    private var appVersion: String {
        let v = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "-"
        let b = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "-"
        return "\(v) (\(b))"
    }
    
    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }
    
    private var themeDisplayValue: String {
        selectedLanguage == "KOR" ? theme.theme.displayNameKOR : theme.theme.displayName
    }
    
    private var kor: Bool { selectedLanguage == "KOR" }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                ScreenHeader(theme: theme)

                SectionTitle(theme: theme, title: kor ? "화면" : "Display")
                    .padding(.top, 22)
                    .padding(.bottom, 10)

                SettingsSection(theme: theme) {
                    SettingsRow(theme: theme, icon: "circle.lefthalf.filled", title: localization.settings("Theme"), value: themeDisplayValue) {
                        showThemeSelection = true
                    }
                    SettingsRow(theme: theme, icon: "globe", title: localization.settings("Language"), value: localization.settings(selectedLanguage)) {
                        showLanguageSelection = true
                    }
                }

                // 데이터 갱신 안내
                Text(kor ? "지표는 매일 오후 1시(KST, UTC 04:00)에 갱신되고, AI 분석은 5분 뒤에 준비돼요."
                         : "Readings refresh daily at 04:00 UTC. The AI analysis is ready five minutes later.")
                    .font(PFont.caption)
                    .foregroundColor(theme.tertiaryText)
                    .lineSpacing(3)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.horizontal, 22)
                    .padding(.top, 12)

                // 정보: 투자 유의사항, 개인정보처리방침, 이용약관·문의
                SectionTitle(theme: theme, title: kor ? "정보" : "About")
                    .padding(.top, 28)
                    .padding(.bottom, 10)

                SettingsSection(theme: theme) {
                    SettingsRow(theme: theme, icon: "exclamationmark.shield", title: kor ? "투자 유의사항" : "Investment disclaimer") {
                        showDisclaimer = true
                    }
                    SettingsRow(theme: theme, icon: "hand.raised", title: kor ? "개인정보처리방침" : "Privacy policy") {
                        openURL(privacyPolicyURL)
                    }
                    SettingsRow(theme: theme, icon: "doc.text", title: kor ? "이용약관 · 문의" : "Terms & contact") {
                        openURL(siteURL)
                    }
                }

                Text((kor ? "버전 " : "Version ") + appVersion)
                    .font(PFont.caption)
                    .foregroundColor(theme.tertiaryText)
                    .padding(.horizontal, 22)
                    .padding(.top, 12)
                    .padding(.bottom, 28)
            }
        }
        .scrollIndicators(.hidden)
        .background(theme.appBackground.ignoresSafeArea())
        .sheet(isPresented: $showLanguageSelection) {
            LanguageSelectionView(selectedLanguage: $selectedLanguage)
                .environmentObject(theme)
        }
        .sheet(isPresented: $showThemeSelection) {
            ThemeSelectionView(theme: theme)
        }
        .sheet(isPresented: $showDisclaimer) {
            InvestmentDisclaimerSheet()
                .environmentObject(theme)
        }
    }
}

// MARK: - Settings Section
/// 행들을 하나의 표면으로 묶고 사이에 구분선을 넣는다.
struct SettingsSection<Content: View>: View {
    @ObservedObject var theme: ThemeManager
    let content: Content

    init(theme: ThemeManager, @ViewBuilder content: () -> Content) {
        self.theme = theme
        self.content = content()
    }

    var body: some View {
        ReadingGroup(theme: theme) { content }
    }
}

// MARK: - Settings Row
struct SettingsRow: View {
    @ObservedObject var theme: ThemeManager
    let icon: String
    let title: String
    let value: String?
    let action: () -> Void

    init(theme: ThemeManager, icon: String, title: String, value: String? = nil, action: @escaping () -> Void) {
        self.theme = theme
        self.icon = icon
        self.title = title
        self.value = value
        self.action = action
    }

    var body: some View {
        Button(action: action) {
            HStack(spacing: 14) {
                Image(systemName: icon)
                    .font(.system(size: 17))
                    .foregroundColor(theme.secondaryText)
                    .frame(width: 24)

                Text(title)
                    .font(PFont.rowTitle)
                    .foregroundColor(theme.primaryText)

                Spacer()

                if let value = value {
                    Text(value)
                        .font(PFont.body)
                        .foregroundColor(theme.secondaryText)
                }

                Image(systemName: "chevron.right")
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundColor(theme.tertiaryText)
            }
            .padding(.horizontal, 18)
            .padding(.vertical, 15)
            .contentShape(Rectangle())
        }
        .buttonStyle(PressableStyle(theme: theme))
    }
}

// MARK: - Theme Selection View
struct ThemeSelectionView: View {
    @Environment(\.dismiss) var dismiss
    @ObservedObject var theme: ThemeManager
    @AppStorage("selectedLanguage") private var selectedLanguage: String = "ENG"
    
    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }
    
    var body: some View {
        NavigationView {
            List {
                ThemeOptionRow(
                    themeOption: .dark,
                    displayName: localization.settings("Dark"),
                    isSelected: theme.theme == .dark
                ) {
                    theme.theme = .dark
                    dismiss()
                }
                
                ThemeOptionRow(
                    themeOption: .light,
                    displayName: localization.settings("Light"),
                    isSelected: theme.theme == .light
                ) {
                    theme.theme = .light
                    dismiss()
                }
            }
            .navigationTitle(localization.settings("Theme"))
            .navigationBarTitleDisplayMode(.inline)
            .scrollContentBackground(.hidden)
            .background(theme.appBackground)
            .toolbar {
                ToolbarItem(placement: .navigationBarTrailing) {
                    Button(localization.common("Done")) {
                        dismiss()
                    }
                }
            }
        }
        .tint(theme.accent)
        .preferredColorScheme(theme.theme == .dark ? .dark : .light)
    }
}

// MARK: - Theme Option Row
struct ThemeOptionRow: View {
    let themeOption: AppTheme
    let displayName: String
    let isSelected: Bool
    let action: () -> Void
    
    var body: some View {
        Button(action: action) {
            HStack {
                Text(displayName)
                    .font(.system(size: 16))
                    .foregroundColor(.primary)
                
                Spacer()
                
                if isSelected {
                    Image(systemName: "checkmark")
                        .font(.system(size: 16, weight: .semibold))
                        .foregroundStyle(.tint)
                }
            }
        }
    }
}

// MARK: - Language Selection View
struct LanguageSelectionView: View {
    @Environment(\.dismiss) var dismiss
    @EnvironmentObject var theme: ThemeManager
    @Binding var selectedLanguage: String
    
    private var localization: Localization {
        Localization.shared.language = selectedLanguage
        return Localization.shared
    }
    
    var body: some View {
        NavigationView {
            List {
                LanguageOptionRow(
                    language: localization.settings("ENG"),
                    languageCode: "ENG",
                    isSelected: selectedLanguage == "ENG",
                    action: {
                        selectedLanguage = "ENG"
                        dismiss()
                    }
                )
                
                LanguageOptionRow(
                    language: localization.settings("KOR"),
                    languageCode: "KOR",
                    isSelected: selectedLanguage == "KOR",
                    action: {
                        selectedLanguage = "KOR"
                        dismiss()
                    }
                )
            }
            .navigationTitle(localization.settings("Language"))
            .navigationBarTitleDisplayMode(.inline)
            .scrollContentBackground(.hidden)
            .background(theme.appBackground)
            .toolbar {
                ToolbarItem(placement: .navigationBarTrailing) {
                    Button(localization.common("Done")) {
                        dismiss()
                    }
                }
            }
        }
        .tint(theme.accent)
        .preferredColorScheme(theme.theme == .dark ? .dark : .light)
    }
}

// MARK: - Language Option Row
struct LanguageOptionRow: View {
    let language: String
    let languageCode: String
    let isSelected: Bool
    let action: () -> Void
    
    var body: some View {
        Button(action: action) {
            HStack {
                Text(language)
                    .font(.system(size: 16))
                    .foregroundColor(.primary)
                
                Spacer()
                
                if isSelected {
                    Image(systemName: "checkmark")
                        .font(.system(size: 16, weight: .semibold))
                        .foregroundStyle(.tint)
                }
            }
        }
    }
}

#Preview {
    SettingsView()
        .environmentObject(ThemeManager.shared)
}

