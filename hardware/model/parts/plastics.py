"""The plastics the printed parts are made of, and how heavy they are. Which part gets which, and why, is in
docs/decisions.md. The numbers behind it are in LOADS.md."""

NYLON, ASA, SOFT_TPU, TPU, CLEAR = "carbon nylon (PA612-CF15)", "ASA", "TPU 85A", "TPU 95A", "clear PETG"
WEIGHT = {NYLON: 1.03, ASA: 1.07, SOFT_TPU: 1.20, TPU: 1.21, CLEAR: 1.27}  # g/cm3
PLA = 1.24  # what hardware/body/design/export.py counts with, because the published robot is printed in it
