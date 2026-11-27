#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
k=(kubectl --context k3d-flashscale --namespace flashscale)
profile=${1:-}
case "$profile" in
  TH01|TH03|TH04) pods=1 ;;
  TH02) pods=3 ;;
  *) echo 'Dùng: bash scripts/profile.sh TH01|TH02|TH03|TH04' >&2; exit 2 ;;
esac

# Mỗi lần đo bắt đầu ở đúng số Pod ban đầu, với lịch sử HPA mới.
"${k[@]}" delete hpa web --ignore-not-found
"${k[@]}" scale deployment/web --replicas="$pods"
"${k[@]}" rollout status deployment/web --timeout=180s
case "$profile" in
  TH03) "${k[@]}" apply -f kubernetes/hpa.yaml ;;
  TH04)
    target='[{"op":"replace","path":"/spec/metrics/0/resource/target/averageUtilization","value":80}]'
    "${k[@]}" patch --local -f kubernetes/hpa.yaml --type=json -p "$target" -o yaml |
      "${k[@]}" apply -f -
    ;;
esac
"${k[@]}" get deployment/web
