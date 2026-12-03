# mpu_test.py - first test of the MPU6050 motion sensor ONLY (no servo, buttons or calibration needed).
# Wiring: VCC -> 3V3, GND -> GND, SDA -> GPIO11, SCL -> GPIO12 (AD0 and INT not connected, or AD0 to GND).
#
# Run:  import mpu_test   -> checks the sensor, then prints the tilt for 15 seconds. Tilt the board by hand.
# Roll should be POSITIVE when the participant's RIGHT side is lower. If it is negative, SIGN is -1 (calibrate.py sets it).
from machine import Pin, I2C
from math import atan2, sqrt, degrees

# How is the MPU6050 stuck on the lid?
#   "edge": board stands on its edge, X axis pointing up (ax is about +1 g at level)
#   "flat": board lies flat on the lid (az is about 1 g at level)
MOUNT = "edge"
from struct import unpack
import time

SDA_PIN = 11
SCL_PIN = 12
ADDR = 0x68          # 104 in decimal

i2c = I2C(0, scl=Pin(SCL_PIN), sda=Pin(SDA_PIN), freq=400000)
found = i2c.scan()
print("I2C devices found:", found, "(the MPU6050 should show 104)")

def run():
    if ADDR not in found:
        print("MPU6050 NOT found. Check: VCC on 3V3, GND, SDA on GPIO11, SCL on GPIO12, and that")
        print("the pins are pushed fully into the breadboard (the sensor's pin header is often loose).")
        return
    i2c.writeto_mem(ADDR, 0x6B, b'\x00')           # wake the sensor (it starts asleep)
    time.sleep_ms(100)
    who = i2c.readfrom_mem(ADDR, 0x75, 1)[0]
    print("WHO_AM_I register: 0x%02x (0x68 is normal; some clones report 0x70 or 0x72 and still work)" % who)
    print("Your board stands on its edge: at level ax is about +1 g and the edge tilt is about 0. Tilt the lid left/right: the edge tilt should change smoothly and the other column is meaningless.")
    for _ in range(60):
        ax, ay, az = unpack('>hhh', i2c.readfrom_mem(ADDR, 0x3B, 6))
        ax, ay, az = ax / 16384, ay / 16384, az / 16384   # in g (default range +/-2 g)
        flat = degrees(atan2(ax, sqrt(ay * ay + az * az)))
        edge = degrees(atan2(ay, ax))
        print("ax %+.2f  ay %+.2f  az %+.2f g   tilt(edge-mounted) %+6.1f   tilt(flat-mounted) %+6.1f deg" % (ax, ay, az, edge, flat))
        time.sleep_ms(250)
    print("Done.")

run()
