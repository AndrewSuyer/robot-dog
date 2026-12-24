// robodog://laptop?url=<the phone link>: the phone web page's "Open in the robodog app"
// button hands the laptop's link (with its access key) to the native app, so nobody types it.
// Any website could open such a link, so only a laptop on the home network is accepted:
// http(s), a private IPv4 address (10.x, 172.16-31.x, 192.168.x) or a .local name, path /phone.
// Plain Kotlin (java.net only) so `just android-test` can check it.
package robodog.fengma

import java.net.URI
import java.net.URLDecoder

object DeepLink {
    fun laptopUrl(link: String): String? {
        val outer = runCatching { URI(link) }.getOrNull() ?: return null
        if (outer.scheme != "robodog" || outer.host != "laptop") return null
        val inner = (outer.rawQuery ?: return null).split("&")
            .firstOrNull { it.startsWith("url=") }?.removePrefix("url=")
            ?.let { URLDecoder.decode(it, "UTF-8") } ?: return null
        val url = runCatching { URI(inner) }.getOrNull() ?: return null
        val host = url.host ?: return null
        if (url.scheme !in setOf("http", "https") || url.path != "/phone" || !isHomeNetwork(host)) return null
        return inner
    }

    fun isHomeNetwork(host: String): Boolean {
        if (host.endsWith(".local")) return true
        val parts = host.split(".")
        if (parts.size != 4) return false
        val n = parts.map { it.toIntOrNull() ?: return false }
        if (n.any { it !in 0..255 }) return false
        return n[0] == 10 || (n[0] == 172 && n[1] in 16..31) || (n[0] == 192 && n[1] == 168)
    }
}
