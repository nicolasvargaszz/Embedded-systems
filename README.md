# Gym Coach IA

TinyML gym coach that counts repetitions and checks technique on the device. A pose model runs on a Grove Vision AI V2 camera, the Wio Terminal turns the keypoints into joint angles, counts reps with rule-based feedback, and an Edge Impulse classifier recognizes the exercise. Team project for the NTUST Embedded Systems course (2026).

## How it works

```mermaid
flowchart LR
    CAM["OV5647 camera"] --> V["Grove Vision AI V2<br/>YOLOv8n-pose 256<br/>17 body keypoints"]
    V -- "I2C" --> W["Wio Terminal"]
    subgraph W2["Wio Terminal firmware"]
        A["Joint angles<br/>elbow, knee, hip, torso"] --> R["Rep counter<br/>rules per exercise"]
        A --> EI["Edge Impulse classifier<br/>curl, squat, extension, rest"]
    end
    W --> A
    R --> O["RGB LED, 3 LEDs,<br/>buzzer, LCD"]
    EI --> O
    W -- "USB" --> P["PC panel (localhost)<br/>live angles, reps, voice,<br/>session CSV"]
```

Supported exercises: preacher curl, squat and leg extension. Once the pose model is loaded on the Vision AI, counting runs without a laptop or Wi-Fi.

## Results (mid demo, 2026-10-27)

| Model | Result |
|---|---|
| Edge Impulse classifier v1.0.3, test set | 86.6 % accuracy, F1 0.90 |
| Same model running live on the Wio | 86 % correct |

Hardware in use at the mid demo: Wio Terminal, Grove Vision AI V2 + OV5647, common-anode RGB LED, 3 LEDs and the Wio buzzer. The firmware also supports an SG90 servo, a TM1637 display and a XIAO ESP32-C3 bridge to Blynk; those are written but not wired yet (the servo browned out the Wio, so builds use `--no-servo`).

## Repository layout

| Folder | What it is |
|---|---|
| `GymCoachIA/` | Wio Terminal firmware (counting, technique rules, outputs, Edge Impulse adapter, XIAO + Blynk bridge) with its tools and tests. See its own [README](GymCoachIA/README.md). |
| `proyecto/` | `coach_pc.py`: live view and data recorder on the PC (Edge Impulse format, 10 Hz), plus the pose model and recorded data |
| `vision_wio/` | Vision AI V2 to Wio over I2C test, showing the camera on the LCD |
| `clases/` | Course checkpoints and homework (servo, microphone, DHT20, RGB, gestures) |
| `GRABAR_DATOS.md` | Step-by-step guide (Spanish) to record data, train in Edge Impulse and flash the Wio |

## Tests

```bash
cd GymCoachIA
g++ -std=c++17 tests/test_core.cpp -o /tmp/test_core && /tmp/test_core   # rep counter and angle math
cd tests && python3 -m unittest test_dataset                              # dataset export, splits, F1
```

The C++ test drives the rep counter with synthetic angle sequences for each exercise (21 checks). The Python tests cover parsing serial frames, resampling to 10 Hz, exporting Edge Impulse CSVs, participant-disjoint splits and the F1 evaluation. CI runs both on every push.

## Tech

C++ (Arduino), Python, TinyML, Edge Impulse, YOLOv8n-pose on the Grove Vision AI V2, SenseCraft, Wio Terminal, XIAO ESP32-C3, Blynk.
