import re
import os

with open("space/app.py", "r", encoding="utf-8") as f:
    content = f.read()

# Replace the px.scatter_mapbox block
# We look for fig = px.scatter_mapbox(...)\n        fig.update_traces(...)
pattern = re.compile(r'fig\s*=\s*px\.scatter_mapbox\s*\(.*?fig\.update_traces\([^\)]+\)', re.DOTALL)

new_map = '''import plotly.graph_objects as go
        
        fig = go.Figure()
        
        # Add traces manually per category
        for livello in pf["TIPO_ISTRUZIONE"].unique():
            df_sub = pf[pf["TIPO_ISTRUZIONE"] == livello]
            
            # Format hover text manually
            hovertext = df_sub["DENOMINAZIONESCUOLA"] + "<br>" + df_sub["DESCRIZIONECOMUNE"]
            
            fig.add_trace(go.Scattermapbox(
                lat=df_sub["LATITUDINE"].astype(str),
                lon=df_sub["LONGITUDINE"].astype(str),
                mode='markers',
                marker=go.scattermapbox.Marker(
                    size=6,
                    color=LIVELLI_COLORS.get(livello, "#ffffff"),
                    opacity=0.8
                ),
                text=hovertext,
                hoverinfo='text',
                name=livello
            ))
            
        fig.update_layout(
            mapbox=dict(
                style="carto-darkmatter",
                center=center,
                zoom=zoom
            ),
            margin=dict(l=0, r=0, b=0, t=0)
        )'''

if pattern.search(content):
    content = pattern.sub(new_map, content)
    with open("space/app.py", "w", encoding="utf-8") as f:
        f.write(content)
    print("SUCCESS: Replaced px.scatter_mapbox with go.Scattermapbox")
else:
    print("FAILED: Could not find px.scatter_mapbox pattern")
