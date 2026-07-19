#!/usr/bin/env python3
"""
Create and deploy the HF Space for the Italian Schools visualizer.
"""

import os
import sys
import argparse
import textwrap
from pathlib import Path
from huggingface_hub import HfApi, create_repo

def create_space(hf_token, space_name="italian-schools-explorer",
                 dataset_repo="italian-schools-opendata"):
    """Create a Gradio HF Space with the visualization frontend."""

    api = HfApi(token=hf_token)
    user_info = api.whoami()
    username = user_info["name"]
    full_space_id = f"{username}/{space_name}"
    full_dataset_id = f"{username}/{dataset_repo}"

    print(f"Creating HF Space: {full_space_id}")

    # Create the Space repo
    try:
        create_repo(
            repo_id=full_space_id,
            repo_type="space",
            space_sdk="gradio",
            token=hf_token,
            exist_ok=True,
        )
    except Exception as e:
        print(f"Space creation note: {e}")

    # -----------------------------------------------------------------------
    # app.py - Main Gradio application (using v2 for UNICA style)
    # -----------------------------------------------------------------------
    app_template_path = Path(__file__).parent / "app_template_v2.py"
    with open(app_template_path, "r", encoding="utf-8") as f:
        app_py = f.read()


    # -----------------------------------------------------------------------
    # requirements.txt for the Space
    # -----------------------------------------------------------------------
    requirements_txt = textwrap.dedent("""\
        gradio>=4.0.0
        pandas>=2.0.0
        plotly>=5.18.0
        datasets>=2.18.0
        numpy>=1.24.0
        pyarrow>=14.0.0
        huggingface_hub>=0.20.0
    """)

    # -----------------------------------------------------------------------
    # README.md for the Space
    # -----------------------------------------------------------------------
    readme_md = textwrap.dedent(f"""\
        ---
        title: {space_name}
        emoji: 🏛️
        colorFrom: blue
        colorTo: indigo
        sdk: gradio
        sdk_version: 4.44.0
        app_file: app.py
        pinned: false
        ---
        
        # Italian Schools Explorer
        National explorer for the Italian education system.
    """)

    # -----------------------------------------------------------------------
    # Upload files to the Space
    # -----------------------------------------------------------------------

    print("Uploading README.md...")
    api.upload_file(
        path_or_fileobj=readme_md.encode("utf-8"),
        path_in_repo="README.md",
        repo_id=full_space_id,
        repo_type="space",
        token=hf_token,
    )

    print("Uploading app.py...")
    api.upload_file(
        path_or_fileobj=app_py.encode("utf-8"),
        path_in_repo="app.py",
        repo_id=full_space_id,
        repo_type="space",
        token=hf_token,
    )

    print("Uploading requirements.txt...")
    api.upload_file(
        path_or_fileobj=requirements_txt.encode("utf-8"),
        path_in_repo="requirements.txt",
        repo_id=full_space_id,
        repo_type="space",
        token=hf_token,
    )

    print("Uploading .python-version (forcing 3.10 to fix build)...")
    api.upload_file(
        path_or_fileobj=b"3.10\n",
        path_in_repo=".python-version",
        repo_id=full_space_id,
        repo_type="space",
        token=hf_token,
    )

    space_url = f"https://huggingface.co/spaces/{full_space_id}"
    print(f"\nSpace created successfully: {space_url}")
    print(f"   It will take a few minutes to build and deploy.")
    return full_space_id


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hf-token", required=True)
    parser.add_argument("--space-name", default="italian-schools-explorer")
    parser.add_argument("--dataset-repo", default="italian-schools-opendata")
    args = parser.parse_args()
    create_space(args.hf_token, args.space_name, args.dataset_repo)
