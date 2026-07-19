import re

with open('space/app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Add json import
content = content.replace('import numpy as np', 'import numpy as np\nimport json')

# Modify sfig
old_sfig = '''def sfig(fig, h=420):
    fig.update_layout(
        height=h, template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", size=12),
        margin=dict(t=50, b=40, l=40, r=20),
    )
    return fig'''

new_sfig = '''def clean_fig(fig):
    if hasattr(fig, "to_json"):
        return json.loads(fig.to_json())
    return fig

def sfig(fig, h=420):
    fig.update_layout(
        height=h, template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", size=12),
        margin=dict(t=50, b=40, l=40, r=20),
    )
    return clean_fig(fig)'''

content = content.replace(old_sfig, new_sfig)

replacements = [
    ('sfig(fig_pyr, 380)\n                    gr.Plot(value=fig_pyr)', 'gr.Plot(value=sfig(fig_pyr, 380))'),
    ('sfig(fig_gest, 380)\n                gr.Plot(value=fig_gest)', 'gr.Plot(value=sfig(fig_gest, 380))'),
    ('sfig(fig_ti, 700)\n                gr.Plot(value=fig_ti)', 'gr.Plot(value=sfig(fig_ti, 700))'),
    ('sfig(fig_reg, 520)\n                gr.Plot(value=fig_reg)', 'gr.Plot(value=sfig(fig_reg, 520))'),
    ('sfig(fig_tri, 400)\n                gr.Plot(value=fig_tri)', 'gr.Plot(value=sfig(fig_tri, 400))'),
    ('sfig(fig, h)\n                    return f"**{fmt(n)}** scuole visualizzate · Dimensione: **{dim}**" + (f" · Colore: **{color_col}**" if color_col else ""), fig', 
     'fig = sfig(fig, h)\n                    return f"**{fmt(n)}** scuole visualizzate · Dimensione: **{dim}**" + (f" · Colore: **{color_col}**" if color_col else ""), fig'),
    ('return info, fig', 'return info, clean_fig(fig)'),
    ('sfig(fig_isc, 550)\n                gr.Plot(value=fig_isc)', 'gr.Plot(value=sfig(fig_isc, 550))'),
    ('sfig(fig_abb, 400)\n                gr.Plot(value=fig_abb)', 'gr.Plot(value=sfig(fig_abb, 400))'),
    ('sfig(fig_inf, 400)\n                    gr.Plot(value=fig_inf)', 'gr.Plot(value=sfig(fig_inf, 400))'),
    ('sfig(fig_inf_pie, 400)\n                    gr.Plot(value=fig_inf_pie)', 'gr.Plot(value=sfig(fig_inf_pie, 400))'),
    ('sfig(fig_cit, 400)\n                    gr.Plot(value=fig_cit)', 'gr.Plot(value=sfig(fig_cit, 400))'),
    ('sfig(fig_stra, 400)\n                    gr.Plot(value=fig_stra)', 'gr.Plot(value=sfig(fig_stra, 400))')
]

for old, new in replacements:
    content = content.replace(old, new)

with open('space/app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated space/app.py')
