"""
analyze_tremor.py
-----------------
WHAT THIS DOES:
  Finds the tremor frequency (how many shakes per second) and the tremor
  strength in IMU recordings. It works on two kinds of data:

  MODE 1 - The public PADS dataset (real Parkinson's and essential tremor patients)
    Compares Parkinson's (PD) vs essential tremor (ET) patients in two tasks:
      "Relaxed"    = hands resting in lap   (PD tremor is usually strongest at rest)
      "HoldWeight" = arms held out, holding a weight (ET tremor is usually strongest here)

  MODE 2 - A recording from OUR device (the CSV from capture_imu.py)
    Prints the tremor frequency and strength for that one recording.

BEFORE YOU RUN IT (one time only):
  pip install numpy matplotlib

HOW TO RUN IT:
  Mode 1 (public dataset):
    1. Download the PADS dataset ZIP (free, no login):
       https://physionet.org/content/parkinsons-disease-smartwatch/1.0.0/
    2. Unzip it. Then run (change the folder path to where you unzipped it):
       python analyze_tremor.py --pads "C:/Downloads/parkinsons-disease-smartwatch-1.0.0"

  Mode 2 (our device):
       python analyze_tremor.py --file trial_5Hz.csv

HOW THE ANALYSIS WORKS (simple version):
  1. Remove the first 0.5 seconds (the sensor is still settling).
  2. Remove the slow "drift" so only the shaking is left.
  3. Use an FFT (Fourier transform), which splits the signal into the
     frequencies it contains, like splitting music into notes.
  4. The tremor frequency = the strongest frequency between 3 and 12 Hz.
     The tremor power = how much shaking there is between 3 and 12 Hz.
"""

import argparse
import csv
import glob
import os
import re
import numpy as np

SAMPLE_RATE = 100        # readings per second (our device AND the PADS dataset)
SKIP_SECONDS = 0.5       # ignore the start of each recording (sensor settling)
TREMOR_BAND = (3, 12)    # Hz, the range where tremors happen
G = 9.81                 # 1 g = 9.81 m/s^2 (PADS stores acceleration in g)


# ------------------------------------------------------------------
# The core analysis: find tremor frequency and power in one recording
# ------------------------------------------------------------------
def tremor_frequency_and_power(accel_xyz):
    """
    accel_xyz: array with 3 columns (x, y, z acceleration in m/s^2),
               one row per reading at SAMPLE_RATE readings per second.
    Returns (peak frequency in Hz, tremor power).
    """
    data = accel_xyz[int(SKIP_SECONDS * SAMPLE_RATE):]      # step 1
    if len(data) < 2 * SAMPLE_RATE:                         # need at least 2 seconds
        return np.nan, np.nan

    # Step 2: remove slow drift by subtracting a straight-line fit from each axis
    t = np.arange(len(data))
    for axis in range(3):
        slope, offset = np.polyfit(t, data[:, axis], 1)
        data[:, axis] -= slope * t + offset

    # Step 3: FFT of each axis, then add the 3 axes together
    # (the Hann window just reduces errors at the edges of the recording)
    window = np.hanning(len(data))
    spectrum = sum(np.abs(np.fft.rfft(data[:, axis] * window)) ** 2 for axis in range(3))
    freqs = np.fft.rfftfreq(len(data), d=1 / SAMPLE_RATE)

    # Step 4: look only at the tremor range
    in_band = (freqs >= TREMOR_BAND[0]) & (freqs <= TREMOR_BAND[1])
    peak_freq = freqs[in_band][np.argmax(spectrum[in_band])]
    power = spectrum[in_band].sum() / len(data) ** 2
    return peak_freq, power


# ------------------------------------------------------------------
# Reading files
# ------------------------------------------------------------------
def load_numbers(path):
    """Read a CSV/text file of numbers, skipping any header line."""
    rows = []
    with open(path) as f:
        for line in f:
            parts = line.strip().split(",")
            try:
                rows.append([float(p) for p in parts])
            except ValueError:
                continue            # header or broken line
    return np.array(rows)


def load_pads_accel(path):
    """
    PADS files: comma-separated, acceleration x/y/z (in g) then gyroscope x/y/z.
    Some files may also have a time column first, so we check for that.
    """
    data = load_numbers(path)
    if data.ndim != 2 or data.shape[1] < 6:
        return None
    if data.shape[1] >= 7:                 # first column is time -> skip it
        data = data[:, 1:]
    return data[:, 0:3] * G                # convert g -> m/s^2


def load_our_device_accel(path):
    """Our device's CSV: t_ms,ax,ay,az,gx,gy,gz,motor (acceleration already in m/s^2)."""
    data = load_numbers(path)
    return data[:, 1:4]


def load_pads_conditions(file_list_path):
    """Read file_list.csv and return {patient id: condition}, e.g. {'066': 'Essential Tremor'}."""
    conditions = {}
    with open(file_list_path, newline="") as f:
        for row in csv.DictReader(f):
            conditions[row["id"].zfill(3)] = row["condition"]
    return conditions


# ------------------------------------------------------------------
# Mode 1: compare PD vs ET in the public dataset
# ------------------------------------------------------------------
def analyze_pads(folder):
    conditions = load_pads_conditions(os.path.join(folder, "preprocessed", "file_list.csv"))
    groups = {"Parkinson's": "PD", "Essential Tremor": "ET"}
    tasks = ["Relaxed", "HoldWeight"]

    # results[group][task] = list of (freq, power), one per patient-wrist
    results = {g: {t: [] for t in tasks} for g in groups.values()}

    files = glob.glob(os.path.join(folder, "movement", "timeseries", "*.txt"))
    if not files:
        print("No files found. Check the folder path: it should contain movement/timeseries/")
        return
    print(f"Found {len(files)} recording files. Analyzing...")

    for path in files:
        # File names look like 066_Relaxed1_LeftWrist.txt -> id, task, wrist
        match = re.match(r"(\d+)_([A-Za-z]+?)(\d?)_(\w+)\.txt", os.path.basename(path))
        if not match:
            continue
        patient_id, task = match.group(1).zfill(3), match.group(2)
        group = groups.get(conditions.get(patient_id))
        if group is None or task not in tasks:
            continue                       # not PD/ET, or a task we don't use
        accel = load_pads_accel(path)
        if accel is None:
            continue
        freq, power = tremor_frequency_and_power(accel)
        if not np.isnan(freq):
            results[group][task].append((freq, power))

    # ---- Print a summary table ----
    print("\nMedian tremor frequency (Hz) and power, per group and task")
    print(f"{'Group':6} {'Task':11} {'Recordings':>10} {'Freq (Hz)':>10} {'Power':>10}")
    for group in results:
        for task in tasks:
            values = np.array(results[group][task])
            if len(values) == 0:
                print(f"{group:6} {task:11} {'0':>10}")
                continue
            print(f"{group:6} {task:11} {len(values):>10} "
                  f"{np.median(values[:, 0]):>10.2f} {np.median(values[:, 1]):>10.4f}")

    # Rest vs hold comparison: PD is expected to shake relatively more at rest
    print("\nRest-to-hold power ratio (higher = more tremor at rest than when holding)")
    for group in results:
        rest = [p for _, p in results[group]["Relaxed"]]
        hold = [p for _, p in results[group]["HoldWeight"]]
        if rest and hold:
            print(f"  {group}: {np.median(rest) / np.median(hold):.2f}")

    make_plot(results, tasks)


def make_plot(results, tasks):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("(Install matplotlib to also get a plot: pip install matplotlib)")
        return
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, task in zip(axes, tasks):
        data = [np.array(results[g][task])[:, 0] for g in results if results[g][task]]
        labels = [g for g in results if results[g][task]]
        ax.boxplot(data)
        ax.set_xticks(range(1, len(labels) + 1))
        ax.set_xticklabels(labels)
        ax.set_title(f"Task: {task}")
        ax.set_ylabel("Tremor frequency (Hz)")
    fig.suptitle("PADS dataset: tremor frequency, Parkinson's vs essential tremor")
    fig.tight_layout()
    fig.savefig("pads_pd_vs_et.png", dpi=150)
    print("\nSaved plot: pads_pd_vs_et.png")


# ------------------------------------------------------------------
# Mode 2: one recording from our device
# ------------------------------------------------------------------
def analyze_our_file(path):
    accel = load_our_device_accel(path)
    freq, power = tremor_frequency_and_power(accel)
    print(f"{path}: {len(accel)} readings ({len(accel) / SAMPLE_RATE:.1f} s)")
    print(f"  Tremor frequency: {freq:.2f} Hz")
    print(f"  Tremor power:     {power:.4f}")


# ------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pads", help="folder of the unzipped PADS dataset")
    parser.add_argument("--file", help="a CSV recorded with our device")
    args = parser.parse_args()

    if args.pads:
        analyze_pads(args.pads)
    elif args.file:
        analyze_our_file(args.file)
    else:
        print("Use --pads <folder> or --file <our_recording.csv>")
