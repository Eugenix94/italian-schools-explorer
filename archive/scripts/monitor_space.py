import urllib.request, json, time
while True:
  try:
    data=json.loads(urllib.request.urlopen('https://huggingface.co/api/spaces/diatribe00/italian-schools-dashboard').read())
    s=data.get('runtime', {}).get('stage')
    print('Stage:', s)
    if s in ['RUNNING', 'RUNTIME_ERROR', 'BUILD_ERROR']:
      break
  except Exception as e:
    print("Error:", e)
  time.sleep(10)
