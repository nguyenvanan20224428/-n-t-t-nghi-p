"""Xuất sáu chuỗi dữ liệu của dashboard theo đúng cửa sổ của một lượt đo."""
import argparse
import csv
import json
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen


parser = argparse.ArgumentParser()
parser.add_argument("run", type=Path, help="Thư mục kết quả có events.tsv")
trial = parser.parse_args().run
with (trial / "events.tsv").open() as stream:
    events = {row["event"]: row["unix_seconds"] for row in csv.DictReader(stream, delimiter="\t")}
if "observation_end" not in events:
    sys.exit("Lượt đo chưa có mốc kết thúc quan sát trong events.tsv.")
dashboard = Path(__file__).resolve().parents[1] / "monitoring" / "dashboard.json"
panels = json.loads(dashboard.read_text(encoding="utf-8"))["panels"]
results = {}
for panel in panels:
    expression = panel["targets"][0]["expr"]
    query = urlencode({"query": expression, "start": events["k6_start"], "end": events["observation_end"], "step": "15s"})
    try:
        with urlopen("http://127.0.0.1:9090/api/v1/query_range?" + query, timeout=20) as response:
            payload = json.load(response)
    except (URLError, TimeoutError) as error:
        sys.exit(f"Chưa đọc được Prometheus. Kiểm tra port-forward 9090. {error}")
    if payload.get("status") != "success":
        sys.exit(f"Lỗi truy vấn cho biểu đồ {panel['title']}: {payload.get('error')}")
    series = payload["data"]["result"]
    if not series:
        print(f"Chưa có chuỗi dữ liệu cho {panel['title']}. Kiểm tra target và thời gian lưu.", file=sys.stderr)
    results[panel["title"]] = {"expression": expression, "series": series}
path = trial / "prometheus.json"
temp_path = path.with_suffix(".tmp")
temp_path.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
temp_path.replace(path)
print(path)
