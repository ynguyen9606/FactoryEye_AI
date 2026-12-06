# FactoryEye AI · Kiểm soát chất lượng trái cây

FactoryEye AI nhận video băng chuyền hoặc hình từ camera, dùng YOLO để nhận diện trái cây, MobileNetV3-Small để phân loại tươi/hỏng và ByteTrack để đếm sản phẩm qua vạch trong video. Ứng dụng lưu lịch sử vào SQLite và hiển thị báo cáo trên web và ứng dụng Android.

## Cần giữ những gì khi chuyển dự án

Chép nguyên thư mục `FactoryEye_AI` sang vị trí mới. Mở PowerShell ngay trong thư mục đó, cùng cấp với `main.py`. Các lệnh bên dưới dùng đường dẫn tương đối từ thư mục này, trừ phần chạy Flutter.

| Tệp hoặc thư mục | Vai trò |
| --- | --- |
| `main.py` | Backend Flask, API Android và toàn bộ mã xử lý AI. |
| `requirements.txt` | Các thư viện Python cho backend, AI, xử lý ảnh và video. |
| `models/nhan_dien.pt` | Mô hình YOLO nhận diện trái cây. |
| `models/tuoi_hong.pt` | Mô hình MobileNetV3-Small phân loại tươi/hỏng. |
| `models/yolo11n_coco.pt` | Mô hình phụ để lọc vật thể ngoài nhóm trái cây. |
| `templates/` và `static/` | Giao diện HTML, CSS, JavaScript và tệp kết quả. |
| `04_Mobile_App/` | Mã Flutter, cấu hình Android, `pubspec.yaml` và `pubspec.lock`. |
| `chay_factoryeye_usb.ps1` và `tools/platform-tools/` | Trình chạy web và ADB cho demo qua USB. |

Để giữ tài khoản, lịch sử và video của bản đang dùng, sao lưu `fruitqc.db`, `.secret_key`, `static/uploads/` và `static/results/` cùng nhau sau khi dừng server. Nếu chỉ chia sẻ mã nguồn, giữ các tệp dữ liệu thật và khóa phiên trong bản sao riêng. Khi chuyển vị trí, tạo lại `.venv` theo bước cài đặt bên dưới. [Tài liệu Python về môi trường ảo](https://docs.python.org/3.13/library/venv.html)

## 1. Cài trên Windows

- Dùng Windows 64-bit và Python 3.13 x64. Lệnh `python --version` cần hiện `Python 3.13.x`.
- Dành vài GB dung lượng trống cho môi trường Python và tệp tải tạm. Lần cài đầu cần Internet. Giao diện web cũng tải Bootstrap, biểu đồ và thư viện tạo QR từ CDN.
- [requirements.txt](requirements.txt) khai báo Flask, Werkzeug, psutil, PyTorch, TorchVision, Ultralytics, OpenCV, NumPy, lap, Pillow và imageio-ffmpeg. `pip` tự cài các phụ thuộc của những gói này. SQLite đi kèm Python và các mô hình đi kèm thư mục `models/`.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

## 2. Chạy và trình diễn trên máy tính

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\main.py
```

1. Đợi terminal báo `Đã nạp model (YOLO + MobileNetV3)` và mở [http://127.0.0.1:5000](http://127.0.0.1:5000). Ứng dụng tự chọn GPU khi PyTorch nhận được CUDA, hoặc dùng CPU.
2. Đăng nhập bằng tài khoản đã lưu trong `fruitqc.db`. Với cơ sở dữ liệu mới, mã doanh nghiệp mặc định là `default`, tên đăng nhập là `admin`, mật khẩu demo là `admin1234` nếu chưa đặt biến `FACTORYEYE_INIT_PW`. Đổi mật khẩu theo yêu cầu ở lần đăng nhập đầu.
3. Ở **Kiểm tra video**, chọn clip MP4, MOV, AVI hoặc MKV. Chỉnh hướng và vị trí vạch đếm rồi bấm **Phân tích video**. Mỗi yêu cầu tải lên có giới hạn 300 MiB. Dùng clip ngắn khi demo trên CPU.
4. Ở **Camera**, cấp quyền camera cho trình duyệt rồi thử đưa trái cây vào khung hình. Ở **Lịch sử** hoặc **Báo cáo**, xem kết quả đã lưu và xuất báo cáo CSV, Excel hoặc JSON bằng tài khoản có quyền.
5. Nhấn `Ctrl+C` tại terminal để dừng server.

Ứng dụng hỗ trợ xác thực hai bước, phân quyền theo doanh nghiệp và vai trò, bảo vệ CSRF, giới hạn lần đăng nhập sai và nhật ký hoạt động.

## 3. Demo trên Android qua USB

1. Kết nối một điện thoại Android bằng cáp truyền dữ liệu, bật **USB debugging** và đồng ý cho máy tính kết nối khi điện thoại hỏi.
2. Từ thư mục `FactoryEye_AI`, chạy các lệnh sau. Danh sách thiết bị cần hiện trạng thái `device`. Nếu server web ở mục 2 đang chạy, dừng server đó trước khi chạy script USB.

   ```powershell
   .\tools\platform-tools\adb.exe devices
   powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\chay_factoryeye_usb.ps1
   ```

3. Giữ terminal này mở. `adb reverse` chuyển cổng 5000 trên điện thoại về server trên máy tính. Có thể mở `http://127.0.0.1:5000` bằng trình duyệt trên điện thoại ngay ở bước này.
4. Để chạy ứng dụng Flutter, cài Flutter SDK từ 3.47.0 với Dart từ 3.13 đến dưới 4.0, Android Studio và Android SDK. Nếu Flutter đang nằm trong một bản dự án sắp dọn, cài SDK ở vị trí riêng trước. Thêm Flutter vào `PATH`, dùng `flutter doctor -v` để kiểm tra và chạy `flutter doctor --android-licenses` nếu còn giấy phép chưa chấp nhận. [Thiết lập Flutter cho Android](https://docs.flutter.dev/platform-integration/android/setup)
5. Mở PowerShell thứ hai tại `FactoryEye_AI`, chạy các lệnh dưới đây và thay `ID_THIET_BI` bằng ID từ `flutter devices`.

   ```powershell
   Set-Location .\04_Mobile_App
   flutter pub get
   flutter devices
   flutter run -d ID_THIET_BI --debug --dart-define=FACTORYEYE_ORIGIN=http://127.0.0.1:5000
   ```

`flutter pub get` đọc [pubspec.yaml](04_Mobile_App/pubspec.yaml) và [pubspec.lock](04_Mobile_App/pubspec.lock) để cài các gói Flutter, gồm `flutter_secure_storage` và `material_ui`.

Nếu máy vẫn giới hạn chạy tệp `.ps1`, có thể chạy `.\tools\platform-tools\adb.exe reverse tcp:5000 tcp:5000` rồi khởi động web bằng lệnh Python ở mục 2. Tham số `RemoteSigned` trong lệnh trên chỉ áp dụng cho phiên PowerShell được mở để chạy script. [Tài liệu về chính sách chạy PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies)

Nếu cần tạo APK demo, chạy lệnh sau trong `04_Mobile_App`. Kết quả nằm ở `build/app/outputs/flutter-apk/app-debug.apk`.

```powershell
flutter build apk --debug --dart-define=FACTORYEYE_ORIGIN=http://127.0.0.1:5000
```

## Kiểm tra khi gặp lỗi

| Hiện tượng | Cách kiểm tra |
| --- | --- |
| `ModuleNotFoundError` hoặc `pip check` báo lỗi | Chạy lại lệnh cài `requirements.txt` bằng `.venv\Scripts\python.exe` ngay trong `FactoryEye_AI`. |
| Web mở được nhưng AI báo lỗi | Kiểm tra đủ ba tệp `.pt` đúng tên trong `models/`, rồi thêm `-KiemTra` vào cuối lệnh chạy script USB. Dòng `FACTORYEYE_PORTABLE_READY` xác nhận mô hình đã nạp. |
| Cổng 5000 đang được dùng | Dừng phiên server cũ hoặc thêm `-Cong 5001` vào cuối lệnh chạy script USB. Khi đổi cổng, dùng `http://127.0.0.1:5001` trên trình duyệt và trong `FACTORYEYE_ORIGIN` của ứng dụng Android. |
| Điện thoại hiện `unauthorized` hoặc ứng dụng báo không kết nối | Xác nhận hộp thoại USB debugging, kiểm tra lại bằng `adb devices`, rồi chạy lại script USB. Dùng cùng cổng ở script và ứng dụng. |
| Flutter báo sai đường dẫn SDK sau khi chuyển thư mục | Chạy `flutter doctor -v` và chạy ứng dụng bằng `flutter run` để Flutter cập nhật cấu hình SDK theo máy hiện tại. |
| Gradle báo lỗi vì đường dẫn có dấu tiếng Việt | Chép `FactoryEye_AI` tới đường dẫn ngắn dùng chữ và số như `D:\FactoryEye_AI`, rồi chạy lại các bước từ đó. |
