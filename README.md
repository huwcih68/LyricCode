# Lyric Code

Trình diễn lời bài hát dạng code bằng Python + pygame-ce. Chạy độc lập, có nền ảnh/GIF/video, màu cú pháp, thụt dòng, số dòng tối thiểu hai chữ số, gợi ý tự hoàn thành và con trỏ. Lời bài hát chỉ được vẽ thành chữ, không được thực thi thành mã.

Giao diện mặc định chỉ có code, số dòng và con trỏ trên nền phủ kín cửa sổ. Không có menu, tab, thanh trạng thái, minimap hay bảng trợ giúp. Hộp gợi ý tắt mặc định; có thể bật lại bằng `editor.autocomplete = true`. Cửa sổ có khung Windows với nút thu nhỏ, phóng to, đóng và có thể kéo/đổi kích thước (`window.borderless = false`). Esc thoát, F11 toàn màn hình. Đặt `borderless = true` để ẩn khung Windows. Lỗi nhạc hiển thị trong terminal.

## Chạy trên Windows

Cần Python 3.11 trở lên. Mở terminal tại thư mục dự án:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Sau khi cài xong, những lần sau có thể nhấp đúp `run.bat`.

Khi mở, chương trình tải nền/font/nhạc và vẽ sẵn khung hình đầu khi cửa sổ còn ẩn, rồi mới hiện cửa sổ phóng to. GIF lớn có thể mất vài giây chuẩn bị; đồng hồ lyric và nhạc chỉ bắt đầu sau bước này.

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

Để `music = ""` nếu chưa có nhạc. Ảnh hỗ trợ PNG, JPG, GIF, WebP mà Pillow đọc được. GIF chạy lặp, tạm dừng cùng lời. Mặc định nền được fit trọn trong cửa sổ, giữ tỷ lệ và căn giữa, thêm viền tối khi khác tỷ lệ; `background_dim` điều chỉnh độ tối. Dùng GIF vừa phải để tải nhanh; chương trình giảm độ phân giải GIF dài để giới hạn bộ nhớ các khung hình giải mã.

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

Chương trình lấy 1–3 từ đầu làm tên hàm/biến và chỉ đặt phần lời còn lại trong chuỗi, ví dụ:

```javascript
motNgay("thật đẹp");
const nuCuoi02 = "dưới ánh nắng";
```

Có 8 mẫu code gọn trên một dòng: arrow function `=>`, object `{}`, mảng `[]`, callback và chuỗi `.then()`, cùng toán tử `&&`, `&`, `<<` có màu riêng. Mỗi câu lyric chỉ sinh đúng một dòng, không tự chèn xuống dòng. Ví dụ:

```javascript
motNgay(() => { return "thật đẹp"; });
```

Tên hàm/biến lấy từ lời. Các từ đã dùng trong tên không được in lặp lại trong chuỗi; tên chuyển sang camelCase không dấu, phần lời còn lại giữ dấu và dấu câu. Nếu câu bắt đầu bằng số/ký hiệu thì dùng tên dự phòng `lyric` và giữ nguyên câu trong chuỗi. Giữ nguyên `at`, `duration` và mức thụt dòng của từng câu. Các câu quá sát nhau sẽ gõ nhanh hơn để kịp câu tiếp theo. File nguồn không bị sửa. Chế độ này tạo code trang trí bằng mẫu, không dùng AI phân tích ý nghĩa.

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

Mặc định cửa sổ mở ở trạng thái phóng to (`window.maximized = true`), vẫn có nút thu nhỏ, khôi phục và đóng của Windows. `fullscreen = false` giữ thanh tiêu đề; F11 chuyển sang chế độ toàn màn hình sẽ ẩn thanh này, nhấn F11 lần nữa để trở lại.

| Phím | Chức năng |
| --- | --- |
| Space | Tạm dừng / tiếp tục cả nhạc, chữ và GIF/video |
| R | Phát lại từ đầu |
| ← / → | Lùi / tiến 5 giây |
| F11 | Toàn màn hình |
| Ctrl + / Ctrl - | Tăng / giảm cỡ chữ |
| F5 | Nạp lại cấu hình, ảnh và lời; phát lại |
| Esc | Thoát |

Khả năng tua nhạc phụ thuộc định dạng và codec SDL_mixer. Nếu codec không hỗ trợ tua, có thông báo và nhạc dừng; nhấn R để phát lại đồng bộ từ đầu. MP3 hoặc OGG phù hợp hơn WAV cho thao tác tua. Mốc lời dùng đồng hồ đơn điệu; nếu làm video cần canh thật sát âm thanh, kiểm tra và điều chỉnh timestamp theo file nhạc bạn dùng.

## Tùy chỉnh giao diện

Sửa `[editor]` trong config.toml:

- `font`: đường dẫn `.ttf` có tiếng Việt, hoặc để trống để tìm Cascadia Code / Consolas / font mono hệ thống.
- `font_size`, `line_spacing`, `indent_spaces`: cỡ chữ, giãn dòng, độ thụt.
- `vertical_offset`: khối code được căn giữa theo chiều dọc rồi đẩy lên theo tỷ lệ chiều cao cửa sổ; mặc định `0.05` (5%). Đặt `0` để giữa hẳn. Vị trí dựa trên tổng số dòng để chữ không nhảy khi gõ thêm câu; bài dài tự cuộn trong vùng này.
- `background_dim`: từ 0 đến 1.
- `background_fit`: `"contain"` (mặc định) hiện trọn nền, giữ tỷ lệ; `"cover"` phủ kín cửa sổ, có thể cắt mép; `"stretch"` kéo giãn kín cửa sổ, có thể méo hình. Áp dụng cho ảnh, GIF và video, tự cập nhật khi đổi kích thước cửa sổ. Nhấn F5 sau khi sửa cấu hình.
- `active_typing_ms`: khoảng giữ con trỏ sáng sau ký tự cuối, mặc định 420 ms. Biến `is_actively_typing` nằm trong `Editor.draw()` ở main.py.
- `cursor_blink_ms`: chu kỳ một pha sáng/tắt khi nghỉ.
- `autocomplete`, `autocomplete_hold_ms`: bật gợi ý, thời gian giữ hộp sau khi hoàn tất từ.

Câu dài tự cuộn ngang để giữ con trỏ trong vùng nhìn; nhiều dòng tự cuộn dọc. Đây là cửa sổ trình diễn, chưa phải editor cho phép sửa chữ trực tiếp.

`main.py` xử lý cửa sổ, nền, nhạc và giao diện. `video_background.py` đọc khung hình video và lặp theo timeline. `lyric_engine.py` xử lý đọc lời, thời gian gõ và tách màu cú pháp.

Xuất một ảnh xem trước để kiểm tra layout (không mở cửa sổ):

```powershell
.\.venv\Scripts\python.exe main.py --screenshot preview.png --at 8
```
