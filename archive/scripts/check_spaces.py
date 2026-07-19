import os
from huggingface_hub import HfApi
api = HfApi(token=os.environ.get('HF_TOKEN'))
spaces = api.list_spaces(author='diatribe00')
for s in spaces:
    try:
        r = api.get_space_runtime(s.id)
        print(f"{s.id}: {r.stage}")
    except:
        print(f"{s.id}: ???")
