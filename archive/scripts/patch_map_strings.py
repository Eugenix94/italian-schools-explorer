import os

with open("space/app.py", "r", encoding="utf-8") as f:
    content = f.read()

old_map = '''        fig = px.scatter_mapbox(
            pf, lat="LATITUDINE", lon="LONGITUDINE", color="TIPO_ISTRUZIONE",
            hover_name="DENOMINAZIONESCUOLA", hover_data=["DESCRIZIONECOMUNE"],
            color_discrete_map=LIVELLI_COLORS,
            zoom=zoom, center=center,
            mapbox_style="carto-darkmatter"
        )
        fig.update_traces(marker=dict(size=6, opacity=0.8))'''

new_map = '''        # Use go.Scattermapbox to manually prevent Gradio from serializing lat/lon into binary numpy arrays.
        # Plotly JS can happily parse string coordinates, but Gradio 5's optimizer ignores them!
        import plotly.graph_objects as go
        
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
            )
        )'''

content = content.replace(old_map, new_map)

with open("space/app.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Patched app.py with go.Scattermapbox fix!")
