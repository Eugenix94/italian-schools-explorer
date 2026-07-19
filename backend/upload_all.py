import os
import time
from huggingface_hub import HfApi
api = HfApi(token=os.environ.get('HF_TOKEN'))

print("Uploading SIC...")
api.upload_file(
    path_or_fileobj="backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet",
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset"
)
print("SIC Uploaded!")

print("Uploading MUR folder...")
api.upload_folder(
    folder_path="backend/data/mur",
    path_in_repo="data/mur",
    repo_id="diatribe00/italian-schools-opendata",
    repo_type="dataset",
    commit_message="Batch upload MUR datasets"
)
print("MUR Uploaded!")
