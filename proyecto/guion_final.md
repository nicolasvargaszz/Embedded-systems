# Final demo script (8 min, 4 speakers)

Slides: `proyecto/Gym_Coach_IA_Final_Slides.pptx` (speaker notes inside). Every number was measured on our recordings; the source is
in `HANDOFF.md` section 5. Keep the order: what changed since the midterm first, then the demo.

Timing per slide is a target for the rehearsal. Rehearse twice with a stopwatch.

## Speaker 1 (0:00 to 2:00)

**Slide 1: Cover (~30 s)**

"Good morning. We are group 6, Gym Coach IA. Our device watches you exercise, recognizes the
exercise and counts your good repetitions. Everything runs on the Wio Terminal and the Grove
Vision AI, with no phone and no cloud."

**Slide 2: What changed since the midterm (~90 s)**

"At the midterm the classifier worked, but the rep count changed with where the camera was. So we
changed four things.

First, a controlled station. The camera is fixed at 3 meters and 1 meter high, level, and the user
stands on a mark on the floor, right side to the camera, in front of a plain background. At the
midterm every recording came from a different place, and that was the main reason for errors.

Second, a new dataset recorded through the Wio itself, in that same station, so the model learns
exactly what the Wio sees: the camera at 3 frames per second, with its noise.

Third, the rep counter was tuned on real recordings, with the real number of reps counted by a
person. And fourth, the F1 we show comes from a person the model never saw in training."

## Speaker 2 (2:00 to 4:00)

**Slide 3: System diagram and circuit (~60 s)**

"This is the system. The camera sends images to the Grove Vision AI V2, which runs YOLOv8n-pose
and finds 17 body points. Over I2C it sends them to the Wio Terminal. The Wio calculates four
angles: elbow, knee, hip and torso. Then two things run on the Wio at the same time: the Edge
Impulse classifier, which says which exercise it is, and the rep counter. The outputs are the
screen, the RGB LED, three depth LEDs and the buzzer. Here is the circuit in Fritzing." [show it]

**Slide 4: The station and the case (~60 s)**

"Here is the case: the camera on top, the Wio below, everything inside one box, and only one USB
cable comes out. And this is the station card: 3 meters, 1 meter, level, right side, plain
background. It takes five minutes to set up, and the panel has a framing view to check that the
whole body is in the image." [photo of the box, photo of the floor mark]

## Speaker 3 (4:00 to 6:00)

**Slide 5: Dataset and model (~60 s)**

"We recorded three people with a guided session: a voice tells you which exercise to do, records
the take and asks how many reps you really did.

For an honest number we used a person who had never recorded before. The midterm model scored 0.92
on that new person but only 0.68 on me, the demo user. Adding my station data took me to 0.77 and the new person to 0.81;
adding one more person gave the new person 0.88 and me 0.73. So the station data mostly helps whoever recorded
it, and generalizing needs more people. The Wio runs the model that works best for the demo user."

**Slide 6: The rep counter (~60 s)**

"The counter follows one angle per exercise: the elbow for curls, the knee for squats and leg
extensions. A rep counts only if you start from the rest position, reach the target, and come back.
If the range is too short, or the chest leans too much in a squat, the rep is counted as bad and
the device tells you why.

Replaying our recordings through the same code that runs on the Wio, we found two problems and
fixed them. At the bottom of a squat, and when you sit for the leg extension, the camera can lose
you for about one second, and those reps were thrown away. And in automatic mode, when the model
hesitated between squat and leg extension, the counter went back to zero. Now it does not change
the exercise while reps keep coming. In one squat series that took the count from 2 to 11 out of
16." [flow chart of the counter]

## Speaker 4 (6:00 to 8:00)

**Slide 7: Live demo (~90 s)**

"I stand on the mark, right side to the camera. I press Start set. I do slow curls..." [narrate:
the exercise on the screen, the green LED, the count going up, the beep]. "Now squats, slowly,
two seconds down and two seconds up..." [narrate the switch]. "And a bad rep, a short one: it
counts as bad and the screen says why."

If the live demo fails: play the video recorded on Monday in the same station.

**Slide 8: Results and lessons (~30 s)**

"In numbers: with other people, the Wio chose the right exercise in 10 of 10 takes, and the
counter was within one or two reps per exercise. Our lessons: a fixed station mattered more than a
bigger model; at 3 frames per second fast reps hide their lowest point; and the camera ribbon and
the Grove cable must be fixed inside the case. Thank you, we are happy to answer your questions."

## Likely questions

- Why 3 fps? The pose model runs on the Vision AI and the result goes over I2C to the Wio; that is
  the real rate we measured (3.2 to 3.3 fps).
- Why only the right side? The station is fixed, so the user always shows the right side; mixing
  both sides made the angles noisier at the midterm.
- What is the F1 on? On a person who never recorded before (p3), plus the demo user's takes that were left out of training.
- Does it need the laptop? No. The laptop only shows the panel; the Wio counts and classifies alone.
