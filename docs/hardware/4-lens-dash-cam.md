# "Vehicle Blackbox DVR, 4 Lenses" dash cam: hardware and interface reference

Compiled 2026-12-22 from the owner's manual photos, box photos and open-source reverse-engineering projects.
Nothing in this document has been tested on the owner's unit.

**Confidence labels**

| Label | Meaning |
|---|---|
| **[Confirmed]** | Read directly from the owner's manual or from this product's box |
| **[Sibling]** | Documented on a related camera, not on this one |
| **[Inferred]** | A conclusion drawn from evidence; the reasoning is given |
| **[Unknown]** | Looked for and not found |

---

## 0. Findings on the owner's unit (updated as tests run)

| Date | Test | Result | Meaning |
|---|---|---|---|
| 2026-12-22 | QR code on the manual cover (`photos/dashcam-manual-cover-qr.jpg`, decoded with `zbarimg`) | `https://www.6zhentan.com/app/d0001/index.html`. That page links to **Viidure**: Android `com.vidure.app`, iOS id1489090807, Huawei `com.vii.hmos.lufengzhe` | The camera is a **Viidure-family** device. Try the Viidure `/app/` HTTP API (§7) **first**, before Jieli (§5). Viidure serves several chip vendors, so "Program: JR" may still be Jieli. **[Confirmed app; Inferred protocol]** |
| 2026-12-22 | Manual text next to the QR code | "长按下键打开机器热点" = "**long-press the DOWN key** to open the hotspot". SSID XC201, password 12345678 | Corrects the guess in §3.3, which said Up. **[Confirmed]** |
| 2026-12-22 | Owner | The external wired rear camera **is included** | All four lenses are available. **[Confirmed]** |
| 2026-12-23 | Owner: buttons | Keys are **power, left, M, right, OK** (no Up/Down). Left: nothing. Right: cycles the 3 camera views. M: cycles video/photo/playback; long-press M opens settings. OK: "Prompt. No Card". Long-press of each key: only M does anything | The manual's "long-press DOWN" doesn't map to a key on this unit. **[Confirmed]** |
| 2026-12-23 | Owner: settings menu | No Wi-Fi entry seen | Combined with the manual's "WIFI products download the app (non-WIFI products don't need to)", this unit may be the **non-Wi-Fi variant**. To be settled by `wifi-watch` (H18) and menu photos. **[Inferred]** |
| 2026-12-23 | `cam-probe` | Crashed before scanning: host `nmcli` loaded the dev shell's glibc (`GLIBC_2.43 not found`) | Our bug (fixed: `tools/proc.py`). Says nothing about the camera. **[Confirmed]** |
| 2026-12-23 | Owner: full settings menu (`photos/dashcam-menu-1..4.jpg`) | Resolution, photo resolution, cyclic record, white balance, EV, motion detection, audio, parking wake, date tag, G-sensor, beep, date format, time, auto power-off, language, flicker, screen saver, format, reset, version. **No Wi-Fi, USB or PC-camera item** | Non-Wi-Fi variant **[Confirmed]** |
| 2026-12-23 | `usb-watch` (H19), USB-A to USB-C cord | Camera powers on, no USB menu, **nothing enumerated** | Cable not proven to carry data; retry with the iPhone's proven cable (H23) and with an SD card **[Unknown]** |
| 2026-12-23 | `usb-watch` (H23) with a USB-C cable the owner knows carries data | **Nothing enumerated** | The USB-C port is probably power-only (common on 4-channel dash cams), or USB needs a card **[Inferred]** |
| 2026-12-23 | Owner: Version screen | `7675-M70-8340 20260521 V1.0`; a web search found nothing for this string | Firmware dated 2026-05-21; platform still **[Unknown]** |
| 2026-12-23 | Owner photos (`photos/dash-cam-*.jpg`) | Bottom edge: **TF** (microSD) slot, **AV** 3.5 mm jack, **USB-C**. Front: wide-angle lens + speaker. Back: 2.0\" screen, two cabin lenses with IR LEDs, keys power/◀/M/▶/OK | The **AV jack** may be composite video *out* (would need a 3.5 mm-to-RCA cable + USB composite grabber) or a rear-camera *input* **[Unknown]** |

## 1. Summary for an agent starting cold

1. The camera creates its own Wi-Fi hotspot: name **XC201**, password **12345678**. **[Confirmed]**
2. The main chip is **not confirmed**. The box says "**Program: JR**". In Chinese spec sheets that row usually names the chip platform, and "JR" may stand for **Jieli** (杰理, often machine-translated as "Jerry"). **[Inferred, moderate confidence]**
3. If it is Jieli, live video uses the **CTP protocol on TCP 3333**, which several open-source projects implement (section 5).
4. If not, the next candidates are Generalplus (ports 8080/8081) and the Viidure "/app/" web API (port 80). Section 4 tells them apart in minutes.
5. **Seeing all four lenses at once over Wi-Fi is unproven.** Sibling cameras send one lens at a time, or front and rear as two separate streams.
6. No USB webcam mode is advertised, only "USB-Disk".
7. The internal battery is just 150 mAh, so the camera needs a constant 5 V supply.

---

## 2. Identity and specifications

The box in the [eBay listing](https://www.ebay.com/itm/278198355164) shows exactly the camera drawn in the owner's manual.

| Item | Value | Source |
|---|---|---|
| Name on box | Vehicle Blackbox DVR, 4 Lenses | Box |
| Name on manual | Four-Channel Driving Recorder | Manual |
| Wi-Fi name / password | **XC201 / 12345678** | Manual |
| **Program** | **JR** | Box |
| Layout | "Front + Inside*2 + Rear" | Box |
| Video | "Full HD 1080", H.264 | Box |
| Audio | AAC | Box |
| File format | **MOV** | Box |
| Photos | JPEG, "5 Mega Pixel" | Box |
| Screen | 2 in | Box |
| Memory card | TF (micro SD), **max 64 GB** | Box |
| Battery | Built-in **150 mAh** | Box |
| Power | **5 V / 1 A**, USB Type-C | Box and manual |
| USB function | "USB-Disk" | Box |
| Sensors | G-sensor, microphone | Box |
| Other | Infrared night vision, motion detection, loop recording, power on/off with ignition, PAL/NTSC, 50/60 Hz | Box |

Brand, model number, FCC ID and manufacturer: **[Unknown]**. Searches for "XC201" returned nothing relevant.

**Resolution per lens is not stated.** Two cheap 4-lens listings record 1920x1080 on the front lens but only **640x480** on the left, right and rear ([example 1](https://www.ebay.com/itm/205058478609), [example 2](https://www.ebay.com/itm/306852553660)). Assume the same here until measured. **[Sibling]**

---

## 3. What the manual says [Confirmed]

### 3.1 Parts

| No. | Part | Notes |
|---|---|---|
| 1-5 | OK, Down, Up, Mode/Menu, Power | |
| 6 | Reset hole | Press with a pin to force shutdown |
| 7 | Microphone | |
| 8 | Charging port | Type-C |
| 9 | "Pull back interface" | Input for the external rear camera |
| 10 | Speaker | |
| 11 | "Rear camera" | The main lens on the back of the screen, **facing the road**. The label is a mistranslation |
| 12, 13 | Left and right lenses | On rotating arms, each with four infrared LEDs |
| 14 | TF card slot | |

The fourth lens is a separate wired camera that plugs into port 9. Without it, only three lenses work.

### 3.2 Buttons

| Button | Action |
|---|---|
| Power, 2 s hold | On / off |
| Power, short press | **Infrared lights on / off** |
| OK | Start or stop recording, take a photo |
| **Down, short press** | **Switch camera view** |
| Up | Navigation; slower playback |
| Mode/Menu, short press | Change mode; while recording, lock the current clip |
| Mode/Menu, hold | Settings |

### 3.3 Wi-Fi

The manual says only: "WiFi products, please download. No download required for non WIFI. Press and hold the key to turn on the machine hotspot."

- **A version without Wi-Fi exists.** Check that this unit has it.
- **It does not say which key.** On similar cameras it is a long press of **Up** ([example](https://manuals.plus/ae/1005010694027435)); that model also has a Wi-Fi item in its menu.
- **The app name is not printed.** It is only in the QR code, which was too blurred in the photo to decode. **A sharp photo of that QR code would identify the app, and with it the protocol family.**

---

## 4. Identifying the chip platform

### 4.1 Candidates

| Platform | For | Against | App | Usual address |
|---|---|---|---|---|
| **Jieli** AC54xx/AC57xx | "Program: JR"; H.264 supported; same default password on the iBOX | "JR" is an interpretation | DVRunning2, others | `192.168.1.1` |
| **Generalplus** | Common in [4-channel dash cams](https://www.ebay.com/itm/316717494616) (one listing shows a "6248" chip); newer chips record MOV | "JR" does not fit | GoPlus Cam, Viidure | `192.168.25.1` or `192.168.100.1` |
| **Viidure-type** (eeasytech and others) | Very common; same default password | "JR" does not fit | Viidure | `192.168.169.1` |
| **Allwinner / Novatek** | Used in better 4-channel models | Those are larger, with 3 in screens and higher specs | Various | `192.168.1.254` for Novatek |

Neither MOV/H.264 nor the password `12345678` is proof: several platforms share them.

### 4.2 Procedure

1. Turn on the hotspot and join **XC201** from a laptop. Ignore "no internet" warnings.
2. Read the camera's address: it is your connection's **gateway** (`ip route`, `ipconfig`, or `route -n get default`).
3. Scan it: `nmap -Pn -p 80,554,2223,2229,3333,5000,6666,7070,8080,8081,8192 <gateway>`
4. Interpret:

| Result | Platform | Go to |
|---|---|---|
| **3333** open | Jieli | Section 5 |
| **8080 and 8081** open | Generalplus | Section 6 |
| **80** open and `http://<gateway>/app/getdeviceattr` returns JSON | Viidure API | Section 7 |
| **80** open and `http://<gateway>/?custom=1&cmd=3012` returns XML | Novatek | Section 8 |

5. For Jieli, also open `http://<gateway>:8080/mnt/spiflash/res/dev_desc.txt`. It describes the device and its streams.

**Do not rely on the scan alone.** One Jieli camera [showed no open TCP ports](https://github.com/marcodelpin/jl-dv-viewer/blob/main/docs/protocol.md) to a scanner until a client connected to 3333. If the scan is empty, connect to 3333 directly.

An independent cross-check is the settings menu's version entry, or a photo of the circuit board.

---

## 5. If it is Jieli: the CTP protocol

### 5.1 Reference implementations

| Project | Language | Value |
|---|---|---|
| [eltary/zem-ibox](https://github.com/eltary/zem-ibox) | Java | **Closest match:** verified on a real dash cam (iBOX Flash WiFi Dual, `AC54xx_wifi_car_camera`), with front and rear cameras, H.264, files and settings |
| [marcodelpin/jl-dv-viewer](https://github.com/marcodelpin/jl-dv-viewer) | Kotlin | Best written [protocol description](https://github.com/marcodelpin/jl-dv-viewer/blob/main/docs/protocol.md); MJPEG live view |
| [seb5594/wifi-drone-connect](https://github.com/seb5594/wifi-drone-connect) | **Python** | Async library that returns complete JPEG frames; `jieli://` URLs |
| [mightymop/camtest](https://github.com/mightymop/camtest) | Kotlin | Another Jieli viewer |
| [Manfredi-Giudice/drone-pilot](https://github.com/Manfredi-Giudice/drone-pilot) | Python | Includes a **fake Jieli device** for offline testing |
| [marshallrichards/turbodrone](https://github.com/marshallrichards/turbodrone) | Python | Jieli adapters and [research notes](https://github.com/marshallrichards/turbodrone/blob/master/docs/research/rxdrone.md) |

`wifi-drone-connect` handles JPEG only. If the camera insists on H.264, follow zem-ibox.

### 5.2 Ports reported across these projects

| Port | Use |
|---|---|
| TCP **3333** | Control |
| TCP **2229** | Live video over TCP (iBOX) |
| UDP **2224**, 2225 | Live video, front and rear |
| UDP 6666, 1234 | RTP video and audio on some devices |
| TCP 2223 | Alternative stream port in one app |
| TCP **554** | RTSP |
| TCP **8080** | Files and `dev_desc.txt` |

### 5.3 Control message format

```
"CTP:" | topic length (2, LE) | topic | JSON length (4, LE) | JSON
```

JSON body: `{"errno":0,"op":"PUT","param":{...}}`. Values are strings. `op` is PUT, GET or NOTIFY.

### 5.4 Starting live video

1. Connect to TCP 3333.
2. Send `APP_ACCESS` with `{"type":"0","ver":"25"}`. zem-ibox sends `20938` as the version; one toy drone needed `2`.
3. The camera answers with a burst of status messages: battery, card, Wi-Fi name, video settings, keep-alive interval.
4. Optionally send `DATE_TIME` with `{"date":"YYYYMMDDHHMMSS"}`.
5. Send `OPEN_RT_STREAM` with `{"format":"1","w":"1280","h":"720","fps":"25","rate":"8000"}`. Format **0 is MJPEG, 1 is H.264**.
6. Receive video by the transport named in `dev_desc.txt`: `net_type` 0 means TCP 2229, 1 means UDP 2224.
7. Keep the session alive with `CTP_KEEP_ALIVE`. The projects use intervals from under 3 to 10 seconds. The camera announces its timeout in `KEEP_ALIVE_INTERVAL`.
8. Finish with `CLOSE_RT_STREAM`, `{"status":"1"}`.

**Second camera:** `OPEN_PULL_RT_STREAM` and `CLOSE_PULL_RT_STREAM`. `PULL_VIDEO_STATUS` reports whether it is present. Whether this selects the rear camera or a side lens on a four-lens unit is **[Unknown]**.

Error numbers seen: 0 OK, 2 no memory card, 6 not supported, 15 or 16 second camera missing.

### 5.5 Video packet format

Each chunk has a 20-byte little-endian header:

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | Type; add 0x80 for the last chunk of a frame. **2 = JPEG** |
| 1 | 1 | unused |
| 2 | 2 | Chunk length |
| 4 | 4 | Frame number |
| 8 | 4 | **Total frame size** |
| 12 | 4 | Offset of this chunk in the frame |
| 16 | 4 | Timestamp |

Points that catch people out:

- **One UDP packet can hold several chunks.** Reading only the first loses most of the picture.
- Over TCP on the iBOX, the chunk length is 0 and the whole frame follows, using the total size.
- jl-dv-viewer labels offset 8 as a timestamp. zem-ibox and wifi-drone-connect both use it as total size, and that is what this table follows.
- Some firmware adds 32 bytes of `0x88` after a packet.
- The type codes for H.264 and audio are handled in zem-ibox's `LiveStream.java`.

### 5.6 RTSP

If `dev_desc.txt` contains `rtsp_forward_support`, these URLs are the simplest route of all:

```
rtsp://192.168.1.1:554/264_pcm_rt/XXX.sd      (640x480)
rtsp://192.168.1.1:554/264_pcm_rt/XXX.hd      (1280x720)
rtsp://192.168.1.1:554/264_pcm_rt/XXX.fhd     (1920x1080)
rtsp://192.168.1.1:554/264_pcm_rt/rear.hd     (rear camera)
rtsp://192.168.1.1:554/avi_pcm_rt/front.hd    (MJPEG version)
```

"XXX" is literal. Try them with `ffplay -rtsp_transport udp <url>` and then `tcp`.

### 5.7 Known behaviour on the iBOX [Sibling]

- It may send 1920x1080 even when a lower resolution is requested, especially while recording to the card. Stopping card recording can help.
- The device description may claim a rear camera that is not connected.
- Recording is controlled with `VIDEO_CTRL` (`{"status":"0"}` stops it).
- File lists come from `FORWARD_MEDIA_FILES_LIST` and `BEHIND_MEDIA_FILES_LIST`; files download over HTTP 8080.
- `FORMAT` erases the memory card. Keep it out of any automated client.

### 5.8 Performance reference [Sibling]

jl-dv-viewer measured 1280x720 MJPEG at 25 fps, about 37 KB per frame (roughly 7.5 Mbit/s), with the first video packet about 0.3 s after connecting. End-to-end delay was not reported.

---

## 6. If it is Generalplus

- Address `192.168.25.1` (vendor default) or `192.168.100.1`.
- Control: TCP 8081, "GPSOCKET" binary protocol. One client at a time.
- Video: `rtsp://<address>:8080/?action=stream`

[EasyDashcam](https://github.com/juanmespina/EasyDashcam) covers a dash cam that identifies itself as `1084-w90-WIFI-7789`, normally used with Viidure. Its notes:

- Video starts only after a mode command on port 8081.
- Live video is MJPEG over UDP. VLC plays it; Android's ExoPlayer does not.
- Only one RTSP session is allowed, and closing it uncleanly blocks the next one.
- Every track in the SDP must be set up, audio included.
- Live view and file downloads cannot run together.

By contrast, [cammac-studio](https://github.com/henriqueCIC/cammac-studio) found a Generalplus action camera that accepts **only TCP** and sends H.264. Try both transports.

The command table is in the companion document `4k-sports-action-camera.md`, section 6. **Command (0, 3) is power off in the vendor's code**, although one project uses it as a status query. Generalplus's own source is at [GoPlusCam_SDK](https://github.com/Generalplus/GoPlusCam_SDK).

---

## 7. If it uses the Viidure "/app/" web API

Address usually `192.168.169.1`; plain HTTP on port 80, JSON replies, no login.

| Request | Returns |
|---|---|
| `/app/getdeviceattr` | Firmware version, Wi-Fi name, **`camnum` and `curcamid`** (number of cameras, current camera) |
| `/app/getproductinfo` | Maker and chip (`soc`) |
| `/app/getmediainfo` | RTSP address and port |
| `/app/enterrecorder` | Enters live/record mode |
| `/app/getparamitems?param=all` | All settings and their options |
| `/app/getparamvalue?param=all` | Current settings |
| `/app/setparamvalue?param=switchcam&value=1` | **Selects the camera**, if `switchcam` is offered |
| `/app/setparamvalue?param=rec&value=0` | Stops recording |
| `/app/getfilelist?folder=loop&start=0&end=20` | File list |
| `/app/getsdinfo`, `/app/getbatteryinfo` | Card and battery |
| `/app/setsystime?date=YYYYMMDDHHMMSS` | Sets the clock |
| `/app/sdformat`, `/app/deletefile` | **Destructive** |

One body camera answered `getmediainfo` with `rtsp://192.168.169.1`, port 5000, transport TCP.

References:

- [ganyuke/DashcamViewer](https://github.com/ganyuke/DashcamViewer): carefully written Kotlin client for the WANLIPO A13 (`soc: eeasytech`, front/back `switchcam`)
- [lr-m/Action-Cam-Hacking](https://github.com/lr-m/Action-Cam-Hacking): Python tool and [blog series](https://luke-m.xyz/body_cam/p1.md). It also contains exploits; the ordinary query commands are all that is needed here
- [shahriarnat/hoshyar-dashcam](https://github.com/shahriarnat/hoshyar-dashcam): Android app that auto-detects several families. **Useful as a quick test tool**, although its author says the Viidure and HiSilicon parts are unconfirmed

---

## 8. If it is Novatek or another platform

- Novatek: `http://192.168.1.254/?custom=1&cmd=NNNN`. Live video at `rtsp://192.168.1.254/xxx.mov` (literal), or MJPEG at `http://192.168.1.254:8192`.
- HiSilicon: `rtsp://192.168.0.1:554/livestream/1`
- General guesses: `rtsp://<gateway>/live`, `rtsp://<gateway>:554/live/ch1`

These URLs come from hoshyar-dashcam's detection code.

---

## 9. Capturing the traffic if nothing matches

1. Decode the QR code and install its app on an Android phone.
2. Capture with PCAPdroid on the phone, which needs no root access.
3. Connect to XC201, open live view, switch lenses, then stop.
4. In Wireshark, look at the first TCP connection to the gateway. `CTP:` or `GPSOCKET` at the start of the data identifies the platform at once.

---

## 10. The four-lens question

| Possibility | How to check |
|---|---|
| Wi-Fi sends only the lens shown on screen | Press **Down** while streaming and watch whether the stream changes |
| Front and second camera are separate streams | Try `OPEN_PULL_RT_STREAM` or the RTSP `rear` URLs |
| Wi-Fi sends a composite (split screen) | Set a split view on the camera first |
| Side lenses are recorded but never streamed | Compare the stream with files on the card |

Recorded files are worth examining first. Record one minute, then run `ffprobe` on each file. Separate files per lens, one combined picture, or several video tracks in one file each say a lot about the internal design.

---

## 11. USB

- The box lists only **"USB-Disk"**, meaning card access from a computer. No webcam function is claimed.
- It is still worth plugging into a computer and checking `lsusb` and the camera's screen for a menu, because some cameras offer "PC camera" without advertising it.
- Jieli also makes USB dash cams (vendor ID `1902`, products `3241` and `3333`) with a separate storage-based protocol, documented in [RivasMario/open-jl-dashcam](https://github.com/RivasMario/open-jl-dashcam), including a Python command-line tool. That is a different product type and only relevant if the same vendor ID appears.

---

## 12. Practical limits

- **Power:** 150 mAh is only enough to close a file safely. Supply 5 V at 1 A or more. Losing power ends the stream.
- **Automatic behaviour:** the box says it powers on and off with the ignition, so expect it to start when 5 V appears and shut down soon after it goes.
- **Wi-Fi:** the camera is the access point and has no internet. A computer needs a second network adapter to stay online. Whether it can join another network is **[Unknown]**.
- **Hotspot at power-up:** it may need a key press every time. Check for a menu setting that keeps it on.
- **Loop recording** runs in the background and may affect stream quality.
- **Size and weight:** not stated.
- **Infrared:** the side lenses have LEDs; the front lens has none visible.

---

## 13. Privacy

EasyDashcam's author recorded the Viidure app contacting its own cloud and Baidu servers while connected to a camera, and cites [independent research](https://brownfinesecurity.com/blog/police-bodycam-data-to-china) that found it sending phone identifiers. A local client avoids this. Anyone nearby can join the hotspot with the default password, so change it if the camera allows.

---

## 14. Open questions, in order of value

1. What does the QR code say?
2. Which ports are open on the camera's address?
3. Can each lens be selected or streamed separately?
4. What are the real resolutions of the side lenses?
5. Is the external rear camera included with this unit?
6. Does the hotspot survive a power cycle?

---

## 15. Sources

- Owner's photo of the manual (cover, structure and first operating pages; the later pages were not photographed)
- Box photos: [front](https://i.ebayimg.com/images/g/EYAAAeSwVktqXSlU/s-l1600.jpg), [features](https://i.ebayimg.com/images/g/~bQAAeSwMDlqXSlV/s-l1600.jpg), [specifications](https://i.ebayimg.com/images/g/kxoAAeSw6JVqXSlU/s-l1600.jpg)
- Apps: [DVRunning2](https://play.google.com/store/apps/details?id=com.jieli.stream.dv), [Viidure](https://viidure.app/), [GoPlus Cam](https://play.google.com/store/apps/details?id=generalplus.com.GPCamDemo&hl=en&gl=US)
- Projects: linked in the sections above
