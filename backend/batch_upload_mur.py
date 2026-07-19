import os
"""Batch upload all 381 MUR parquet files in a single folder upload to avoid rate limits."""
from huggingface_hub import HfApi

api = HfApi(token=os.environ.get('HF_TOKEN'))

print("Uploading entire MUR folder...")
api.upload_folder(
    folder_path="backend/data/mur",
    path_in_repo="data/mur",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset",
    commit_message="Batch upload all MUR USTAT university datasets (381 files)",
)
print("Done! All MUR files uploaded.")
