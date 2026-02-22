import re
import os

input_dir = "input"
files = os.listdir(input_dir)
for sid in range(1, 6):
    matched = None
    for f in files:
        if f.startswith(f"{sid}-") and f.endswith(".png"):
            matched = os.path.join(input_dir, f)
            break
    print(f"Scene {sid}: {matched}")
