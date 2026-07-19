import os
from huggingface_hub import HfApi, create_repo

HF_TOKEN = os.environ.get("HF_TOKEN")
api = HfApi(token=HF_TOKEN)
username = api.whoami()["name"]
repo_id = f"{username}/italian-schools-pipeline"

print(f"Creating Docker Space: {repo_id}...")
try:
    create_repo(repo_id=repo_id, repo_type="space", space_sdk="docker", token=HF_TOKEN, exist_ok=True)
except Exception as e:
    print(f"Repo creation note: {e}")

print("Setting HF_TOKEN secret...")
api.add_space_secret(repo_id=repo_id, key="HF_TOKEN", value=HF_TOKEN)

print("Uploading extract_italian_schools.py...")
api.upload_file(
    path_or_fileobj="extract_italian_schools.py",
    path_in_repo="extract_italian_schools.py",
    repo_id=repo_id,
    repo_type="space",
    token=HF_TOKEN
)

print("Uploading create_hf_space.py (to run after extraction)...")
api.upload_file(
    path_or_fileobj="create_hf_space.py",
    path_in_repo="create_hf_space.py",
    repo_id=repo_id,
    repo_type="space",
    token=HF_TOKEN
)

print("Uploading requirements.txt...")
reqs = "requests\npandas\ndatasets\nhuggingface_hub\nbeautifulsoup4\ntqdm\npyarrow\ngradio\nplotly\nnumpy\n"
api.upload_file(
    path_or_fileobj=reqs.encode(),
    path_in_repo="requirements.txt",
    repo_id=repo_id,
    repo_type="space",
    token=HF_TOKEN
)

print("Uploading Dockerfile...")
dockerfile = """FROM python:3.10
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY extract_italian_schools.py .
COPY create_hf_space.py .

# Run extraction, then run Space deployment, then idle to prevent container restart
CMD python extract_italian_schools.py --hf-token $HF_TOKEN && python create_hf_space.py --hf-token $HF_TOKEN && echo '✅ ALL DONE!' && sleep infinity
"""
api.upload_file(
    path_or_fileobj=dockerfile.encode(),
    path_in_repo="Dockerfile",
    repo_id=repo_id,
    repo_type="space",
    token=HF_TOKEN
)

print(f"✅ Successfully deployed automated pipeline to Hugging Face!")
print(f"Check progress here: https://huggingface.co/spaces/{repo_id}")
