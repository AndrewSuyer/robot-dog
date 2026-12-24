// The laptop's phone page (`robodog web --phone`) inside the app: video, map, tricks, voice.
// Paste the link the laptop prints (it contains the access key).
import SwiftUI
import WebKit

enum LaptopLink {
    /// The page link, e.g. http://192.168.1.59:8000/phone?key=abc
    static func page(from link: String) -> URL? {
        guard let url = URL(string: link.trimmingCharacters(in: .whitespaces)),
            url.scheme?.hasPrefix("http") == true, url.host != nil
        else { return nil }
        return url
    }

    /// The same laptop's MJPEG video stream, with the same access key.
    static func video(from link: String) -> URL? {
        guard let page = page(from: link), var parts = URLComponents(url: page, resolvingAgainstBaseURL: false)
        else { return nil }
        parts.path = "/video.mjpg"
        // a phone-sized stream (the laptop shrinks it): less to send, so less delay
        parts.queryItems = (parts.queryItems ?? []) + [URLQueryItem(name: "w", value: "1280")]
        return parts.url
    }
}

struct LaptopView: View {
    @Binding var laptopLink: String
    @State private var draft = ""

    var body: some View {
        VStack(spacing: 8) {
            HStack {
                TextField("Laptop link (http://…/phone?key=…)", text: $draft)
                    .textFieldStyle(.roundedBorder)
                    .keyboardType(.URL)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                Button("Open") { laptopLink = draft }
            }
            .padding(.horizontal)
            if let url = LaptopLink.page(from: laptopLink) {
                WebPage(url: url)
            } else {
                Spacer()
                Text("On the laptop run\n`uv run robodog web --phone`\nand paste the link it prints here.")
                    .multilineTextAlignment(.center).foregroundStyle(.secondary)
                Spacer()
            }
        }
        .onAppear { draft = laptopLink }
    }
}

struct WebPage: UIViewRepresentable {
    let url: URL

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        let view = WKWebView(frame: .zero, configuration: config)
        view.isOpaque = false
        view.backgroundColor = .black
        view.load(URLRequest(url: url))
        return view
    }

    func updateUIView(_ view: WKWebView, context: Context) {
        if view.url?.host != url.host || view.url?.port != url.port { view.load(URLRequest(url: url)) }
    }
}

/// An MJPEG stream shown the simplest way that works on iOS: an <img> in a web view.
struct WebImage: UIViewRepresentable {
    let url: URL

    func makeUIView(context: Context) -> WKWebView {
        let view = WKWebView()
        view.isOpaque = false
        view.backgroundColor = .black
        view.scrollView.isScrollEnabled = false
        load(view)
        return view
    }

    func updateUIView(_ view: WKWebView, context: Context) {}

    private func load(_ view: WKWebView) {
        let html = """
            <meta name=viewport content="width=device-width,initial-scale=1">
            <body style="margin:0;background:#000"><img src="\(url.absoluteString)"
            style="width:100%;height:100vh;object-fit:contain"></body>
            """
        view.loadHTMLString(html, baseURL: url)
    }
}
