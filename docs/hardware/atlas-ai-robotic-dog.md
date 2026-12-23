# Atlas AI Robotic Dog (Fengma 2444A): hardware and interface reference

Compiled 2026-12-22 from the owner's manual photos, FCC filings, app listings and open-source reverse-engineering projects.
Nothing in this document has been tested on the owner's unit.

**Confidence labels**

| Label | Meaning |
|---|---|
| **[Confirmed]** | Read directly from this product's manual, FCC filing or app listing |
| **[Sibling]** | Measured or documented on a closely related product, not on this one |
| **[Inferred]** | A conclusion drawn from evidence; the reasoning is given |
| **[Unknown]** | Looked for and not found |

---

## 0. Findings on the owner's unit (updated as tests run)

| Date | Test | Result | Meaning |
|---|---|---|---|
| 2026-12-22 | Photos (`photos/README.md`) | Battery is an **18650 Li-ion, 1200 mAh, 3.7 V, 4.44 Wh** with a 2-pin plug. Remote takes **2 × AA**. No model label on the belly | Settles §3 conflicts. **[Confirmed]** |
| 2026-12-22 | Remote key labels | Left: ↑ ↓ ← →, centre **pause (Stop)**, PROGRAM. Centre columns: DANCE, SWIM, PATROL, URINATE / power+light, music, STUDY / GREET, AI, COQUETRY (= act cute), BLESSING. Right: KUNGFU, SIT DOWN, GET DOWN, HANDSTAND, PUSH-UP | Matches §4.1. "Backward" (↓) exists on the remote, so the dog can walk backwards. **[Confirmed]** |
| 2026-12-22 | BLE scan, dog off vs on, 20 s each, laptop 1-2 m away (`data/ble-scans/`) | **Identical device sets (24 devices); nothing new when the dog was on.** No named devices, no `0x1100` company ID | The dog does **not** advertise over BLE while idle. Rapidpower dogs advertise at power-on, so this counts **against** §6.1. Consistent with §6.2 (silent until a phone broadcasts a pairing packet) or with classic Bluetooth (invisible to an LE scan). **[Confirmed observation; interpretation Inferred]** |
| 2026-12-22 | Static decompile of the FENG MA APK (`docs/protocols/fengma-ble.md`) | Package `com.frank.fengma` (same developer as the YEL app in §6.2). Commands are **XN297-style 2.4 GHz packets disguised as BLE advertisements**: manufacturer id `0x0006`, non-connectable, 100 ms, pre-whitened for channel 39. Pairing = cmd `D0` for 3 s; commands = cmd `E0` carrying the held button | **None of §6.1-6.3 applies.** The dog has no Bluetooth stack, only a proprietary 2.4 GHz receiver (as the 22-key remote uses). This explains the silent scan. Encoder: `robodog.dog.protocols.fengma`, verified byte-for-byte against the app's code. **[Confirmed from app code; untested on the dog]** |
| 2026-12-23 | `just dog-test` (H10), 4 tries | Never reached the dog: BlueZ "Failed to register advertisement"; bluetoothd: "Failed to add advertisement: Failed (0x03)" for ~10 min right after a suspend/resume. Same code works later | Laptop-side transient, not the dog. Broadcaster now has fallbacks + Bluetooth reset (H16). **[Confirmed]** |
| 2026-12-23 | Owner | The official FENG MA **iPhone** app connects to and controls the dog; the dog does not appear in nRF Connect | Expected: the dog only receives. The iPhone app must use a non-manufacturer-data layout (iOS restriction); capture planned (H17). **[Confirmed / Inferred]** |
| 2026-12-23 | `dog-test --pair` (H16) | **Works.** Light, greet, forward 1 s, turn left 1 s, stop all obeyed; Stop changes the side-light animation | FENG MA broadcast protocol **[Confirmed]** (ADR 0004) |
| 2026-12-23 | Laptop recording the iPhone app (H17) | The iPhone app sends the same 22-byte packets inside 16-bit service UUIDs (PDU offset 16, channel 39). Pair, forward, release, left, greet all equal our encoder's output | **[Confirmed]**; details in `docs/protocols/fengma-ble.md` |

Next test: control the dog from the laptop (hardware task H10).

## 1. Summary for an agent starting cold

1. The product is **item 2444A** by **Shantou Fengma Toys Industrial Co., Ltd.**, FCC ID **2BFMM-2444A-1**. "Atlas" is only the name on the box. **[Confirmed]**
2. It has two separate radio paths: a **2.4 GHz proprietary remote** and **Bluetooth** for the phone app "FENG MA". **[Confirmed]**
3. **Nobody has published the FENG MA Bluetooth protocol.** Three related toy dogs have published findings, and they use three different schemes (section 6). **[Confirmed by search]**
4. The best first guess is the **Rapidpower GATT protocol** (section 6.1). The two apps share the same five sections and the same eight "feed" items. This is a hypothesis. **[Inferred]**
5. The dog has **no known camera, Wi-Fi, SDK or documented telemetry**. **[Unknown]** for telemetry.
6. The most valuable next step is a 10-minute Bluetooth scan (section 7). It decides which of the three schemes applies.
7. If Bluetooth proves impractical, two fallbacks exist: wiring to the remote's 22 buttons (section 8.3), or replacing the control board with an ESP32, which others have done on similar dogs (section 9).

---

## 2. Identity

| Field | Value | Status |
|---|---|---|
| Names seen | Atlas AI Robotic Dog, Atlas Robotic Dog, AI Intelligent Mechanical Dog, FENG MA Smart Robot Dog | Confirmed |
| Manufacturer | Shantou Fengma Toys Industrial Co., Ltd. (Shantou, Guangdong, China) | Confirmed |
| Item numbers | 2444A-1, 2444A-2, 2444A-3, 8877 | Confirmed (FCC report) |
| Difference between them | Declared electrically identical; only item number and colour differ. Only 2444A-1 was tested | Confirmed |
| FCC ID | 2BFMM-2444A-1, filed 2026-05-14 | Confirmed |
| Remote badge | "THUNDER" | Confirmed (manual and FCC photos match) |
| App | FENG MA, by Hangzhou Liegui Technology Co., Ltd. (杭州猎归科技) | Confirmed |

Why the match is certain: the manual filed under this FCC ID has the same title ("AI Intelligent Mechanical Dog"), the same function list and the same wording as the owner's booklet, and the FCC photos show the same "THUNDER" remote.

**Other listings of the same item**

- [MA Toys](https://matoys.net/product/atlas-ai-robotic-dog-2-4g-remote-app-control/) (the owner's listing)
- [Amazon, model 2444A-1](https://www.amazon.com/FENG-MA-Interactive-Control-Programmable/dp/B0H8717F7C)
- [eBay, MPN 2444A-2](https://www.ebay.com/itm/227473279018) and [eBay, model 2444A-2](https://www.ebay.com/itm/137779282679)
- [Amazon, ANTSIR, part number 2444A](https://us.amazon.com/ANTSIR-Smart-Interactive-Companion-Remote/dp/B0H3671BG1)

---

## 3. Physical and electrical facts

| Item | Value | Source |
|---|---|---|
| Dog size | about 32 x 17 x 20 cm | MA Toys (labelled approximate) |
| Dog size, alternate | 7.68 x 5.87 x 12.59 in (19.5 x 14.9 x 32.0 cm) | eBay 2444A-2 listing |
| Remote size | about 15 x 8.7 x 3.2 cm | MA Toys |
| Dog battery | one 3.7 V rechargeable lithium pack, removable | Manual |
| Battery capacity | 1200 mAh | eBay 2444A-2 image text and the ANTSIR 2444A listing; not in the manual |
| Remote battery | 2 x 1.5 V **AA** per the manual; the FCC report says **AAA** | Conflict: check the compartment |
| Charging | pack is unplugged from the dog and connected to a USB lead | Manual |
| Feet | small wheels visible at the end of each leg | Manual photos |
| Lighting | amber side panels and front "eye" lights | Manual, MA Toys |
| Speaker | yes (voice prompts, songs, stories) | Manual, MA Toys |
| Weight, payload, walking speed, runtime | **[Unknown]** | |

**Operating behaviours that affect any controller [Confirmed, manual]**

- Power on: hold the switch on the belly. The dog speaks a voice prompt.
- **Auto power-off:** if unused for a long time the dog shuts down and must be switched on by hand. The timeout is not stated.
- Because the pack is unplugged to charge, the dog cannot be charged in place without modification. **[Inferred]**
- The battery compartment is closed with a screw.

---

## 4. Functions

### 4.1 Remote control

Hold the power button to pair with the dog; a short press toggles the light. The FCC photos and the manual show **22 keys**.

| Group | Functions named in the manual |
|---|---|
| Basic | Forward, Left turn, Right turn, Backward, Stop |
| Actions | Swimming, Patrolling, Urinating, Greeting, Acting cute, Blessing, Sitting, Lying down, Handstand, Push-ups, Programming |
| Entertainment | AI, Kung Fu, Dance, Song, Learning |

Physical layout: arrow pad with a centre key and one round key on the left (6), three centre columns of 4, 3 and 4 keys (11), and a diamond of four plus one round key on the right (5). The key labels are too small to read reliably in either photo set. A close-up photo of the remote would settle the key-to-label map.

**Programming mode:** any key except AI, Song and Learning can be recorded into a sequence.

### 4.2 Phone app

The app has five sections: **Voice, Feeding, Control, Programming, Content**.

| Section | Behaviour |
|---|---|
| Voice | Hold the microphone button and speak **in Mandarin**. If no text appears in the prompt box, nothing happens |
| Feeding | Eight icons: gem, water drops, nucleus/radiation, ice cream, meat/bone, sun, battery, fuel pump. Each triggers a sound and action |
| Control | On-screen copy of the remote |
| Programming | Four arrows plus about 12 action buttons; "Execute" runs the sequence, "Delete" clears it |
| Content | Numbered items under Dance, Song, AI and Story (roughly 4, 3, 4 and up to 8; small print, so approximate) |

The start screen has a "蓝牙连接 / Connection" (Bluetooth connection) button and a Chinese/English switch. Chinese is the default.

A second screen selects the product variant: **Mechanical dog, Turret mech dog, Armed mech dog, Excavation robotic dog**. The app therefore serves several models, probably with a shared base command set plus extras. **[Inferred]**

---

## 5. The 2.4 GHz remote link

All values are from the [FCC test report](https://fccid.io/m/e8acd30d7cf97b055ff8315284c7784dc2b92d45ae8573d66e74b7bbdada27a0.pdf) unless noted.

| Parameter | Value |
|---|---|
| Rule part | FCC 15.249 |
| Range | 2405-2475 MHz |
| Modulation | **GFSK** |
| Channels | **25** |
| 20 dB bandwidth | 1.245 / 1.348 / 1.374 MHz (low / middle / high) |
| Burst length (T_on) | **0.20 ms** |
| Burst period | **12.28 ms** (about 81 packets per second) |
| Duty cycle | 1.63 % |
| Antenna | PCB trace, 0.17 dBi |

**Channel list (MHz):** 2405, 2407, 2408, 2410, 2411, 2414, 2418, 2422, 2425, 2427, 2428, 2435, 2445, 2451, 2452, 2453, 2454, 2462, 2469, 2470, 2471, 2472, 2473, 2474, 2475.

**The remote's circuit board [Confirmed, FCC internal photos]**

- Single-sided board marked **TS-FM1300TA**, dated 2025.11.03 (read from a low-resolution photo).
- Two small 14/16-pin chips. The one beside the antenna is presumably the radio SoC. Neither marking is legible.
- Carbon-contact keypad on the same board.

**What this suggests [Inferred]**

- 0.20 ms at 1 Mbit/s is about 200 bits, or 25 bytes including preamble, address and checksum. The payload is therefore short, probably under 17 bytes.
- The modulation, bandwidth and burst timing are typical of XN297/nRF24-class toy radios. Two robot dogs from another Shantou maker declare such chips: XNS102C in the [Subotech BG1536](https://device.report/shantou-subotech-toy/bg1536) and XN297LBW in the [BG1544](https://device.report/shantou-subotech-toy/bg1544). **That does not prove Fengma uses the same part.**
- An irregular 25-channel list implies frequency hopping or a per-pairing channel choice. A replay tool must follow it.

**Tools if this path is chosen**

- [goebish/nrf24_multipro](https://github.com/goebish/nrf24_multipro): nRF24L01 multi-protocol transmitter, useful as a reference for XN297 emulation.
- [pascallanger/DIY-Multiprotocol-TX-Module](https://github.com/pascallanger/DIY-Multiprotocol-TX-Module): a large library of toy protocols.
- An SDR covering 2.4 GHz to capture bursts first.

---

## 6. Bluetooth: three documented schemes in this product class

No public description of the FENG MA protocol was found. These three are the candidates.

| | 6.1 Rapidpower | 6.2 YEL / FansiKids | 6.3 "TS-1300RA" dog |
|---|---|---|---|
| Transport | BLE GATT connection | BLE **advertisements**, no connection | Reported as an L2CAP channel |
| Commands known | Yes, full table | Yes, full table | No |
| Run on real hardware | Yes | Yes | Not solved |
| Link to the Atlas | Same app sections and feed items | Same product type | Same board-name family |

### 6.1 Rapidpower GATT protocol: strongest functional match

Source: [GainSec/RapidPower-RoboDog](https://github.com/GainSec/RapidPower-RoboDog) ([protocol write-up](https://github.com/GainSec/RapidPower-RoboDog/blob/main/PROTOCOL.md)). It includes a Python library, a web dashboard and a REST/WebSocket API, and its author marks it as working on real hardware. [Deluciferrral/rapiddog](https://github.com/Deluciferrral/rapiddog) is a derivative that adds an LLM "brain" and an iPhone app; its protocol file is identical.

**Why it may apply [Inferred]:** the Rapidpower app also has voice, control, content, feeding and programming. Its eight feed items (water, bone, ice, gem, battery, sun, oil, nucleus) are the same eight as on the Atlas feeding screen. The action lists also overlap heavily.

**Why it may not:** the apps come from different developers (Shantou Huahui versus Hangzhou Liegui), and copied features do not require a copied protocol.

| Property | Value |
|---|---|
| Advertised name | `Rapidpower-dog` (one variant: `Rapidpower-dog-fire`); often advertises no name, with a randomised address |
| Pairing | none |
| Write characteristic | `b02eaeaa-f6bc-4a7e-bc94-f7b7fc8ded0b` |
| Notify characteristic | `10e2fde2-d7fe-4845-b3f3-a32010ebb095` |
| Write type | **With response.** Writes without response were silently ignored |
| Characteristic discovery | The vendor app picks the first service that has both a writable and a notifying characteristic |

**Packet: always 7 bytes**

```
F0 | TYPE | PARAM_HI | PARAM_LO | ~TYPE | ~PARAM_HI | ~PARAM_LO
```

The last three bytes are the bitwise complement of the middle three. Example, forward: `F0 2A 00 01 D5 FF FE`.

| TYPE | Class | PARAM |
|---|---|---|
| `2A` | Actions | table below |
| `12` | Dance | 1-4 |
| `18` | Story | 1-4 |
| `1E` | Music | 1-4 |
| `24` | Sleep | 1-4 |
| `30` | Feed | 1 water, 2 bone, 3 ice, 4 gem, 5 battery, 6 sun, 7 oil, 8 nucleus |
| `36` | Per-leg pose | four hex digits: front-left, front-right, back-left, back-right |

| Action | PARAM | Action | PARAM |
|---|---|---|---|
| Forward | `0001` | Attack | `001F` |
| Turn left | `0004` | Surrender | `0022` |
| Turn right | `0007` | Urinate | `0025` |
| **Stop** | `000A` | Handstand | `0028` |
| Swim | `000D` | Patrol | `002B` |
| Sit | `0010` | Kung fu | `002E` |
| Greet | `0013` | Push-up | `0031` |
| Get down | `0016` | *Backward* | *`0002`* |
| Act cute | `0019` | *Strafe left / right* | *`0005` / `0008`* |
| Handshake | `001C` | *Stand up* | *`0011`* |

*Italic opcodes are the author's guesses, not observed values.* Backward matters for navigation, so verify it first.

Leg pose codes: front 0° = 4, 40° = 5, 45° = 3, 80° = 6, 85° = 2, 120° = 1; back 0° = 3, 45° = 4, 50° = 2, 75° = 5, 90° = 1, 110° = 6. Neutral pose: `F0 36 44 33 C9 BB CC`. Rapidpower-type dogs have leg position sensors; it is unknown whether the Atlas does.

Notifications arrive but nobody has decoded them.

### 6.2 YEL / FansiKids broadcast protocol

Source: [assueromorais/robocao-ble-controller](https://github.com/assueromorais/robocao-ble-controller) ([protocol, in Portuguese](https://github.com/assueromorais/robocao-ble-controller/blob/main/docs/PROTOCOL.md)). It was recovered from the bytecode of the app `com.frank.yeldog` and tested by the author on one dog.

There is **no GATT connection**. The phone broadcasts manufacturer data with company ID `0x1100`. The payload is `07` followed by an 11-byte packet:

| Byte | Meaning |
|---|---|
| 0 | Header |
| 1-3 | Random phone ID, each byte 1-254 |
| 4-6 | Robot ID, zeros while pairing |
| 7 | Counter, 0-254 |
| 8 | Command |
| 9 | Sum of bytes 0-8, low 8 bits |
| 10 | `AA` |

| Family | Models | Pair | Reply | Command |
|---|---|---|---|---|
| A | 66005, 66006, 66008 | `D0` | `D1` | `E0` |
| B | 66009, 66010, 66011 | `D5` | `D6` | `E5` |

- **Pairing:** broadcast the pair packet while scanning. The robot replies with an advertisement whose raw bytes hold the reply header at index 2, your phone ID at 3-5 and the robot ID at 6-8.
- **Repeat:** re-broadcast the current packet every 300 ms. The counter advances only when the command changes.
- **Commands, family B:** 0 stop, 1 forward, 2 back, 3 left, 4 right, 6 music, 7 hula hoop, 8 story, 9 sit, 10 lie, 11 crawl, 12 stretch, 13 swim, 14 walk upright, 15 affection, 17 back paw, 18 patrol, 19 pause.
- **Programming:** send 16 to enter, 0 to reset, up to 16 steps, then 20 to execute.
- **No feedback:** the sender cannot tell whether the robot is still on.

Practical note: this needs a radio that can **advertise** custom manufacturer data, such as an ESP32, an Android phone or Linux with BlueZ. The Python library `bleak` is a central/client and cannot do it alone.

### 6.3 The "TS-1300RA" dog: strongest hardware match

Source: [hangar2apps/robot-dog](https://github.com/hangar2apps/robot-dog), a teardown of Amazon item B0FL6GTHL4.

- Its radio/MCU board is marked **TS-1300RA** (2025-07-08). The Atlas remote is marked **TS-FM1300TA** (2025-11-03). The shared "TS-…1300" naming suggests one electronics supplier, with T for transmitter, R for receiver and FM for Fengma. **[Inferred]**
- The README says the vendor app talks over an **L2CAP dynamic channel, not standard GATT**, which defeated the author's phone captures.
- **Treat that with care.** The same repository's assessment file still lists GATT enumeration as pending and includes no capture.
- The author gave up on the radio and replaced the board (section 9).

---

## 7. How to identify the Atlas's scheme

1. Install **nRF Connect** (Android or iOS). Turn the dog on and keep the FENG MA app closed.
2. Scan, note all devices, switch the dog off, and scan again. The entry that disappears is the dog. If nothing disappears, it may only listen for broadcasts (scheme 6.2).
3. Read the result:

| What you see | Meaning | Next step |
|---|---|---|
| Characteristics `b02eaeaa…` and `10e2fde2…` | Rapidpower protocol | Try the GainSec library: Stop, then Sit |
| A connectable device with other write/notify characteristics | Own GATT protocol | Capture traffic (step 4) |
| Company ID `0x1100`, or nothing until the app connects | Broadcast scheme likely | Scan with a second phone while the app connects and commands |
| Connects but exposes almost no GATT | Possible L2CAP or classic Bluetooth | Capture traffic, check for classic audio profiles |

4. **Capture on Android:** enable Developer options → Bluetooth HCI snoop log, restart Bluetooth, open FENG MA, connect, then press each button three times with pauses. Pull a bug report and open the log in Wireshark. Filter `btatt.opcode == 0x52 || btatt.opcode == 0x12` for GATT writes. Broadcast commands show up as LE advertising-data commands instead.
5. **Inspect the Android app.** The manual's QR code points to `http://app.lieguikeji.com/index.php?p=front&c=index&a=index&code=fengma`, which offers a direct APK. Open it in `jadx` and search for `writeCharacteristic`, `startAdvertising`, `createL2capChannel`, `UUID` and `F0`/`AA` constants. **The APK was not downloaded or analysed for this document.** It is the single richest untapped source.

**Safe first command:** always test Stop before any movement, with the dog on its side or held so the legs are free.

---

## 8. Control options compared

| Option | Effort | Latency | Two-way | Main risk |
|---|---|---|---|---|
| 8.1 Bluetooth from a computer or ESP32 | Low once the protocol is known | Low | Possibly | Protocol unknown today |
| 8.2 Emulating the 2.4 GHz remote | High | about 12 ms per packet | No | Chip, address and hopping unknown |
| 8.3 Electrically pressing the remote's keys | Medium | Tens of ms | No | Soldering 22 contacts |
| 8.4 Replacing the control board | High | Lowest | Yes | Loses stock gaits and sounds |

Notes on 8.3: the remote runs on 3 V and uses a carbon-contact matrix read by a small chip. Analog switches or optocouplers across the needed contacts reproduce key presses with no protocol work. Only about five keys (four directions and stop) are needed for driving. **[Inferred from the PCB photo; trace the matrix before wiring.]**

---

## 9. Inside similar dogs [Sibling]

The Atlas dog itself has no public teardown. The FCC photos cover only the remote.

| | Rapidpower 8008M | ClawDog donor (SDL-8008 board) | TS-1300RA dog |
|---|---|---|---|
| Source | [52audio teardown](https://www.52audio.com/archives/242695.html) | [keynight/ClawDog](https://github.com/keynight/ClawDog) | [hangar2apps/robot-dog](https://github.com/hangar2apps/robot-dog) |
| Main chip | Jieli AC6965E Bluetooth audio SoC, 24 MHz | Unmarked; author guesses JX3721 | Unidentified ARM; **SWD pads exposed** |
| Leg drive | One DC motor per leg | One DC motor per leg | Four DC gear motors |
| Leg position sensing | Potentiometer per leg | 3-wire potentiometer per leg | None mentioned |
| Motor drivers | 4 x MX1616S, plus SA8301 for the claw | 5 x SA8301 | Separate board, dual drivers, 16 MHz crystal |
| Amplifier / flash | TC8002D / KH25L3233F (32 Mbit) | | |
| Battery | 14500 cell, 600 mAh, DW01A protection | 14500 cell, about 1000 mAh | 3.7 V, about 1200 mAh |
| Weight | 786.9 g | about 500 g | |
| Remote | VB6824B offline voice chip, 3 x AAA | 2.4 GHz board | |

**Points likely to carry over to the Atlas [Inferred]**

- One motor per leg, so it walks by swinging whole legs. It cannot sidestep, and turning is by left/right difference.
- In the 8008M, the foot wheels are passive and the shoulder motors do the walking. The Atlas also has foot wheels.
- Expect wheel slip and drift, so step counts are not odometry.

**Caution with ClawDog's documents:** the README contains unresolved merge-conflict markers, and one table swaps the PWM and direction pin descriptions. Check pins with a meter.

**Working ESP32 replacement design:** hangar2apps wires an ESP32 to two DRV8833 drivers (left pair and right pair), keeps the stock charge board, and exposes a small HTTP API: `POST /drive {"left": -255..255, "right": -255..255}`, `POST /stop`, `GET /state`. Movement stops after about 0.6 s without a new command. Phase 1 was marked in progress.

**Useful discussion:** [issue 3 on that repository](https://github.com/hangar2apps/robot-dog/issues/3) compares dog variants for an ESP32-S3 camera conversion.

---

## 10. App details

| Item | Value |
|---|---|
| iOS | [FENG MA, id6755325688](https://apps.apple.com/us/app/feng-ma/id6755325688), needs iOS 15.6+ |
| Versions | 1.0 on 2025-12-09 through 1.8 on 27 June 2026; notes say only "fix bugs" |
| Android | APK from the QR-code page |
| HarmonyOS | "FENGMA" in Huawei AppGallery (per manual) |
| Privacy label | Developer declares no data collected; policy at `http://app.adamasp.com/policy.html` |
| Rating | 3.0/5 from only 2 ratings ([MWM](https://mwm.ai/apps/feng-ma/6755325688)) |

The same developer publishes many near-identical toy apps, which may share code and protocol with this one: [MOKA TOYS](https://apps.apple.com/us/app/moka-toys/id6753206473), [AI ROBOT DOG](https://apps.apple.com/us/app/ai-robot-dog/id6756303680), [670 R/C Robot Dog](https://apps.apple.com/us/app/670-r-c/id6747345285), [757 R/C](https://apps.apple.com/us/app/757-r-c/id6745711646), [Yearlo](https://apps.apple.com/us/app/yearlo/id6749200294), [GC TOYS](https://apps.apple.com/us/app/gc-toys/id6756859580), [JY TOYS](https://apps.apple.com/us/app/jy-toys/id6753741681), [GW R/C](https://apps.apple.com/us/app/gw-r-c/id6753790219) and [WiCamCar](https://apps.apple.com/us/app/wicamcar/id6747079348). A protocol published for any of these is worth trying.

**Privacy precedent [Sibling]:** the YEL dog's app was a debug build that sent microphone audio to Baidu and iFlytek cloud services. That was a different app, but it is a reason to inspect FENG MA before granting microphone access.

**User reports [Sibling]:** [Rapidpower app reviews](https://play.google.com/store/apps/details?id=com.zhongrun.robotdog&hl=en_US) complain of failed pairing, repeated microphone prompts and the language resetting to Chinese. No substantive owner reviews of the Atlas/2444A were found.

---

## 11. Open questions, in order of value

1. Which Bluetooth scheme does it use? (section 7)
2. What does the FENG MA APK contain?
3. Does the dog accept Bluetooth and remote commands at the same time, and does either block the other?
4. Does a movement command run until Stop, or does it need repeating?
5. How long is the idle auto-off, and does a repeated harmless command prevent it?
6. How much weight can it carry while walking? Weigh the dog, then add mass in 25 g steps.
7. Which chip is on the main board? A photo of the opened belly would answer this and show whether debug pads exist.

---

## 12. Sources

**This product**
- [FCC listing 2BFMM-2444A-1](https://fccid.io/2BFMM-2444A-1) · [test report PDF](https://fccid.io/m/e8acd30d7cf97b055ff8315284c7784dc2b92d45ae8573d66e74b7bbdada27a0.pdf) · [internal photos PDF](https://fccid.io/m/1a33bb9ffbe8a7fc12d8986f022fb6b1737e85d3b9557fe3692583f04f627c72.pdf) · [external photos PDF](https://fccid.io/m/e53a988fd81f1e970b1230d723516a1884136bb94a5695b1c1cba5ecb1be316f.pdf) · [antenna spec PDF](https://fccid.io/m/e6fda4b620e1b3d79ba16a17863f292cc5c59a5ce2a762631945834c25deb779.pdf) · [manual PDF (scan)](https://fccid.io/m/82f7a9dd0c50bf07ff129e552ee49d3b7938f8fa90f1fd5e15ff009f9eb29c3b.pdf)
- [All Fengma FCC filings](https://fccid.io/2BFMM)
- [Manuals+ copy of the manual](https://manuals.plus/shantou/2444a-1-ai-intelligent-mechanical-dog-manual) (seen in search results; the page itself could not be opened)
- Owner's photos of the printed manual, pages 1-6

**Related projects**
- [GainSec/RapidPower-RoboDog](https://github.com/GainSec/RapidPower-RoboDog)
- [Deluciferrral/rapiddog](https://github.com/Deluciferrral/rapiddog)
- [Sunny10-coder/robodog-remote](https://github.com/Sunny10-coder/robodog-remote): Flutter remote for the Rapidpower dog. **Its command bytes are placeholders**; use GainSec's instead
- [assueromorais/robocao-ble-controller](https://github.com/assueromorais/robocao-ble-controller)
- [hangar2apps/robot-dog](https://github.com/hangar2apps/robot-dog)
- [keynight/ClawDog](https://github.com/keynight/ClawDog)
- [sunxinrui504/small_dog_web_control](https://github.com/sunxinrui504/small_dog_web_control): a DIY STM32 dog using a JDY-23 module with service FFE0 / characteristic FFE1. Unrelated hardware, but a good Web Bluetooth example
- [52audio teardown of the 8008M (Chinese)](https://www.52audio.com/archives/242695.html)
