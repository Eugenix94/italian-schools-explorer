import os
import textwrap
from pathlib import Path
from huggingface_hub import HfApi, create_repo

HF_TOKEN = os.environ.get('HF_TOKEN')
api = HfApi(token=HF_TOKEN)
space_name = "diatribe00/italian-schools-dashboard"

print(f"Creating fresh repo: {space_name}")
try:
    create_repo(repo_id=space_name, repo_type="space", space_sdk="docker", token=HF_TOKEN)
except Exception as e:
    print(f"Creation note: {e}")

print("Uploading app.py...")
with open("backend/app_template.py", "r", encoding="utf-8") as f:
    app_py = f.read()

api.upload_file(
    path_or_fileobj=app_py.encode("utf-8"),
    path_in_repo="app.py",
    repo_id=space_name,
    repo_type="space",
    token=HF_TOKEN
)

print("Uploading requirements.txt...")
requirements_txt = textwrap.dedent("""\
    gradio==4.36.1
    pandas>=2.0.0
    plotly>=5.18.0
    datasets>=2.18.0
    numpy<2.0.0
    pyarrow>=14.0.0
    huggingface_hub>=0.20.0
    pyaudioop
""")
api.upload_file(
    path_or_fileobj=requirements_txt.encode("utf-8"),
    path_in_repo="requirements.txt",
    repo_id=space_name,
    repo_type="space",
    token=HF_TOKEN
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
    repo_id=space_name,
    repo_type="space",
    token=HF_TOKEN
)

print("Uploading README.md...")
readme_md = textwrap.dedent("""\
    ---
    title: italian-schools-dashboard
    emoji: 🏛️
    colorFrom: blue
    colorTo: indigo
    sdk: docker
    app_port: 7860
    pinned: false
    ---
    
    # Italian Schools Explorer
    National explorer for the Italian education system.
""")
api.upload_file(
    path_or_fileobj=readme_md.encode("utf-8"),
    path_in_repo="README.md",
    repo_id=space_name,
    repo_type="space",
    token=HF_TOKEN
)

print("Deployment complete. Hugging Face will now build the Docker container.")
