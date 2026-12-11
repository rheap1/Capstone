# IMU-Based Approach to Tremor Measurement: Comparing Parkinson's Disease and Essential Tremor

Capstone project, BIOL_EN/BME 4980W Bioengineering Design, University of Missouri–Columbia (Fall 2026).

Team: Tate Cseri, Rhea Pookulangara, Sophie Thomas, Shokhsanam Uktamova.
Advisors: Dr. Kevin Gillis, Dr. Syed Shah.

## What this project does

An Arduino reads a BNO085 IMU (acceleration and rotation, 100 times per second) while a vibration motor
generates tremor-like motion. Python scripts save the recordings and analyze them. The same analysis was
tested on real Parkinson's (PD) and essential tremor (ET) patients from the public PADS dataset.

**Main finding:** tremor frequency alone did not separate PD from ET (both about 6 Hz, p = 0.49),
but comparing tremor at rest with tremor while holding a posture did (p = 0.0004).

## How the programs fit together

```
Our device:     tremor_logger_motor.ino  ->  capture_imu.py   --\
                                                                 >-->  analyze_tremor.py  -->  results
Patient data:   PADS dataset             ->  pick_pads_files.py --/
```

| File | Runs on | What it does |
|---|---|---|
| `arduino/tremor_logger_motor/tremor_logger_motor.ino` | Arduino Due | Reads the IMU at 100 Hz and pulses the motor at a set frequency through the DRV2605L driver |
| `python/capture_imu.py` | Laptop | Records the Arduino's output and saves it as a CSV file |
| `python/analyze_tremor.py` | Laptop | Finds tremor frequency and power with an FFT; compares PD and ET |
| `python/pick_pads_files.py` | Laptop | Picks the patients and tasks we used from the PADS dataset |

## Hardware

- Arduino Due
- Adafruit BNO085 9-DOF IMU, connected to SDA1/SCL1
- Adafruit DRV2605L haptic motor driver, connected to SDA/SCL
- DC motor with an off-center weight

## How to run it

**1. Install the Python packages (once):**

```
pip install -r requirements.txt
```

**2. Arduino:** in the Arduino IDE, install the libraries "Adafruit BNO08x" and "Adafruit DRV2605 Library",
then upload `tremor_logger_motor.ino` through the Due's Programming Port. In the Serial Monitor (115200 baud)
you can type `f5` (pulse at 5 Hz), `s127` (full strength) or `x` (motor off).

**3. Record a trial** (close the Serial Monitor first; find your port under Tools > Port):

```
python python/capture_imu.py --port COM3 --seconds 30 --motor f5 --out trial_5Hz.csv
```

**4. Analyze a recording:**

```
python python/analyze_tremor.py --file trial_5Hz.csv
```

**5. Analyze the patient data:** download the PADS dataset (link below), unzip it, then:

```
python python/pick_pads_files.py "path/to/unzipped/folder"
unzip pads_subset.zip -d pads_subset
python python/analyze_tremor.py --pads pads_subset
```

This prints the PD vs. ET comparison and saves the chart `pads_pd_vs_et.png`.

## Data

Patient data is not stored in this repository. It comes from:

Varghese, J., Brenner, A., Plagwitz, L., van Alen, C., Fujarski, M., & Warnecke, T. (2024).
PADS - Parkinsons Disease Smartwatch dataset (version 1.0.0). PhysioNet. https://doi.org/10.13026/m0w9-zx22

Free download, no login: https://physionet.org/content/parkinsons-disease-smartwatch/1.0.0/

## AI disclosure

Code was developed with assistance from Claude (Anthropic). The team reviewed and ran all scripts,
and all reported results were verified against the original data.
