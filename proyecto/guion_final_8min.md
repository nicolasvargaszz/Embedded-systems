# Gym Coach IA: 8-minute script

Group 6 · Final demo · Tuesday 22 Dec 2026, 10:20 · Deck: `Gym_Coach_IA_Final_Demo_v3.pptx` (10 slides)

| # | Slide | Who | Time |
|---|---|---|---|
| 1 | Title | Fabian | 0:15 |
| 2 | What it does | Fabian | 0:45 |
| 3 | Since the midterm | Fabian | 0:40 |
| 4 | How it works | Mathias | 0:45 |
| 5 | The station | Mathias | 0:30 |
| 6 + 7 | Dataset + Model | **Alfredo** | 0:50 |
| 8 | Rep counter | Juan | 0:40 |
| 9 | **Live demo**: Alfredo exercises, Juan narrates at the laptop | Alfredo + Juan | 2:40 |
| 10 | Results | Mathias | 0:35 |
| | **Total** | | **7:40** |

Change from the long script: **Alfredo does the exercises** (the model was tuned on him) and **Juan narrates** at the laptop. Juan is already at the laptop for slide 8, and Alfredo walks to the mark while Juan talks.

The rule: say only the lines below. Details stay for the questions.

---

**1. Title (Fabian, 0:15)**
Good morning. We are Group 6, and this is Gym Coach IA: a box that watches you train, recognizes the exercise, counts your reps, and tells you when a rep is wrong. Everything runs on the Wio Terminal.

**2. What it does (Fabian, 0:45)**
It knows four states: biceps curl, squat, leg extension and rest. For each exercise it follows one joint angle, and in the squat it also checks the torso. A rep only counts if it starts from rest, reaches the target angle, comes back, and is not too fast. If it breaks a rule, it is counted as an error with the reason, like "go lower" or "chest up". All of these decisions are taken on the Wio, not on a computer.

**3. Since the midterm (Fabian, 0:40)**
At the midterm the classifier worked, but the count was not reliable, because the camera was in a different place every day. So we did not build a bigger model. We made the system repeatable: the camera and the Wio in one box, the user on a floor mark, a check before every session, new data recorded in that station, a test on a person the model never saw, and a fixed rep counter. Mathias.

**4. How it works (Mathias, 0:45)**
Thank you. The camera feeds the Grove Vision AI V2, which runs YOLOv8 pose and finds 17 body keypoints. They go to the Wio over I2C at about three frames per second. On the Wio: four joint angles, a two-second window, our Edge Impulse classifier every 200 milliseconds, and the state machine that judges every rep. The result goes to the screen and the buzzer. The Wio also creates its own Wi-Fi network, so a phone can show the count. The laptop is only a dashboard.

**5. The station (Mathias, 0:30)**
The station is what made it repeatable: lens one meter high and level, the user on a mark three meters away, right side to the camera. Our check measured 3.2 frames per second with the whole body in every frame. This morning we tested it in this room, with the lights on and off. Alfredo.

**6 + 7. Dataset and model (Alfredo, 0:50)**
Thank you. We recorded the new data inside the station, through the Wio, so the training data has the same camera and frame rate as the demo. A voice-guided recorder runs each take and asks for the real number of reps, which we use to check the counter. Three people recorded, and one of them only for testing: a completely new person.
*(next slide)*
The model is the same small network as the midterm, quantized to int8. With the station data, the score for the demo user went from 0.68 to 0.77 F1. On the new person it is 0.81, and it chose the right exercise in 10 of 10 takes. Juan.
*(Alfredo walks to the mark.)*

**8. Rep counter (Juan, 0:40)**
Thank you. We replayed our recordings through the same code that runs on the Wio and found two bugs. In AUTO mode, when the classifier hesitated, the Wio switched exercise and reset the count: one squat take counted only 2 of 16 reps. Now it keeps the exercise while reps keep coming, and that take went to 11. Second, the camera loses you for about a second at the bottom of a squat, so we raised that tolerance. On new people: 54 curls counted for 53, 44 squats for 43. Let's see it live.

**9. Live demo (Juan narrates, Alfredo exercises, 2:40)**
1. **Framing (10 s).** Juan opens Framing: "Alfredo is on the mark, three meters away. This is what the Wio sees." Then **Start set**.
2. **Curls (30 s, 5 slow reps, bottle up to the shoulder).** Juan: "It recognized the curl by itself. Every valid rep: a tone, the counter goes up, a green bar."
3. **Squats (40 s).** Alfredo stands still 3 s, then 4 slow squats, then **one squat leaning the chest forward**. Juan: "AUTO switched to squat by itself. Now a bad rep: chest too far forward. Red bar, the reason, and the coach says 'chest up'."
4. **End set (10 s).** Juan: "The summary: valid reps, errors, and technique."
5. **No laptop (60 s).** Juan gives the phone to David with the page open. Alfredo moves the USB cable from the laptop to the power bank; the Wio restarts in about 15 s. Juan: "Now there is no computer. Please press Start set on the phone." Alfredo does curls; the count goes up on David's phone.

If it fails: reseat the Grove cable and replug the USB. After 30 s with nothing, show the video.

**10. Results (Mathias, 0:35)**
To summarize: with people the model never saw, it chose the right exercise in 10 of 10 takes and counted within one or two reps. This morning another person it had never seen tried it, and it counted correctly. The limit is the camera, three frames per second, so reps must be slow. What we learned: a fixed station mattered more than a bigger model, replaying real data through the firmware found our bugs, and every cable has to be fixed inside the box. Thank you, we are happy to take questions.
