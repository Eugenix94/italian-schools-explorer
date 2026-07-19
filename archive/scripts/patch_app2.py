import json

with open('space/app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix clean_fig
old_clean = '''def clean_fig(fig):
    if hasattr(fig, "to_json"):
        return json.loads(fig.to_json())
    return fig'''

new_clean = '''def clean_fig(fig):
    if hasattr(fig, "to_json"):
        return go.Figure(json.loads(fig.to_json()))
    return fig'''

content = content.replace(old_clean, new_clean)

# Remove map limit
old_limit = '''                MAX_POINTS = 10000'''
new_limit = '''                MAX_POINTS = 150000'''

content = content.replace(old_limit, new_limit)

with open('space/app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated space/app.py with proper go.Figure wrap and raised map limit')
