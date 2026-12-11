"""
capture_imu.py
--------------
WHAT THIS DOES:
  The Arduino sends IMU readings to the computer through the USB cable.
  This script "listens" to that cable for a set number of seconds and
  saves every reading into a CSV file (a spreadsheet-style text file).
  It can also tell the motor what to do (for example, pulse at 5 Hz)
  right before recording starts.

BEFORE YOU RUN IT (one time only):
  Open a terminal and type:   pip install pyserial

HOW TO RUN IT:
  1. Plug in the Arduino Due (Programming Port), with the
     tremor_logger_motor sketch already uploaded.
  2. CLOSE the Arduino Serial Monitor. Only one program can use the USB port
     at a time, so the script won't work if the Serial Monitor is open.
  3. Find the port name: in the Arduino IDE go to Tools > Port.
       Windows looks like:  COM3
       Mac looks like:      /dev/cu.usbmodem1101
  4. Open a terminal in the folder where this file is saved and type
     (change the port name to yours):

       python capture_imu.py --port COM3 --seconds 30 --motor f5 --out trial_5Hz.csv

  --port     = which USB port the Arduino is on (required)
  --seconds  = how long to record (default: 30 seconds)
  --motor    = motor command to send first (optional). Same commands as the
               Serial Monitor: f5 = pulse at 5 Hz, f9 = 9 Hz, c = continuous,
               x = off, s100 = strength 100. Leave it out to keep the motor off.
  --out      = name of the file to save (default: imu_data.csv)

  The motor is switched OFF automatically when recording ends.

WHAT THE SAVED FILE LOOKS LIKE:
  t_ms,ax,ay,az,gx,gy,gz,motor
  0,0.0039,0.0000,-0.0273,-0.0078,0.0000,0.0000,1
  10,0.0039,0.0312,0.0000,0.0215,0.0000,0.0000,1
  ...
  t_ms       = time in milliseconds since the Arduino started
  ax, ay, az = how fast the sensor is speeding up in each direction (m/s^2)
  gx, gy, gz = how fast the sensor is rotating around each direction (rad/s)
  motor      = 1 if the motor was ON at that moment, 0 if OFF
"""

import argparse   # lets us type settings (port, seconds, file name) when running
import time       # lets us keep track of time
import serial     # talks to the USB port (this is the "pyserial" package)

COLUMNS = "t_ms,ax,ay,az,gx,gy,gz,motor"
NUM_COMMAS = COLUMNS.count(",")   # a good data line has this many commas


# ---- Step 1: Read the settings typed in the terminal ----
parser = argparse.ArgumentParser()
parser.add_argument("--port", required=True)
parser.add_argument("--seconds", type=float, default=30)
parser.add_argument("--motor", default=None)
parser.add_argument("--out", default="imu_data.csv")
args = parser.parse_args()


# ---- Step 2: Connect to the Arduino ----
# 115200 is the communication speed. It MUST match Serial.begin(115200)
# in the Arduino sketch, or the data comes out as garbage.
ser = serial.Serial(args.port, 115200, timeout=1)

# The Arduino restarts itself whenever a program connects to it,
# so we wait for it to finish starting up (the IMU can take a few tries).
print("Waiting for the Arduino to start...")
ready = False
wait_until = time.time() + 15
while time.time() < wait_until:
    line = ser.readline().decode(errors="ignore").strip()
    if line.startswith("#"):
        print(line)                     # show startup messages
    if line == COLUMNS:                 # the Arduino prints this when it's ready
        ready = True
        break
if not ready:
    print("The Arduino didn't say it was ready. Check the messages above.")
    ser.close()
    raise SystemExit

# ---- Step 3: Send the motor command, if one was given ----
if args.motor:
    ser.write((args.motor + "\n").encode())
    print(f"Sent motor command: {args.motor}")


# ---- Step 4: Record data and save it to the CSV file ----
rows_saved = 0
print(f"Recording for {args.seconds} seconds...")

with open(args.out, "w") as file:
    # Write the column names as the first line of the file
    file.write(COLUMNS + "\n")

    stop_time = time.time() + args.seconds

    # Keep going until the recording time is up
    while time.time() < stop_time:

        # Read one line from the Arduino and turn it into normal text
        line = ser.readline().decode(errors="ignore").strip()

        # Skip empty lines
        if line == "":
            continue

        # Lines starting with "#" are status messages from the Arduino.
        # Show them, but don't save them.
        if line.startswith("#"):
            print(line)
            continue

        # A good data line has exactly 8 values (7 commas).
        # Anything else is a broken/partial line, so we skip it.
        if line.count(",") == NUM_COMMAS:
            file.write(line + "\n")
            rows_saved += 1


# ---- Step 5: Turn the motor off, disconnect, and report ----
ser.write(b"x\n")
time.sleep(0.2)
ser.close()
print(f"Done! Saved {rows_saved} readings to {args.out}")
print(f"That's about {rows_saved / args.seconds:.0f} readings per second "
      f"(should be close to 100).")
