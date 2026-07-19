import os
from huggingface_hub import HfApi
api = HfApi(token=os.environ.get('HF_TOKEN'))
spaces = api.list_spaces(author='diatribe00')
for s in spaces:
    if s.id != 'diatribe00/scuole-italiane':
        try:
            api.pause_space(s.id)
            print(f'Paused {s.id}')
        except Exception as e:
            print(f'Failed to pause {s.id}: {e}')
api.restart_space(repo_id='diatribe00/scuole-italiane', factory_reboot=True)
print('Rebooted scuole-italiane')
