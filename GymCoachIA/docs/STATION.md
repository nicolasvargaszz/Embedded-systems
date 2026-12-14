# Camera station: tripod mount (plan A)

The midterm demo miscounted reps because the camera saw the person from a different place than in
training: 49 of the 60 failed reps were "incomplete range", which means the camera could not see the
limb in a clean profile. The fix is a station that puts the camera in exactly the same spot every
time: when recording the new dataset, when testing, and at the final demo.

Plan A uses a cheap phone tripod. It needs no 3D printing, no design software and no tools beyond
scissors and tape. Plan B (no tripod) is at the end.

## What the station must guarantee

These numbers come from `proyecto/protocolo_grabacion.md` section 1. Every recording and the demo
use the same ones:

- Lens center **1.0 m** above the floor.
- Lens **3.0 m** from the person's feet, measured along the floor.
- Camera **level** (0° tilt), not pointing up or down.
- Person in **right profile** to the camera, on a plain matte sheet, nobody else in the image.

If the person does not fit in the image, move the tripod back and write the new distance in the
protocol. Never fix it by tilting the camera, and never change the numbers in the middle of the
recordings: the model learns what the camera sees from that exact spot.

## Shopping list

- **Phone tripod with a phone clamp.** It must reach 1.0 m at the lens with the legs fully open and
  the center column mostly down, so it does not wobble. A tabletop mini tripod is too short. A
  bubble level on the head helps; a phone level app works too.
- **A rigid plate** for the camera: foam board, corrugated plastic or a piece of thin acrylic, cut to
  the width the phone clamp accepts (the range is on the clamp's package).
- **Double-sided foam tape** or adhesive velcro, plus a few **small zip ties**.
- **Velcro straps** (the reusable cable kind) to hold the Wio on the tripod column.
- **USB-C data cable, 2 m or more**, from the Wio to the laptop. Check that it carries data: some
  cheap cables only charge. Plug it in and run `ls /dev/cu.usbmodem*`; if nothing appears, it is
  a charge-only cable.
- **Painter's or gaffer tape** (it peels off the classroom floor) and a **tape measure** of at least 3 m.

## Build the camera head

1. Cut the plate to the clamp width and a bit taller than the Vision AI board plus the camera.
2. Stick the camera module near the top of the plate, centered, lens facing out. Use foam tape on
   the back of the camera board, never on the lens or the ribbon.
3. Stick the Grove Vision AI V2 board below or behind the camera with foam tape or velcro, so the
   ribbon reaches without stretching.
4. Lay the camera ribbon flat and tape it to the plate at two points. Bend it gently and never crease
   it. A loose ribbon is the known failure from the midterm: boot log `dw_iic_write err ... Fail:-60`
   and `code 4` replies mean it is not seated (see "If something goes wrong").
5. Put the plate in the phone clamp with the lens on the clamp's center line, and close the clamp firmly.
6. Put the level on top of the plate (or a phone with a level app against it) and adjust the head
   until it reads 0°. Lock the head.

## Where the Wio goes

The Wio rides on the tripod, strapped to the center column just below the head with velcro straps,
screen facing the operator. Three reasons:

- The Grove cable from the kit is short, so the Wio has to stay close to the Vision AI.
- The Vision AI is powered from the Wio's Grove port. Keep the Vision AI's own USB port unplugged.
- Only one cable leaves the tripod: the long USB-C cable to the laptop.

Use the **left Grove port** (viewed from the screen), as in the wiring table in `README.md`. Hold the
Grove cable to the column with a zip tie so its weight does not pull on the Vision AI connector.
Run the USB-C cable down one tripod leg (tape it in two places) and tape it flat on the floor to the
laptop table, so nobody trips over it during the demo.

Shake the tripod gently once everything is on. If the head sags or the clamp slips, move the Wio
lower on the column, closer to the legs.

## Place it the first time and mark the floor

Do this once, in the room where you record. Repeat it in the demo room on the day.

1. Put the sheet on the wall and tape an **X** on the floor where the feet go, about a step in
   front of the sheet.
2. Tape an **arrow** at the X for the direction the person faces, so the right side is toward the camera.
3. Measure **3.0 m** from the X, straight out and perpendicular to the sheet, and tape a mark. The
   lens goes directly above that mark.
4. Open the tripod over the mark. Hang a string with a small weight from the lens, or just look from
   the side, to check that the lens is right above the mark.
5. Raise the column until the lens center is at **1.0 m**. Put a strip of tape on the column at the
   lock, so the next time you set it up you can stop at the tape without measuring again.
6. Check the level again (raising the column can move it).
7. Tape the **outline of the three tripod feet** on the floor.
8. For the leg extension, tape a **rectangle** for the chair legs, with the chair in profile too.
9. Take a phone photo of the whole station from behind the tripod. It helps you rebuild it quickly.

## Check it with the panel

```bash
cd GymCoachIA
~/.venvs/gym-coach/bin/python tools/panel.py --chequeo   # firmware, fps and pose quality: all PASS
~/.venvs/gym-coach/bin/python tools/panel.py             # then open http://localhost:8000
```

Press **Framing** in the panel and stand on the X. Every line in the station check must be a ✓:
shoulder, elbow, wrist, hip, knee and ankle seen; right side to the camera; head and feet inside the
image; in profile. Do it standing and at the **bottom of a squat**: if the feet or head touch the
edge, the tripod is too close. Framing turns itself off after 60 s, because it slows the Wio to
about 1.5 fps.

## Demo day

Bring: tripod with the camera head already built, Wio, Grove cable, long USB-C cable, sheet, tape,
tape measure, the station photo, and the laptop with `panel.py` working.

Setup, about 10 minutes, before the demo slot:

1. Sheet on the wall, X and arrow on the floor.
2. Measure 3.0 m, open the tripod on it, raise the column to the tape strip, check the level.
3. Tape the tripod feet and the chair rectangle.
4. Plug the USB-C cable into the laptop, run `panel.py --chequeo`, then the panel and Framing.
5. Turn on projector mode in the panel (press **P**) before starting.

## Plan B: no tripod

If there is no time to buy a tripod, use the same camera plate on a stack of boxes or books on a
table or chair:

1. Stack them until the lens center is at **1.0 m**, and put the stack with its front edge above the
   3.0 m mark.
2. Tape the plate upright to the top box, with something heavy behind it so it does not tip back.
   Check it is level with a phone level app.
3. Put the Wio on the top box next to the plate.
4. Tape the outline of the stack on the floor and keep the same boxes for every session.

It looks less tidy, but it works just as well for the model, because what matters is that the
camera is in the same place every time.

## If something goes wrong

- **`code 4` from the Vision AI or `Fail:-60` in its boot log:** the camera ribbon is loose. Reseat
  it, tape it flat, and unplug and replug the Wio's USB.
- **The panel says it cannot see the legs or the feet:** the tripod is too close or too low. Check the
  3.0 m and 1.0 m marks before changing anything else.
- **Framing says the camera sees the LEFT side:** the person is facing the wrong way. Follow the arrow on the floor.
- **The image looks tilted or the angles drift between sessions:** the head moved. Level it again and
  check the column is at the tape strip.
- **No `/dev/cu.usbmodem*` port:** charge-only USB cable, or the cable is loose at the Wio.

## Later: the circuit on the same tripod

If the new circuit (LED ring and 4-digit display) gets built, it can be mounted on a small board
strapped to the tripod column below the Wio, facing the person exercising. That keeps the jumper
wires short and lets the person see the feedback from 3 m away. This depends on the circuit
decision, which is still open.
