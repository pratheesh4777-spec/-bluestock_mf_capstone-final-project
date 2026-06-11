"""
run_pipeline.py — Master Execution Script
==========================================
Bluestock Mutual Fund Capstone Project

Runs the complete end-to-end pipeline in order:
    1. Extract   — fetch NAV data from AMFI API
    2. Transform  — clean, fill, compute returns
    3. Load       — persist to SQLite database
    4. EDA        — generate exploratory charts
    5. Performance — compute and visualise metrics

Usage:
    python run_pipeline.py [--skip-extract] [--skip-eda]

Flags:
    --skip-extract   Skip the extract step (use existing raw data)
    --skip-eda       Skip EDA and performance charts (data pipeline only)
"""

import os
import sys
import time
import argparse
import logging
from datetime import datetime

# ── Logging setup ──────────────────────────────────────────────
os.makedirs("logs", exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(f"logs/pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def run_step(name: str, func, *args, **kwargs):
    """
    Execute a pipeline step, log timing, and handle failures gracefully.

    Parameters
    ----------
    name : str
        Human-readable step name for logging.
    func : callable
        The function to call.
    *args, **kwargs
        Arguments forwarded to func.

    Returns
    -------
    Any
        Return value of func, or None on failure.

    Raises
    ------
    SystemExit
        If the step fails (non-optional steps are hard failures).
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"STEP: {name}")
    logger.info(f"{'='*60}")
    start = time.time()
    try:
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        logger.info(f"✓ {name} completed in {elapsed:.1f}s")
        return result
    except Exception as exc:
        elapsed = time.time() - start
        logger.error(f"✗ {name} FAILED after {elapsed:.1f}s: {exc}", exc_info=True)
        raise SystemExit(1)


def parse_args() -> argparse.Namespace:
    """
    Parse command-line arguments.

    Returns
    -------
    argparse.Namespace
        Parsed arguments with skip_extract and skip_eda flags.
    """
    parser = argparse.ArgumentParser(
        description="Bluestock MF Capstone — Full ETL + Analysis Pipeline"
    )
    parser.add_argument(
        "--skip-extract",
        action="store_true",
        help="Skip data extraction and use existing raw data",
    )
    parser.add_argument(
        "--skip-eda",
        action="store_true",
        help="Skip EDA and performance chart generation",
    )
    return parser.parse_args()


def main() -> None:
    """
    Orchestrate the complete pipeline.

    Steps run in order:
        1. extract_all()            — extract.py
        2. transform_all()          — transform.py
        3. load_all()               — load.py
        4. run_eda()                — eda.py
        5. run_performance_analysis() — performance.py
    """
    args = parse_args()
    pipeline_start = time.time()

    logger.info("╔══════════════════════════════════════════════════════╗")
    logger.info("║     BLUESTOCK MF CAPSTONE — PIPELINE STARTING        ║")
    logger.info(f"║     {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}                              ║")
    logger.info("╚══════════════════════════════════════════════════════╝")

    # ── Step 1: Extract ────────────────────────────────────────
    if not args.skip_extract:
        from extract import extract_all
        run_step("Data Extraction", extract_all)
    else:
        logger.info("Skipping extraction (--skip-extract flag set)")

    # ── Step 2: Transform ──────────────────────────────────────
    from transform import transform_all
    run_step("Data Transformation", transform_all)

    # ── Step 3: Load ───────────────────────────────────────────
    from load import load_all
    run_step("Database Load", load_all)

    # ── Step 4: EDA ────────────────────────────────────────────
    if not args.skip_eda:
        from eda import run_eda
        run_step("Exploratory Data Analysis", run_eda)

        # ── Step 5: Performance ────────────────────────────────
        from performance import run_performance_analysis
        run_step("Performance Analysis", run_performance_analysis)
    else:
        logger.info("Skipping EDA/performance (--skip-eda flag set)")

    total = time.time() - pipeline_start
    logger.info("\n╔══════════════════════════════════════════════════════╗")
    logger.info(f"║  PIPELINE COMPLETE  —  Total time: {total:.1f}s" + " " * (22 - len(f"{total:.1f}")) + "║")
    logger.info("╚══════════════════════════════════════════════════════╝")
    logger.info("\nOutputs:")
    logger.info("  data/raw/           — raw CSV files")
    logger.info("  data/processed/     — cleaned & enriched CSV")
    logger.info("  data/bluestock_mf.db — SQLite database")
    logger.info("  reports/figures/    — EDA and performance charts")
    logger.info("  logs/               — execution logs")


if __name__ == "__main__":
    main()
