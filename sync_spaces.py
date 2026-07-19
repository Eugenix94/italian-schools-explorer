import os
from huggingface_hub import HfApi

HF_TOKEN = os.environ.get('HF_TOKEN')
api = HfApi(token=HF_TOKEN)

readme_content = """---
title: Italian Schools Explorer
emoji: "🏛️"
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
"""

reqs_content = """pandas>=2.0.0
plotly>=5.24.0
datasets>=2.18.0
numpy<2.0.0
pyarrow>=14.0.0
huggingface_hub<=0.23.2
fastapi==0.112.2
starlette==0.37.2
"""

# Delete the duplicate space
try:
    print('Deleting duplicate space diatribe00/scuole-italiane...')
    api.delete_repo(repo_id='diatribe00/scuole-italiane', repo_type='space')
    print('Successfully deleted diatribe00/scuole-italiane')
except Exception as e:
    print('Note on deleting diatribe00/scuole-italiane:', e)

# Sync only the canonical space
sp = 'diatribe00/italian-schools-explorer'
ds = 'diatribe00/italian-schools-opendata'
try:
    print('Syncing dataset repo:', ds)
    api.upload_file(path_or_fileobj='backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet', path_in_repo='data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet', repo_id=ds, repo_type='dataset', commit_message='Upload normalized geographical and administrative schools dataset')
    print('Uploaded cleaned parquet to dataset repo')
except Exception as e:
    print('Note on syncing dataset repo:', e)

try:
    print('Syncing canonical space:', sp)
    api.upload_file(path_or_fileobj=readme_content.encode('utf-8'), path_in_repo='README.md', repo_id=sp, repo_type='space')
    api.upload_file(path_or_fileobj=reqs_content.encode('utf-8'), path_in_repo='requirements.txt', repo_id=sp, repo_type='space')
    api.upload_file(path_or_fileobj='backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet', path_in_repo='data/scuola_in_chiaro/SIC_ANAGRAFE_COMPLETA.parquet', repo_id=sp, repo_type='space')
    api.upload_file(path_or_fileobj='space/app.py', path_in_repo='app.py', repo_id=sp, repo_type='space', commit_message='Deploy universal Scattermapbox renderer and append 155 UNICA 2026/27 schools')
    print('Uploaded and triggered reboot on', sp)
except Exception as e:
    print('Error on', sp, e)
