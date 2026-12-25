# Insta360 X3 (360° camera): hardware and interface reference

Compiled 2026-12-23 from Insta360's online manual and developer FAQ, the open-source `insta360`
Python package, the RigacciOrg reverse-engineering notes, and press coverage. **Nothing here has
been tested on the owner's unit yet.** The owner brought this camera to the project on
2026-12-23. It is the owner's own camera, so it fits ADR 0005; no purchase was involved.

**Confidence labels**

| Label | Meaning |
|---|---|
| **[Confirmed]** | Stated by Insta360's own documentation (or measured on the owner's unit, in §0) |
| **[Sibling]** | Documented by third parties on an X3 or a close relative (ONE RS, X4), not on this unit |
| **[Inferred]** | A conclusion drawn from evidence; the reasoning is given |
| **[Unknown]** | Looked for and not found |

---

## 0. Findings on the owner's unit (updated as tests run)

| Date | Test | Result | Meaning |
|---|---|---|---|
| 2026-12-23 | Owner | Has an Insta360 X3 and thinks it can be mounted on the dog | Planning only; see §6. First tests: H27 (USB webcam), H28 (Wi-Fi preview) |
| 2026-12-24 | H27 (`data/usb-probes/20261225T024625Z-x3`) | Plugged in: first `2e1a:0002` (vendor class) for 1.2 s, then **`2e1a:00c1` webcam mode**: UVC **MJPG 1920x1080 / 1280x720 / 640x360 @ 30 fps** plus a **USB Audio (UAC) microphone**. Two video nodes: `video0` = picture, `video1` = metadata (opening it failed). 640x360 grabbed at 29 fps. The frame is a vertical split: the back lens on top, the front lens below. Webcam mode then didn't reappear on later plug-ins (battery? the camera's screen was off) | **[Confirmed]** Route 1 works. `--camera x3` picks the picture node; `--device x3` uses the mic. Reliability: H42 |
| 2026-12-24 | Desk test | The Insta360 app can push its live stream to a custom RTMP address (online manual). `just x3-rtmp` (mediamtx) relays it as RTSP; tested with a synthetic H.264 + AAC stream: OpenCV frames and voice both worked | Wireless with sound, if the app accepts a LAN address: H43. Topology: the laptop and phone both on the X3's Wi-Fi **[Inferred]** |

## 1. Summary for an agent starting cold

- **It's a well-documented, well-made camera, unlike the other two.** It has two fisheye
  lenses back to back that together see the whole sphere. It runs Linux inside, and it has
  Wi-Fi, Bluetooth and USB-C.
- **Route 1, USB webcam mode (try first).** A 2023 firmware update added webcam mode:
  Settings → USB mode → Webcam. In that mode the camera is a standard USB webcam on any
  computer, with no Wi-Fi and no driver needed. We need neither internet loss nor the camera's
  app. `robodog usb-watch x3` already handles standard webcams.
  - Insta360 confirms the menu path and the view choices: either lens, or the full 360° split
    across the frame. **[Confirmed]**
  - The resolution and frame rate in this mode are **[Unknown]**.
  - Whether it works on Linux is **[Unknown]**. It almost certainly does if it is standard
    UVC, which it must be to work driverless on Windows and Mac **[Inferred]**.
- **Route 2, Wi-Fi preview.** The camera makes its own hotspot "`X3 XXXXXX.OSC`" (password
  `88888888` by default), and is at `192.168.42.1`. **[Sibling]**
  - The open-source `insta360` package, which copies what the official phone app does, gets a
    live H.264 preview at **1440 × 720, 30 fps** on the X3. Other sizes are glitchy.
    **[Sibling]**
  - We have an owner-run probe for this: `robodog x3-probe` (H28).
- **Route 3, the official SDK.** Insta360's Camera SDK gives live preview over **USB only**
  on desktop computers, as H.264 that FFmpeg decodes. The SDK can't control webcam mode.
  **[Confirmed]** How to get it (application form, licence) is **[Unknown]**. We keep it in
  reserve.
- **Not useful for live video:** OSC, the Open Spherical Camera Wi-Fi API. Insta360 says
  "OSC cannot provide real-time camera feed". **[Confirmed]**
- **Mounting on the dog:** 180 g, 1/4"-20 tripod thread. Whether the dog can carry 180 g on its
  back and still walk is **[Unknown]**: test it (H29). A 360° camera on the dog sees obstacles
  all round *and* the room markers, which suits the navigation and gesture goals.
- **Or as the room camera:** on a shelf or tripod, powered over USB in webcam mode. It could be
  the fixed overhead "ground truth" camera that Phase 4 is waiting for. Our ArUco tracker needs
  normal (pinhole) images. `robodog.camera.panorama` converts any 360° frame into virtual
  pinhole views (tested in `tests/test_panorama.py`).
- **Software ready for both uses** (sim-tested end to end; see sections 3 and 6):
  - room camera: `web --camera ... --reframe auto` (look around), `room-calib` (camera pose
    from floor markers, no checkerboard), `web --calib` (track the dog and click-to-go);
  - on the dog: `self-locate` and `web --walls` (the dog's pose from wall markers).
  - Owner tests: H27 (webcam), H33 (room camera), H34 (on the dog).

## 2. Specifications

| Item | Value | Label |
|---|---|---|
| Lenses / sensors | 2 × fisheye, back to back, 1/2" sensors | [Confirmed] |
| 360° video | 5.7K (5760 × 2880) at 30/25/24 fps; 4K 360° up to 60 fps; 3K at 100 fps | [Confirmed] |
| Single-lens video | 4K 30 fps, 3.6K and 2.7K at 60 fps | [Confirmed] |
| Max bitrate | 120 Mb/s | [Confirmed] |
| Wi-Fi | 2.4 GHz and 5 GHz, 802.11 a/b/g/n/ac | [Confirmed] |
| Bluetooth | BLE 5.0 | [Confirmed] |
| USB | Type-C, USB 2.0 | [Confirmed] |
| Storage | microSD, UHS-I V30 or faster | [Confirmed] |
| Battery | 1800 mAh, removable; about 81 min of 5.7K30 recording; 90 min to charge | [Confirmed] |
| Weight | about 180 g | [Confirmed] |
| Size | 46.0 × 124.5 × 38.2 mm with lenses (excluding lenses: 26.2 mm deep) | [Confirmed] |
| Mount | Standard 1/4"-20 tripod thread in the base (Insta360's spec table was garbled on this row) | [Inferred, high confidence] |
| Waterproof | IPX8 to 10 m (50 m in the dive case) | [Confirmed] |
| Operating temperature | -20 °C to 40 °C | [Confirmed] |

**Look after the lenses.** The two lenses bulge out and scratch easily. Put the lens cap or
pouch on when the camera isn't in use, and never set it down on a lens.

## 3. Route 1: USB webcam mode

- **Added by firmware** in April 2023. A community post names version **v1.0.60**.
  **[Sibling]** Update the firmware with the Insta360 *phone* app; never from this laptop
  (CLAUDE.md).
- **Enable it:** on the camera, Settings → USB mode → **Webcam**, then plug into the
  computer. It shows up as "Insta360 X3". **[Confirmed]**
- **Views:**
  - the front lens;
  - the back lens;
  - the full 360°, "split in half horizontally on the screen". The panoramic image is cut
    in two and the halves are stacked. This is a third layout, which
    `panorama.py` will need once we see a real frame **[Inferred]**.
- **No horizon levelling** in webcam mode, according to a review. **[Sibling]**
- **Unknown, to be measured in H27:**
  - resolution and frame rate;
  - Linux behaviour;
  - whether it needs a microSD card;
  - whether it runs indefinitely on USB power, and how hot it gets;
  - latency.
- `usb-watch` reads frames continuously, saves snapshots and reports the frame rate.
- **Ready to use the moment H27 works** (all tested in the simulator):
  - `robodog web --camera /dev/videoN [--reframe equirect]` shows live video. With
    `--reframe`, a virtual normal camera (`ReframedSource`) gets turn/tilt/zoom sliders.
  - `robodog room-calib --camera /dev/videoN --reframe equirect --layout floor.json` finds
    where the X3 is from the printed floor markers. It needs no checkerboard: a reframed
    view's focal length is exact by construction. In the simulator (`sim/render360.py`), an
    X3 at 2.4 m height finds its own position to within 3 cm.
  - `robodog web --camera ... --calib data/calib/room.json` then tracks the dog and
    navigates. The saved reframe settings are re-applied automatically.
  - The "two stacked halves" layout is handled (`stacked_equirect`, which assumes the left
    half is on top). `--reframe auto` picks the layout from the first frame
    (`guess_layout`). **[Inferred]** until H27 shows a real frame.

## 4. Route 2: Wi-Fi (the phone app's protocol)

| Fact | Value | Label |
|---|---|---|
| Hotspot name | `X3 XXXXXX.OSC` (model + serial suffix + `.OSC`) | [Sibling] |
| Password | `88888888` by default; the X3 lets you change it | [Sibling] |
| Camera IP | `192.168.42.1` | [Sibling] |
| Control | TCP **6666**, Protocol Buffers messages (not self-describing; the message definitions come from the Android app's library) | [Sibling] (ONE RS, X3/X4) |
| Live preview | Started with a protobuf command; H.264 video data then arrives on the same connection. X3: **1440 × 720 @ 30 fps** | [Sibling] |
| Working commands (X3) | sync time, camera info, take picture, list files, get/set video options, start/stop capture, capture status, start/stop preview | [Sibling] |

**Security note (older models).** The `insta360` README warns that older cameras accept
**telnet as root** on 192.168.42.1, with a fixed Wi-Fi password, and calls it "a huge security
hole". We will **not** use telnet. Our rules forbid writing to camera firmware, and a root
shell makes it far too easy to brick the camera. Treat it as a reason to keep the camera's
Wi-Fi off when not in use, or to change its password.

**Our implementation.** The `insta360` package (GPL-3.0, v0.1.26, latest upload 2026-12-08)
pins `opencv-python<5`, which clashes with this project. So it runs as a separate script with
its own pinned environment: `tools/x3_preview.py` (`uv run --script`). The owner-run command
`robodog x3-probe` then:

1. finds the hotspot;
2. prepares the script while the internet still works;
3. joins the hotspot and records 10 s;
4. reconnects;
5. analyses the clip offline (frame size, first frame, and front views under both layout
   guesses).

Claude never ran the package: running third-party code isn't something it does unattended.
The probe is written against the package's README and is **[Unverified]**.

**Layout of the preview frame.** The ratio is 2:1. It could be dual fisheye (two 720 × 720
circles side by side) or equirectangular. **[Unknown]** `x3-probe` saves
`front-if-equirect.jpg` and `front-if-dual_fisheye.jpg`; the one that looks like a normal
photo tells us.

## 5. Route 3: official SDK and OSC

From Insta360's developer FAQ: **[Confirmed]**

- "Through the SDK, desktop devices can only connect via USB and cannot use Wi-Fi or
  Bluetooth."
- "The SDK allows you to access real-time footage, whereas OSC cannot provide real-time camera
  feed."
- After you get the H.264 preview stream, you can decode it with FFmpeg into YUV420.
- "Other models require preview resolution settings before streaming." The X3's value is
  **[Unknown]**.
- The SDK "does not support controlling the Webcam mode". Webcam mode and the SDK are two
  separate USB personalities.
- OSC: photos and settings over Wi-Fi only, with in-camera stitching for X3 photos. No
  preview, no exposure control.

## 6. On the dog, or in the room?

| | On the dog's back | Fixed in the room (shelf/tripod) |
|---|---|---|
| Sees | All round the dog: obstacles, people, hand signals | The whole floor: the dog's position from above |
| Goals served | G5 (obstacle avoidance, gestures), first-person video for the dashboard | G7 (ground-truth tracking), Phase 4 motion calibration |
| Link | Wi-Fi preview (Route 2), or a long, light USB cable while testing | USB webcam mode; powered indefinitely |
| Risks | 180 g on a toy: balance, falls (the lenses scratch!), tricks like handstand | Fewer; needs a high spot |

**Recommendation.** Start **in the room** (Route 1): it's the fastest way to a working,
live, tracked dog, which everything else builds on. Then try it **on the dog** once we know
the dog can carry it (H29 is a dry run with a 180 g stand-in, before risking the camera).
Never run flips or handstands with the camera on.

**On the dog, the dog can find itself.** Five printed markers on the walls
(`docs/print/wall-markers-id10-14-150mm.pdf`, roughly at the lens height) are enough. The
360° view sees several of them at once, and `vision/self_localize.py` solves the dog's
(x, y, heading) from their directions. In the simulator this is accurate to within 5 cm and
3° from three different spots, with no room camera and no lens calibration. Open questions:
the webcam stream's resolution, and how much the dog's walking wobble hurts. Until the live
link works, this runs on still frames:
`uv run robodog self-locate --camera /dev/videoN --walls walls.json` (or `--image frame.png`).
Live: `uv run robodog web --driver fengma --pair --camera /dev/videoN --walls walls.json`
makes the dashboard navigate from the dog's own view (sim-tested end to end).
**[Inferred]**

**Mount idea, no tools needed:** a 1/4"-20 thumb screw through a small piece of stiff card or
plastic, strapped to the dog's back with two rubber bands or Velcro. Keep the camera low and
centred over the legs.

## 7. Open questions, in order of value

1. Does webcam mode work on this laptop, and at what resolution and frame rate? (H27)
2. Does the Wi-Fi preview work, and which frame layout does it send? (H28)
3. Can the dog walk with 180 g on its back? (H29)
4. The latency of each route. Film a stopwatch shown on the laptop screen.
5. Can webcam mode run for an hour on USB power without overheating?

## 8. Sources

- [Insta360 X3 hardware specs (online manual)](https://onlinemanual.insta360.com/x3/en-us/specs/hardware)
- [Insta360 developer FAQ: SDK vs OSC](https://onlinemanual.insta360.com/developer/en-us/resource/integration)
- [Insta360 X3 product page](https://www.insta360.com/product/insta360-x3)
- [B&H Insta360 X3 listing](https://www.bhphotovideo.com/c/product/1724558-REG/insta360_cinsaaq_b_one_x3.html)
- [Insta360 news: X3 webcam mode](https://insta360.com/blog/news/new-insta360-x3-update-webcam-mode.html) (could not be fetched; cited via the search summary)
- [PetaPixel: X3 gets a webcam mode](https://petapixel.com/2023/04/28/insta360-x3-gets-a-webcam-mode-and-improved-pureshot-photo-quality)
- [Insta360 community: "Using Insta360 X3 as a Webcam"](https://forums.insta360.com/section/14/post/46880) (firmware v1.0.60)
- [`insta360` Python package on PyPI](https://pypi.org/project/insta360/) (read via the PyPI JSON API) and its [docs](https://insta360.whitebox.aero)
- [RigacciOrg/insta360-wifi-api](https://github.com/RigacciOrg/insta360-wifi-api) (ONE RS; TCP 6666, protobuf, 192.168.42.1, GPL-3.0)
- [Google Open Spherical Camera API](https://developers.google.com/streetview/open-spherical-camera/reference)
