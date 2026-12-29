# S Core Lite

[English](README.md)

**Tác giả PNS · Phát triển bởi PNS Works · © 2026 PNS**

Một ứng dụng mã nguồn dùng chung lõi cho tiếng Việt và tiếng Anh. Lite lưu
công việc, tài liệu và Bộ nhớ AI cục bộ; bạn trò chuyện bằng ứng dụng AI riêng.
Mã PNS thuộc giấy phép [MIT](LICENSE); giữ thông báo bản quyền bên thứ ba.

![Bảng Kanban S Core Lite](docs/images/kanban-vi.png)

## Mở lần đầu với AI

1. Trên GitHub, chọn **Code → Download ZIP**, giải nén rồi mở thư mục chứa
   `README.md`, `AGENTS.md`, `app` và `tests` trong ứng dụng AI có thể chạy lệnh
   trên máy của bạn. Nếu đã có thư mục này, mở luôn.
2. Sao chép và gửi câu sau cho AI.

> Đọc AGENTS.md và README.vi.md trong thư mục này, kiểm tra máy, dùng lại công cụ đã có, hỏi tôi trước khi cài phần còn thiếu, rồi chạy thử S Core Lite bằng tiếng Việt với dữ liệu mới ngoài mã nguồn, gửi tôi đường dẫn để mở và hướng dẫn tôi tạo công việc đầu tiên.

3. Mở đường dẫn AI trả về trên cùng máy. Chọn **Công việc → Thêm CV mới**,
   nhập tiêu đề và mục tiêu, rồi lưu. Muốn giao việc cho AI, chọn
   **Công việc → Sao chép lời nhắc cho AI** và gửi vào cuộc trò chuyện.

**Đã dùng Lite trước đây?** Thay phần “với dữ liệu mới” bằng “mở lại đúng
thư mục dữ liệu lần trước”. Nếu chưa biết thư mục nào, kiểm tra lệnh mở cũ
hoặc Cài đặt của phiên đang chạy trước khi tiếp tục.

ZIP đủ để chạy Lite. Nếu muốn sửa nguồn bằng Git, dùng **Code → HTTPS**
để sao chép địa chỉ kho rồi chạy `git clone` với địa chỉ đó. Bản ZIP không có
lịch sử Git. Không cần tài khoản Lite, khóa API của Lite hay `pip install`.

## Tự chạy nếu AI không có quyền dùng cửa sổ lệnh

Mở Terminal hoặc PowerShell tại thư mục chứa README. Chạy từng dòng và
**dừng nếu có lỗi**. Hai dòng đầu kiểm tra Git, Python 3.12 và SQLite.
Dòng thứ ba kiểm tra Lite bằng dữ liệu tạm. Dòng cuối mở ứng dụng.
Lần đầu hãy chọn thư mục dữ liệu mới ngoài mã nguồn. Nếu đường dẫn ví dụ
đã có dữ liệu, chỉ dùng lại khi bạn muốn mở đúng kho đó.

### macOS · Terminal

```sh
git --version
python3 -B -c "import sys, sqlite3; print(sys.version, sqlite3.sqlite_version); sys.exit(0 if sys.version_info[:2] == (3, 12) else 'Python 3.12 required')"
python3 -B tests/smoke.py
python3 -B app/lite_entry.py --language vi --no-browser --port 0 --data-dir "$HOME/PNSWorks-Trial"
```

### Windows · PowerShell

```powershell
git --version
py -3.12 -B -c "import sys, sqlite3; print(sys.version, sqlite3.sqlite_version); sys.exit(0 if sys.version_info[:2] == (3, 12) else 'Python 3.12 required')"
py -3.12 -B tests/smoke.py
py -3.12 -B app/lite_entry.py --language vi --no-browser --port 0 --data-dir "$env:LOCALAPPDATA\PNSWorks\Trial"
```

### Mở lại và xử lý lỗi

- **Mở và dừng** — Mở địa chỉ `http://127.0.0.1` kèm số cổng vừa in.
  Giữ cửa sổ lệnh mở. Dừng bằng nút Thoát hoặc Ctrl+C. Lần sau chạy lại
  dòng cuối với cùng `--data-dir` từ thư mục nguồn. Cổng có thể đổi.
- **Không tìm thấy Python hoặc sai phiên bản** — Thử `python3.12` trên Mac
  hoặc dùng đường dẫn đầy đủ tới Python 3.12 đã cài trên máy. Dùng cùng chương trình cho
  mọi lệnh. Nếu máy chưa có, cài [Python 3.12](https://www.python.org/downloads/)
  cho hệ điều hành của bạn rồi mở lại cửa sổ lệnh.
- **Lỗi sqlite3** — Kiểm tra lại đúng Python. Nếu vẫn lỗi, sửa hoặc cài lại
  bản Python có mô-đun sqlite3. Lite không cần máy chủ SQLite riêng.
- **Không tìm thấy Git** — Kiểm tra PATH. Nếu thiếu, cài [Git](https://git-scm.com/downloads),
  mở cửa sổ lệnh mới và kiểm tra lại.
- **Không có quyền ghi** — Với kho mới, chọn thư mục bạn có quyền ghi.
  Với kho cũ, kiểm tra quyền truy cập trước khi mở lại. Không xóa kho hay chạy
  bằng quyền quản trị để bỏ qua lỗi.
- **Cổng bận hoặc mất kết nối** — Giữ `--port 0` để chọn cổng trống.
  Nếu không thấy đường dẫn mới, kiểm tra cửa sổ Lite đang chạy cùng kho.
  Dùng địa chỉ mới nhất trên cùng máy. Không mở cổng ra mạng.
- **Bài thử lỗi** — Dừng trước khi dùng dữ liệu thật. Khi nhờ hỗ trợ,
  gửi phiên bản công cụ và dòng lỗi đầu tiên sau khi ẩn thông tin riêng.

## Tiếng Việt và tiếng Anh

`--language vi` hoặc `--language en` chọn ngôn ngữ khởi động và ngôn ngữ của
Quy tắc 0 mặc định trong kho mới. Quy tắc đã có luôn được giữ nguyên.

Nút Tiếng Việt / English trên thanh trên cùng đổi ngôn ngữ hiển thị trong
trình duyệt. Lưu hoặc đóng biểu mẫu trước khi đổi. Công việc, tài liệu, ghi nhớ,
mã định danh, tên tệp và quy tắc đã được chủ máy duyệt không bị dịch tự động.
Mỗi kho chỉ có một Quy tắc 0 có hiệu lực; sửa quy tắc cần chủ máy duyệt.

Hướng dẫn ngoại tuyến gồm bốn nhóm: Bắt đầu; Làm việc với AI; Tài liệu và Bộ nhớ
AI; Dữ liệu và sao lưu. API `/api/lite/manual?lang=vi` hoặc `?lang=en` trả danh
sách mục. Phiếu AI tại `/api/ai-start?part=phieu&lang=vi` hoặc `?lang=en`.

AI có thể chọn tiếng Việt hoặc tiếng Anh khi gọi `/api/ai-start`, `/api/ai-find`,
`/api/ai-read` và khi đọc bảng việc dạng chữ như `/api/tasks?format=text&lang=vi`.
Lite ưu tiên tham số `lang`, sau đó đến tiêu đề HTTP `X-Lite-Language`.
Nếu thiếu cả hai, Lite dùng ngôn ngữ lúc mở. Khi ghi dữ liệu, giữ nguyên mã
trạng thái và tên trường.

## Giao việc và giữ dữ liệu

Mở Công việc → Sao chép lời nhắc cho AI, dán vào AI có công cụ trên cùng máy.
AI phải đọc Quy tắc 0 trước khi làm. Chủ máy xem kết quả rồi tự nghiệm thu.
Ghi nhớ mới là đề xuất chờ duyệt. Không gửi cookie hoặc mật khẩu chủ máy cho AI.

Giữ dữ liệu ngoài mã nguồn. Kiểm nơi lưu trong Cài đặt. Mac mặc định dùng
`~/Library/Application Support/PNSWorks/SCoreLite`; Windows dùng
`%LOCALAPPDATA%\PNSWorks\SCoreLite`. Thử nguồn mới trên bản sao dữ liệu trước,
giữ nguồn cũ và bản sao tương ứng để quay lại. Dừng Lite trước khi sao chép
nguyên kho thủ công. Sao lưu riêng dự án và tài liệu nối từ bên ngoài.

Để xem lịch sử Git và tạo Worktree bằng phần đã có, xem các lệnh tương ứng
trong [README tiếng Anh](README.md#git-history-and-worktrees). Không tự gộp hay
đẩy mã. Worktree không cách ly quyền hệ điều hành.

## Phần chưa kiểm

Windows mới có bằng chứng dùng Python x64 giả lập trên Windows 11 ARM; chưa
kiểm Intel/AMD thật. Linux chưa kiểm. Đổi giao diện không tạo khả năng tự hiểu
từ đồng nghĩa giữa hai ngôn ngữ khi tìm kiếm. Xem [SECURITY.md](SECURITY.md).

Kiểm ngôn ngữ bằng `python3 -B tests/languages.py`. Lệnh
`python3 -B tests/language_coverage.py` đã đạt cho các khóa giao diện được tham
chiếu tĩnh và biến chèn. Vẫn cần rà chữ viết trực tiếp trong màn hình và API;
không coi bản này là hoàn tất song ngữ chỉ vì kiểm tra bảng dịch đạt.

### Kiểm tra mã nguồn trên Windows Intel/AMD

Xem [danh mục biểu tượng](notices/Assets.md). Trên máy Windows Intel/AMD thật,
giải nén ZIP vào thư mục mới và chạy `py -3.12 -B tests/windows_native.py`.
Lệnh kiểm tra bộ xử lý, Python, SQLite và Git, sau đó thử biểu tượng, ngôn ngữ
và các chức năng chính bằng dữ liệu tạm. Lệnh không cài thêm phần mềm.
Ghi lại mã SHA-256 của ZIP và thông tin máy thử. Kết quả chạy giả lập cần
ghi riêng.

Mở một kho thử mới. Lưu thẻ mẫu, đổi ngôn ngữ hai lần và đối chiếu mã thẻ,
tiêu đề, trạng thái. Thử đổi ngôn ngữ khi đang soạn để kiểm tra bản nháp còn
nguyên. Đóng biểu mẫu rồi xem Cài đặt, Hướng dẫn, Lịch sử Git và kiểm tra
bản sao lưu.
