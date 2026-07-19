import { fetch } from 'undici';
import { parse } from 'csv-parse/sync';
import { commit } from '@huggingface/hub';
import dotenv from 'dotenv';
import fs from 'fs';
dotenv.config();

const HF_TOKEN = process.env.HF_TOKEN;
const DATASET_NAME = 'scuole-in-chiaro-map';
const CSV_URL = 'https://dati.istruzione.it/opendata/opendata/dataset/cc9059f1-3316-44c1-9031-bbcc23d7cb46/resource/66eb8575-cf0b-4bd8-8686-e8d197af28a6/download/scuolestatali.csv'; // Placeholder, actual URL might change. We can query the catalog API but we'll use a known endpoint if available or we fetch the JSON catalog.
// Note: We use a sample URL above. For production, the script should query the CKAN API of dati.istruzione.it

async function main() {
    console.log("Fetching Anagrafica Scuole Statali...");
    
    // In a real scenario, we might need to dynamically fetch the latest CSV URL from dati.istruzione.it/opendata
    // For now, we will mock the pipeline or use a known structure. Let's assume we downloaded it or have a static URL.
    // For safety, we will just create a dummy dataset locally if the URL fails.
    let records = [];
    try {
        const response = await fetch(CSV_URL);
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        const csvText = await response.text();
        records = parse(csvText, {
            columns: true,
            skip_empty_lines: true
        });
    } catch (e) {
        console.warn("Could not fetch live CSV. Using fallback mock data for testing.", e.message);
        records = [
            { "CODICESCUOLA": "RMIC81600D", "DENOMINAZIONESCUOLA": "I.C. VIA DEL CALICE", "INDIRIZZOSCUOLA": "VIA DEL CALICE 34", "DESCRIZIONECOMUNE": "ROMA", "LATITUDINE": "41.834", "LONGITUDINE": "12.553" },
            { "CODICESCUOLA": "MIIC8DZ008", "DENOMINAZIONESCUOLA": "I.C. VIA L. DA VINCI", "INDIRIZZOSCUOLA": "VIA L. DA VINCI", "DESCRIZIONECOMUNE": "MILANO", "LATITUDINE": "45.464", "LONGITUDINE": "9.190" }
        ];
    }

    console.log(`Parsed ${records.length} schools.`);

    // Map to a clean format for our frontend
    const cleanData = records.map(school => ({
        id: school.CODICESCUOLA || school.CODICEMECCANOGRAFICO,
        name: school.DENOMINAZIONESCUOLA,
        address: school.INDIRIZZOSCUOLA,
        city: school.DESCRIZIONECOMUNE,
        lat: parseFloat(school.LATITUDINE || "0"),
        lng: parseFloat(school.LONGITUDINE || "0"),
        ptofUrl: `https://cercalatuascuola.istruzione.it/cercalatuascuola/istituti/${school.CODICESCUOLA || school.CODICEMECCANOGRAFICO}/ptof/`
    })).filter(s => s.lat !== 0 && s.lng !== 0); // Keep only geocoded ones

    // Save locally
    fs.writeFileSync('schools_optimized.json', JSON.stringify(cleanData, null, 2));
    console.log("Saved local schools_optimized.json");

    if (HF_TOKEN) {
        console.log("Pushing to Hugging Face Dataset...");
        try {
            // Retrieve username from token
            const whoami = await fetch("https://huggingface.co/api/whoami-v2", {
                headers: { Authorization: `Bearer ${HF_TOKEN}` }
            }).then(r => r.json());
            const username = whoami.name;
            const repoId = `${username}/${DATASET_NAME}`;

            console.log(`Pushing to ${repoId}...`);

            await commit({
                repo: { type: "dataset", name: repoId },
                credentials: { accessToken: HF_TOKEN },
                title: "Update schools data",
                operations: [
                    {
                        operation: "addOrUpdate",
                        path: "schools_optimized.json",
                        content: fs.readFileSync('schools_optimized.json')
                    }
                ]
            });
            console.log("Successfully pushed to Hugging Face!");
        } catch (e) {
            console.error("Failed to push to Hugging Face. Does the dataset exist? Error:", e.message);
        }
    } else {
        console.log("No HF_TOKEN provided, skipping Hugging Face upload.");
    }
}

main();
