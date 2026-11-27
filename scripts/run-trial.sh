#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# != 3 || ! $1 =~ ^TH0[1-4]$ || ! $2 =~ ^(steady|ramp|spike)$ || ! $3 =~ ^[1-9][0-9]*$ ]]; then
  echo 'Dùng: bash scripts/run-trial.sh TH01|TH02|TH03|TH04 steady|ramp|spike lần_lặp' >&2
  exit 2
fi
profile=$1
scenario=$2
repeat=$3
base=${BASE_RPS:-5}
peak=${PEAK_RPS:-40}
for tool in kubectl k6 flock curl python3; do command -v "$tool" >/dev/null || { echo "Thiếu $tool" >&2; exit 1; }; done
mkdir -p results
exec 9>results/.trial.lock
flock -n 9 || { echo 'Một lượt đo khác đang chạy.' >&2; exit 1; }
k=(kubectl --context k3d-flashscale --namespace flashscale)
curl -fsS http://127.0.0.1:8080/readyz >/dev/null
out="results/${profile}-${scenario}-r${repeat}-$(date -u +%Y%m%dT%H%M%S%NZ)"
mkdir "$out"
bash scripts/profile.sh "$profile" | tee "$out/profile.txt"
echo "Chờ 60 giây cho trạng thái ban đầu ổn định. Kết quả: $out"
sleep 60
expected=1
if [[ $profile == TH02 ]]; then expected=3; fi
state=$("${k[@]}" get deployment web -o 'jsonpath={.spec.replicas}/{.status.readyReplicas}')
if [[ $state != "$expected/$expected" ]]; then
  echo "Số Pod mong muốn/sẵn sàng là $state. Kiểm tra tải nền và Pod trước khi đo lại." >&2
  exit 1
fi
if [[ $profile == TH03 || $profile == TH04 ]]; then
  cpu=$("${k[@]}" get hpa web -o 'jsonpath={.status.currentMetrics[0].resource.current.averageUtilization}')
  if [[ ! $cpu =~ ^[0-9]+$ ]]; then
    echo 'HPA chưa đọc được CPU. Xem kubectl -n flashscale describe hpa web.' >&2
    exit 1
  fi
  "${k[@]}" get hpa web -o yaml > "$out/hpa.yaml"
fi
{
  echo "profile=$profile scenario=$scenario repeat=$repeat BASE_RPS=$base PEAK_RPS=$peak"
  k6 version
  "${k[@]}" version
  "${k[@]}" get pod -l app=flashscale -o 'custom-columns=POD:.metadata.name,IMAGE_ID:.status.containerStatuses[0].imageID'
} > "$out/metadata.txt"
"${k[@]}" get deployment web -o yaml > "$out/deployment.yaml"
python3 scripts/sample_pods.py > "$out/replicas.csv" 2> "$out/sampling.log" &
sampler=$!
trap 'kill "$sampler" 2>/dev/null || true; wait "$sampler" 2>/dev/null || true' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf 'event\tunix_seconds\n' > "$out/events.tsv"
mark() { printf '%s\t%s\n' "$1" "$(date -u +%s.%3N)" >> "$out/events.tsv"; }
mark k6_start
k6 run --quiet --summary-export "$out/k6.json" -e "SCENARIO=$scenario" \
  -e "BASE_RPS=$base" -e "PEAK_RPS=$peak" load-testing/store.js 2>&1 | tee "$out/k6.txt"
mark k6_end
echo 'Giữ cửa sổ mở thêm 6 phút để ghi lại quá trình giảm Pod.'
sleep 360
mark observation_end
echo "Đã lưu số liệu tại $out"
