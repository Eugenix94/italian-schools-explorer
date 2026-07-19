#!/usr/bin/env python3
"""
Unica SIC (Scuola in Chiaro) Data Extraction Pipeline
======================================================
Extracts ALL Italian schools with their geo-coordinates, addresses,
and educational pathways from the official Unica/SIC API.

API Base: https://unica.istruzione.gov.it/services/sic/api/v1.0/
"""

import os
import sys
import json
import time
import argparse
import logging
from pathlib import Path
from datetime import datetime

os.environ["PYTHONIOENCODING"] = "utf-8"
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import requests
import pandas as pd
from tqdm import tqdm

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

API_BASE = "https://unica.istruzione.gov.it/services/sic/api/v1.0"
DATA_DIR = Path(__file__).parent / "data"
PROCESSED_DIR = DATA_DIR / "processed"
SIC_DIR = DATA_DIR / "sic_raw"

DATA_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
SIC_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(stream=sys.stdout),
        logging.FileHandler(DATA_DIR / "sic_pipeline.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "ItalianSchoolsOpenData/2.0 (research)",
    "Accept": "application/json",
    "Accept-Language": "it-IT,it;q=0.9",
})

# School type codes
SCHOOL_TYPES = {
    "AA": "Scuola dell'Infanzia",
    "EE": "Scuola Primaria",
    "MM": "Scuola Sec. di I Grado",
    "SS": "Scuola Sec. di II Grado",
}

# ---------------------------------------------------------------------------
# API Helpers
# ---------------------------------------------------------------------------

def api_get(endpoint, params=None, retries=3):
    """GET request with retry logic."""
    url = f"{API_BASE}/{endpoint}"
    for attempt in range(retries):
        try:
            resp = SESSION.get(url, params=params, timeout=30)
            if resp.status_code == 200:
                return resp.json()
            else:
                log.warning(f"HTTP {resp.status_code} for {url} (attempt {attempt+1})")
        except Exception as e:
            log.warning(f"Request error for {url}: {e} (attempt {attempt+1})")
        time.sleep(2 ** attempt)  # Exponential backoff
    log.error(f"Failed after {retries} attempts: {url}")
    return None


def get_regions():
    """Fetch all Italian regions."""
    data = api_get("tipologiche/regioni")
    if data and "listaRegioni" in data:
        return data["listaRegioni"]
    return []


def get_provinces(region_code):
    """Fetch provinces for a region."""
    data = api_get(f"tipologiche/province/{region_code}")
    if data and "listaProvince" in data:
        return data["listaProvince"]
    return []


def search_schools(region_code, page=1, page_size=100):
    """
    Search schools by region using the Advanced Search API.
    Returns (schools_list, total_count).
    """
    params = {
        "regione": region_code,
        "numeroElementiPagina": str(page_size),
        "numeroPagina": str(page),
    }
    data = api_get("ricerche/ricercaAvanzata", params=params)
    if data and "scuole" in data:
        total = data.get("paginazione", {}).get("numeroElementiTotale", 0)
        return data["scuole"], total
    return [], 0


# ---------------------------------------------------------------------------
# Main Extraction
# ---------------------------------------------------------------------------

def extract_all_schools():
    """
    Extract every school from every region, paginating through results.
    Returns a list of all school records.
    """
    regions = get_regions()
    if not regions:
        log.error("Failed to fetch regions list!")
        return []

    log.info(f"Found {len(regions)} regions")
    all_schools = []
    page_size = 100  # Max sensible page size

    for reg in regions:
        region_code = reg["codiceRegione"]
        region_name = reg["regione"]
        log.info(f"\n--- Extracting: {region_name} ({region_code}) ---")

        # First request to get total count
        schools, total = search_schools(region_code, page=1, page_size=page_size)
        if total == 0:
            log.warning(f"  No schools found for {region_name}")
            continue

        log.info(f"  Total schools: {total}")
        all_schools.extend(schools)

        # Calculate remaining pages
        total_pages = (total + page_size - 1) // page_size

        if total_pages > 1:
            for page in tqdm(range(2, total_pages + 1), desc=f"  {region_name}", leave=False):
                page_schools, _ = search_schools(region_code, page=page, page_size=page_size)
                all_schools.extend(page_schools)
                time.sleep(0.3)  # Be polite to the server

        log.info(f"  Extracted {len([s for s in all_schools if s.get('provincia','').upper() in region_name.upper() or True])} schools so far (cumulative: {len(all_schools)})")

        # Save intermediate checkpoint per region
        checkpoint_path = SIC_DIR / f"sic_{region_code}.json"
        region_schools = [s for s in all_schools if True]  # We'll filter later
        with open(checkpoint_path, "w", encoding="utf-8") as f:
            json.dump(schools, f, ensure_ascii=False, indent=1)

        time.sleep(0.5)  # Pause between regions

    log.info(f"\nTotal schools extracted: {len(all_schools)}")
    return all_schools


def schools_to_dataframe(schools):
    """Convert raw API records to a clean DataFrame."""
    records = []
    for s in schools:
        records.append({
            "CODICESCUOLA": s.get("codiceDebole", ""),
            "DENOMINAZIONESCUOLA": s.get("denominazione", ""),
            "CODICEISTITUTO": s.get("codiceDeboleIstituto", ""),
            "DENOMINAZIONEISTITUTO": s.get("denominazioneIstituto", ""),
            "EMAIL": s.get("email", ""),
            "TELEFONO": s.get("telefono", ""),
            "INDIRIZZOSCUOLA": s.get("indirizzo", ""),
            "DESCRIZIONECOMUNE": s.get("comune", ""),
            "PROVINCIA_NOME": s.get("provincia", ""),
            "CAPSCUOLA": s.get("cap", ""),
            "LATITUDINE": s.get("latitudine"),
            "LONGITUDINE": s.get("longitudine"),
            "SCUOLA_STATALE": s.get("scuolaStatale", ""),
            "SCUOLA_PARITARIA": s.get("scuolaParitaria", ""),
            "TIPO_ISTRUZIONE_COD": s.get("tipoDiIstruzione", ""),
            "TIPO_ISTRUZIONE": SCHOOL_TYPES.get(s.get("tipoDiIstruzione", ""), "Altro"),
            "_source": "unica_sic_api",
            "_extracted_at": datetime.utcnow().isoformat(),
        })

    df = pd.DataFrame(records)

    # Clean up
    df["LATITUDINE"] = pd.to_numeric(df["LATITUDINE"], errors="coerce")
    df["LONGITUDINE"] = pd.to_numeric(df["LONGITUDINE"], errors="coerce")

    log.info(f"DataFrame shape: {df.shape}")
    log.info(f"Schools with coordinates: {df['LATITUDINE'].notna().sum()}/{len(df)}")
    log.info(f"Unique schools (codice): {df['CODICESCUOLA'].nunique()}")

    return df


def upload_to_huggingface(parquet_path, hf_token, repo_id="italian-schools-opendata"):
    """Upload the SIC parquet file to the existing HF dataset."""
    from huggingface_hub import HfApi

    api = HfApi(token=hf_token)
    user_info = api.whoami()
    username = user_info["name"]
    full_repo_id = f"{username}/{repo_id}"

    remote_path = f"data/scuola_in_chiaro/{parquet_path.name}"

    log.info(f"Uploading {parquet_path.name} to {full_repo_id}/{remote_path}")
    api.upload_file(
        path_or_fileobj=str(parquet_path),
        path_in_repo=remote_path,
        repo_id=full_repo_id,
        repo_type="dataset",
        token=hf_token,
    )
    log.info(f"Upload complete: https://huggingface.co/datasets/{full_repo_id}")
    return full_repo_id


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Extract all schools from Unica SIC API")
    parser.add_argument("--hf-token", help="Hugging Face API token for upload")
    parser.add_argument("--repo-id", default="italian-schools-opendata", help="HF dataset repo name")
    parser.add_argument("--skip-upload", action="store_true", help="Skip HF upload")
    args = parser.parse_args()

    log.info("=" * 60)
    log.info("UNICA SIC DATA EXTRACTION PIPELINE")
    log.info("=" * 60)

    # Step 1: Extract
    log.info("\n[STEP 1] Extracting all schools from Unica SIC API...")
    all_schools = extract_all_schools()

    if not all_schools:
        log.error("No schools extracted!")
        sys.exit(1)

    # Save raw JSON
    raw_path = SIC_DIR / "all_schools_sic.json"
    with open(raw_path, "w", encoding="utf-8") as f:
        json.dump(all_schools, f, ensure_ascii=False, indent=1)
    log.info(f"Raw JSON saved: {raw_path} ({len(all_schools)} records)")

    # Step 2: Convert to DataFrame & Parquet
    log.info("\n[STEP 2] Converting to Parquet...")
    df = schools_to_dataframe(all_schools)

    # Remove exact duplicates (same school appearing in multiple search results)
    before = len(df)
    df = df.drop_duplicates(subset=["CODICESCUOLA"], keep="first")
    log.info(f"Deduplicated: {before} -> {len(df)} records")

    parquet_path = PROCESSED_DIR / "SIC_ANAGRAFE_COMPLETA.parquet"
    df.to_parquet(parquet_path, index=False, engine="pyarrow")
    log.info(f"Parquet saved: {parquet_path} ({len(df)} rows)")

    # Step 3: Upload
    if args.hf_token and not args.skip_upload:
        log.info("\n[STEP 3] Uploading to Hugging Face...")
        upload_to_huggingface(parquet_path, args.hf_token, args.repo_id)
    else:
        log.info("\n[STEP 3] Upload skipped (no --hf-token or --skip-upload)")

    log.info("\nPipeline complete!")
    log.info(f"  Total unique schools: {len(df)}")
    log.info(f"  With GPS coordinates: {df['LATITUDINE'].notna().sum()}")
    log.info(f"  Parquet file: {parquet_path}")


if __name__ == "__main__":
    main()
