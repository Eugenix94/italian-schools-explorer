#!/usr/bin/env python3
"""
Comprehensive audit: compare our dataset against the live UNICA SIC API.
Find missing schools and identify extras.
"""
import requests
import pandas as pd
import time
import json

API = "https://unica.istruzione.gov.it/services/sic/api/v1.0"
HEADERS = {"User-Agent": "ItalianSchoolsOpenData/2.0 (research)", "Accept": "application/json"}

def fetch_all_api_codes():
    """Fetch every single school code from the UNICA API."""
    regions = requests.get(f"{API}/tipologiche/regioni", headers=HEADERS, timeout=30).json()["listaRegioni"]
    
    all_codes = {}  # codiceDebole -> school info
    page_size = 100
    
    for reg in regions:
        code = reg["codiceRegione"]
        name = reg["regione"]
        
        # First page to get total
        params = {"regione": code, "numeroElementiPagina": str(page_size), "numeroPagina": "1"}
        data = requests.get(f"{API}/ricerche/ricercaAvanzata", headers=HEADERS, params=params, timeout=30).json()
        total = data.get("paginazione", {}).get("numeroElementiTotale", 0)
        schools = data.get("scuole", [])
        
        for s in schools:
            cd = s.get("codiceDebole", "")
            if cd:
                all_codes[cd] = {
                    "nome": s.get("denominazione", ""),
                    "comune": s.get("comune", ""),
                    "provincia": s.get("provincia", ""),
                    "tipo": s.get("tipoDiIstruzione", ""),
                    "regione": name,
                }
        
        total_pages = (total + page_size - 1) // page_size
        for page in range(2, total_pages + 1):
            params["numeroPagina"] = str(page)
            try:
                data = requests.get(f"{API}/ricerche/ricercaAvanzata", headers=HEADERS, params=params, timeout=30).json()
                for s in data.get("scuole", []):
                    cd = s.get("codiceDebole", "")
                    if cd:
                        all_codes[cd] = {
                            "nome": s.get("denominazione", ""),
                            "comune": s.get("comune", ""),
                            "provincia": s.get("provincia", ""),
                            "tipo": s.get("tipoDiIstruzione", ""),
                            "regione": name,
                        }
            except Exception as e:
                print(f"  Error page {page} of {name}: {e}")
            time.sleep(0.2)
        
        print(f"  {name}: {total} (fetched {len([c for c in all_codes.values() if c['regione'] == name])} unique codes)")
    
    return all_codes

def main():
    # 1. Load our dataset
    df = pd.read_parquet("backend/data/processed/SIC_ANAGRAFE_COMPLETA.parquet")
    our_codes = set(df["CODICESCUOLA"].dropna().unique())
    print(f"Our dataset: {len(our_codes)} unique school codes")
    
    # 2. Fetch all API codes
    print("\nFetching all schools from UNICA API...")
    api_codes = fetch_all_api_codes()
    api_set = set(api_codes.keys())
    print(f"\nUNICA API: {len(api_set)} unique school codes")
    
    # 3. Compare
    missing_from_us = api_set - our_codes
    extra_in_us = our_codes - api_set
    common = our_codes & api_set
    
    print(f"\n=== COMPARISON ===")
    print(f"  In common: {len(common)}")
    print(f"  Missing from our dataset (in API but not in ours): {len(missing_from_us)}")
    print(f"  Extra in our dataset (in ours but not in API): {len(extra_in_us)}")
    
    # 4. Show missing schools
    if missing_from_us:
        print(f"\n=== MISSING SCHOOLS ({len(missing_from_us)}) ===")
        for code in sorted(missing_from_us)[:30]:
            info = api_codes[code]
            print(f"  {code}: {info['nome']} ({info['comune']}, {info['provincia']}) [{info['tipo']}]")
        if len(missing_from_us) > 30:
            print(f"  ... and {len(missing_from_us) - 30} more")
    
    # 5. Show extra schools (sample)
    if extra_in_us:
        print(f"\n=== EXTRA SCHOOLS IN OUR DATASET ({len(extra_in_us)}) ===")
        extras = df[df["CODICESCUOLA"].isin(extra_in_us)]
        tipo_counts = extras["TIPO_ISTRUZIONE"].value_counts()
        print("  By type:")
        for t, c in tipo_counts.items():
            print(f"    {t}: {c}")
    
    # 6. Save missing codes for re-extraction
    if missing_from_us:
        missing_data = [{"CODICESCUOLA": code, **api_codes[code]} for code in missing_from_us]
        pd.DataFrame(missing_data).to_csv("backend/data/missing_schools.csv", index=False)
        print(f"\nSaved missing schools to backend/data/missing_schools.csv")

if __name__ == "__main__":
    main()
