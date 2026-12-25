# Mounting the Insta360 X3 on the dog (with the snow-kit straps)

Written 2026-12-24 for H41. Status: **design, not yet built**. What the snow kit contains
exactly is **[Unknown]**: the owner describes "straps and mount brackets used for skiing or
snowboarding". This design uses parts that such kits usually have, with fallbacks for each.

## What we know about the dog's body

From the belly photo (`photos/dog-belly.jpg`) and the size listings (atlas dossier §2):

- The body is a long box, about **32 × 15 cm**, about 20 cm tall standing.
- The leg joints (the big black gear hubs) sit at the four corners. Between the front and
  rear joints there is a **clear middle section about 10 cm long**, with the orange side
  panels (the side lights) on each side.
- Underneath, from front to back: the power button, the battery door (one screw), then the
  **speaker grille**, toward the rear.
- Payload: **[Unknown]**. The X3 is 180 g; with a mount it is about 230–250 g. H29 tests
  this with a stand-in weight first.

## The design: a "saddle" (strap around the waist, camera upright on top)

```
        side view                                  seen from the front
                                                 
              ┌──┐  ← X3 standing upright,             ┌──┐
              │  │    lenses facing front/back         │  │
              │  │                                     │  │
             ─┴──┴─ ← quick-release buckle          ═══╧══╧═══ ← strap mount base
    ┌───────═══════════────────┐                  ║┌────────────┐║
    │ head   saddle  │         │ ← body           ║│   body     │║ ← strap goes
    └──┬──┬────═══─────────┬──┬┘                  ║└────────────┘║   right round
       │  │  strap goes    │  │                   ╚══════════════╝   the waist
      legs   round here   legs                          belly
          (middle section, between the leg joints)
```

**Parts (snow kit first, then fallbacks):**

| Job | From the snow kit | Fallback |
|---|---|---|
| Girth strap round the dog's waist | the **helmet / head strap** (elastic band with a buckle) or a ski-pole / handlebar strap | a long Velcro cable tie, or two wide rubber bands |
| Base on the dog's back | the strap's own mount base, or a **flat adhesive mount** threaded onto the strap (don't stick it to the dog) | a small piece of stiff card under the strap |
| Camera holder | the X3's **quick-release / two-prong mount adapter** with its 1/4" screw | the 1/4" thumb screw the X3 came with |
| Anti-slip | a strip of the kit's foam pad, or a square of rubber shelf liner, under the base | a few turns of tape on the strap, sticky side out |
| Safety leash | the kit's **lanyard / wrist strap**, tied from the camera mount to the girth strap | a shoelace |
| Lens protection | **lens guards**, if the kit has them | none: avoid tricks (below) |

**Why this layout:**

- **Middle section only.** Nothing touches a leg joint, so the strap can't jam a leg or
  rub a gear. The speaker grille stays uncovered.
- **Centred over the legs.** The weight sits at the dog's balance point, between the front
  and rear legs. A camera on the head or the tail would tip the dog when it walks.
- **Upright camera, lenses front and back.** That's how the X3 is designed to stand, and
  the software's views assume it (`--reframe auto`, `--x3-height`). The dog's body then
  fills only the bottom of the 360° picture.
- **Low.** About 25–28 cm lens height is high enough to see over the dog's head, and still
  stable. `self-locate`/`web --walls` default to 0.25 m (`--x3-height`): measure it and pass
  the real value.
- **The microphone is well placed.** The X3's mics are on top of the dog; the speaker is
  on the belly, so the dog's body sits between them. The software also ignores everything
  except "stop" for 8 s after a trick, so the dog's own music isn't taken as a command.

## Optional: the "drone view" mast

If the kit has the **Invisible Selfie Stick**, a short mast gives a third-person view from
above and behind. The X3 erases the stick from the 360° picture, so it looks like a drone is
following the dog. Fix the stick's foot under the girth strap, pointing straight up, and
extend **only one or two sections (20–30 cm)**. This is great for video and navigation, but
it's top-heavy: walking on a flat floor only, and slowly. Not for the first test.

## For testing with a cable: the "leash"

USB webcam mode (H27) needs a cable but gives video *and* sound with no Wi-Fi setup. Run a
long, light USB-C cable from the camera up to your hand and hold it slack above the dog, like
a leash. Never let the cable pull the dog. The camera also charges while it streams.

## Rules while the camera is on the dog

- First, **H29** (the stand-in weight) with the whole mount, and the dog's legs free.
- **No tricks** that roll or tip the dog: handstand, push-up, swim, kung fu, dance. They can
  throw the camera, and the lenses scratch easily. Walking, turning, sit, lie down and greet
  are fine.
- Keep the lanyard tied, and stay within arm's reach for the first runs.
- Check the strap after every few minutes of walking: it can creep forward.
