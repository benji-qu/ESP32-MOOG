# shift_test.py - investigate the "goes right, then slightly left" shifts.
# It repeats trial-like moves WITHOUT corrections and records the platform angle every ~20 ms, so you can
# see exactly what the lid does: overshoot, the dip back, settling, and drift after it stops.
# Run it with the Run button, hands off the platform. It takes about 3 minutes.
# Output: a summary table in the console and /shift_log.jsonl on the board (copy it to the laptop and
# run laptop/plot_shift.py to see the angle-versus-time curves).
import time, random, json
import tilt_hw as hw

TARGETS = (-8, -2, 2, 8)         # degrees (+ = right side lower)
REPS = 3                         # repeats per target and mode
MODES = ("direct", "staged")     # direct: start -> target.  staged: start -> target-APPROACH -> target (as trial.py)
APPROACH_DEG = hw.APPROACH_DEG
START_RANGE = 8
RAMP_MS = 700
PAUSE_MS = 300
HOLD_MS = 1500                   # watch the platform this long after the last move
STEP_MS = 20                     # one sample per step
LOG = "/shift_log.jsonl"

t_rec, a_rec, u_rec, mark = [], [], [], []
t0 = 0

def sample():
    t_rec.append(time.ticks_diff(time.ticks_ms(), t0))
    a_rec.append(round(hw.read_roll(2), 2))
    u_rec.append(round(hw.current_us()))

def move(deg, ms, label):
    """Same glide as hw.move_deg, but samples the sensor on every step."""
    mark.append((len(t_rec), label))
    start = hw.current_us()
    target = hw.us_for(deg)
    steps = max(1, ms // STEP_MS)
    for i in range(1, steps + 1):
        hw.servo_us(start + (target - start) * i / steps)
        time.sleep_ms(STEP_MS - 6)
        sample()

def hold(ms, label):
    mark.append((len(t_rec), label))
    for _ in range(ms // STEP_MS):
        time.sleep_ms(STEP_MS - 6)
        sample()

def analyse(i_end, direction):
    """Numbers for the last move: i_end = index where the last move ended, direction = +1 rising, -1 falling."""
    a = a_rec
    final = a[-1]
    after = a[i_end:]
    settled = a[i_end + 10] if i_end + 10 < len(a) else a[-1]          # about 200 ms after the move
    drift = final - settled
    # overshoot: how far beyond the final value, in the direction of travel
    over = max((x - final) * direction for x in a[i_end - 10:i_end + 25] ) if i_end >= 10 else 0
    over = max(0.0, over)
    # reversal: after the platform first gets within 1 deg of the final value, the largest step back against travel
    run = None; back = 0.0
    for x in a[i_end - 15:]:
        if run is None or (x * direction) > (run * direction):
            run = x
        back = max(back, (run - x) * direction)
    return final, over, back, drift

print("Hands off the platform. Starting shift_test...")
hw.move_deg(0, 800)
time.sleep_ms(800)
log = open(LOG, "w")
rows = []
for mode in MODES:
    for target in TARGETS * REPS:
        start = random.randint(-1000 * START_RANGE, 1000 * START_RANGE) / 1000
        t_rec.clear(); a_rec.clear(); u_rec.clear(); del mark[:]
        t0 = time.ticks_ms()
        move(start, RAMP_MS, "to start")
        hold(PAUSE_MS, "pause")
        if mode == "staged":
            move(target - APPROACH_DEG, RAMP_MS, "to pre")
            hold(PAUSE_MS, "pause")
            direction = 1
        else:
            direction = 1 if target > a_rec[-1] else -1
        move(target, RAMP_MS, "to target")
        i_end = len(t_rec)
        hold(HOLD_MS, "hold")
        final, over, back, drift = analyse(i_end, direction)
        rows.append((mode, target, start, final, over, back, drift))
        log.write(json.dumps({"mode": mode, "target": target, "start": round(start, 2), "t": t_rec, "a": a_rec,
                              "u": u_rec, "marks": mark}) + "\n")
        log.flush()
        print("%-6s target %+5.1f start %+5.1f -> final %+6.2f (err %+5.2f)  overshoot %.2f  dip-back %.2f  drift %+.2f" % (
            mode, target, start, final, final - target, over, back, drift))
        time.sleep_ms(400)
log.close()
hw.move_deg(0, 800)
hw.servo.duty_u16(0)

print("")
print("SUMMARY (average over all trials of each mode)")
for mode in MODES:
    r = [x for x in rows if x[0] == mode]
    n = len(r)
    print("  %-6s  |error| %.2f deg   overshoot %.2f   dip-back %.2f   |drift| %.2f   (%d moves)" % (
        mode, sum(abs(x[3] - x[1]) for x in r) / n, sum(x[4] for x in r) / n,
        sum(x[5] for x in r) / n, sum(abs(x[6]) for x in r) / n, n))
print("How to read it: 'overshoot' = how far past the final angle the lid went; 'dip-back' = the largest")
print("backward step after getting there (the 'right then slightly left' you saw); 'drift' = slow creep")
print("after the move ended. Copy /shift_log.jsonl to the laptop and run laptop/plot_shift.py.")
