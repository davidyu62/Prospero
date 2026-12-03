//
//  InterstitialAdManager.swift
//  Prospero
//
//  AI 탭 진입 시 표시하는 전면(Interstitial) 광고.
//  쿨다운 없이 진입할 때마다 표시를 시도하고, 광고가 닫히면 진입을 허용한다.
//  광고가 준비되지 않았으면 콘텐츠 진입을 막지 않고 즉시 진입시킨다.
//

import Foundation
import SwiftUI
import GoogleMobileAds

/// 전면 광고 매니저 - AI 탭 진입 시마다 광고 노출
@MainActor
final class InterstitialAdManager: NSObject {
    static let shared = InterstitialAdManager()

    private var interstitialAd: GADInterstitialAd?

    // 전면 광고 단위 ID
    #if DEBUG
    private let adUnitID = "ca-app-pub-3940256099942544/4411468910" // Google 테스트 전면 광고 ID
    #else
    // AdMob 전면 광고 단위 AI_Advisor (AI 탭 진입 시 노출)
    private let adUnitID = "ca-app-pub-4332007596408909/3581087089"
    #endif

    // 로드 진행 중 여부 (중복 로드 방지)
    private var isLoading = false

    // 광고가 닫힌 뒤 실행할 콜백 (예: AI 탭으로 진입)
    private var onFinish: (() -> Void)?

    private override init() {
        super.init()
    }

    /// 광고 미리 로드 (앱 시작 시 및 광고 표시 후 호출)
    func loadAd() {
        // 이미 로드됐거나 로드 중이면 중복 요청하지 않음
        guard interstitialAd == nil, !isLoading else { return }
        isLoading = true

        Task {
            defer { isLoading = false }
            do {
                let ad = try await GADInterstitialAd.load(
                    withAdUnitID: adUnitID,
                    request: GADRequest()
                )
                ad.fullScreenContentDelegate = self
                interstitialAd = ad
                print("AdMob: 전면 광고 로드 성공")
            } catch {
                print("AdMob: 전면 광고 로드 실패 - \(error.localizedDescription)")
            }
        }
    }

    /// 광고 표시 - 광고가 닫히면 onFinish 호출.
    /// 광고 미로드/루트 뷰컨트롤러 없음이면 즉시 onFinish 호출 후 재로드 시도(진입 차단 안 함).
    func showAd(onFinish: @escaping () -> Void) {
        guard let interstitialAd = interstitialAd else {
            print("AdMob: 전면 광고가 아직 로드되지 않음")
            onFinish()
            loadAd()
            return
        }

        guard let rootVC = UIApplication.shared.connectedScenes
            .compactMap({ $0 as? UIWindowScene })
            .flatMap({ $0.windows })
            .first(where: { $0.isKeyWindow })?
            .rootViewController else {
            print("AdMob: rootViewController를 찾을 수 없음")
            onFinish()
            loadAd()
            return
        }

        // 광고가 닫힐 때 진입시키기 위해 콜백 보관
        self.onFinish = onFinish

        // 이미 표시 중인 화면(시트 등)이 있으면 최상단 뷰컨트롤러에서 표시
        var presenter = rootVC
        while let presented = presenter.presentedViewController {
            presenter = presented
        }
        interstitialAd.present(fromRootViewController: presenter)

        // 광고는 1회용이므로 비우고 다음 진입을 위해 선로드
        self.interstitialAd = nil
        loadAd()
    }

    /// 보관한 콜백을 한 번만 실행 (중복 호출 방지)
    private func finish() {
        let callback = onFinish
        onFinish = nil
        callback?()
    }
}

extension InterstitialAdManager: GADFullScreenContentDelegate {
    /// 광고가 닫히면 보관한 콜백 실행(AI 진입)
    nonisolated func adDidDismissFullScreenContent(_ ad: GADFullScreenPresentingAd) {
        Task { @MainActor in
            self.finish()
        }
    }

    /// 광고 표시 실패 시에도 사용자가 갇히지 않도록 진입 콜백 실행
    nonisolated func ad(_ ad: GADFullScreenPresentingAd, didFailToPresentFullScreenContentWithError error: Error) {
        Task { @MainActor in
            print("AdMob: 전면 광고 표시 실패 - \(error.localizedDescription)")
            self.finish()
        }
    }
}
