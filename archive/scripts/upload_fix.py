import os
from huggingface_hub import HfApi

HF_TOKEN = os.environ.get('HF_TOKEN')
api = HfApi(token=HF_TOKEN)
username = api.whoami()["name"]
space_id = f"{username}/italian-schools-explorer"

print(f"Uploading app.py to {space_id}...")
api.upload_file(
    path_or_fileobj="space/app.py",
    path_in_repo="app.py",
    repo_id=space_id,
    repo_type="space",
    token=HF_TOKEN
)

print(f"Uploading README.md to {space_id}...")
api.upload_file(
    path_or_fileobj="README.md",
    path_in_repo="README.md",
    repo_id=space_id,
    repo_type="space",
    token=HF_TOKEN
)

# requirements.txt needs to be exactly what we want
reqs = "gradio>=5.0.0\npandas>=2.0.0\nplotly>=5.18.0\ndatasets>=2.18.0\nnumpy>=1.24.0\npyarrow>=14.0.0\nhuggingface_hub>=0.20.0\n"
api.upload_file(
    path_or_fileobj=reqs.encode("utf-8"),
    path_in_repo="requirements.txt",
    repo_id=space_id,
    repo_type="space",
    token=HF_TOKEN
)

print("Fix uploaded successfully!")
