import os
"""
Definitive deployment script for the Italian Schools Explorer.
Uses Gradio SDK (NOT Docker) for instant builds on Hugging Face.
"""
import textwrap
from huggingface_hub import HfApi, create_repo

HF_TOKEN = os.environ.get('HF_TOKEN')
SPACE_ID = "diatribe00/scuole-italiane"

api = HfApi(token=HF_TOKEN)

# Step 1: Create the Space repo with Gradio SDK
print(f"Creating Space: {SPACE_ID}")
try:
    create_repo(
        repo_id=SPACE_ID,
        repo_type="space",
        space_sdk="gradio",
        token=HF_TOKEN,
        exist_ok=True,
    )
except Exception as e:
    print(f"  Note: {e}")

# Step 2: Upload README.md with correct YAML frontmatter
readme = textwrap.dedent("""\
    ---
    title: Italian Schools Explorer
    emoji: "\U0001f3db\ufe0f"
    colorFrom: blue
    colorTo: indigo
    sdk: gradio
    sdk_version: 4.44.1
    python_version: 3.10.13
    app_file: app.py
    pinned: false
    ---

    # Italian Schools Explorer
    National explorer for the Italian education system.
""")

print("Uploading README.md...")
api.upload_file(
    path_or_fileobj=readme.encode("utf-8"),
    path_in_repo="README.md",
    repo_id=SPACE_ID,
    repo_type="space",
    token=HF_TOKEN,
)

# Step 3: Upload requirements.txt
# Key: we do NOT pin gradio here because the Gradio SDK auto-installs it.
# We only list the extra dependencies our app needs.
requirements = textwrap.dedent("""\
    pandas>=2.0.0
    plotly>=5.18.0
    datasets>=2.18.0
    numpy<2.0.0
    pyarrow>=14.0.0
    huggingface_hub<=0.23.2
    fastapi==0.112.2
    starlette==0.37.2
""")

print("Uploading requirements.txt...")
api.upload_file(
    path_or_fileobj=requirements.encode("utf-8"),
    path_in_repo="requirements.txt",
    repo_id=SPACE_ID,
    repo_type="space",
    token=HF_TOKEN,
)

# Step 4: Upload app.py
print("Uploading app.py...")
api.upload_file(
    path_or_fileobj="space/app.py",
    path_in_repo="app.py",
    repo_id=SPACE_ID,
    repo_type="space",
    token=HF_TOKEN,
)

print(f"\nDeployment complete!")
print(f"  URL: https://huggingface.co/spaces/{SPACE_ID}")
print(f"  Gradio SDK will build instantly (no Docker compile needed).")
