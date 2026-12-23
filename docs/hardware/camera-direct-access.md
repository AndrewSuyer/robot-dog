# Getting video out of the owner's cameras without Wi-Fi

Written 2026-12-23 after round 3. The owner asked whether we can reach the camera hardware
directly, without Wi-Fi. This page lists every route I know, from the least to the most
invasive. It also says what each route needs and what it risks. ADR 0005 still applies: we use
these two cameras and no others.

## What we know so far

| | Action cam ("4K Sports") | Dash cam (XC201, 4 lenses) |
|---|---|---|
| Wi-Fi | None (H4) **[Confirmed]** | None: no hotspot after any long-press (H18), and no Wi-Fi item in the settings menu (photos `dashcam-menu-1..4.jpg`) **[Confirmed]** |
| USB port | micro-USB | USB-C |
| Seen by the laptop over USB | Never, with 3 different cables (H12, H20) | Never (H19) |
| Is the cable proven to carry data? | **No.** None of the 3 cables has been shown to work with any other device | **No** |
| Video output port | The manual says "TV out: hold Up 3-5 s" and lists "HDMI", but its drawings show no HDMI socket **[Unknown]** | None known |
| SD card | None yet (arriving in a few days) | None yet |

So far no test has given a clean "no". Each one had one of two problems: a cable that may not
carry data, or no SD card. Both are cheap to fix.

## Routes, least invasive first

### 1. Prove the cable (free, 5 minutes): do this first

USB has two power wires and two data wires. Cheap cables often leave out the data wires, and
then a computer cannot see the device at all. That matches what we saw: the kernel log showed no
connection attempt at all.

- **Dash cam (USB-C):** the iPhone *did* show up on the laptop (H20), so the iPhone's cable
  is proven to carry data. If that cable is USB-C at the phone end, it fits the dash cam.
  This is the single most valuable test right now (H23).
- **Action cam (micro-USB):** no cable has been proven yet. Two cheap fixes:
  - test each cable with any other micro-USB gadget (an old Android phone, a Kindle, a game
    controller);
  - buy a USB-C-female to micro-USB-male adapter (about $3), and use the proven iPhone cable
    through it.

### 2. Webcam ("PC camera") mode with an SD card (card already being bought)

Many cheap cameras only offer the USB menu ("Mass storage / PC camera") when a card is inserted.
Some, like the Mobius, do the opposite and offer webcam mode only *without* a card. So we test
both ways once the card arrives. `robodog usb-watch` is ready for this: it grabs the video as
soon as a webcam appears and keeps reading it, because these cameras drop out if nobody reads.

### 3. The camera's video output (needs a capture adapter, about $10-15)

If the action cam really has a micro-HDMI socket, a USB HDMI capture stick (MS2109 chip)
turns its screen output into a standard webcam on Linux. That route is reliable and doesn't
touch the camera's software. The stick is not a camera: it is an adapter, like a cable. The
manual's "TV out" might instead be analogue video (composite) through the USB socket, which
would need a special AV cable and a composite capture stick. A photo of the camera's sides
(H24) tells us which, if either, exists.

### 4. The serial console inside the camera (advanced, opening the case)

Almost every camera board has three or four tiny test pads marked TX, RX, GND (sometimes
VCC). They carry a text console, the same kind a router has. With a $5 "USB to TTL serial,
3.3 V" adapter and either soldered wires or spring-loaded probe pins, we could:

- read the boot log, which names the chip and firmware (helping every other route);
- maybe get a command shell, where hidden settings can sometimes be changed.

It **cannot** carry live video: it is about 10 KB/s, enough for roughly one small still image
every few seconds. Risks: opening the case can break clips or waterproof seals, and touching
the wrong pad can damage the board. For a beginner this is a "later, if all else fails" step.
I would write exact, photo-based instructions first.

### 5. Reading the flash chip (expert, last resort)

A $10 CH341A programmer with a clip can copy the firmware chip without desoldering it. The copy
could show hidden features, such as a disabled webcam mode. Our rules forbid *writing* firmware
without a verified backup and an ADR, and reading alone gives no live video. This route only
makes sense if routes 1-4 fail.

### 6. Offline clips (fallback that always works)

Once the card arrives, both cameras can record. The laptop can then process the clips after the
fact (motion calibration, tracking tests). This is not live, but it unblocks Phase 4
measurements (ADR 0005).

## Recommendation

Do route 1 now: H23, then H24 photos. Do route 2 when the card arrives. Consider route 3 only if
H24 shows a video socket. Keep routes 4-5 in reserve. Meanwhile, most software effort goes to
the dog, which works.

Sources:
- [OM System webcam manual](https://learning.omsystem.com/OM-5MarkII/zz_html_manual/en/webcam_273.html): webcam mode without a card
- [Mobius Mini2 manual](https://www.manualslib.com/manual/2864052/Mobius-Mini2.html?page=6): remove the card to get webcam mode
- [Insta360 X5 troubleshooting](https://onlinemanual.insta360.com/x5/en-us/troubleshooting/connection/connect-computer): mode menu, direct port, try another cable
- [Tom's Guide forum](https://forums.tomsguide.com/threads/vivitar-action-cam-not-sub-streaming-to-pc.431156/?view=date): cheap action cam not detected until it is in PC-cam mode
