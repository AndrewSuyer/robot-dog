import XCTest

@testable import FengmaProtocol

final class DeepLinkTests: XCTestCase {
    func testAcceptsOnlyAHomeNetworkLaptop() {
        let good = "http://192.168.1.59:8000/phone?key=abc"
        let enc = good.addingPercentEncoding(withAllowedCharacters: .alphanumerics)!
        XCTAssertEqual(DeepLink.laptopURL(from: "robodog://laptop?url=\(enc)"), good)
        XCTAssertEqual(DeepLink.laptopURL(from: "robodog://laptop?url=https%3A%2F%2F10.0.0.7%3A8000%2Fphone%3Fkey%3Dk"), "https://10.0.0.7:8000/phone?key=k")
        XCTAssertNotNil(DeepLink.laptopURL(from: "robodog://laptop?url=http%3A%2F%2Fmy-laptop.local%3A8000%2Fphone"))
        XCTAssertNotNil(DeepLink.laptopURL(from: "robodog://laptop?url=http%3A%2F%2F172.20.1.2%2Fphone"))
        for bad in [
            "robodog://laptop?url=http%3A%2F%2Fevil.example%2Fphone",  // the internet
            "robodog://laptop?url=http%3A%2F%2F8.8.8.8%2Fphone",
            "robodog://laptop?url=http%3A%2F%2F172.32.0.1%2Fphone",  // just outside 172.16/12
            "robodog://laptop?url=javascript%3Aalert(1)",
            "robodog://laptop?url=file%3A%2F%2F%2Fetc%2Fpasswd",
            "robodog://laptop?url=http%3A%2F%2F192.168.1.5%2Fadmin",  // not the phone page
            "robodog://other?url=http%3A%2F%2F192.168.1.5%2Fphone",
            "https://laptop?url=http%3A%2F%2F192.168.1.5%2Fphone",
            "robodog://laptop",
        ] {
            XCTAssertNil(DeepLink.laptopURL(from: bad), bad)
        }
    }
}
