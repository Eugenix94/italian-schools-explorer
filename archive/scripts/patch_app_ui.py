import re

with open('space/app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update the link schema
old_link = 'https://cercalatuascuola.istruzione.gov.it/cercalatuascuola/istituti/{c}/scuola/'
new_link = 'https://unica.istruzione.gov.it/cercalatuascuola/istituti/{c}/scuola'
old_text = 'Scheda</a>'
new_text = 'Apri Scheda ↗️</a>'

content = content.replace(old_link, new_link)
content = content.replace(old_text, new_text)

# 2. Add Premium CSS
new_css = """CSS = \"\"\"
/* Base Container */
.gradio-container { max-width: 1400px !important; }

/* Tabs & Navigation */
.tab-nav { border-bottom: 2px solid #e2e8f0 !important; }
.tab-nav button { 
    font-size: 1.05em !important; 
    font-weight: 600 !important; 
    color: #64748b !important;
    transition: all 0.3s ease !important;
    border: none !important;
    padding: 12px 24px !important;
}
.tab-nav button.selected { 
    color: #1e3a8a !important; 
    border-bottom: 3px solid #3b82f6 !important; 
}
.tab-nav button:hover { 
    color: #3b82f6 !important; 
    background-color: #f8fafc !important; 
}

/* Premium KPI Cards */
.kpi-card {
    transition: transform 0.2s ease, box-shadow 0.2s ease !important;
}
.kpi-card:hover {
    transform: translateY(-4px) !important;
    box-shadow: 0 10px 25px rgba(0,0,0,0.3) !important;
}

/* Search Filters & Buttons */
button.primary {
    background: linear-gradient(135deg, #2563eb, #1e40af) !important;
    border: none !important;
    box-shadow: 0 4px 10px rgba(37, 99, 235, 0.3) !important;
    transition: all 0.2s ease !important;
}
button.primary:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 15px rgba(37, 99, 235, 0.4) !important;
}

/* Dataframe & Tables */
.table-wrap {
    border-radius: 12px !important;
    overflow: hidden !important;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06) !important;
}
td { padding: 12px 16px !important; }
tr:hover td { background-color: #f1f5f9 !important; transition: background-color 0.2s ease; }

/* Map Container */
.map-container {
    border-radius: 16px !important;
    overflow: hidden !important;
    border: 1px solid #e2e8f0 !important;
    box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1) !important;
}
\"\"\""""

content = re.sub(r'CSS\s*=\s*"""\s*\.gradio-container[^\"]+"""', new_css, content, flags=re.DOTALL)

# Also update the kpi function to add the kpi-card class
old_kpi = '<div style="flex:1;min-width:130px;background:linear-gradient(135deg,{c1},{c2});'
new_kpi = '<div class="kpi-card" style="flex:1;min-width:130px;background:linear-gradient(135deg,{c1},{c2});'
content = content.replace(old_kpi, new_kpi)

with open('space/app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("App patched successfully!")
