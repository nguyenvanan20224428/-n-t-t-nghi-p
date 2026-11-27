# Thực nghiệm Flash Sale trên K3s

Làm phần này sau khi website trả tên Pod ở `http://127.0.0.1:8080/whoami`. Chạy lệnh trong **Ubuntu**, từ `~/do-an/flashscale-lab`. Mỗi tab Ubuntu mới cần `cd ~/do-an/flashscale-lab`. Dùng `kubectl config current-context` để kiểm tra ngữ cảnh là `k3d-flashscale`.

## 1. Kiểm tra nguồn dữ liệu của HPA

~~~bash
kubectl -n kube-system get deployment metrics-server
kubectl top nodes
kubectl -n flashscale top pods
bash scripts/profile.sh TH03
kubectl -n flashscale get hpa web -w
~~~

K3s mặc định có Metrics Server và Traefik. Khi cụm vừa khởi động, chờ vài chu kỳ lấy mẫu rồi kiểm tra lại. **Qua mốc** khi `kubectl top pods` có số liệu và cột TARGETS của HPA có phần trăm CPU thực. HPA lấy CPU từ API `metrics.k8s.io`. Prometheus phục vụ lưu lịch sử và dựng biểu đồ. [Thành phần đi kèm K3s](https://docs.k3s.io/installation/packaged-components) · [Nguyên lý HPA](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)

| Mã | Cấu hình | Trạng thái lúc bắt đầu đo |
|---|---|---|
| TH01 | Cố định 1 Pod | 1 Pod Ready, không có HPA |
| TH02 | Cố định 3 Pod | 3 Pod Ready, không có HPA |
| TH03 | HPA 50% CPU, 1–4 Pod | 1 Pod Ready |
| TH04 | HPA 80% CPU, 1–4 Pod | 1 Pod Ready |

Mỗi Pod web có `requests.cpu: 100m`, `limits.cpu: 500m` và RAM request/limit lần lượt 128/256 MiB. Mục tiêu 50% tương ứng trung bình khoảng **50m CPU mỗi Pod**, mục tiêu 80% tương ứng khoảng **80m**. Dung sai của bộ điều khiển, thời điểm lấy mẫu, trạng thái Ready và độ dài đỉnh tải đều ảnh hưởng thời điểm tăng Pod. Cửa sổ ổn định giảm Pod trong bộ này là 300 giây. [Thuật toán và cửa sổ ổn định](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)

## 2. Cài k6 và chạy một lượt thử

Nếu `k6 version` chưa chạy được, cài k6 trong Ubuntu từ kho của Grafana. [Hướng dẫn cài k6](https://grafana.com/docs/k6/latest/set-up/install-k6/)

~~~bash
sudo apt install -y ca-certificates curl gnupg
curl -fsSL https://dl.k6.io/key.gpg | sudo gpg --dearmor --yes -o /usr/share/keyrings/k6-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/k6-archive-keyring.gpg] https://dl.k6.io/deb stable main" | sudo tee /etc/apt/sources.list.d/k6.list
sudo apt update
sudo apt install -y k6
k6 version
k6 run -e SCENARIO=smoke load-testing/store.js
~~~

Bài smoke gửi một lưu lượng nhỏ trong 10 giây qua Ingress. **Qua mốc** khi check `HTTP 200` đạt 100%. Nếu đã đạt, thử `SCENARIO=spike`. Giữ cửa sổ `kubectl -n flashscale get hpa web -w` mở và dùng một cửa sổ khác cho các lệnh sau.

~~~bash
bash scripts/profile.sh TH03
k6 run -e SCENARIO=spike -e BASE_RPS=5 -e PEAK_RPS=40 load-testing/store.js
~~~

Theo dõi `kubectl -n flashscale get deploy web -w` để biết lúc replica mong muốn và replica sẵn sàng thay đổi. Sau khi dừng tải, tiếp tục quan sát ít nhất khoảng 5–6 phút. Nếu tải nhẹ khiến CPU dưới ngưỡng, hãy ghi nhận rồi hiệu chỉnh tốc độ đỉnh trên **TH01** trước khi chốt kế hoạch đo. Dùng từng mức tăng nhỏ, quan sát CPU của web và phần tài nguyên còn trống của node. Giá trị 40 yêu cầu/giây là điểm xuất phát cho bước hiệu chỉnh.

Mỗi lượt k6 lập lịch đúng một yêu cầu, theo tỷ lệ 60% trang tìm laptop, 30% trang Flash Sale, 10% trang chi tiết. Hãy giới hạn kết luận hiệu năng ở tải đọc các trang nghiệp vụ. Việc tải toàn bộ tài nguyên của trình duyệt hoặc tranh mua tồn kho cần kịch bản riêng. Tên ở cột `SCENARIO` được truyền vào `load-testing/store.js`.

| Kịch bản | SCENARIO | Dạng tải trong 4 phút |
|---|---|---|
| Ổn định | `steady` | Giữ nguyên `BASE_RPS` |
| Tăng dần | `ramp` | 60 giây ở mức cơ sở, 120 giây tăng lên đỉnh, giữ 60 giây |
| Đột biến | `spike` | 60 giây cơ sở, tăng tới đỉnh trong 5 giây, giữ 120 giây, hạ trong 5 giây, giữ cơ sở 50 giây |

Công cụ dùng mô hình arrival-rate. Theo dõi `dropped_iterations` bên cạnh `http_reqs` và `http_req_failed`. Một iteration bị bỏ chưa tạo yêu cầu tới cửa hàng. Nguyên nhân có thể do hết VU trống vì phản hồi quá chậm, hoặc do máy tạo tải bị giới hạn. So sánh tốc độ yêu cầu đã gửi với tốc độ đặt trước khi diễn giải p95. [Mô hình tải](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/ramping-arrival-rate/) · [Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/)

## 3. Thêm Prometheus và Grafana

Trước khi cài, xem `free -h`, `kubectl top nodes` và `kubectl describe node`. Đóng các ứng dụng nặng khi cần. Bộ giá trị đi kèm giữ kube-state-metrics và kubelet/cAdvisor để đo Pod, CPU và RAM. Chỉ cài sau khi đã kiểm tra tuyến truy cập và HPA cơ bản. Giữ nguyên bộ giám sát trong tất cả các lần đo dùng để so sánh.

Nếu đã có Helm, kiểm tra `helm version --short` rồi sang khối cài chart. Nếu chưa có, các lệnh sau cài bản Helm 3 dùng để kiểm tra cấu hình đi kèm. [Cài Helm](https://helm.sh/docs/intro/install/)

~~~bash
(
  set -e
  ver=v3.18.6
  arch=$(dpkg --print-architecture)
  tmp=$(mktemp -d)
  cd "$tmp"
  archive="helm-$ver-linux-$arch.tar.gz"
  curl -fsSLO "https://get.helm.sh/$archive"
  curl -fsSLO "https://get.helm.sh/$archive.sha256sum"
  sha256sum --check "$archive.sha256sum"
  tar -xzf "$archive" "linux-$arch/helm"
  sudo install -m 0755 "linux-$arch/helm" /usr/local/bin/helm
)
helm version --short
~~~

Cài chart và khai báo cho Prometheus lấy dữ liệu từ từng Pod web. Giữ nguyên tên Helm release `flashmon` để khớp nhãn của ServiceMonitor.

~~~bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update prometheus-community
helm upgrade --install flashmon prometheus-community/kube-prometheus-stack \
  --kube-context k3d-flashscale --namespace monitoring --create-namespace \
  --version 94.2.0 -f monitoring/values.yaml --wait --timeout 10m
kubectl apply -f monitoring/service-monitor.yaml
kubectl -n monitoring get pods,svc
~~~

Khi các Pod sẵn sàng, ở một cửa sổ riêng chạy `kubectl -n monitoring port-forward svc/flashmon-grafana 3000:80`. Mở [http://localhost:3000](http://localhost:3000), đăng nhập bằng `admin` và lấy mật khẩu trong một cửa sổ khác bằng lệnh dưới đây.

~~~bash
kubectl -n monitoring get secret flashmon-grafana -o jsonpath='{.data.admin-password}' | base64 -d
echo
~~~

Trong Grafana vào **Dashboards → New → Import**, chọn `monitoring/dashboard.json`, chọn nguồn **Prometheus** rồi Import. Nếu chọn từ Windows, mở thư mục dự án trong Ubuntu bằng `explorer.exe .` để tìm file. Tạo một lượt k6 để có lưu lượng. Chọn khoảng thời gian **Last 15 minutes**. Các biểu đồ tỷ lệ và p95 cần vài mẫu scrape mới hiển thị. [Nhập dashboard](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/import-dashboards/)

Ở cửa sổ riêng, chạy `kubectl -n monitoring port-forward svc/flashmon-prometheus 9090:9090`. Mở [trang Targets](http://localhost:9090/targets), tìm `flashscale-web`. **Qua mốc** khi thấy các đích Pod web `UP`, tải k6 tạo đường yêu cầu/giây, và biểu đồ CPU, RAM, số Pod có dữ liệu thật. Nếu thiếu số Pod, kiểm tra kube-state-metrics. Nếu thiếu CPU/RAM, kiểm tra target kubelet/cAdvisor. Nếu thiếu lưu lượng, kiểm tra nhãn `release: flashmon`, nhãn `app: flashscale` và tên cổng Service `http`. [ServiceMonitor](https://prometheus-operator.dev/docs/developer/getting-started/)

## 4. Ghi kết quả có thể tái lập

Chốt mục tiêu trước đợt đo. Ví dụ cho đồ án là **p95 ≤ 300 ms** và **lỗi < 1%** ở kịch bản đột biến. Đây là ngưỡng minh họa để bạn và giảng viên điều chỉnh. Chạy một vòng thăm dò để chọn tải cơ sở và đỉnh phù hợp với máy. Giữ nguyên image, dataset, CPU/RAM request và limit, số worker, phiên bản phần mềm, số VU, vị trí máy tạo tải và cấu hình giám sát cho các cấu hình được so sánh.

Chạy lệnh sau từ thư mục dự án khi cụm ở trạng thái nhàn rỗi. Một lượt tự bật cấu hình đã chọn, chờ 60 giây, chạy k6 trong 4 phút và quan sát thêm 6 phút. Công cụ lấy mẫu replica mỗi khoảng 5 giây. Hãy làm xong một lượt và đọc các tệp kết quả trước khi chạy cả ma trận.

~~~bash
BASE_RPS=5 PEAK_RPS=40 bash scripts/run-trial.sh TH03 spike 1
~~~

Kết quả nằm trong thư mục `results/TH03-spike-r1-…/` được in trên màn hình. Để xuất thêm các chuỗi Grafana/Prometheus ngay sau lượt đo, giữ port-forward 9090 đang chạy. Thay đối số ví dụ bằng **đường dẫn chính xác** vừa in.

~~~bash
python3 scripts/export_metrics.py results/TH03-spike-r1-THAY_BANG_MOC_THOI_GIAN
~~~

| Tệp | Cách dùng |
|---|---|
| `k6.txt`, `k6.json` | Xem p95 phía máy khách, tỷ lệ HTTP lỗi, số yêu cầu và req/s thực đạt. Kiểm tra số lượt bị bỏ. |
| `replicas.csv` | Ghép thời điểm, số replica mong muốn và số replica Ready. Ô trống nghĩa là lần lấy mẫu thất bại. |
| `events.tsv` | Mốc UTC bắt đầu/kết thúc tiến trình k6 và kết thúc cửa sổ quan sát. |
| `prometheus.json` | Dữ liệu số của sáu biểu đồ theo đúng cửa sổ của lượt đo, sau khi chạy lệnh xuất. |
| `metadata.txt`, `deployment.yaml`, `hpa.yaml` | Đối chiếu phiên bản, image ID, tài nguyên và ngưỡng HPA. Tệp HPA xuất hiện ở TH03 và TH04. |

Phần giám sát mặc định lưu trong 6 giờ và dùng lưu trữ tạm. Xuất từng lượt trước khi dữ liệu hết hạn hoặc Pod giám sát được tạo lại. So sánh cấu hình **trong cùng một kịch bản**. Chạy ba lần mỗi ô, tổng cộng 4 × 3 × 3 = **36 lượt**. Luân phiên thứ tự cấu hình giữa các lần lặp, ghi lại nếu laptop đổi nguồn điện, nghẽn CPU, thiếu RAM hoặc có ứng dụng nền xuất hiện. Riêng thời gian chạy và chờ dự kiến khoảng 6 giờ 36 phút cho 36 lượt, chưa tính hiệu chỉnh và chuẩn bị. Không chạy các lượt chồng lên nhau.

| Chỉ số | Quy ước ghi vào báo cáo |
|---|---|
| p95, thông lượng, lỗi | Dùng `http_req_duration` p(95), `http_reqs`/s và `http_req_failed` của k6. p95 trên Grafana đo trong Flask và có thể khác p95 phía máy khách. Tỷ lệ lỗi HTTP ở Flask chỉ bao gồm các route nghiệp vụ. |
| Thời gian mở rộng | Với ramp/spike, đo từ khi bắt đầu tăng tốc độ đặt (xấp xỉ giây thứ 60 sau khi k6 bắt đầu tạo tải) đến khi có thêm Pod Ready so với mốc ban đầu. Ghi rõ độ phân giải lấy mẫu, và ghi “không quan sát được” nếu không có lần tăng. |
| CPU, RAM | CPU container web theo core, bộ nhớ working set theo byte, đổi sang MiB bằng cách chia 1.048.576. Có thể báo cáo cả tổng các Pod và phân bố theo Pod. |
| Phút-Pod Ready | Từ `replicas.csv`, cộng `readyᵢ × (tᵢ₊₁ − tᵢ) / 60` trong cùng cửa sổ cho mọi cấu hình. Dùng giá trị trước cho mỗi khoảng. Ghi rõ nếu thiếu mẫu. Dùng chỉ số này để so sánh lượng bản sao được huy động trong môi trường local. |
| Thời gian phục hồi | Đo riêng ở thử nghiệm xóa Pod trong README, từ lúc xóa đến khi Pod thay thế Ready. Để đánh giá gián đoạn dịch vụ, ghi thêm chuỗi phản hồi HTTP trong cùng khoảng. |

Đối với mỗi ô, giữ cả ba giá trị gốc rồi trình bày trung vị và khoảng nhỏ nhất–lớn nhất của p95 từng lượt. Nếu muốn phân tích 5 giây đầu của đột biến, có thể ghi một lượt chẩn đoán riêng với `k6 run --out csv=results/chi-tiet.csv -e SCENARIO=spike load-testing/store.js`, rồi lọc `http_req_duration` theo thời gian. Số tổng hợp toàn lượt có thể che mất đoạn ngắn đó. [Kết quả k6](https://grafana.com/docs/k6/latest/results-output/)

## 5. Đọc lỗi theo dấu hiệu

| Dấu hiệu | Thao tác kiểm tra |
|---|---|
| Ubuntu không thấy Docker hoặc không kết nối được daemon | Mở Docker Desktop, kiểm tra WSL Integration cho đúng distro, chạy lại `docker version` trong Ubuntu. |
| `ImagePullBackOff` | Dùng `kubectl -n flashscale describe pod <tên-pod>`. Đối chiếu tag đang chạy với `docker image ls` rồi dùng `k3d image import` đúng tên cụm. |
| Cổng 8080 trả 404 hoặc không kết nối | Kiểm tra Traefik, `kubectl -n flashscale get ingress,svc,endpointslices` và cổng đã ánh xạ. Nếu cổng laptop đã bị chiếm, dừng ứng dụng đang dùng cổng của bài hoặc sửa đồng bộ cổng cho cụm và k6. |
| HPA báo `<unknown>` lâu | Dùng `kubectl describe apiservice v1beta1.metrics.k8s.io`, `kubectl -n flashscale describe hpa web`, `kubectl -n flashscale top pods` và xem `requests.cpu` của web. |
| CPU vượt mục tiêu nhưng số Pod Ready không tăng | So sánh desired và ready, kiểm tra maxReplicas và `kubectl -n flashscale get events --sort-by=.lastTimestamp`. Với `Pending`, xem scheduler báo thiếu CPU hay RAM nào. |
| Grafana làm máy chậm | So sánh `free -h`, `kubectl top nodes` và `kubectl top pods -A` trước/sau khi cài. Nếu cụm thiếu tài nguyên, ghi nhận giới hạn và chọn máy có thêm tài nguyên hoặc tách máy tạo tải cho cả đợt đo chính thức. |
| Tải dừng mà HPA vẫn giữ nhiều Pod | Kiểm tra CPU hiện tại, `kubectl describe hpa` và cửa sổ ổn định 300 giây. Tiếp tục ghi nhận cho tới khi giảm hoặc ghi rõ hết thời gian quan sát. |

## 6. Trình diễn trước hội đồng

1. Mở trang Flash Sale, thêm một sản phẩm vào giỏ và tạo đơn mô phỏng.
2. Mở kết quả đếm `/whoami` qua Service khi có ba Pod Ready.
3. Bật TH03, đặt hai cửa sổ cạnh nhau cho HPA và Grafana rồi chạy kịch bản đã hiệu chỉnh trên laptop. Chỉ ra **lúc tải tăng**, **lúc desired tăng** và **lúc Pod mới Ready**.
4. Trình bày phép thử xóa một Pod có UID cụ thể và kết quả theo dõi Pod thay thế. Dùng dữ liệu đã ghi cho đoạn thu hẹp kéo dài vài phút nếu thời gian thuyết trình ngắn.
5. Chốt bằng số liệu thật của bốn cấu hình. Nếu HPA không cải thiện p95, kiểm tra xem đỉnh tải có quá ngắn, node có hết CPU hay máy tạo tải có bỏ lượt. Kết quả âm vẫn trả lời câu hỏi nghiên cứu nếu điều kiện đo được ghi rõ.
