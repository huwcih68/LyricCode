# Lyric Code

Trình diễn lời bài hát dạng code bằng Python + pygame-ce. Chạy độc lập, có nền ảnh/GIF/video, màu cú pháp, thụt dòng, số dòng tối thiểu hai chữ số, gợi ý tự hoàn thành và con trỏ. Lời bài hát chỉ được vẽ thành chữ, không được thực thi thành mã.

## Chạy trên Windows

Cần Python 3.11 trở lên. Mở terminal tại thư mục dự án:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Sau khi cài xong, những lần sau có thể nhấp đúp `run.bat`.

Chưa thêm ảnh hoặc nhạc vẫn chạy được với nền mặc định và lời minh họa.

## Thay ảnh / GIF / video ở đâu?

1. Chép file vào thư mục `assets`, ví dụ `assets/anime.gif` hoặc `assets/my_photo.jpg`.
2. Mở **config.toml**, sửa ngay đầu file:

```toml
[files]
background = "assets/anime.gif" # SỬA TÊN FILE ẢNH Ở DÒNG NÀY
lyrics = "assets/lyrics.txt"
music = "assets/song.mp3"
```

Để `music = ""` nếu chưa có nhạc. Ảnh hỗ trợ PNG, JPG, GIF, WebP mà Pillow đọc được. GIF chạy lặp, tạm dừng cùng lời. Nền được phóng vừa kín cửa sổ và có thể cắt bớt mép; `background_dim` điều chỉnh độ tối. Dùng GIF vừa phải để tải nhanh; chương trình giảm độ phân giải GIF dài để giới hạn bộ nhớ các khung hình giải mã.

Để dùng video, chép file vào `assets` rồi đổi **cùng dòng background**:

```toml
background = "assets/background.mp4"
```

Hỗ trợ đuôi MP4, WebM, MKV, MOV, AVI, M4V khi codec của OpenCV giải mã được. Video tự lặp liên tục nếu ngắn hơn bài hát. Space tạm dừng/tiếp tục, R phát lại và phím mũi tên tua cả nền theo thời gian lyric. Chương trình chỉ giữ khung hình hiện tại, không tải toàn bộ video vào bộ nhớ. Video có FPS thay đổi được phát dựa trên FPS trung bình do OpenCV cung cấp.

**Video nền không phát âm thanh**; nhạc bài hát vẫn lấy từ `files.music`. Trong `[playback]`, `background_speed = 1.0` là tốc độ bình thường; `0.5` chậm một nửa, `2.0` nhanh gấp đôi, áp dụng cho cả GIF và video. Cấu hình cũ `gif_speed` vẫn dùng được nếu chưa có `background_speed`. Nhấn F5 để nạp file mới. Khi cập nhật từ bản cũ, chạy lại lệnh cài `requirements.txt` ở trên để thêm thư viện đọc video.

Đường dẫn tính từ thư mục chứa config.toml, không phụ thuộc nơi bạn mở terminal. Nên dùng dấu `/`. Đường dẫn tuyệt đối Windows có thể viết bằng dấu nháy đơn TOML: `background = 'D:\Pictures\anime.gif'`.

## Nhập lời và chỉnh nhịp

Mặc định đã bật **tự chuyển lời thành code**. Chỉ cần dán lời bình thường vào `assets/lyrics.txt`, mỗi dòng một câu, lưu UTF-8 rồi nhấn F5:

```text
Một ngày thật đẹp
Nụ cười dưới ánh nắng
```

Chương trình giữ nguyên câu chữ bên trong chuỗi và chọn ngẫu nhiên mẫu như:

```javascript
heart.remember("Một ngày thật đẹp");
const nuCuoiDuoi02 = "Nụ cười dưới ánh nắng";
```

Có 7 mẫu câu lệnh, tên hàm/biến lấy từ lời hoặc danh sách tên có sẵn, thụt dòng thay đổi tự động. Mỗi dòng đầu vào vẫn là một dòng trình diễn, giữ nguyên timestamp và thời lượng gõ. File nguồn không bị sửa. Chế độ này tạo code trang trí bằng mẫu, không dùng AI phân tích ý nghĩa.

Trong config.toml:

```toml
[auto_code]
enabled = true
seed = "random"
```

`seed = "random"` tạo kiểu mới mỗi lần mở hoặc F5. Nhấn R phát lại đúng kiểu hiện tại. Đặt `seed = 42` (hoặc số khác) để giữ cố định kết quả giữa các lần mở.

Muốn tự viết code theo ý mình, đặt `enabled = false`, đổi `files.lyrics = "assets/lyrics.json"` và dùng mẫu có sẵn:

```json
[
  {"at": 0, "duration": 1.5, "text": "function ourStory() {"},
  {"at": 2, "duration": 2, "indent": 1, "text": "heart.remember(\"nụ cười dưới ánh nắng\");"},
  {"at": 5, "duration": 0.3, "text": "}"}
]
```

- `at`: giây bắt đầu gõ câu, tính từ khi nhạc bắt đầu.
- `duration`: số giây để gõ xong câu. Khi hai câu quá gần nhau, câu trước tự gõ nhanh hơn để hoàn tất trước câu sau.
- `indent`: số cấp thụt dòng (mặc định 0); mỗi cấp dùng `indent_spaces` trong config.
- `text`: nội dung hiển thị. Trong JSON, dấu `"` bên trong chuỗi phải viết `\"`. Lưu file UTF-8.

Chương trình gõ tự động theo thời gian, với các khoảng dừng nhỏ ở dấu câu. Tên hàm/biến trong lời được dùng để tạo gợi ý, không gọi AI hay language server. Khi bật `auto_code`, `text` trong JSON cũng chỉ cần là lời bình thường; khi tắt thì hiển thị nguyên văn code bạn viết.

Cũng có thể đổi cấu hình sang `lyrics = "assets/song.lrc"`:

```text
[00:00.00]Dòng đầu tiên
[00:03.50]Dòng thứ hai
```

Hoặc `lyrics = "assets/song.txt"`, mỗi dòng một câu. Khoảng thời gian giữa các câu dùng `default_line_seconds`, thời gian gõ dùng `default_type_seconds`. LRC dùng thời lượng gõ mặc định; JSON cho phép chỉnh từng câu kỹ hơn. LRC hỗ trợ nhiều timestamp trên một dòng và `[offset:...]` tính bằng mili giây. Cả ba định dạng đều hỗ trợ `auto_code`. Khi tắt chế độ này, TXT giữ thụt dòng theo nhóm 4 dấu cách hoặc tab và LRC hiện nguyên văn lời.

`start_delay` cho khoảng chờ trước khi bắt đầu cả nhạc và lời. Canh `at` theo bản nhạc thực tế của bạn. Chương trình không tự nhận diện giọng hát hay đồng bộ lời từ âm thanh.

## Điều khiển

| Phím | Chức năng |
| --- | --- |
| Space | Tạm dừng / tiếp tục cả nhạc, chữ và GIF/video |
| R | Phát lại từ đầu |
| ← / → | Lùi / tiến 5 giây |
| F11 | Toàn màn hình |
| Ctrl + / Ctrl - | Tăng / giảm cỡ chữ |
| F5 | Nạp lại cấu hình, ảnh và lời; phát lại |
| F1 | Hiện / ẩn trợ giúp |
| Esc | Đóng trợ giúp hoặc thoát |

Khả năng tua nhạc phụ thuộc định dạng và codec SDL_mixer. Nếu codec không hỗ trợ tua, có thông báo và nhạc dừng; nhấn R để phát lại đồng bộ từ đầu. MP3 hoặc OGG phù hợp hơn WAV cho thao tác tua. Mốc lời dùng đồng hồ đơn điệu; nếu làm video cần canh thật sát âm thanh, kiểm tra và điều chỉnh timestamp theo file nhạc bạn dùng.

## Tùy chỉnh giao diện

Sửa `[editor]` trong config.toml:

- `tab_name`: tên tab mô phỏng.
- `font`: đường dẫn `.ttf` có tiếng Việt, hoặc để trống để tìm Cascadia Code / Consolas / font mono hệ thống.
- `font_size`, `line_spacing`, `indent_spaces`: cỡ chữ, giãn dòng, độ thụt.
- `background_dim`: từ 0 đến 1.
- `active_typing_ms`: khoảng giữ con trỏ sáng sau ký tự cuối, mặc định 420 ms. Biến `is_actively_typing` nằm trong `Editor.draw()` ở main.py.
- `cursor_blink_ms`: chu kỳ một pha sáng/tắt khi nghỉ.
- `autocomplete`, `autocomplete_hold_ms`: bật gợi ý, thời gian giữ hộp sau khi hoàn tất từ.
- `show_minimap`: sơ đồ code nhỏ bên phải (ẩn khi cửa sổ hẹp).

Câu dài tự cuộn ngang để giữ con trỏ trong vùng nhìn; nhiều dòng tự cuộn dọc. Đây là cửa sổ trình diễn, chưa phải editor cho phép sửa chữ trực tiếp.

`main.py` xử lý cửa sổ, nền, nhạc và giao diện. `video_background.py` đọc khung hình video và lặp theo timeline. `lyric_engine.py` xử lý đọc lời, thời gian gõ và tách màu cú pháp.

Xuất một ảnh xem trước để kiểm tra layout (không mở cửa sổ):

```powershell
.\.venv\Scripts\python.exe main.py --screenshot preview.png --at 8
```
