import json

with open('space/app.py', 'r', encoding='utf-8') as f:
    content = f.read()

old_sfig = '''def clean_fig(fig):
    if hasattr(fig, "to_json"):
        return go.Figure(json.loads(fig.to_json()))
    return fig

def sfig(fig, h=420):
    fig.update_layout(
        height=h, template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", size=12),
        margin=dict(t=50, b=40, l=40, r=20),
    )
    return clean_fig(fig)'''

new_sfig = '''def sfig(fig, h=420):
    fig.update_layout(
        height=h, template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", size=12),
        margin=dict(t=50, b=40, l=40, r=20),
    )
    return fig'''

content = content.replace(old_sfig, new_sfig)
content = content.replace('return info, clean_fig(fig)', 'return info, fig')

with open('space/app.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Reverted clean_fig from app.py')
