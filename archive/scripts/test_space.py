import requests
from huggingface_hub import HfApi

api = HfApi()
repo = 'diatribe00/italian-schools-explorer'
info = api.get_space_runtime(repo_id=repo)
print('Status:', info.stage)

if info.stage == 'RUNNING':
    print('Testing HTTP endpoint...')
    try:
        res = requests.get('https://diatribe00-italian-schools-explorer.hf.space/')
        print('HTTP Status Code:', res.status_code)
        if res.status_code == 200:
            print('Space is fully functional!')
    except Exception as e:
        print('Error hitting endpoint:', e)
elif info.stage == 'RUNTIME_ERROR':
    print('Logs:', info.hardware.logs if hasattr(info, "hardware") else "Check logs manually")
