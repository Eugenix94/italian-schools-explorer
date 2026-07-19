from huggingface_hub import HfApi
import os

HF_TOKEN = os.environ.get('HF_TOKEN')
api = HfApi(token=HF_TOKEN)

dataset_repo = "diatribe00/italian-schools-opendata"

print("Uploading SIC_ANAGRAFE_COMPLETA.parquet to dataset...")
api.upload_file(
    path_or_fileobj="backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet",
    path_in_repo="data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet",
    repo_id=dataset_repo,
    repo_type="dataset",
    commit_message="Update dataset with missing autonomous schools and ArcGIS coords"
)
print("Upload complete!")
