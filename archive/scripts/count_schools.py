import requests
regions = ['AB','BA','CA','CL','EM','FR','LA','LI','LO','MA','MO','PI','PU','SA','SI','TO','TR','UM','VA','VE']
total = 0
for r in regions:
    resp = requests.get(
        "https://unica.istruzione.gov.it/services/sic/api/v1.0/ricerche/ricercaAvanzata",
        params={"regione": r, "numeroElementiPagina": "1", "numeroPagina": "1"},
        headers={"User-Agent": "Mozilla/5.0"}
    )
    n = resp.json()["paginazione"]["numeroElementiTotale"]
    total += n
    print(f"{r}: {n}")
print(f"\nTOTAL SCHOOLS: {total}")
