# Hardware photos

Originals (`IMG_*.HEIC`) are from the owner's iPhone, 2026-12-22. The `.jpg` files are
1600 px copies made with `heif-dec` + `magick -auto-orient -resize 1600x1600`, so they can be
viewed anywhere.

| JPG | Original | Shows | Findings |
|---|---|---|---|
| remote-front.jpg | IMG_4595 | "THUNDER" remote, front | All 22 key labels readable (see atlas dossier §0) |
| dashcam-manual-cover-qr.jpg | IMG_4596 | Dash cam manual cover | QR → `https://www.6zhentan.com/app/d0001/index.html` → **Viidure** app (`com.vidure.app`); "长按下键打开机器热点" = **long-press DOWN** opens the hotspot; SSID XC201 / 12345678 |
| dog-belly.jpg | IMG_4598 | Dog underside | Power button, battery door (1 screw), speaker grille, "QC 02" sticker; no model label |
| dog-battery.jpg | IMG_4599 | Dog battery | **18650 Li-ion 1200 mAh 3.7 V 4.44 Wh**, 2-pin plug with red/black leads |
| remote-back-battery.jpg | IMG_4600 | Remote battery bay | **2 × AA** (settles AA vs AAA) |
| H16-nRF-screenshot.PNG | (screenshot) | nRF Connect showing the laptop's beacon | Data string matches what `ble-beacon` printed: the laptop's broadcast is on the air |
| dashcam-menu-1..4.jpg | H18-M-screen-1..4 | Dash cam settings menu, all 4 pages | No Wi-Fi / USB / PC-camera item; "No card" icon in the status bar. Made with `magick -auto-orient -resize 1400x1400` |
| action-cam-{front,back,left,right,top,bottom}.jpg | same names .HEIC | Action cam, all sides | micro-USB + microSD only, **no HDMI**; buttons mode/OK/◀▶; battery "LDL" |
| action-cam-{4k,A,mic,video}-mode.jpg | same names .HEIC | Action cam screen in each mode | Video 4K, photo 12M "A", voice recorder, playback "No Card" |
| dash-cam-{front,back,top,bottom}.jpg | same names .HEIC | Dash cam, all sides | Bottom: TF slot, **AV jack**, USB-C; two cabin lenses with IR LEDs |

The 2026-12-23 JPGs were made with `magick -auto-orient -resize 1000x1000 -quality 80`.
