# tilt_hw.py - hardware layer for the MiniMoog project (ESP32-S3, MicroPython)
# Shared by calibrate.py and trial.py. Store this file on the board; run the other scripts from the editor.

from machine import Pin, I2C, PWM
from math import atan2, sqrt, degrees

# How is the MPU6050 stuck on the lid?
#   "edge": board stands on its edge, X axis pointing up (ax is about +1 g at level)
#   "flat": board lies flat on the lid (az is about 1 g at level)
MOUNT = "edge"
from struct import unpack
import time

# ===== PIN CONFIGURATION (workshop pin map; check Appendix A) =====
SERVO_PIN = 21        # servo signal (servo powered from its own 5 V supply, grounds joined)
BTN_LEFT_PIN = 4      # workshop button: "LEFT side is lower"
BTN_RIGHT_PIN = 6     # second button: "RIGHT side is lower"
PIEZO_PIN = 7         # "judge now" beep
LED_PIN = 5           # on while a block is running
SDA_PIN = 11
SCL_PIN = 12

# ===== CALIBRATION (calibrate.py writes tilt_cal.py; defaults are only a first guess) =====
try:
    import tilt_cal as _c
    US_LEVEL, DEG_PER_US, ROLL_OFFSET, SIGN = _c.US_LEVEL, _c.DEG_PER_US, _c.ROLL_OFFSET, _c.SIGN
except ImportError:
    US_LEVEL, DEG_PER_US, ROLL_OFFSET, SIGN = 1900, -0.075, 0.0, 1

APPROACH_DEG = 8              # every positioning ends with a move of this size, always in the same direction
                              # (angle rising). It must be bigger than the platform's slack (about 4-5 deg on this build).
US_MIN, US_MAX = 1500, 2300   # never ask the servo for more than this (level is near 1900 on this build)

# ===== devices =====
i2c = I2C(0, scl=Pin(SCL_PIN), sda=Pin(SDA_PIN), freq=400000)
i2c.writeto_mem(0x68, 0x6B, b'\x00')   # wake the MPU6050
i2c.writeto_mem(0x68, 0x1A, b'\x03')   # low-pass filter, about 44 Hz: less noise

servo = PWM(Pin(SERVO_PIN), freq=50)
piezo = PWM(Pin(PIEZO_PIN), freq=1800, duty_u16=0)
led = Pin(LED_PIN, Pin.OUT)
btn_left = Pin(BTN_LEFT_PIN, Pin.IN, Pin.PULL_UP)     # pressed reads 0
btn_right = Pin(BTN_RIGHT_PIN, Pin.IN, Pin.PULL_UP)

_cur_us = US_LEVEL

def servo_us(us):
    """Send a pulse width in microseconds (clamped to the safe range)."""
    global _cur_us
    us = max(US_MIN, min(US_MAX, us))
    _cur_us = us
    servo.duty_u16(int(us / 20000 * 65535))

def us_for(deg):
    return US_LEVEL + deg / DEG_PER_US

def current_us():
    return _cur_us

def move_us(target_us, ms):
    """Glide to a pulse width over ms milliseconds (same duration for every move)."""
    start = _cur_us
    steps = max(1, ms // 20)
    for i in range(1, steps + 1):
        servo_us(start + (target_us - start) * i / steps)
        time.sleep_ms(20)

def move_deg(deg, ms):
    move_us(us_for(deg), ms)

def arrive_us(us, ms=600):
    """Go to a pulse width and ARRIVE the same way every time: first to a point APPROACH_DEG before it,
    then the last stretch in the direction that raises the angle. The slack in the pivot is then taken up
    identically on every move, so the platform lands in the same place."""
    dip = APPROACH_DEG / max(abs(DEG_PER_US), 0.03)
    sgn = 1 if DEG_PER_US > 0 else -1          # angle rises when the pulse moves in the direction of sgn
    move_us(us - sgn * dip, ms)
    time.sleep_ms(150)
    move_us(us, ms)

def arrive_deg(deg, ms=600):
    arrive_us(us_for(deg), ms)

def read_roll(n=40):
    """Average n accelerometer readings and return the roll angle in degrees.
    Positive = RIGHT side lower (after SIGN and ROLL_OFFSET from calibration)."""
    sx = sy = sz = 0
    for _ in range(n):
        ax, ay, az = unpack('>hhh', i2c.readfrom_mem(0x68, 0x3B, 6))
        sx += ax
        sy += ay
        sz += az
        time.sleep_ms(4)
    sx /= n
    sy /= n
    sz /= n
    if MOUNT == "edge":
        a = degrees(atan2(sy, sx))             # board stands on its edge, X arrow up
    else:
        a = degrees(atan2(sx, sqrt(sy * sy + sz * sz)))   # board lying flat
    return SIGN * a - ROLL_OFFSET

def beep(ms=80):
    piezo.duty_u16(30000)
    time.sleep_ms(ms)
    piezo.duty_u16(0)

def wait_all_released():
    while btn_left.value() == 0 or btn_right.value() == 0:
        time.sleep_ms(5)
    time.sleep_ms(30)

def wait_press(timeout_ms):
    """Wait for ONE button. Returns ('L' or 'R', reaction time in ms) or (None, None).
    Both buttons at once is ignored. Debounced by a 20 ms confirm."""
    t0 = time.ticks_us()
    while time.ticks_diff(time.ticks_us(), t0) < timeout_ms * 1000:
        l = btn_left.value() == 0
        r = btn_right.value() == 0
        if l != r:
            rt = time.ticks_diff(time.ticks_us(), t0) / 1000
            time.sleep_ms(20)
            if (btn_left.value() == 0) == l and (btn_right.value() == 0) == r:
                return ('L' if l else 'R'), rt
        time.sleep_ms(1)
    return None, None
