"""Lấy mẫu số Pod để đối chiếu với các mốc UTC trong events.tsv."""
import csv
import json
import subprocess
import sys
import time
from datetime import datetime, timezone


query = ["kubectl", "--context", "k3d-flashscale", "-n", "flashscale", "get", "deploy/web", "-o", "json"]
writer = csv.writer(sys.stdout)
writer.writerow(["utc", "unix_seconds", "desired", "ready"])
sys.stdout.flush()
while True:
    timestamp = time.time()
    desired = ready = ""
    try:
        output = subprocess.run(query, check=True, capture_output=True, text=True, timeout=5)
        deployment = json.loads(output.stdout)
        desired = deployment["spec"].get("replicas", 1)
        ready = deployment["status"].get("readyReplicas", 0)
    except (subprocess.SubprocessError, ValueError, KeyError) as error:
        print(f"{timestamp:.3f} {error}", file=sys.stderr, flush=True)
    utc = datetime.fromtimestamp(timestamp, timezone.utc).isoformat(timespec="milliseconds")
    writer.writerow([utc, f"{timestamp:.3f}", desired, ready])
    sys.stdout.flush()
    time.sleep(max(0, 5 - (time.time() - timestamp)))
