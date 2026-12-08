import UIKit
import WebKit
import Capacitor
import DeclaredAgeRange

// The site is the app, so a swipe from the left edge goes back a page, like any iOS app.
class MainViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        webView?.allowsBackForwardNavigationGestures = true
    }
}

// Yearnly is for adults. Where a state law makes the App Store share a person's age range,
// the app asks for it before the site loads, with one gate at 18 (ADR 0024, #380).
// The range stays on this phone: it's never stored or sent.
enum AgeCheckResult {
    case open, underage, unconfirmed
}

@MainActor
func checkAge(in viewController: UIViewController) async -> AgeCheckResult {
    // Apple says whether the law applies from iOS 26.2. Before that, or when Apple can't say,
    // the sign-up attestation applies, as it always has, so an error never locks out people
    // the law doesn't cover.
    guard #available(iOS 26.2, *) else { return .open }
    guard let eligible = try? await AgeRangeService.shared.isEligibleForAgeFeatures, eligible else {
        return .open
    }
    // The law applies, so the app opens only on a shared range of 18 or over.
    do {
        switch try await AgeRangeService.shared.requestAgeRange(ageGates: 18, nil, nil, in: viewController) {
        case .sharing(let range):
            // With one gate at 18, an adult's range starts at 18 and a minor's ends below 18. A range
            // that says neither stays closed with Try again, as on Android.
            if let lower = range.lowerBound, lower >= 18 { return .open }
            if let upper = range.upperBound, upper < 18 { return .underage }
            return .unconfirmed
        case .declinedSharing:
            return .unconfirmed
        @unknown default:
            return .unconfirmed
        }
    } catch {
        return .unconfirmed
    }
}

class AgeCheckViewController: UIViewController {
    private enum Screen { case underage, unconfirmed }

    private let onOpen: () -> Void
    private let spinner = UIActivityIndicatorView(style: .medium)
    private let message = UILabel()
    private var started = false
    private lazy var tryAgain: UIButton = {
        // The same white outline as the offline page's Try again (mobile/www/index.html).
        var style = UIButton.Configuration.plain()
        style.title = "Try again"
        style.baseForegroundColor = .white
        style.cornerStyle = .capsule
        style.background.strokeColor = .white
        style.background.strokeWidth = 2
        style.contentInsets = NSDirectionalEdgeInsets(top: 12, leading: 24, bottom: 12, trailing: 24)
        return UIButton(configuration: style, primaryAction: UIAction { [weak self] _ in self?.run() })
    }()

    init(onOpen: @escaping () -> Void) {
        self.onOpen = onOpen
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("The scene delegate builds this in code.")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        // Plain black, like the launch screen and the offline page.
        view.backgroundColor = .black
        spinner.color = .white
        message.textColor = .white
        message.font = .preferredFont(forTextStyle: .body)
        message.adjustsFontForContentSizeCategory = true
        message.numberOfLines = 0
        let stack = UIStackView(arrangedSubviews: [spinner, message, tryAgain])
        stack.axis = .vertical
        stack.alignment = .leading
        stack.spacing = 16
        // Centered when it fits. At the largest text sizes it scrolls, so Try again stays reachable.
        let scroll = UIScrollView()
        scroll.translatesAutoresizingMaskIntoConstraints = false
        stack.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(scroll)
        scroll.addSubview(stack)
        let area = view.safeAreaLayoutGuide
        let content = scroll.contentLayoutGuide
        let frame = scroll.frameLayoutGuide
        let fit = content.heightAnchor.constraint(equalTo: frame.heightAnchor)
        fit.priority = .defaultLow
        NSLayoutConstraint.activate([
            scroll.topAnchor.constraint(equalTo: area.topAnchor),
            scroll.bottomAnchor.constraint(equalTo: area.bottomAnchor),
            scroll.leadingAnchor.constraint(equalTo: area.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: area.trailingAnchor),
            content.widthAnchor.constraint(equalTo: frame.widthAnchor),
            content.heightAnchor.constraint(greaterThanOrEqualTo: frame.heightAnchor),
            fit,
            stack.leadingAnchor.constraint(equalTo: content.leadingAnchor, constant: 24),
            stack.trailingAnchor.constraint(equalTo: content.trailingAnchor, constant: -24),
            stack.topAnchor.constraint(greaterThanOrEqualTo: content.topAnchor, constant: 24),
            stack.bottomAnchor.constraint(lessThanOrEqualTo: content.bottomAnchor, constant: -24),
            stack.centerYAnchor.constraint(equalTo: content.centerYAnchor),
        ])
        show(nil)
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        // Apple's age prompt needs a view controller on screen, so the check starts here, once.
        guard !started else { return }
        started = true
        run()
    }

    private func run() {
        show(nil)
        Task { [weak self] in
            guard let self else { return }
            switch await checkAge(in: self) {
            case .open: self.onOpen()
            case .underage: self.show(.underage)
            case .unconfirmed: self.show(.unconfirmed)
            }
        }
    }

    private func show(_ screen: Screen?) {
        if screen == nil { spinner.startAnimating() } else { spinner.stopAnimating() }
        spinner.isHidden = screen != nil
        message.isHidden = screen == nil
        tryAgain.isHidden = screen != .unconfirmed
        switch screen {
        case nil:
            message.text = nil
        case .underage?:
            message.text = "Yearnly is for adults 18 and over. Your Apple Account's age range is under 18, so the app can't open."
        case .unconfirmed?:
            message.text = "We couldn't confirm your age. Yearnly is for adults 18 and over, so where the law requires it, the app asks your Apple Account for your age range first. Only the range is shared, and it stays on this iPhone. If you chose not to share it, you can change that in Settings, then tap Try again."
        }
    }
}

class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }

        let window = UIWindow(windowScene: windowScene)
        self.window = window
        // The age check comes first, and the site loads only once it passes (ADR 0024).
        window.rootViewController = AgeCheckViewController { [weak window] in
            window?.rootViewController = MainViewController()
        }
        window.makeKeyAndVisible()

        SceneDelegateProxy.shared.scene(scene, willConnectTo: session, options: connectionOptions)
    }

    // The app has no URL schemes or associated domains, so no links reach these today. If push
    // (#261) or universal links add some, hold them until MainViewController exists (ADR 0024).

    func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {
        SceneDelegateProxy.shared.scene(scene, openURLContexts: URLContexts)
    }

    func scene(_ scene: UIScene, continue userActivity: NSUserActivity) {
        SceneDelegateProxy.shared.scene(scene, continue: userActivity)
    }
}
