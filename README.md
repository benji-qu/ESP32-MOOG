# MiniMoog

**A miniature one-axis motion platform that measures how well people judge a small tilt, by touch and by touch plus vision.**

Final project of the *Wired for Neuroscience* workshop (ESP32-S3 and MicroPython).
A servo tilts a lid by a small random angle. The participant rests a palm on it and presses **LEFT** or **RIGHT** for "which side is lower?". An MPU6050 on the lid measures the angle that was actually delivered on every trial, and the analysis fits a psychometric curve per condition.

![The MiniMoog platform on the bench](docs/images/build_photo.png)

## The question

How well do people judge a small tilt using different senses, and when two senses are available, do they combine them as well as theory predicts? Each sense gives a noisy estimate of the tilt. The experiment measures that noise (the threshold) and any consistent offset (the bias) for each sense alone and for the senses together. If the combined threshold matches the best possible prediction, the cues were combined well.

| | |
|---|---|
| Condition A | touch only, eyes closed |
| Condition B | touch + vision, eyes open |
| Response | LEFT or RIGHT button, with reaction time |
| Tilts | commanded angles of +/-2 to +/-8 degrees about one (left-right) axis |
| Ground truth | MPU6050 angle, logged on every trial |

Audio (a tone whose pitch maps to the angle) is planned but not built. The inner ear is not tested.

## Hardware

No extra parts were used: everything comes from the workshop kit.

| Ref | Part | Connection |
|---|---|---|
| U1 | ESP32-S3 board | MicroPython |
| U2 | MPU6050 motion sensor, on the lid, edge-mounted | I2C: SDA GPIO 11, SCL GPIO 12 (address 0x68), powered from 3V3 |
| M1 | Micro servo (SG90 type) | signal GPIO 21; own 5 V supply, ground joined to the board |
| C1 | 470 uF capacitor | across the servo's 5 V supply |
| SW1 | LEFT push button | GPIO 4 to GND (internal pull-up, pressed = 0) |
| SW2 | RIGHT push button | GPIO 6 to GND (internal pull-up, pressed = 0) |
| BZ1 | Piezo buzzer | GPIO 7 |
| R1, D1 | 220-330 ohm resistor and LED (optional) | GPIO 5, on while a block is running |

![Circuit schematic](docs/images/minimoog_schematic.png)

*All ground symbols are one net: the servo's supply ground is joined to the ESP32 ground.*

Servo wiring close-up: [docs/images/servo_wiring.png](docs/images/servo_wiring.png).

### The build

A tin lid is the platform. A micro servo tilts it, and the MPU6050 sits on the lid with its X axis pointing up, so the tilt is `atan2(ay, ax)`.

![Annotated photo of the build](docs/images/build_annotated.png)

1. MPU6050 motion sensor, on the lid
2. Tin lid: the tilting platform
3. Micro servo
4. ESP32-S3 on the breadboard
5. LED (optional)
6. Push button (the blue one is RIGHT, the yellow one LEFT)
7. Piezo buzzer
8. 5 V power module for the servo
9. Spirit level, used for calibration

### Mechanics

The servo's pivot has about 4 degrees of slack, so the lid lags the command when it rises. Two things deal with it:

- every positioning ends with a move in the same direction, after a pre-position `APPROACH_DEG = 8` degrees below the target;
- the sensor re-reads the real angle after each move and corrects it (tolerance 0.5 degrees, at most 5 corrections), and the analysis uses the **measured** angle.

Measured on the real board, asked for +3 degrees: 3.06 +/- 0.32 deg when arriving in the usual direction, 6.69 +/- 0.02 deg from the other side.

## Repository layout

```
esp32/            MicroPython code for the board
  tilt_hw.py        hardware layer (pins, servo, sensor, buttons); the one file that must be stored on the board
  calibrate.py      sign check, servo sweep, levelling, repeatability; writes tilt_cal.py to the board
  trial.py          the experiment: instructions, practice, blocks, logging
  mpu_test.py       sensor check
  button_test.py    button check (ghost edges, chatter)
  shift_test.py     records the lid angle during moves (diagnostic)
laptop/           analysis (Python 3)
  quick_summary.py  percent correct per angle and condition
  analyse.py        psychometric fit per participant and condition, with bootstrap intervals
  plot_shift.py     plots the shift_test log
  simulate_experiment.py   generates SIMULATED data to test the pipeline
data/             simulated data and results; real/ holds the early pilot
docs/             project charter, images, presentation and videos
```

## Quick start

1. **Check the parts.** Run `esp32/mpu_test.py` (the sensor is found at address 104 and the angle changes smoothly) and `esp32/button_test.py` (both buttons register).
2. **Store the hardware file on the board:** `mpremote fs cp esp32/tilt_hw.py :` (or save it to the board from your editor). The other scripts are run from the editor with Run; only imported files must be on the board.
3. **Calibrate.** Run `esp32/calibrate.py` and follow the prompts (answer the sign check from the participant's seat; level the lid with a bubble level). It writes `tilt_cal.py` to the board. Restart the board.
4. **Run the experiment.** Set `PARTICIPANT` and `MODE` at the top of `esp32/trial.py` and press Run:
   - `QUICK`: 2 x 20 trials (touch, then touch + vision);
   - `FULL`: 128 trials, 8 angles x 4 repeats, conditions in ABBA order.

   The script prints the instructions, runs 6 practice trials with feedback beeps (not saved), then the blocks. Every trial is printed with angle, direction, truth and response.
5. **Copy the data off the board** (close the editor's serial connection first): `mpremote fs cp :/tilt_P01.csv .` and the same for the `.jsonl`.
6. **Analyse:**

```
pip install -r requirements.txt
python3 laptop/quick_summary.py data/tilt_P01.csv
python3 laptop/analyse.py data/tilt_P*.csv --boot 1000 --out data/results
```

Real participant files `data/tilt_P*.csv` are git-ignored; remove those lines from `.gitignore` if you want to publish yours.

## Data format

`tilt_<ID>.csv`, one row per trial:

| Column | Meaning |
|---|---|
| participant, block, trial | identifiers |
| commanded_deg | angle asked of the servo |
| start_deg | angle at the start of the trial |
| measured_deg | angle read by the MPU6050 just before the beep |
| response | `L` or `R` (empty if no answer within 6 s) |
| rt_ms | reaction time after the beep |
| t_ms | timestamp |
| condition | `touch` or `touch+vision` |

`tilt_<ID>.jsonl` holds the same trials with extra fields (direction of the last move, truth, correct, number of corrections, mode). Practice trials go to `tilt_<ID>_practice.jsonl`.

## Model

For each condition the proportion of "right side lower" answers is fitted with a cumulative Gaussian:

```
P(right) = lapse + (1 - 2*lapse) * Phi((angle - mu) / sigma)
```

`mu` is the bias, `sigma` the noise (smaller means more sensitive), `lapse` the rate of random presses. The 75%-correct threshold is `0.6745 * sigma`. If touch and vision were combined optimally,

```
1/sigma_c^2 = 1/sigma_touch^2 + 1/sigma_vision^2
```

so the combined threshold should be smaller than either alone.

![Psychometric curves and cue combination](docs/images/psychometric_model.png)

*Illustrative curves with assumed sigma values (touch 3.0, vision 4.5, combined 2.5 degrees).*

## Results so far

**Real measurements (platform).** Servo sweep linear at 0.0862 deg per microsecond (misfit 0.15 deg); level at 1902 us; sensor offset -0.43 deg; noise at rest 0.015 deg SD; slack about 3.6 deg. In an early pilot the measured angle was never more than 0.5 deg from the command. That pilot had the two buttons swapped; after recoding, 86-100% of answers were correct at +/-8 deg and 67-79% at +/-2 deg, so the threshold is below 2 deg. The diagnostic below was recorded before the same-direction arrival fix:

![Lid angle during moves, before the fix](docs/images/platform_shift_diagnostic.png)

**Simulated data (not real people).** `data/` holds 20 simulated participants x 128 trials, made by `laptop/simulate_experiment.py` to test the analysis. The fits recovered the generating values on average (touch sigma 2.30 fitted vs 2.68 true) and, as designed, show no vision benefit (2.30 vs 2.32 deg, paired t-test p = 0.95). A few fits are degenerate (sigma near zero) for sharply separable data. **These are not experimental results.**

![Simulated analysis](docs/images/simulated_results.png)

No full two-condition experiment with participants has been run yet.

## Limitations

- One tilt axis (left-right roll); a second axis needs a second servo and a gimbal.
- Touch combines skin and joint position, which this kit cannot separate. A palm judgement is not a vestibular one.
- Servo slack and about +/-1 deg ringing are mitigated, not removed.
- Only a pilot exists; a few participants would give a pilot, not a population result.
- The vision sigma in the simulation is assumed, not measured.

## Next steps

Run the full experiment on participants, measure the vision-alone threshold, build the audio cue and a conflict-cue condition, and compare the measured combined threshold with the prediction.

## Documents

- `docs/presentation/MiniMoog_Presentation.pptx`: project presentation with speaker notes
- `docs/presentation/videos/experiment_video.mp4`: the platform in operation (captioned)
- `docs/presentation/videos/cartoon.mp4`: a 39 s captioned rubber-hose cartoon of the project (an owl scientist runs the rig, a cat participant judges the tilt)
- `docs/project-charter.pdf`: the original idea, data fields and milestones

![Four panels from the cartoon: the question, touch only, the servo slack fix, and touch plus vision](docs/images/cartoon_panels.png)

## License

MIT, see [LICENSE](LICENSE). Copyright (c) 2026 Benjamin Quartiermeister.
