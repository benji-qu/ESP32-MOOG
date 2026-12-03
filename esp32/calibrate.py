# calibrate.py - run ONCE after building the platform (and again if anything moves).
# It checks the sensor sign, measures how far the servo really tilts the platform,
# finds the level position with a phone spirit level, tests repeatability, and
# writes tilt_cal.py for trial.py to use.
import time
import tilt_hw as hw

CENTER_US = 1900          # about where the platform is level on this build; the sweep is centred here

def mean_sd(v):
    m = sum(v) / len(v)
    return m, (sum((x - m) ** 2 for x in v) / max(1, len(v) - 1)) ** 0.5

print("STEP 1: sign check. Tilt the platform with your hand so the RIGHT side is lower.")
print("        The angle below should become POSITIVE. 8 seconds...")
for _ in range(8):
    print("  roll = %.1f deg" % hw.read_roll(10))
    time.sleep(1)
ans = input("Was it positive when the right side went down? (y/n) ")
sign = 1 if ans.strip().lower().startswith("y") else -1
hw.SIGN = sign
hw.ROLL_OFFSET = 0.0     # ignore any old calibration while measuring

print("\nSTEP 2: sweep. Keep hands off the platform.")
hw.move_us(CENTER_US - 100, 700); time.sleep_ms(600); r1 = hw.read_roll(30)     # which way does the angle go?
hw.move_us(CENTER_US + 100, 700); time.sleep_ms(600); r2 = hw.read_roll(30)
print("  quick probe: %.2f deg at %d us, %.2f deg at %d us" % (r1, CENTER_US - 100, r2, CENTER_US + 100))
if abs(r2 - r1) < 0.5:
    print("The platform did not tilt (or the sensor did not notice). Check the servo, the sensor and the power.")
    raise SystemExit
hw.DEG_PER_US = (r2 - r1) / 200                                                  # rough slope; its sign sets the approach direction
xs, ys = [], []
for us in range(CENTER_US - 100, CENTER_US + 201, 50):   # 1800-2100: skips the stuck end near +17 deg
    hw.arrive_us(us, 500)                 # always arrive the same way
    time.sleep_ms(500)
    r = hw.read_roll(60)
    xs.append(us - CENTER_US)
    ys.append(r)
    print("  %d us -> %.2f deg" % (us, r))
n = len(xs)
mx, my = sum(xs) / n, sum(ys) / n
b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
a = my - b * mx
worst = max(abs(y - (a + b * x)) for x, y in zip(xs, ys))
print("fit: roll = %.2f + %.4f x (us - %d);  worst misfit %.2f deg" % (a, b, CENTER_US, worst))
if worst > 0.3:
    print("WARNING: not very linear. Check the linkage/horn for play before going on.")
us_level = CENTER_US - a / b

print("\nSTEP 3: find LEVEL with a spirit level (a phone level app on the platform).")
print("  Type a pulse width in us (e.g. %d) to nudge the platform, or 'ok' when it is level." % us_level)
cur = us_level
while True:
    hw.arrive_us(cur, 500)
    time.sleep_ms(500)
    print("  now %d us, sensor says %.2f deg" % (cur, hw.read_roll(40)))
    s = input("  new us, or ok: ").strip()
    if s.lower() == "ok":
        break
    try:
        cur = float(s)
    except ValueError:
        pass
level_us = cur
offset = hw.read_roll(100)          # sensor reading when the platform is truly level
print("  level at %.0f us; sensor offset %.2f deg" % (level_us, offset))

print("\nSTEP 4: repeatability. Platform goes to +3 deg 6 times, arriving the SAME way as in trial.py,")
print("        and 6 times arriving from the OTHER side, to show how big the slack is.")
hw.US_LEVEL, hw.DEG_PER_US, hw.ROLL_OFFSET = level_us, b, offset
same, other = [], []
for _ in range(6):
    hw.arrive_deg(3, 500)
    time.sleep_ms(500)
    same.append(hw.read_roll(60))
    hw.move_deg(3 + hw.APPROACH_DEG, 500)       # arrive from above (the wrong way)
    hw.move_deg(3, 500)
    time.sleep_ms(500)
    other.append(hw.read_roll(60))
ms_, ss = mean_sd(same)
mo_, so = mean_sd(other)
print("  same way as trial.py: %.2f +/- %.2f deg (target 3.00);  from the other side: %.2f +/- %.2f deg" % (ms_, ss, mo_, so))
print("  slack (difference between the two ways): %.2f deg" % abs(ms_ - mo_))
hw.move_deg(0, 600)
time.sleep_ms(800)
rest = [hw.read_roll(40) for _ in range(20)]
print("  sensor noise at rest: SD %.3f deg" % mean_sd(rest)[1])

with open("tilt_cal.py", "w") as f:
    f.write("US_LEVEL = %.1f\nDEG_PER_US = %.5f\nROLL_OFFSET = %.3f\nSIGN = %d\n" % (level_us, b, offset, sign))
print("\nSaved tilt_cal.py. Restart the board (Ctrl-D) before running trial.py.")
print("Write down the backlash, the +/- values and the noise: they go in your methods section.")
