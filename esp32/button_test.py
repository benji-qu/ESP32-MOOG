# button_test.py - check that LEFT (GPIO4) and RIGHT (GPIO6) register every press.
# Run it with the Run button. Phase 1: hands off, 5 s, counts "ghost" presses (noise).
# Phase 2: press each button 5 times at a normal speed; it reports how every press looked:
#   how long it lasted, how many times the contact chattered (bounce), and whether trial.py's
#   debounced reader (wait_press) would have caught it.
from machine import Pin
import time

LEFT_PIN, RIGHT_PIN = 4, 6
L = Pin(LEFT_PIN, Pin.IN, Pin.PULL_UP)
R = Pin(RIGHT_PIN, Pin.IN, Pin.PULL_UP)
btn = {"LEFT": L, "RIGHT": R}

print("PHASE 1: hands off both buttons for 5 seconds (checking for ghost presses)...")
ghosts = {"LEFT": 0, "RIGHT": 0}
t_end = time.ticks_add(time.ticks_ms(), 5000)
last = {k: p.value() for k, p in btn.items()}
while time.ticks_diff(t_end, time.ticks_ms()) > 0:
    for k, p in btn.items():
        v = p.value()
        if v != last[k]:
            ghosts[k] += 1
            last[k] = v
    time.sleep_ms(1)
print("  ghost edges: LEFT %d, RIGHT %d  (should both be 0)" % (ghosts["LEFT"], ghosts["RIGHT"]))
if ghosts["LEFT"] or ghosts["RIGHT"]:
    print("  -> the line is picking up noise: long wires or a loose leg. Try shorter wires, or a 10k resistor")
    print("     from the GPIO pin to 3V3.")

def debounced(p, confirm_ms=20):
    """Same rule as trial.py: pressed, and still pressed 20 ms later."""
    if p.value() != 0:
        return False
    time.sleep_ms(confirm_ms)
    return p.value() == 0

print("\nPHASE 2: press each button 5 times, normal speed, releasing fully each time.")
for name in ("LEFT", "RIGHT"):
    p = btn[name]
    print("\nPress the %s button 5 times (30 s limit)..." % name)
    presses = 0
    t_stop = time.ticks_add(time.ticks_ms(), 30000)
    other = btn["RIGHT" if name == "LEFT" else "LEFT"]
    while presses < 5 and time.ticks_diff(t_stop, time.ticks_ms()) > 0:
        if p.value() == 0:
            t0 = time.ticks_ms()
            edges = 0
            prev = 0
            caught = debounced(p)
            wrong = other.value() == 0
            while True:                         # follow the press until fully released for 30 ms
                v = p.value()
                if v != prev:
                    edges += 1
                    prev = v
                if v == 1:
                    time.sleep_ms(30)
                    if p.value() == 1:
                        break
                time.sleep_ms(1)
            dur = time.ticks_diff(time.ticks_ms(), t0)
            presses += 1
            print("  press %d: %3d ms, chatter edges %d, trial.py would %s%s" % (
                presses, dur, edges - 1, "CATCH it" if caught else "MISS it",
                "  (the other button was also down!)" if wrong else ""))
        time.sleep_ms(1)
    if presses < 5:
        print("  only %d presses seen in 30 s: this button is not registering reliably." % presses)
print("\nDone. 'MISS it' or lots of chatter = loose leg or contact; ghost edges = noise on the line.")
