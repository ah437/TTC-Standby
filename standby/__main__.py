"""Command line entry point:  python -m standby <step>"""
import argparse
import logging
import subprocess
import sys

from . import backtest, export, extract, load, publish, recommend
from .config import ROOT


def transform() -> None:
    """Build and test the warehouse with dbt."""
    subprocess.run(["dbt", "build", "--project-dir", "dbt", "--profiles-dir", "dbt"],
                   cwd=ROOT, check=True)


def _ml(job: str):
    """The ML steps need requirements-ml.txt, so they are only imported when used."""
    def step() -> None:
        from .ml import pipeline
        getattr(pipeline, job)()
    return step


STEPS = {
    "extract": extract.run,     # optional: refresh the raw files from the open data portal
    "load": load.run,
    "transform": transform,
    "backtest": backtest.run,
    "recommend": recommend.run,
    "export": export.run,
    "publish": publish.run,              # optional: copy the finished tables to Snowflake
    "publish-local": publish.run_local,  # the same steps against a local stand-in
    "train": _ml("train"),               # compare models and rebuild the live one
    "monitor": _ml("monitor"),           # monthly: check for drift, retrain, promote only a winner
}
PIPELINE = ["load", "transform", "backtest", "recommend", "export"]


def main() -> None:
    parser = argparse.ArgumentParser(prog="standby", description=__doc__)
    parser.add_argument("step", choices=[*STEPS, "all"],
                        help="'all' runs everything except extract, publish and the ML steps")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    for name in PIPELINE if args.step == "all" else [args.step]:
        logging.info("== %s", name)
        STEPS[name]()


if __name__ == "__main__":
    sys.exit(main())
