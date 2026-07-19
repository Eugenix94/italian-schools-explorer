#!/usr/bin/env python3
"""
Master Orchestrator
===================
Runs the full pipeline: extract -> upload dataset -> deploy Space
"""

import sys
import os
import subprocess
import argparse
from pathlib import Path

# Fix Windows encoding
os.environ["PYTHONIOENCODING"] = "utf-8"

SCRIPT_DIR = Path(__file__).parent


def run_step(name, cmd):
    """Run a pipeline step."""
    sep = "=" * 60
    print(f"\n{sep}")
    print(f"  {name}")
    print(f"{sep}\n")
    result = subprocess.run(cmd, cwd=str(SCRIPT_DIR),
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if result.returncode != 0:
        print(f"\n[FAIL] Step failed: {name}")
        return False
    print(f"\n[OK] Step complete: {name}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Run full Italian Schools pipeline")
    parser.add_argument("--hf-token", required=True, help="Hugging Face API token")
    parser.add_argument("--repo-id", default="italian-schools-opendata")
    parser.add_argument("--space-name", default="italian-schools-explorer")
    parser.add_argument("--all-years", action="store_true")
    parser.add_argument("--skip-extract", action="store_true",
                        help="Skip extraction (use existing data)")
    parser.add_argument("--skip-space", action="store_true",
                        help="Skip Space creation")
    args = parser.parse_args()

    python = sys.executable
    success = True

    # Step 1: Extract and upload dataset
    if not args.skip_extract:
        extract_cmd = [
            python, str(SCRIPT_DIR / "extract_italian_schools.py"),
            "--hf-token", args.hf_token,
            "--repo-id", args.repo_id,
        ]
        if args.all_years:
            extract_cmd.append("--all-years")

        success = run_step("DATA EXTRACTION & UPLOAD", extract_cmd)
        if not success:
            print("\n[WARN] Extraction failed, but continuing to Space creation...")

    # Step 2: Create HF Space
    if not args.skip_space:
        space_cmd = [
            python, str(SCRIPT_DIR / "create_hf_space.py"),
            "--hf-token", args.hf_token,
            "--space-name", args.space_name,
            "--dataset-repo", args.repo_id,
        ]
        success = run_step("HF SPACE DEPLOYMENT", space_cmd)

    sep = "=" * 60
    print(f"\n{sep}")
    if success:
        print("  ALL DONE!")
        print(f"  Dataset: https://huggingface.co/datasets/YOUR_USERNAME/{args.repo_id}")
        print(f"  Space:   https://huggingface.co/spaces/YOUR_USERNAME/{args.space_name}")
    else:
        print("  Pipeline completed with some errors. Check logs above.")
    print(f"{sep}\n")


if __name__ == "__main__":
    main()
