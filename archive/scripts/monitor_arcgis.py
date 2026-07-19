import subprocess
import time
import os

print("Starting ArcGIS Monitor...")
while True:
    print("Running backend/fix_with_arcgis.py...")
    result = subprocess.run(["py", "backend/fix_with_arcgis.py"])
    if result.returncode == 0:
        print("fix_with_arcgis.py completed successfully!")
        break
    else:
        print("fix_with_arcgis.py failed or was interrupted. Restarting in 5 seconds...")
        time.sleep(5)

print("Uploading to Hugging Face...")
subprocess.run(["py", "backend/upload_all.py"])
print("All tasks completed successfully!")
