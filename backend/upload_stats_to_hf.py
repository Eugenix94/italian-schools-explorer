import os
"""Upload latest statistical parquet files to HF dataset repo."""
from huggingface_hub import HfApi
import glob, os

HF_TOKEN = os.environ.get('HF_TOKEN')
REPO_ID = "diatribe00/italian-schools-opendata"
DATA_DIR = "backend/data/processed"

api = HfApi(token=HF_TOKEN)

# Map: category prefix -> latest file pattern -> HF remote path
uploads = {
    # Students
    "data/studenti/ALUCORSOETASTA.parquet": "ALUCORSOETASTA2024*",
    "data/studenti/ALUCORSOETAPAR.parquet": "ALUCORSOETAPAR2024*",
    "data/studenti/ALUCORSOINDCLASTA.parquet": "ALUCORSOINDCLASTA2024*",
    "data/studenti/ALUCORSOINDCLAPAR.parquet": "ALUCORSOINDCLAPAR2024*",
    "data/studenti/ALUITASTRACITSTA.parquet": "ALUITASTRACITSTA2024*",
    "data/studenti/ALUITASTRACITPAR.parquet": "ALUITASTRACITPAR2024*",
    "data/studenti/ALUSECGRADOINDSTA.parquet": "ALUSECGRADOINDSTA2024*",
    "data/studenti/ALUSECGRADOINDPAR.parquet": "ALUSECGRADOINDPAR2024*",
    "data/studenti/ALUTEMPOSCUOLASTA.parquet": "ALUTEMPOSCUOLASTA2024*",
    "data/studenti/ALUTEMPOSCUOLAPAR.parquet": "ALUTEMPOSCUOLAPAR2024*",
    # Kindergarten
    "data/studenti/INFANZIACLASTA.parquet": "INFANZIACLASTA2024*",
    "data/studenti/INFANZIACLAPAR.parquet": "INFANZIACLAPAR2024*",
    "data/studenti/INFANZIASTRACITSTA.parquet": "INFANZIASTRACITSTA2024*",
    "data/studenti/INFANZIASTRACITPAR.parquet": "INFANZIASTRACITPAR2024*",
    # Infrastructure (latest year)
    "data/edifici/EDIAMBFUNZSTA.parquet": "EDIAMBFUNZSTA20212024*",
    "data/edifici/EDICONSISTENZASTA.parquet": "EDICONSISTENZASTA20212024*",
    "data/edifici/EDIAMBIENTESTA.parquet": "EDIAMBIENTESTA20212024*",
    "data/edifici/EDIANAGRAFESTA.parquet": "EDIANAGRAFESTA20212024*",
    "data/edifici/EDICONSICUREZZASTA.parquet": "EDICONSICUREZZASTA20212024*",
    "data/edifici/EDIVINCOLISTA.parquet": "EDIVINCOLISTA20212024*",
    "data/edifici/EDITIPORISCSTA.parquet": "EDITIPORISCSTA20212024*",
    "data/edifici/EDISUPBARARCSTA.parquet": "EDISUPBARARCSTA20212024*",
    "data/edifici/EDIUNITASTRUTSTA.parquet": "EDIUNITASTRUTSTA2024*",
    # Staff
    "data/personale/DOCSUPXXV.parquet": "DOCSUPXXV2024*",
    "data/personale/DOCTIT.parquet": "DOCTIT2024*",
    "data/personale/ATASUP.parquet": "ATASUP2024*",
    "data/personale/ATATIT.parquet": "ATATIT2024*",
    # Evaluation
    "data/valutazione/VALUTAZIONE_ESITI_STA.parquet": "VALUTAZIONE_ESITI_STA*",
    "data/valutazione/VALUTAZIONE_ESITI_PAR.parquet": "VALUTAZIONE_ESITI_PAR*",
    "data/valutazione/VALUTAZIONE_PROCESSI_STA.parquet": "VALUTAZIONE_PROCESSI_STA*",
    "data/valutazione/VALUTAZIONE_PROCESSI_PAR.parquet": "VALUTAZIONE_PROCESSI_PAR*",
    # Registry
    "data/scuole/SCUANAGRAFESTAT.parquet": "SCUANAGRAFESTAT2025*",
    "data/scuole/SCUANAGRAFEPAR.parquet": "SCUANAGRAFEPAR2025*",
}

uploaded = 0
skipped = 0
for remote_path, pattern in uploads.items():
    matches = sorted(glob.glob(os.path.join(DATA_DIR, pattern)))
    if matches:
        local_file = matches[-1]  # Latest file
        print(f"Uploading {os.path.basename(local_file)} -> {remote_path}")
        api.upload_file(
            path_or_fileobj=local_file,
            path_in_repo=remote_path,
            repo_id=REPO_ID,
            repo_type="dataset",
            token=HF_TOKEN,
        )
        uploaded += 1
    else:
        print(f"SKIP (no match): {pattern}")
        skipped += 1

print(f"\nDone! Uploaded: {uploaded}, Skipped: {skipped}")
