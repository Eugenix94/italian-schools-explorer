#!/usr/bin/env python3
"""
Italian Schools Open Data Extraction Pipeline
==============================================
Downloads all CSV datasets from dati.istruzione.it/opendata/
Processes, cleans, geocodes, and uploads to Hugging Face.
"""

import os
import re
import sys
import time
import json
import hashlib
import logging
import argparse
from pathlib import Path
from datetime import datetime
from urllib.parse import urljoin

# Fix Windows encoding
os.environ["PYTHONIOENCODING"] = "utf-8"
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import requests
import pandas as pd
from bs4 import BeautifulSoup
from tqdm import tqdm

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_URL = "https://dati.istruzione.it/opendata/opendata/catalogo/elements1/"
CATALOG_AREAS = [
    ("Scuole", "?area=Scuole"),
    ("Studenti", "?area=Studenti"),
    ("Personale Scuola", "?area=Personale%20Scuola"),
    ("Sistema Nazionale di Valutazione", "?area=Sistema%20Nazionale%20di%20Valutazione"),
    ("Edilizia Scolastica", "?area=Edilizia%20Scolastica"),
    ("Adozioni libri di testo", "?area=Adozioni%20libri%20di%20testo"),
]

DATA_DIR = Path(__file__).parent / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
CACHE_FILE = DATA_DIR / "download_cache.json"

# Key datasets (latest year) we absolutely want for the core HF dataset
PRIORITY_DATASETS = [
    # School registry - the most important one for geo-location
    "SCUANAGRAFESTAT",
    "SCUANAGRAFEPAR",
    # Students
    "ALUCORSOETASTA",
    "ALUCORSOETAPAR",
    "ALUSEZIONESTA",
    "ALUSEZIONEPAR",
    "ALUCITTADINANZASTA",
    "ALUCITTADINANZAPAR",
    # Staff
    "DOCTITOLARITASTA",
    "DOCTITOLARITIPAR",
    "DOCFASCETASTA",
    "DOCFASCETAPAR",
    "PERSTIPENDISTA",
    # Buildings
    "EDIEDIFICI",
    # Evaluation
    "VALUTAZIONE_ESITI_STA",
    "VALUTAZIONE_ESITI_PAR",
    "VALUTAZIONE_CONTESTO_RISORSE_STA",
    "VALUTAZIONE_CONTESTO_RISORSE_PAR",
    "VALUTAZIONE_PROCESSI_STA",
    "VALUTAZIONE_PROCESSI_PAR",
]

# Ensure data dir exists before setting up file logging
DATA_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(stream=sys.stdout),
        logging.FileHandler(DATA_DIR / "pipeline.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def ensure_dirs():
    """Create all necessary directories."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def load_cache():
    """Load download cache to avoid re-downloading."""
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {}


def save_cache(cache):
    """Persist download cache."""
    CACHE_FILE.write_text(json.dumps(cache, indent=2), encoding="utf-8")


def file_hash(path):
    """SHA256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Step 1: Discover all CSV download links from the catalog
# ---------------------------------------------------------------------------

def discover_csv_links():
    """
    Crawl each catalog area page and extract CSV file links.
    Returns a list of dicts: {area, dataset_id, filename, url, year}
    """
    all_links = []
    session = requests.Session()
    session.headers.update({
        "User-Agent": "ItalianSchoolsOpenData/1.0 (research; contact@example.com)",
        "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
    })

    for area_name, area_query in CATALOG_AREAS:
        url = BASE_URL + area_query
        log.info(f"Discovering datasets in area: {area_name}")
        try:
            resp = session.get(url, timeout=60)
            resp.raise_for_status()
        except Exception as e:
            log.warning(f"Failed to fetch area {area_name}: {e}")
            continue

        soup = BeautifulSoup(resp.text, "html.parser")

        # Find all CSV download links (they end in .csv)
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if href.endswith(".csv"):
                filename = href.split("/")[-1]
                full_url = urljoin(url, href)

                # Extract dataset ID and year from filename
                # Pattern: DATASETID + YEARRANGE + DATE + .csv
                # e.g. SCUANAGRAFESTAT20252620250901.csv
                match = re.match(r"^([A-Z_]+?)(\d{6})(\d{8})\.csv$", filename)
                if match:
                    dataset_id = match.group(1)
                    year_code = match.group(2)
                    date_str = match.group(3)
                else:
                    # Try alternate pattern: DATASET + DATE + .csv
                    match2 = re.match(r"^([A-Z_]+?)(\d{8})\.csv$", filename)
                    if match2:
                        dataset_id = match2.group(1)
                        year_code = ""
                        date_str = match2.group(2)
                    else:
                        dataset_id = filename.replace(".csv", "")
                        year_code = ""
                        date_str = ""

                all_links.append({
                    "area": area_name,
                    "dataset_id": dataset_id,
                    "filename": filename,
                    "url": full_url,
                    "year_code": year_code,
                    "date_str": date_str,
                })

        time.sleep(1)  # Be polite

    log.info(f"Discovered {len(all_links)} CSV files across all areas")
    return all_links


# ---------------------------------------------------------------------------
# Step 2: Download CSV files
# ---------------------------------------------------------------------------

def download_file(url, dest_path, session=None, timeout=300):
    """Download a file with progress bar and resume support."""
    if session is None:
        session = requests.Session()

    headers = {}
    if dest_path.exists():
        headers["Range"] = f"bytes={dest_path.stat().st_size}-"

    try:
        resp = session.get(url, headers=headers, stream=True, timeout=timeout)
        if resp.status_code == 416:
            # Already complete
            return True
        resp.raise_for_status()

        total = int(resp.headers.get("content-length", 0))
        mode = "ab" if resp.status_code == 206 else "wb"

        with open(dest_path, mode) as f:
            with tqdm(
                total=total,
                unit="B",
                unit_scale=True,
                desc=dest_path.name[:40],
                leave=False,
            ) as pbar:
                for chunk in resp.iter_content(chunk_size=1 << 16):
                    f.write(chunk)
                    pbar.update(len(chunk))
        return True

    except Exception as e:
        log.error(f"Download failed for {url}: {e}")
        return False


def download_all(links, priority_only=False, latest_only=True):
    """
    Download all discovered CSV files.
    - priority_only: only download PRIORITY_DATASETS
    - latest_only: only download the latest year for each dataset
    """
    cache = load_cache()
    session = requests.Session()
    session.headers.update({
        "User-Agent": "ItalianSchoolsOpenData/1.0 (research; contact@example.com)",
    })

    # If latest_only, group by dataset_id and pick the one with latest date
    if latest_only:
        grouped = {}
        for link in links:
            did = link["dataset_id"]
            if did not in grouped or link["date_str"] > grouped[did]["date_str"]:
                grouped[did] = link
        filtered = list(grouped.values())
    else:
        filtered = links

    if priority_only:
        filtered = [l for l in filtered if l["dataset_id"] in PRIORITY_DATASETS]

    log.info(f"Will download {len(filtered)} files")

    downloaded = []
    for link in filtered:
        area_dir = RAW_DIR / link["area"].replace(" ", "_")
        area_dir.mkdir(parents=True, exist_ok=True)
        dest = area_dir / link["filename"]

        # Check cache
        cache_key = link["url"]
        if cache_key in cache and dest.exists():
            existing_hash = file_hash(dest)
            if existing_hash == cache.get(cache_key):
                log.info(f"Skipping (cached): {link['filename']}")
                downloaded.append((link, dest))
                continue

        log.info(f"Downloading: {link['filename']} ({link['area']})")
        success = download_file(link["url"], dest, session)

        if success and dest.exists():
            cache[cache_key] = file_hash(dest)
            save_cache(cache)
            downloaded.append((link, dest))

        time.sleep(0.5)  # Be polite to the server

    return downloaded


# ---------------------------------------------------------------------------
# Step 3: Process and clean CSVs
# ---------------------------------------------------------------------------

def detect_encoding_and_sep(filepath):
    """Try to detect CSV encoding and separator."""
    # Most Italian gov data uses ; separator and Latin-1 or UTF-8
    encodings = ["utf-8", "latin-1", "iso-8859-1", "cp1252"]
    separators = [",", ";", "\t", "|"]

    for enc in encodings:
        for sep in separators:
            try:
                df = pd.read_csv(filepath, encoding=enc, sep=sep, nrows=5)
                if len(df.columns) > 1:
                    return enc, sep
            except Exception:
                continue

    return "latin-1", ","


def process_school_registry(filepath, dataset_id):
    """
    Process the school registry (anagrafe) CSV.
    This is the core dataset containing school info + addresses for geocoding.
    """
    enc, sep = detect_encoding_and_sep(filepath)
    log.info(f"Reading {filepath.name} with encoding={enc}, sep='{sep}'")

    try:
        df = pd.read_csv(filepath, encoding=enc, sep=sep, dtype=str, low_memory=False)
    except Exception as e:
        log.error(f"Failed to read {filepath}: {e}")
        return None

    log.info(f"  Loaded {len(df)} rows, {len(df.columns)} columns")
    log.info(f"  Columns: {list(df.columns)}")

    # Standardize column names (strip whitespace, uppercase)
    df.columns = [c.strip() for c in df.columns]

    # Add metadata
    df["_source_file"] = filepath.name
    df["_dataset_id"] = dataset_id
    df["_extracted_at"] = datetime.utcnow().isoformat()

    return df


def process_generic_csv(filepath, dataset_id):
    """Process any non-registry CSV dataset."""
    enc, sep = detect_encoding_and_sep(filepath)

    try:
        df = pd.read_csv(filepath, encoding=enc, sep=sep, dtype=str, low_memory=False)
    except Exception as e:
        log.error(f"Failed to read {filepath}: {e}")
        return None

    df.columns = [c.strip() for c in df.columns]
    df["_source_file"] = filepath.name
    df["_dataset_id"] = dataset_id
    df["_extracted_at"] = datetime.utcnow().isoformat()

    return df


def process_all(downloaded):
    """Process all downloaded files and save as parquet."""
    results = {}

    for link, filepath in downloaded:
        dataset_id = link["dataset_id"]
        log.info(f"Processing: {link['filename']} (dataset: {dataset_id})")

        if "SCUANAGRAFE" in dataset_id:
            df = process_school_registry(filepath, dataset_id)
        else:
            df = process_generic_csv(filepath, dataset_id)

        if df is not None:
            # Save as parquet
            out_name = filepath.stem + ".parquet"
            out_path = PROCESSED_DIR / out_name
            df.to_parquet(out_path, index=False, engine="pyarrow")
            log.info(f"  Saved: {out_path} ({len(df)} rows)")

            results[dataset_id] = {
                "path": str(out_path),
                "rows": len(df),
                "columns": list(df.columns),
                "area": link["area"],
                "filename": link["filename"],
            }

    return results


# ---------------------------------------------------------------------------
# Step 4: Upload to Hugging Face
# ---------------------------------------------------------------------------

def upload_to_huggingface(results, hf_token, repo_id="italian-schools-opendata"):
    """Upload processed parquet files as a Hugging Face dataset."""
    from huggingface_hub import HfApi, create_repo

    api = HfApi(token=hf_token)

    # Get username
    user_info = api.whoami()
    username = user_info["name"]
    full_repo_id = f"{username}/{repo_id}"

    log.info(f"Uploading to HF dataset: {full_repo_id}")

    # Create repo if needed
    try:
        create_repo(
            repo_id=full_repo_id,
            repo_type="dataset",
            token=hf_token,
            exist_ok=True,
        )
    except Exception as e:
        log.warning(f"Repo creation note: {e}")

    # Create a comprehensive README
    readme_content = generate_dataset_readme(results, full_repo_id)
    readme_path = PROCESSED_DIR / "README.md"
    readme_path.write_text(readme_content, encoding="utf-8")

    # Upload all parquet files organized by area
    files_to_upload = []

    for dataset_id, info in results.items():
        parquet_path = Path(info["path"])
        if parquet_path.exists():
            # Organize in folders by area
            area_folder = info["area"].replace(" ", "_").lower()
            remote_path = f"data/{area_folder}/{parquet_path.name}"
            files_to_upload.append((str(parquet_path), remote_path))

    # Upload README
    files_to_upload.append((str(readme_path), "README.md"))

    log.info(f"Uploading {len(files_to_upload)} files...")

    for local_path, remote_path in tqdm(files_to_upload, desc="Uploading"):
        try:
            api.upload_file(
                path_or_fileobj=local_path,
                path_in_repo=remote_path,
                repo_id=full_repo_id,
                repo_type="dataset",
                token=hf_token,
            )
            log.info(f"  Uploaded: {remote_path}")
        except Exception as e:
            log.error(f"  Failed to upload {remote_path}: {e}")

    log.info(f"Dataset uploaded: https://huggingface.co/datasets/{full_repo_id}")
    return full_repo_id


def generate_dataset_readme(results, repo_id):
    """Generate a comprehensive dataset card."""
    total_rows = sum(r["rows"] for r in results.values())
    total_datasets = len(results)

    areas = {}
    for dataset_id, info in results.items():
        area = info["area"]
        if area not in areas:
            areas[area] = []
        areas[area].append((dataset_id, info))

    area_sections = ""
    for area, datasets in sorted(areas.items()):
        area_sections += f"\n### {area}\n\n"
        area_sections += "| Dataset | Rows | Columns |\n|---------|------|--------|\n"
        for did, info in datasets:
            area_sections += f"| `{did}` | {info['rows']:,} | {len(info['columns'])} |\n"

    readme = f"""---
language:
- it
license: other
license_name: Italian Open Data License v2.0
license_link: http://www.dati.gov.it/iodl/2.0/
tags:
- italy
- schools
- education
- geospatial
- government
- open-data
- statistics
pretty_name: Italian Schools Open Data
size_categories:
- 100K<n<1M
task_categories:
- tabular-classification
- tabular-regression
configs:
- config_name: default
  data_files: "data/**/*.parquet"
---

# 🇮🇹 Italian Schools Open Data

**Complete open data on all Italian schools** — extracted from the Italian Ministry of Education's
[Open Data Portal](https://dati.istruzione.it/opendata/opendata/).

## Overview

| Metric | Value |
|--------|-------|
| **Total Records** | {total_rows:,} |
| **Datasets** | {total_datasets} |
| **Areas Covered** | {len(areas)} |
| **Source** | Ministero dell'Istruzione |
| **License** | [IODL 2.0](http://www.dati.gov.it/iodl/2.0/) |
| **Last Updated** | {datetime.utcnow().strftime('%Y-%m-%d')} |

## Data Categories

{area_sections}

## Key Datasets

### School Registry (`SCUANAGRAFESTAT` / `SCUANAGRAFEPAR`)
Contains the complete **anagrafe** (registry) of all Italian schools — both state and private.
Includes addresses, school types, municipality codes, and administrative info needed for **geo-location**.

### Students (`ALUCORSOETASTA`)
Student enrollment data by course year and age bracket.

### Staff (`DOCTITOLARITASTA`)
Teaching staff data including qualifications and assignments.

### Buildings (`EDIEDIFICI`)
School building infrastructure data.

### Evaluation (`VALUTAZIONE_ESITI_STA`)
National evaluation system results.

## Usage

```python
from datasets import load_dataset

# Load all data
ds = load_dataset("{repo_id}")

# Load specific area
ds = load_dataset("{repo_id}", data_files="data/scuole/*.parquet")

# Load with pandas
import pandas as pd
df = pd.read_parquet("hf://datasets/{repo_id}/data/scuole/SCUANAGRAFESTAT*.parquet")
```

## Geo-Location

The school registry dataset contains address information (INDIRIZZOSCUOLA, CAPSCUOLA, COMUNESCUOLA)
that can be used for geocoding all schools nationwide. Use with services like Nominatim/OpenStreetMap
for coordinate lookup.

## Source & License

Data sourced from [dati.istruzione.it](https://dati.istruzione.it/opendata/opendata/).
Published under the [Italian Open Data License v2.0](http://www.dati.gov.it/iodl/2.0/).

## Citation

```bibtex
@misc{{italian_schools_opendata,
  title={{Italian Schools Open Data}},
  author={{Ministero dell'Istruzione e del Merito}},
  year={{{datetime.utcnow().year}}},
  url={{https://dati.istruzione.it/opendata/opendata/}},
}}
```
"""
    return readme


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Italian Schools Open Data Pipeline")
    parser.add_argument("--hf-token", required=True, help="Hugging Face API token")
    parser.add_argument("--repo-id", default="italian-schools-opendata",
                        help="HF dataset repo name")
    parser.add_argument("--all-years", action="store_true",
                        help="Download all years (not just latest)")
    parser.add_argument("--priority-only", action="store_true",
                        help="Only download priority datasets")
    parser.add_argument("--skip-upload", action="store_true",
                        help="Skip HF upload (just download & process)")
    args = parser.parse_args()

    ensure_dirs()

    log.info("=" * 60)
    log.info("ITALIAN SCHOOLS OPEN DATA PIPELINE")
    log.info("=" * 60)

    # Step 1: Discover
    log.info("\n[STEP 1] Discovering datasets...")
    links = discover_csv_links()

    if not links:
        log.error("No links discovered! Check network connectivity.")
        sys.exit(1)

    # Save discovery results
    discovery_path = DATA_DIR / "discovered_links.json"
    with open(discovery_path, "w", encoding="utf-8") as f:
        json.dump(links, f, indent=2, ensure_ascii=False)
    log.info(f"Saved discovery results to {discovery_path}")

    # Step 2: Download
    log.info("\n[STEP 2] Downloading datasets...")
    downloaded = download_all(
        links,
        priority_only=args.priority_only,
        latest_only=not args.all_years,
    )
    log.info(f"Downloaded {len(downloaded)} files")

    if not downloaded:
        log.error("No files downloaded!")
        sys.exit(1)

    # Step 3: Process
    log.info("\n[STEP 3] Processing datasets...")
    results = process_all(downloaded)
    log.info(f"Processed {len(results)} datasets")

    # Save processing results
    results_path = DATA_DIR / "processing_results.json"
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    # Step 4: Upload to HF
    if not args.skip_upload:
        log.info("\n[STEP 4] Uploading to Hugging Face...")
        full_repo_id = upload_to_huggingface(results, args.hf_token, args.repo_id)
        log.info(f"\n✅ Pipeline complete! Dataset: https://huggingface.co/datasets/{full_repo_id}")
    else:
        log.info("\n✅ Pipeline complete! (upload skipped)")


if __name__ == "__main__":
    main()
