# trial.py - Tilt-and-Judge experiment. Run calibrate.py first.
# A platform tilts to a random angle; the participant rests a palm on it and presses LEFT or RIGHT for
# "which side is lower". Blocks alternate between conditions: TOUCH only (eyes closed) and
# TOUCH + VISION (eyes open, watching the platform). Every trial is logged as one CSV row.
import time, random, os, json
import tilt_hw as hw

# ===== EXPERIMENT CONFIGURATION =====
PARTICIPANT = "P01"                      # change for every person
MODE = "QUICK"                           # "QUICK" = one block per condition (2 x 20 trials, about 5 min); "FULL" = 4 blocks (128 trials)
if MODE == "QUICK":
    ANGLES = (-8, -2, 2, 8)              # degrees; positive = RIGHT side lower
    REPS_PER_BLOCK = 5                   # 4 angles x 5 = 20 trials per block
    BLOCK_CONDITIONS = ("touch", "touch+vision")
else:
    ANGLES = (-8, -4, -2, -1, 1, 2, 4, 8)   # adjust after the pilot
    REPS_PER_BLOCK = 4                   # 8 angles x 4 = 32 trials per block
    BLOCK_CONDITIONS = ("touch", "touch+vision", "touch+vision", "touch")   # ABBA: balances order and fatigue
                                         # (for half of the participants use the reverse order)
N_BLOCKS = len(BLOCK_CONDITIONS)
EYES = {"touch": "CLOSED", "touch+vision": "OPEN and watching the platform"}
N_PRACTICE = 6                           # practice trials with feedback before the real block (0 = skip); NOT saved in the data files
PRACTICE_ANGLES = (-8, -4, 4, 8)         # clear tilts, so a swapped button mapping shows up at once
START_RANGE = 8                          # random start tilt, +/- degrees (hides the direction cue)
RAMP_MS = 700                            # every move takes exactly this long
APPROACH_DEG = hw.APPROACH_DEG           # the last move to every target rises by this much, always from the same side (> the slack)
PAUSE_MS = 300                           # pause between the start move and the target move
SETTLE_MS = 500                          # let the platform and hand settle before measuring
TOLERANCE_DEG = 0.5                      # re-aim if the measured angle is further off than this
MAX_FIXES = 5                            # at most this many small corrections per trial
RESPONSE_TIMEOUT_MS = 6000
ITI_MS = (800, 1500)                     # random wait between trials
FILE = "/tilt_%s.csv" % PARTICIPANT
FILE_PRACTICE = "/tilt_%s_practice.jsonl" % PARTICIPANT   # practice log, kept apart from the data
FILE_JSONL = "/tilt_%s.jsonl" % PARTICIPANT   # same trials, one JSON object per line

def rand_between(a, b):
    return a + random.randint(0, 1000) / 1000 * (b - a)

def shuffled(items):
    items = list(items)
    for i in range(len(items) - 1, 0, -1):
        j = random.randint(0, i)
        items[i], items[j] = items[j], items[i]
    return items

def file_exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False

def one_trial(target):
    start = rand_between(-START_RANGE, START_RANGE)
    hw.move_deg(start, RAMP_MS)                  # random start, independent of the target
    time.sleep_ms(PAUSE_MS)
    hw.move_deg(target - APPROACH_DEG, RAMP_MS)  # pre-position below the target ...
    time.sleep_ms(PAUSE_MS)
    hw.move_deg(target, RAMP_MS)                 # ... so the final move is always the same direction (takes up the slack)
    time.sleep_ms(SETTLE_MS)
    measured = hw.read_roll(40)
    cmd = target                                 # what we ask the servo for (drifts to cancel the platform's slack)
    fixes = 0
    for _ in range(MAX_FIXES):                   # use the sensor to close the last gap
        err = target - measured
        if abs(err) <= TOLERANCE_DEG:
            break
        fixes += 1
        cmd += err
        if err < 0:                              # must come back down: dip below, then rise onto the target
            hw.move_deg(cmd - APPROACH_DEG, 350)
        hw.move_deg(cmd, 350)
        time.sleep_ms(300)
        measured = hw.read_roll(40)
    hw.wait_all_released()
    hw.beep()                                    # "judge now"
    resp, rt = hw.wait_press(RESPONSE_TIMEOUT_MS)
    hw.wait_all_released()
    return start, measured, resp, rt, fixes

def show_instructions():
    n_trials = N_BLOCKS * len(ANGLES) * REPS_PER_BLOCK
    print("=" * 60)
    print("TILT-AND-JUDGE: how well can you feel which side is lower?")
    print("=" * 60)
    print("WHAT THIS IS")
    print("  A small platform tilts a little to the left or to the right. You judge")
    print("  which side is lower. There are no tricks and no right or wrong feelings:")
    print("  the tilts are often too small to feel, and that is exactly what we measure.")
    print("")
    print("WHAT YOU DO")
    print("  1. Rest your whole palm lightly on the platform. Do not push or hold it.")
    print("  2. Eyes: the screen tells you before each block. TOUCH blocks: eyes CLOSED.")
    print("     TOUCH + VISION blocks: eyes OPEN, look at the platform the whole time.")
    print("  3. The platform moves by itself. Wait until you hear a BEEP.")
    print("  4. After the beep, press LEFT if the LEFT side is lower,")
    print("     or RIGHT if the RIGHT side is lower.")
    print("  5. If you feel nothing, GUESS. You must always press one button.")
    print("  6. Do not touch the platform except with your resting palm. Stay still.")
    print("")
    print("THIS SESSION")
    print("  Participant %s, mode %s: %d trials in %d blocks (%s), about %d minutes." % (
        PARTICIPANT, MODE, n_trials, N_BLOCKS, ", ".join(BLOCK_CONDITIONS), max(2, n_trials * 7 // 60)))
    print("  Press LEFT when you are ready to start each block.")
    print("  Results are saved to %s and %s." % (FILE, FILE_JSONL))
    print("=" * 60)

def feedback(ok):
    """Practice only: two high beeps = correct, one long low beep = wrong or no answer."""
    p = hw.piezo
    if ok:
        for _ in range(2):
            p.freq(2600); p.duty_u16(30000); time.sleep_ms(90); p.duty_u16(0); time.sleep_ms(70)
    else:
        p.freq(450); p.duty_u16(30000); time.sleep_ms(400); p.duty_u16(0)
    p.freq(1800)

def run_practice():
    if N_PRACTICE <= 0:
        return
    print("")
    print("PRACTICE (%d trials, not saved in the data). Same task, but you get feedback. Eyes %s:" % (N_PRACTICE, EYES[BLOCK_CONDITIONS[0]]))
    print("  two high beeps = correct, one long low beep = wrong.")
    print("  If most answers are WRONG, stop and check the button labels: LEFT = left side lower.")
    print("Press LEFT to start the practice.")
    while hw.wait_press(60000)[0] is None:
        pass
    hw.led.value(1)
    fp = open(FILE_PRACTICE, "a")
    right_n = 0
    order = shuffled(PRACTICE_ANGLES * ((N_PRACTICE + len(PRACTICE_ANGLES) - 1) // len(PRACTICE_ANGLES)))[:N_PRACTICE]
    for i, target in enumerate(order, 1):
        start, measured, resp, rt, fixes = one_trial(target)
        truth = "R" if target > 0 else "L"
        ok = resp == truth
        right_n += 1 if ok else 0
        feedback(ok)
        fp.write(json.dumps({"participant": PARTICIPANT, "practice": True, "trial": i, "commanded_deg": target,
                             "measured_deg": round(measured, 3), "truth": truth, "response": resp, "correct": ok if resp else None,
                             "rt_ms": round(rt) if rt else None}) + "\n")
        fp.flush()
        print("practice %d/%d | angle %+5.1f deg (%s lower) | truth %s | response %s | %s" % (
            i, N_PRACTICE, target, "right" if target > 0 else "left", truth, resp if resp else "-",
            "correct" if ok else ("no response" if resp is None else "wrong")))
        time.sleep_ms(int(rand_between(*ITI_MS)))
    fp.close()
    hw.led.value(0)
    hw.move_deg(0, 800)
    print("Practice done: %d of %d correct." % (right_n, N_PRACTICE))
    if right_n <= N_PRACTICE // 3:
        print("WARNING: almost all answers were wrong. The buttons or left/right are probably swapped. Stop (Ctrl-C) and check.")

CSV_HEADER = "participant,block,trial,commanded_deg,start_deg,measured_deg,response,rt_ms,t_ms,condition"
new_file = not file_exists(FILE)
if not new_file:
    with open(FILE) as _f:
        if _f.readline().strip() != CSV_HEADER:
            raise SystemExit("%s is from an older version (different columns). Delete it (and its .jsonl) or change PARTICIPANT, then run again." % FILE)
f = open(FILE, "a")
fj = open(FILE_JSONL, "a")
if new_file:
    f.write(CSV_HEADER + "\n")
    f.flush()

show_instructions()
t0 = time.ticks_ms()
trial = 0
hw.move_deg(0, 800)
run_practice()
for block in range(1, N_BLOCKS + 1):
    condition = BLOCK_CONDITIONS[block - 1]
    print("")
    print("Block %d of %d: %s. Palm on the platform, eyes %s. Press LEFT to start." % (
        block, N_BLOCKS, condition.upper(), EYES[condition]))
    while hw.wait_press(60000)[0] is None:
        pass
    hw.led.value(1)
    for target in shuffled(ANGLES * REPS_PER_BLOCK):
        trial += 1
        start, measured, resp, rt, fixes = one_trial(target)
        f.write("%s,%d,%d,%.2f,%.2f,%.3f,%s,%s,%d,%s\n" % (
            PARTICIPANT, block, trial, target, start, measured,
            resp if resp else "", ("%.0f" % rt) if rt else "", time.ticks_diff(time.ticks_ms(), t0), condition))
        f.flush()
        truth = "R" if target > 0 else "L"                       # ground truth: which side is lower
        side = "right lower" if target > 0 else "left lower"
        if resp is None:
            verdict = "no response"
        else:
            verdict = "correct" if resp == truth else "wrong"
        fj.write(json.dumps({
            "participant": PARTICIPANT, "block": block, "trial": trial,
            "commanded_deg": target, "start_deg": round(start, 2), "measured_deg": round(measured, 3),
            "direction": side, "truth": truth, "response": resp, "correct": (resp == truth) if resp else None,
            "rt_ms": round(rt) if rt else None, "fixes": fixes, "mode": MODE, "condition": condition,
            "t_ms": time.ticks_diff(time.ticks_ms(), t0)}) + "\n")
        fj.flush()
        print("trial %3d/%d | %s | angle commanded %+5.1f measured %+6.2f deg | direction: %-11s | truth %s | response %s | %s | rt %s ms" % (
            trial, N_BLOCKS * len(ANGLES) * REPS_PER_BLOCK, condition, target, measured, side, truth,
            resp if resp else "-", verdict, ("%.0f" % rt) if rt else "-"))
        time.sleep_ms(int(rand_between(*ITI_MS)))
    hw.led.value(0)
    hw.move_deg(0, 800)
    print("Block %d done. Rest for a minute." % block)

f.close()
fj.close()
hw.beep(300)
print("Finished. Copy %s and %s to your laptop (mpremote fs cp :%s .)" % (FILE, FILE_JSONL, FILE))
