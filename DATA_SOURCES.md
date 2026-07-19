# 📚 Italian Schools Explorer - Data Sources & Provenience

This document lists the original open data web portals and catalogs where all the data for the **Italian Schools Explorer** is officially published. This allows anyone to verify the provenience of the data, read the official methodology, and explore the original datasets on the respective government platforms.

---

## 🚀 Project Links

* **Live Web App (Hugging Face Space)**: [Italian Schools Explorer](https://huggingface.co/spaces/diatribe00/italian-schools-explorer)
* **Processed Open Dataset (Hugging Face Dataset)**: [italian-schools-opendata](https://huggingface.co/datasets/diatribe00/italian-schools-opendata)

---

## 🏛️ 1. Ministero dell'Istruzione e del Merito (MIM)

The primary source for all school registries, student populations, staffing, and infrastructure.

* **Main Open Data Portal**: [dati.istruzione.it](https://dati.istruzione.it/opendata/opendata/)
* **Official Dataset Catalog (Download Hub)**: [Catalogo Open Data MIM](https://dati.istruzione.it/opendata/opendata/catalogo/)
* **License**: [Italian Open Data License v2.0 (IODL 2.0)](http://www.dati.gov.it/iodl/2.0/)

### Extracted Data Areas (Available in the MIM Catalog):
* **Anagrafe Scuole (School Registries)**: Contains the master list of all state (`SCUANAGRAFESTAT`) and private (`SCUANAGRAFEPAR`) schools.
* **Alunni (Students)**: Contains student enrollments by age, course, and citizenship (`ALUCORSOETASTA`, `ALUSTRACITSTA`, etc.).
* **Personale (Staff)**: Contains teaching and ATA staff statistics (`DOCTITOLARITASTA`).
* **Edilizia Scolastica (Buildings)**: Contains infrastructure data, accessibility features (architectural barriers), and safety certifications (`EDIEDIFICI`, `EDISUPBARARCSTA`, `EDICONSICUREZZASTA`).

---

## 🏫 2. Scuola in Chiaro / Portale Unica (MIM)

The source for precise physical GPS coordinates, public school profiles, and direct PTOF (Piano Triennale dell'Offerta Formativa) details.

* **Official Web Portal**: [Unica - Cerca la tua scuola](https://unica.istruzione.gov.it/it/orientamento/cerca-la-tua-scuola)
* **Data Provenience**: This portal is managed by the Ministry of Education to provide families with transparent information on every school. The coordinates and profiles seen on our map are sourced directly from the public search endpoints of this portal.

---

## 🎓 3. Ministero dell'Università e della Ricerca (MUR)

The source for all University geographic locations, branches, and higher-education structural data.

* **Dataset Webpage**: [Sedi delle Università (USTAT)](https://ustat.mur.gov.it/opendata/dataset/sedi-delle-universit%C3%A0/)
* **Main Open Data Portal**: [USTAT Open Data](https://ustat.mur.gov.it/opendata/)
* **License**: [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)

---

## 🗺️ 4. ISTAT (Istituto Nazionale di Statistica)

The source for the exact municipal boundaries, province codes, and geographic centroids used to resolve missing addresses or ambiguous "Comune" names.

* **List of Italian Municipalities Webpage**: [Codici statistici delle unità amministrative](https://www.istat.it/it/archivio/6789)
* **Territorial Bases / Cartography Webpage**: [Basi territoriali e variabili censuarie](https://www.istat.it/it/archivio/222527)
* **License**: [CC BY 3.0 IT](https://creativecommons.org/licenses/by/3.0/it/)

---

## 🌍 5. OpenStreetMap (OSM) / Photon Komoot

The fallback geocoding service used to convert raw street addresses into latitude and longitude coordinates when the Ministry's databases had missing or corrupted GPS data.

* **Official Service Page**: [Photon API by Komoot](https://photon.komoot.io/)
* **Map Data Origin**: [OpenStreetMap](https://www.openstreetmap.org/)
* **License**: [Open Data Commons Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/)
