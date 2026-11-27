# FlashScale Cloud — hướng dẫn triển khai trên laptop

**Mốc đầu tiên** là mở được cửa hàng trên trình duyệt, tìm một laptop và đặt thử một đơn. **Mốc tiếp theo** là đưa đúng ứng dụng đó lên K3s rồi xác định Pod nào trả lời mỗi yêu cầu. Sau hai mốc này, mở [THUC-NGHIEM.md](THUC-NGHIEM.md) để làm phần giám sát và so sánh hiệu năng.

Bộ thực hành dành cho Windows, WSL2 Ubuntu và laptop RAM 8 GB. Mọi dịch vụ dành cho người dùng đều truy cập qua `127.0.0.1`. K3s chạy trên một nút qua k3d. Docker Desktop cung cấp Docker cho k3d, còn các Pod bên trong K3s sử dụng containerd. Bạn có thể làm toàn bộ bài thực hành mà không thuê máy chủ. Nếu giảng viên yêu cầu hạ tầng public cloud, hãy bổ sung một lần triển khai lên máy ảo được duyệt và ghi riêng kết quả của môi trường đó.

## 1. Kiểm tra Windows và chuẩn bị Ubuntu

Trong **PowerShell trên Windows**, chạy các lệnh sau. `winver` mở một cửa sổ hiển thị phiên bản Windows.

~~~powershell
winver
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
Get-PSDrive C
wsl --status
wsl -l -v
~~~

Mở Task Manager → Performance → CPU và xem dòng **Virtualization**. Nếu đang ở trạng thái Disabled và WSL2 báo lỗi ảo hóa, kiểm tra tùy chọn ảo hóa trong UEFI theo hướng dẫn của hãng máy. Ghi CPU, RAM, phiên bản Windows và dung lượng còn trống vào sổ thực nghiệm. K3s công bố mức tối thiểu 2 lõi, 2 GB RAM cho nút server trước khi cộng tải ứng dụng. Docker Desktop trên Windows cũng có yêu cầu riêng. [K3s](https://docs.k3s.io/installation/requirements) · [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)

| Kết quả ở `wsl -l -v` | Việc tiếp theo |
|---|---|
| Có Ubuntu, cột VERSION là `2` | Mở Ubuntu từ Start và làm mục 2. Trạng thái Stopped khi chưa mở Ubuntu là bình thường. |
| Có Ubuntu, cột VERSION là `1` | Chạy `wsl --set-version Ubuntu 2` trong PowerShell. Thay `Ubuntu` bằng đúng tên đã liệt kê, ví dụ `Ubuntu-24.04`. |
| Chưa có Ubuntu | Mở PowerShell bằng **Run as administrator**, chạy `wsl --install -d Ubuntu`, khởi động lại khi Windows yêu cầu, mở Ubuntu và tạo tài khoản Linux. Chạy lại `wsl -l -v`. |

Các lệnh cài WSL hiện hành áp dụng cho các phiên bản Windows được Microsoft hỗ trợ. [Cài WSL2](https://learn.microsoft.com/en-us/windows/wsl/install)

## 2. Chạy cửa hàng lần đầu

Từ đây, chạy các khối lệnh **Bash trong Ubuntu**. Nếu đã clone dự án, mở thư mục chứa `Dockerfile` và chuyển đến lệnh tạo môi trường Python bên dưới. Các ví dụ trong tài liệu dùng đường dẫn `~/do-an/flashscale-lab`.

**Lấy mã từ GitHub.** Tại trang repository, chọn **Code → Local → HTTPS** và sao chép URL. Trong Ubuntu đã xác thực với GitHub, chạy các lệnh sau rồi dán URL khi được hỏi.

~~~bash
mkdir -p ~/do-an
cd ~/do-an
read -r -p 'Dán URL HTTPS của repository: ' repo_url
git clone "$repo_url" flashscale-lab
~~~

**Nếu bạn dùng bản ZIP**, giải nén trên Windows. Trong Ubuntu, mở thư mục đích bằng các lệnh sau.

~~~bash
mkdir -p ~/do-an
cd ~/do-an
explorer.exe .
~~~

Trong cửa sổ Explorer vừa mở, chép thư mục chứa `Dockerfile` và `README.md` vào đó, đặt tên là `flashscale-lab`. Cách này đặt mã nguồn vào hệ thống tệp Linux. Quay về cửa sổ Ubuntu.

~~~bash
cd ~/do-an/flashscale-lab
ls Dockerfile README.md
sudo apt update
sudo apt install -y python3 python3-venv python3-pip curl git
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app/app.py run --port 8000
~~~

Giữ cửa sổ này mở. Trong trình duyệt Windows, vào **[http://localhost:8000](http://localhost:8000)**. Gõ `laptop` để thấy hai sản phẩm. Thêm **Laptop N14 Air** vào giỏ, chuyển sang trang Flash Sale rồi bấm **Đặt hàng mô phỏng**. Với một sản phẩm này, tổng tiền mẫu là **13.990.000 ₫**. Mã đơn chỉ dùng cho lần xác nhận này. Giỏ nằm trong trình duyệt, còn máy chủ đọc danh mục JSON và tự tính tiền. Trong một cửa sổ Ubuntu thứ hai, kiểm tra thêm hai địa chỉ.

~~~bash
curl -fsS http://127.0.0.1:8000/healthz
curl -fsS 'http://127.0.0.1:8000/api/products?q=laptop'
~~~

**Qua mốc** khi trang web, giỏ hàng và hai lệnh trên đều hoạt động. Lưu một ảnh của cửa hàng và ghi ngày chạy. Nhấn Ctrl+C trong cửa sổ thứ nhất khi muốn dừng Flask. Từ lần sau, bạn chỉ cần vào thư mục dự án và kích hoạt lại `.venv` để chạy ứng dụng.

## 3. Đóng gói và kiểm tra Docker

Cài Docker Desktop **trên Windows**. Trong Settings → General, chọn **Use the WSL 2 based engine** nếu mục này xuất hiện. Trong Settings → Resources → WSL Integration, bật đúng Ubuntu và chọn Apply. Dùng Linux containers. Để phần Kubernetes tích hợp của Docker Desktop ở trạng thái tắt vì k3d sẽ tạo cụm cho bài này. [Docker Desktop và WSL2](https://docs.docker.com/desktop/features/wsl/)

Trong Ubuntu, từ thư mục dự án, chạy các lệnh sau.

~~~bash
docker version
docker run --rm hello-world
docker build -t flashscale-web:lab1 .
docker run --rm -d --name flashscale-check -p 127.0.0.1:8001:8000 flashscale-web:lab1
curl -fsS --retry 8 --retry-connrefused --retry-delay 1 http://127.0.0.1:8001/readyz
docker stop flashscale-check
~~~

**Qua mốc** khi `docker version` có cả Client và Server, và `/readyz` trả `{"ready":true}`. Gunicorn trong image chạy một worker với bốn thread. Cấu hình một worker giúp bộ đếm Prometheus thuộc cùng một tiến trình cho mỗi Pod. Dùng cùng image và cùng số worker cho tất cả các lần đo.

## 4. Tạo K3s một nút và đưa website lên cụm

Trong Ubuntu, kiểm tra `k3d version`. Nếu chưa có k3d, cài từ hướng dẫn chính thức. Có thể tải trình cài về, xem nội dung rồi chạy như sau. [Cài k3d](https://k3d.io/stable/#installation)

~~~bash
curl -fsSLo /tmp/flashscale-install-k3d.sh https://raw.githubusercontent.com/k3d-io/k3d/main/install.sh
bash /tmp/flashscale-install-k3d.sh
k3d version
~~~

Tạo cụm một lần. Nếu cụm này đã tồn tại, dùng `k3d cluster list` để xem và `k3d cluster start flashscale` nếu nó đang dừng. Cổng 8080 trên máy được chuyển đến Traefik. [Ánh xạ cổng k3d](https://k3d.io/stable/usage/exposing_services/)

~~~bash
k3d cluster create flashscale --servers 1 --agents 0 --wait \
  --api-port 127.0.0.1:6550 -p "127.0.0.1:8080:80@loadbalancer"
~~~

Dùng `kubectl` trong **Ubuntu**. Nếu đã cài, chạy `kubectl config use-context k3d-flashscale` và `kubectl version`. Giữ phiên bản client cách server tối đa một phiên bản phụ. Nếu thiếu client hoặc phiên bản lệch quá xa, các lệnh sau tải đúng phiên bản của cụm và kiểm tra checksum. [Cài kubectl trên Linux](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/)

~~~bash
(
  set -e
  kube_ver=$(docker exec k3d-flashscale-server-0 k3s --version | awk 'NR==1 {split($3, v, "[+]"); print v[1]}')
  arch=$(dpkg --print-architecture)
  dest=$(mktemp -d)
  cd "$dest"
  url="https://dl.k8s.io/release/$kube_ver/bin/linux/$arch/kubectl"
  curl -fsSLo kubectl "$url"
  curl -fsSLo kubectl.sha256 "$url.sha256"
  echo "$(cat kubectl.sha256)  kubectl" | sha256sum --check
  sudo install -m 0755 kubectl /usr/local/bin/kubectl
)
kubectl config use-context k3d-flashscale
kubectl get nodes
~~~

**Qua mốc hạ tầng** khi thấy một node `Ready`. Nạp image địa phương vào K3s rồi triển khai ứng dụng.

~~~bash
cd ~/do-an/flashscale-lab
k3d image import flashscale-web:lab1 -c flashscale
kubectl apply -f kubernetes/namespace.yaml
kubectl apply -f kubernetes/web.yaml
kubectl -n flashscale rollout status deployment/web --timeout=180s
kubectl -n kube-system get pods
kubectl -n flashscale get deploy,svc,ingress,pods
curl -fsS http://127.0.0.1:8080/whoami
~~~

Traefik cần hoàn tất khởi động trước khi yêu cầu cuối trả tên Pod có dạng `web-…`. Mở **[http://localhost:8080](http://localhost:8080)** và thử lại luồng mua hàng. Cổng 8000 ở mục 2 phục vụ Flask chạy riêng. Cổng 8080 ở đây đi qua Ingress và là đích của mọi bài k6. Khi thay mã nguồn, dùng một tag image mới, sửa trường `image` trong `kubernetes/web.yaml`, build, import và apply lại. [Nhập image vào k3d](https://k3d.io/stable/usage/commands/k3d_image_import/)

## 5. Chứng minh cân bằng tải và tự phục hồi

Chọn cấu hình cố định ba Pod. Từ bên trong một Pod, gửi 30 kết nối HTTP độc lập đến DNS của Service. Mỗi phản hồi `/whoami` là tên Pod đã xử lý nó.

~~~bash
bash scripts/profile.sh TH02
kubectl -n flashscale get endpointslices -l kubernetes.io/service-name=web
kubectl -n flashscale exec deploy/web -- python -c '
from collections import Counter
from urllib.request import urlopen
counts = Counter()
for _ in range(30):
    with urlopen("http://web.flashscale.svc.cluster.local/whoami", timeout=3) as response:
        counts[response.read().decode().strip()] += 1
print(dict(counts))
'
~~~

Lưu số đếm thực tế. Từ hai tên Pod khác nhau trở lên là bằng chứng có phân phối. Nếu chỉ thấy một, kiểm tra cả ba Pod đã Ready và EndpointSlice đã có các địa chỉ tương ứng. Kết nối giữ sống có thể làm phân bố lệch. Trong cấu hình này, annotation `service.nativelb` trên Service yêu cầu Traefik chuyển lưu lượng qua ClusterIP. `kubectl port-forward svc/web` lại chọn một Pod nên không phù hợp cho phép thử phân phối. [Traefik](https://doc.traefik.io/traefik/reference/routing-configuration/kubernetes/ingress/) · [kubectl port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/)

Cho thử nghiệm tự phục hồi, giữ TH02 và mở hai cửa sổ Ubuntu. Ở cửa sổ A, xem `kubectl -n flashscale get pods -l app=flashscale -w`. Ở cửa sổ B, ghi nhận tên, UID và thời điểm trước khi xóa một Pod của ứng dụng mẫu.

~~~bash
kubectl config current-context
kubectl -n flashscale get pods -l app=flashscale -o custom-columns='NAME:.metadata.name,UID:.metadata.uid'
pod=$(kubectl --context k3d-flashscale -n flashscale get pods -l app=flashscale -o jsonpath='{.items[0].metadata.name}')
date -u -Ins
kubectl --context k3d-flashscale -n flashscale delete pod "$pod" --wait=false
~~~

Khi cửa sổ A xuất hiện Pod có tên mới và cột READY đạt `1/1`, ghi lại `date -u -Ins` và chạy lại lệnh liệt kê UID. Đo từ lúc xóa tới lúc Pod thay thế Ready. Có thể gửi yêu cầu đến `/healthz` qua cổng 8080 trong lúc đó để ghi riêng khả năng phục vụ. Ba Pod cùng dùng một laptop, nên thử nghiệm này đánh giá việc mất **một Pod**. Sự cố mất toàn bộ node cần một thiết kế nhiều node để kiểm chứng.

## 6. Chuyển sang phần thực nghiệm

Mở [THUC-NGHIEM.md](THUC-NGHIEM.md) để cài k6, kiểm tra HPA, nhập dashboard Grafana và chạy ma trận bốn cấu hình. Tạm dừng môi trường khi kết thúc buổi học bằng `k3d cluster stop flashscale`. Tiếp tục bằng `k3d cluster start flashscale` và kiểm tra `kubectl get nodes`. Ghi lại bằng chứng từng buổi vào thư mục báo cáo của bạn.

| Thời gian gợi ý | Bằng chứng nên có cuối giai đoạn |
|---|---|
| Ngày 1–6 | Kết quả kiểm tra máy, cửa hàng chạy, mô tả một hành trình mua sắm và bộ dữ liệu mẫu |
| Ngày 7–14 | Image chạy được, Ingress trả tên Pod, phân phối đến nhiều Pod, Pod thay thế và HPA tăng/giảm |
| Ngày 15–21 | Dashboard sáu biểu đồ có dữ liệu, lượt đo thử và kết quả bốn cấu hình trên ba kịch bản |
| Ngày 22–30 | Đồ thị, bảng so sánh, hạn chế, báo cáo, slide và bản quay demo dự phòng |

Chỉ dành thời gian cho Cloud Control Panel sau khi hoàn thành số liệu so sánh. Với giảng viên yêu cầu triển khai trên public cloud, chốt môi trường và ngân sách sớm để các kết luận ghi rõ nơi đã đo.
