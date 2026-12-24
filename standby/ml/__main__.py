"""Run the ML steps without the database packages:  python -m standby.ml train"""
import logging
import sys

from . import pipeline

JOBS = {"train": pipeline.train, "monitor": pipeline.monitor, "report": pipeline.report}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in JOBS:
        sys.exit("usage: python -m standby.ml [train|monitor|report]")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    JOBS[sys.argv[1]]()
