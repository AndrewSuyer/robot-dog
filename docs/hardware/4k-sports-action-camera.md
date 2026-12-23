# "4K SPORTS Ultra HD DV" action camera: hardware and interface reference

Compiled 2026-12-22 from the owner's manual photos, retail listings, FCC filings, vendor source code and open-source projects.
Nothing in this document has been tested on the owner's unit.

**Confidence labels**

| Label | Meaning |
|---|---|
| **[Confirmed]** | Read directly from the owner's manual or from this product's packaging |
| **[Sibling]** | Documented on a closely related camera, not on this one |
| **[Inferred]** | A conclusion drawn from evidence; the reasoning is given |
| **[Unknown]** | Looked for and not found |

---

## 0. Findings on the owner's unit (updated as tests run)

| Date | Test | Result | Meaning |
|---|---|---|---|
| 2026-12-22 | USB to the laptop, camera on, **no microSD card**, cable from the box | No menu on the camera; **no USB device enumerated at all** (no new `lsusb` entry; kernel log shows no connection attempt) | Either the cable is charge-only, or the firmware opens USB only with a card inserted. Webcam mode is **not ruled out**. **[Confirmed observation]** |
| 2026-12-22 | Up / Down buttons in video mode | Up = mute, Down = unmute; no Wi-Fi icon; no new network on the phone | **No Wi-Fi.** This is candidate A from §4.1 (Generalplus without Wi-Fi), matching the manual rather than the box. **[Confirmed for the button test; Inferred for the chip]** |
| 2026-12-23 | Owner | The camera's port is **micro-USB**; the owner can't tell whether the cable carries data | Next: `usb-watch` with every micro-USB cable in the house (H20). Known Linux behaviour of cheap action cams: webcam mode appears only after choosing it on the camera, and the camera drops out unless the video device is read continuously; `usb-watch` does that. **[Sibling]** |
| 2026-12-23 | `usb-watch` (H20), 3 micro-USB cables | **Nothing enumerated** with any of them; the owner's iPhone enumerated on the same port | Port fine; cables unproven; SD card pending (H21). Routes: `camera-direct-access.md` **[Unknown]** |
| 2026-12-23 | Owner photos (`photos/action-cam-*.jpg`) | Ports: **micro-USB + microSD only; no HDMI socket** (the manual's "HDMI" is wrong for this unit). Battery labelled "LDL". Modes cycle **video (4K) → photo (12M, \"A\") → voice recorder (microphone) → playback (\"No Card\")**; clock unset (2026/02/24) | HDMI capture ruled out **[Confirmed]**; the voice-recorder mode is unusual, a firmware-family hint **[Inferred]** |

Next tests: retry USB with a cable known to carry data (one used for phone file transfer) and
with a microSD card inserted (one needs to be bought).

## 1. Summary for an agent starting cold

1. "4K SPORTS Ultra HD DV" is **packaging, not a model**. The same box is used for cameras with different electronics.
2. **The box and the owner's manual describe different cameras.** The box claims 4K, Wi-Fi, H.264 and MOV. The manual describes a 1080P camera that records AVI and **never mentions Wi-Fi**. Trust the manual until the unit is checked.
3. Most likely chip vendor: **Generalplus** (凌通). A Wi-Fi sibling with the same manual text uses Generalplus's GoPlus Cam app. **[Inferred]**
4. The manual lists **"Web camera"** as a feature, so **USB webcam mode is the first thing to try** (section 5). It needs no Wi-Fi and no reverse engineering if it is standard UVC.
5. If the unit does have Wi-Fi, Generalplus's protocol is openly documented, including vendor source code (section 6).
6. An Allwinner V3 version of this package also exists, using the XDV app and a different protocol (section 7).
7. Do not expect real 4K. If the chip is a GPCV1248-class part, even 1080P is probably upscaled from 720P.

---

## 2. The box versus the manual

| Item | Box (photo in the [eBay listing](https://www.ebay.com/itm/137571321683)) | Owner's manual ("Sports Cam", User Manual v3.0) |
|---|---|---|
| Headline | 4K Ultra HD, WiFi | "Waterproof, Full HD 1080P" |
| Video modes | 4K30, 2.7K30, 1080p60, 1080p30, 720p120 | **1920x1080, 1280x720, 640x480** |
| File format | MOV, H.264 | **AVI** |
| Wi-Fi | Yes, large logo | **Not mentioned anywhere** |
| Photos | up to 16 MP (4640x3480) | |
| Sensor | "16 Mega Pixels CMOS" | |
| Memory card | up to 64 GB | **up to 32 GB**, Class 10 |
| Battery | 900 mAh, about 90 min at 1080P | Removable |
| Screen | 2.0 in LCD | Yes |
| Connections | USB 2.0, "HD Out" | USB, "HDMI HD output" |
| Size and weight | 29.8 x 59.2 x 41 mm; 44 g, or 58 g with battery | |
| Lens | 170° | |

AVI usually means Motion-JPEG on this class of hardware, which is typical of the cheapest chips. H.264 in MOV needs a better one. That is why the file format on the card is a good identification test.

---

## 3. What the manual says [Confirmed]

**Controls and ports**

| Location | Items |
|---|---|
| Top | OK (shutter) button |
| Front | Power/mode button with indicator, lens |
| Side A | Microphone, micro SD slot, USB port |
| Side B | Up button, speaker, Down button |
| Bottom | Battery door and lock |

The feature list mentions HDMI output, but **the labelled drawings show no HDMI port**. Check the unit before planning around HDMI.

**Operation**

- Power on or off: hold Power/mode for 3-5 seconds.
- Power/mode cycles through Video → Photo → Playback → Settings.
- OK starts and stops recording, or takes a photo.
- **TV out: hold Up for 3-5 seconds.**
- Records while charging.
- "Plug and play" when connected to a computer. The manual gives **no webcam instructions** beyond listing the feature.

**Settings**

| Setting | Options |
|---|---|
| Resolution | 1920x1080, 1280x720, 640x480 |
| Date tag, motion detection, audio | Off / On |
| Cyclic record | Off, 3, 5, 10 min |
| G-sensor | Off, low, mid, high |
| Auto power-off | **Off**, 1, 3 min |
| Screen saver | Off, 1, 3, 5 min |
| Light frequency | 50 Hz shown |
| Video rotate | Off / On |
| Others | Format, language, reset, time, version |

For continuous use, set auto power-off and cyclic record to suit, and note the text shown under **Version**: it often identifies the firmware family.

**Matching manuals online**

- [Sports Cam V3.0 on Manuals+](https://manuals.plus/sports/sports-cam-v3-0-waterproof-camera-user-manual): appears to be the same booklet (seen in search results; the page itself could not be opened).
- [Sports Cam, "Full HD 4K" edition](https://manuals.plus/m/8a62a27af48be70812a2593a7b8cec3e3f807ceaa2e0599dae3b30b0adfb7e18): same text plus Wi-Fi. App "GoPlus CamPro", short-press Down to turn Wi-Fi on.

---

## 4. Which hardware is it?

### 4.1 Candidates

| | A. Generalplus, no Wi-Fi | B. Generalplus with Wi-Fi | C. Allwinner V3 |
|---|---|---|---|
| Fits the owner's manual | **Best** | Partly | Poorly |
| Fits the box | No | Partly | **Best** |
| Files on the card | AVI | AVI, or MOV on newer chips | MOV or MP4 |
| Phone app | none | GoPlus Cam, GoPlus CamPro, Viidure | XDV |
| Wi-Fi name | none | "SPORTS DV" + serial (one sibling) | varies |
| Live video | USB webcam | RTSP on port 8080 | Port 6669 or RTSP, varies |

### 4.2 Evidence for Generalplus

- The [Explore One 8883004 manual](https://02d3287.netsolhost.com/brands/exploreone/8883004/8883004.pdf) uses the same introduction and feature list. It records AVI with MJPEG and uses **GoPlus Cam**, which Generalplus publishes only for its own chips.
- The [Bresser 8883001 manual](https://02d3287.netsolhost.com/brands/bresser/8883001/8883001.pdf) is the no-Wi-Fi twin: same text, AVI, "Supports Web camera", 900 mAh.
- [FCC photos of the related 88-83007](https://fccid.io/2ASJU88-83007/Internal-Photos/Internal-Photos-4799205) show a small single-board design: main chip, separate Wi-Fi chip with PCB antenna, SPI flash and a 3.7 V 750 mAh battery. The chip markings are not legible.
- A [hobbyist teardown](https://mastercircuits.blogspot.com/2017/06/gpcv1248-action-camera-teardown.html) of a similar camera found **GPCV1248**, Wi-Fi chip SV6030, flash PN25L16, AVI/MJPEG and 32 kHz PCM audio.

### 4.3 Evidence for Allwinner

A [Daraz listing](https://www.daraz.com.np/products/4k-sports-ultra-hd-dv-water-resistant-action-camera-i123914619.html) with the same product name claims an "Allwinner V3 chipset" and a Sony 179 sensor. Retail claims for these cameras are unreliable, but V3 versions of this design are well documented.

### 4.4 Other chips seen in lookalikes

- One factory listing gives "[Sunplus SPCA1521 / Generalplus 6624](https://easeway.en.made-in-china.com/product/dwVGOnAXrPrN/China-Video-Camcorder-FHD-Camera-Cheap-Digital-Video-Camera-with-WiFi-Accessories.html)" with a GC1004 sensor for an SJ4000-style camera.
- Jieli chips are also common in this price range.

### 4.5 GPCV1248A limits

According to a [Chinese engineer's datasheet notes](https://blog.csdn.net/weixin_41586634/article/details/88793199): ARM7TDMI core up to 144 MHz, hardware MJPEG at up to **1280x720 at 30 fps**, HDMI output, SPI flash. The teardown author reads the same chip as 1080p30. If the lower figure is right, 1080P files are upscaled and **720P is the most useful real setting**. The [datasheet](https://www.alldatasheet.com/datasheet-pdf/pdf/1145880/GENERALPLUS/GPCV1248A.html) is public.

### 4.6 Five-minute identification procedure

1. **Settings → Version:** note the text.
2. **Record 10 seconds and inspect the file:** `ffprobe -hide_banner FILE.AVI`. MJPEG in AVI points to A or B; H.264 in MOV points to B (newer) or C.
3. **Look for Wi-Fi:** in video mode, press Up, then Down, briefly. Look for a Wi-Fi icon or a new network on a phone.
4. **Plug into a computer with a data-capable USB cable:** note any on-screen menu.
5. **Read the USB ID:** `lsusb` on Linux, System Information on macOS, Device Manager on Windows.

| USB vendor ID | Meaning |
|---|---|
| `1b3f` | Generalplus |
| `1f3a` or an Android/ADB device | Allwinner |
| `04fc`, `1bcf` | Sunplus |

6. **Prove the real resolution:** film a printed text page at 1080P and 720P. If both show the same detail, 1080P is upscaled.

---

## 5. USB: the most promising route to live video

### 5.1 What to expect

Cameras of this type usually offer up to three USB behaviours:

| Mode | Appears as |
|---|---|
| Mass storage | A removable drive showing the memory card |
| **PC camera / webcam** | A standard UVC webcam |
| Charging / record | No data connection |

The way to select webcam mode varies:

- A [menu on connection](https://hndgwww2.blob.core.windows.net/www2/products/062%E2%80%93computers/All%20Cameras/DV6000AF%20manual%20v2.pdf): "USB Mode, PC Camera, Charging Mode", chosen with OK (documented for the DV6000AF).
- A button press after connecting: on the SQ11 mini camera, each press of Power [toggles storage and webcam](http://frikinux.blogspot.com/).
- Removing the memory card before connecting is also worth trying. **[Inferred]**

A [Brazilian unboxing video](https://www.youtube.com/watch?v=V3ABl00EVEk) of the "4k Sports Ultra HD DV" describes it as having a webcam function that works with OBS Studio. That is direct evidence for this package, although not necessarily for the same internals.

### 5.2 Known Generalplus USB IDs

| ID | Reported as | Notes |
|---|---|---|
| `1b3f:2002` | "808 Camera #9 (web-cam mode)", "GENERAL - UVC" | [Handled by the Linux `uvcvideo` driver](https://linux-hardware.org/?id=usb%3A1b3f-2002&page=3) |
| `1b3f:2247` | "GENERAL WEBCAM" | UVC 1.00 with [minor non-compliance warnings](https://forums.linuxmint.com/viewtopic.php?t=339701) |
| `1b3f:8301` | SQ11 mini camera; also a USB dash cam | Behaviour varies by product (5.4) |

### 5.3 Linux notes

- Two independent users needed a driver quirk before video worked ([source 1](https://blog.vyhnal.net/2017/04/25/linux-small-webcam.html), [source 2](http://frikinux.blogspot.com/)):

```bash
sudo rmmod uvcvideo
sudo modprobe uvcvideo quirks=2
```

- List what the camera really offers: `v4l2-ctl --list-devices` then `v4l2-ctl -d /dev/video0 --list-formats-ext`
- Quick viewing test: `ffplay -f v4l2 -input_format mjpeg -video_size 1280x720 /dev/video0`
- [Arch Linux users report](https://bbs.archlinux.org/viewtopic.php?id=301737&p=4) `1b3f:2002` webcams failing after some updates. Test on another kernel or machine before blaming the camera.

In OpenCV, request MJPG explicitly (`CAP_PROP_FOURCC`) before setting width and height, then read the values back, because unsupported modes are silently changed.

Webcam resolution is often lower than recording resolution. Expect 640x480 or 1280x720. **[Inferred]**

### 5.4 If it appears as a small drive containing a strange file

Some Generalplus USB cameras (`1b3f:8301`) pretend to be a USB stick. Live frames are read from a virtual file called `elene`. [mylin102/generalplus-elene-stream](https://github.com/mylin102/generalplus-elene-stream) documents this and provides a Python MJPEG server with no dependencies.

- The newest frame is always at file offset 0, as a 16-byte header plus a 1280x720 JPEG.
- Reads must bypass the operating system cache (`O_DIRECT` on Linux, `F_NOCACHE` on macOS), or the same old frame repeats.
- Header field 0 is the packet length and field 3 is a frame counter.

This was found on a car camera, so it is only a fallback idea here.

---

## 6. Wi-Fi: the Generalplus protocol (candidate B)

### 6.1 Connection facts

| Item | Value | Source |
|---|---|---|
| Camera address | `192.168.25.1` | Vendor SDK and CamMac |
| Address, some models | `192.168.100.1` | EasyDashcam |
| Control port | TCP **8081**, "GPSOCKET"; one client at a time | Vendor SDK, CamMac |
| Stream port | TCP **8080** | Vendor SDK |
| Stream URLs | `rtsp://192.168.25.1:8080/?action=stream` or `http://192.168.25.1:8080/?action=stream` | Vendor SDK |
| Wi-Fi password | `12345678` (Explore One) or `12345` ("GoPlus CamPro" edition) | Sibling manuals |

### 6.2 Reference implementations

| Project | Why it matters |
|---|---|
| [Generalplus/GoPlusCam_SDK](https://github.com/Generalplus/GoPlusCam_SDK) | **Vendor source code** for Android and iOS, including the full command library (`jni/module2`) and API documentation |
| [henriqueCIC/cammac-studio](https://github.com/henriqueCIC/cammac-studio) | Python client (`gp_camera.py`) and probe tools for a Generalplus **action camera**, with real measurements |
| [juanmespina/EasyDashcam](https://github.com/juanmespina/EasyDashcam) | Kotlin client for a Generalplus dash cam, with detailed notes in `AGENTS.md` |

### 6.3 Packet format (little-endian)

```
Request : "GPSOCKET" | 01 00 | group | command | payload
Reply OK: "GPSOCKET" | 02 00 | group | command | length (2) | payload
Error   : "GPSOCKET" | 03 00 | group | command | error code (2)
```

### 6.4 Commands, from the vendor header files

| Group, command | Function |
|---|---|
| 0, 0 | Set mode: 0 record, 1 capture, 2 playback, 3 menu, 4 USB |
| 0, 1 | **Get device status** |
| 0, 2 | Get settings file `Menu.xml` (several replies; an empty one ends it) |
| 0, 3 | **Power off** |
| 0, 4 | Restart streaming |
| 0, 5 | Authenticate device |
| 0, 7 / 0, 8 | Check file mapping / picture-in-picture |
| 1, 0 / 1, 1 | Start or stop recording / audio on or off |
| 2, 0 | Take a picture |
| 3, 0 / 3, 1 | Start / pause playback |
| 3, 2 / 3, 3 | File count / file list |
| 3, 4 / 3, 5 / 3, 6 | Thumbnail / download file / stop |
| 3, 8 | Delete file |
| 4, 0 / 4, 1 | Get / set a setting |
| 5, x | Firmware update. **Avoid: can brick the camera** |

Status reply: byte 0 mode; byte 1 flags (bit 0 recording); byte 2 battery level 0-4, with bit 7 set for RTSP; byte 3 external power; then resolution and remaining recording time.

Error codes: `FFFF` busy, `FFFE` invalid command, `FFFD` timeout, `FFFC` wrong mode, `FFFB` no card, `FFF7` card full.

**Conflicts between sources: read before sending commands**

- CamMac labels **(0, 3)** as a status or heartbeat command. The vendor header defines it as **power off**. Use (0, 1) for status.
- CamMac uses (3, 7) to delete files. The vendor header defines (3, 7) as "get specific name" and (3, 8) as delete. Firmware may differ. Do not send either casually.

**Authentication is not a barrier.** In the vendor code the app sends a random 4-byte seed and checks the camera's answer. The camera does not verify the app. A custom client can send any four bytes and ignore the reply. **[Inferred from the source code]**

### 6.5 Vendor's sequence for live video

1. Connect to port 8081 and send the authentication request.
2. Set mode to record (0) or capture (1).
3. Open the stream URL.
4. Send (0, 4) to restart streaming.

### 6.6 Measured behaviour on two cameras [Sibling]

| | Action camera (CamMac) | Dash cam (EasyDashcam) |
|---|---|---|
| Live video | 960x540 H.264, 30 fps, no audio | MJPEG (RTP type 26) plus L16 audio |
| Transport | **TCP only**; UDP refused with error 461 | UDP |
| HTTP stream | Not supported (501) | |
| Recording | 1920x1080 H.264 MOV | MJPEG AVI |
| Transfer speed | about 1.5 MB/s | about 0.75 MB/s |
| Live and file access together | No | No |

Because the two disagree on transport, try both:

```bash
ffplay -rtsp_transport tcp "rtsp://192.168.25.1:8080/?action=stream"
ffplay -rtsp_transport udp "rtsp://192.168.25.1:8080/?action=stream"
```

EasyDashcam also found that its camera sends no video until a preview mode has been set on port 8081, and that it refuses a second session until the first is properly closed.

---

## 7. Wi-Fi: the Allwinner V3 version (candidate C)

These cameras run a stripped-down **Android 4.2 / Linux** system.

| Finding | Source |
|---|---|
| ADB over USB, running as root by default | [XPro2 write-up](https://blog.jonaskoeritz.de/2017/02/21/hacking-the-xpro2-action-camera/) |
| TCP **6666** control; UDP **6669** raw H.264 in a custom wrapper | same |
| Fixed login `admin` / `12345` | same |
| Can be made to join an existing Wi-Fi network | same |
| Wi-Fi name and password can be changed with `setprop persist.sys.softap.ssid` / `.pwd` | [Beike-Tools](https://github.com/JoshAtticus/Beike-Tools) |
| Recovery ("FEL") mode: remove battery and card, hold Up, connect USB | same |
| Sensor names in firmware can be false | same |

More material (the first three links are recommended by Beike-Tools and were not opened for this document):

- [Follow-up post on cheap action cameras](https://blog.jonaskoeritz.de/2019/09/11/revisiting-cheap-action-cams/)
- [Beike-Tools author's blog](https://blog.joshattic.us/posts/2025-12-31-allwinner-v3-action-cameras-happy-new-year)
- [dashcamtalk thread on hacking V3 cameras](https://dashcamtalk.com/forum/threads/hacking-q3h-allwinner-v3-camdroid.20507/)
- [Firmware, manuals and tools collection](https://github.com/SHZ-TOOSAKA/allwinner-v3-v3s) (a surviving copy; petesimon's original repository is gone) and the [V316 equivalent](https://github.com/crnt/allwinner-V316)
- [Mainline u-boot work in progress](https://github.com/ktkd/u-boot-v3-camera), including the serial console pinout

Back up all flash partitions before writing anything. The firmware is only 8 MB and mistakes can brick the camera.

---

## 8. Other ways to get images out

| Route | Notes |
|---|---|
| HDMI capture | Only if a port exists. Needs a USB capture stick. On-screen icons may be included |
| TV out | Hold Up for 3-5 seconds; analogue composite, if wired |
| Memory card | Works on every version, but not live |

---

## 9. Practical limits

- **Focus and lens:** fixed focus, very wide angle. Expect strong barrel distortion, so calibrate before measuring anything.
- **Latency:** not measured for this unit. Generalplus advertises low latency for its Wi-Fi cameras without giving figures.
- **Power:** records while charging. It is not known whether webcam mode also charges the battery.
- **Heat:** the manual warns about overheating while charging. Test long sessions before leaving it unattended.
- **The case blocks the USB port.** Use the open frame mount from the accessory kit for tethered use. **[Inferred from the drawings]**

---

## 10. What users say

- "4K" is generally false at this price. Dashcamtalk's [list of fake 4K cameras](https://dashcamtalk.com/forum/threads/the-list-of-shame-fake-4k-cameras-and-cmos-size.16490/) explains frame duplication and upscaling.
- [Unboxing of this package](https://www.youtube.com/watch?v=3dZu8uFRPu0) and a [comparison with a 1080P camera](https://www.youtube.com/watch?v=FN0rwrx5rOE) are on YouTube. The videos were found but not watched for this document.
- No teardown of this exact package was found.

---

## 11. Open questions, in order of value

1. Does webcam mode work, and with which USB ID and resolutions?
2. Does this unit have Wi-Fi at all?
3. What do Settings → Version and `ffprobe` report?
4. Is there an HDMI port?
5. Which chip is on the board? Two or three screws behind the front panel or screen usually give access.

---

## 12. Sources

All links appear inline above. The most important are the owner's manual photos, the [eBay box photos](https://www.ebay.com/itm/137571321683), [GoPlusCam_SDK](https://github.com/Generalplus/GoPlusCam_SDK), [cammac-studio](https://github.com/henriqueCIC/cammac-studio), [EasyDashcam](https://github.com/juanmespina/EasyDashcam), and the Explore One and Bresser manuals.
