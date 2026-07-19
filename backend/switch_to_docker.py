import os
from huggingface_hub import HfApi

api = HfApi(token=os.environ.get('HF_TOKEN'))
repo_id = "diatribe00/italian-schools-explorer"

print("Downloading app.py...")
app_path = api.hf_hub_download(repo_id=repo_id, repo_type="space", filename="app.py")

with open(app_path, "r", encoding="utf-8") as f:
    content = f.read()

content = content.replace("app.launch()", 'app.launch(server_name="0.0.0.0", server_port=7860)')

print("Uploading modified app.py...")
api.upload_file(
    path_or_fileobj=content.encode("utf-8"),
    path_in_repo="app.py",
    repo_id=repo_id,
    repo_type="space"
)

print("Downloading README.md...")
readme_path = api.hf_hub_download(repo_id=repo_id, repo_type="space", filename="README.md")

with open(readme_path, "r", encoding="utf-8") as f:
    readme = f.read()

readme = readme.replace("sdk: gradio", "sdk: docker")

print("Uploading modified README.md...")
api.upload_file(
    path_or_fileobj=readme.encode("utf-8"),
    path_in_repo="README.md",
    repo_id=repo_id,
    repo_type="space"
)

print("Uploading Dockerfile...")
dockerfile = """FROM python:3.10-slim
WORKDIR /app
RUN apt-get update && apt-get install -y gcc g++ && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \\
    PATH=/home/user/.local/bin:$PATH
WORKDIR $HOME/app
COPY --chown=user . $HOME/app
EXPOSE 7860
CMD ["python", "app.py"]
"""
api.upload_file(
    path_or_fileobj=dockerfile.encode("utf-8"),
    path_in_repo="Dockerfile",
    repo_id=repo_id,
    repo_type="space"
)

print("Done! Factory rebooting Space...")
api.restart_space(repo_id=repo_id, factory_reboot=True)
