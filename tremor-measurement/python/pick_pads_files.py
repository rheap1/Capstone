"""
pick_pads_files.py
------------------
Makes a SMALL zip of the PADS recordings we need, so it can be uploaded.
It picks only:
  - patients with Essential Tremor (all of them) and
    Parkinson's "tremor-dominant" type (the ones who actually have tremor)
  - the "Relaxed" (resting) and "HoldWeight" (holding) tasks, both wrists

HOW TO RUN IT:
  Put this file anywhere, then run (change the path to your unzipped PADS folder):
    python pick_pads_files.py "C:/Downloads/parkinsons-disease-smartwatch-1.0.0"
  It creates  pads_subset.zip  in the same place you ran it. Upload that zip.
"""

import csv
import glob
import os
import sys
import zipfile

folder = sys.argv[1]
file_list = os.path.join(folder, "preprocessed", "file_list.csv")
timeseries = os.path.join(folder, "movement", "timeseries")

# Pick the patients
ids = []
with open(file_list, newline="") as f:
    for row in csv.DictReader(f):
        if row["condition"] == "Essential Tremor":
            ids.append(row["id"])
        elif row["condition"] == "Parkinson's" and "tremordominant" in row["disease_comment"]:
            ids.append(row["id"])

# Zip their Relaxed and HoldWeight recordings, plus the patient list
count = 0
with zipfile.ZipFile("pads_subset.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.write(file_list, "preprocessed/file_list.csv")
    for pid in ids:
        for task in ["Relaxed", "HoldWeight"]:
            for path in glob.glob(os.path.join(timeseries, f"{pid}_{task}*.txt")):
                if "RelaxedTask" in path:
                    continue          # skip the "resting while doing math" task
                z.write(path, "movement/timeseries/" + os.path.basename(path))
                count += 1

print(f"Picked {len(ids)} patients and {count} recording files.")
print(f"Saved pads_subset.zip ({os.path.getsize('pads_subset.zip') / 1e6:.1f} MB). Upload this file.")
