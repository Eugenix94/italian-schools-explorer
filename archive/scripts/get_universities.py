import requests
import json
import pandas as pd

# SPARQL query for all universities and higher education institutions in Italy
query = """
SELECT ?item ?itemLabel ?coord ?website WHERE {
  ?item wdt:P31/wdt:P279* wd:Q38723.
  ?item wdt:P17 wd:Q38.
  ?item wdt:P625 ?coord.
  OPTIONAL { ?item wdt:P856 ?website. }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "it,en". }
}
"""
url = 'https://query.wikidata.org/sparql'
try:
    print("Querying Wikidata...")
    r = requests.get(url, params={'format': 'json', 'query': query}, headers={'User-Agent': 'Bot/1.0'})
    data = r.json()
    results = data['results']['bindings']
    
    records = []
    for row in results:
        name = row.get('itemLabel', {}).get('value', '')
        coord = row.get('coord', {}).get('value', '')
        website = row.get('website', {}).get('value', '')
        
        lat = lon = None
        if coord.startswith('Point('):
            parts = coord[6:-1].split(' ')
            if len(parts) == 2:
                lon, lat = parts
        
        records.append({
            'CODICESCUOLA': name[:10].upper().replace(" ", "") + "UNI", # fake code
            'DENOMINAZIONESCUOLA': name,
            'DESCRIZIONECOMUNE': "Sede Universitaria",
            'PROVINCIA_NOME': "IT",
            'REGIONE': "Italia",
            'LATITUDINE': lat,
            'LONGITUDINE': lon,
            'INDIRIZZOSCUOLA': website,
            'TIPO_ISTRUZIONE': 'Universita / AFAM',
            'LIVELLO': 'Post-secondaria / Altro',
            'SCUOLA_STATALE': '1',
            'SCUOLA_PARITARIA': '0'
        })
    
    df = pd.DataFrame(records)
    print(f'Found {len(df)} Universities/Institutes on Wikidata.')
    df.to_parquet('backend/data/processed/wikidata_universities.parquet', index=False)
except Exception as e:
    print(f'Error: {e}')
