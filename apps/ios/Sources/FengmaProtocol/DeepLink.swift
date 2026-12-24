// robodog://laptop?url=<the phone link>: the phone web page's "Open in the robodog app"
// button hands the laptop's link (with its access key) to the native app, so nobody types it.
// Any website could open such a link, so only a laptop on the home network is accepted:
// http(s), a private IPv4 address (10.x, 172.16-31.x, 192.168.x) or a .local name, path /phone.
import Foundation

public enum DeepLink {
    public static func laptopURL(from link: String) -> String? {
        guard let outer = URLComponents(string: link), outer.scheme == "robodog", outer.host == "laptop",
            let inner = outer.queryItems?.first(where: { $0.name == "url" })?.value,
            let url = URLComponents(string: inner), let scheme = url.scheme, let host = url.host
        else { return nil }
        guard scheme == "http" || scheme == "https", url.path == "/phone", isHomeNetwork(host) else {
            return nil
        }
        return inner
    }

    static func isHomeNetwork(_ host: String) -> Bool {
        if host.hasSuffix(".local") { return true }
        let parts = host.split(separator: ".").compactMap { Int($0) }
        guard parts.count == 4, host.split(separator: ".").count == 4, parts.allSatisfy({ (0...255).contains($0) })
        else { return false }
        return parts[0] == 10 || (parts[0] == 172 && (16...31).contains(parts[1]))
            || (parts[0] == 192 && parts[1] == 168)
    }
}
