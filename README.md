# Lyric Code

Trình diễn lời bài hát dạng code bằng Python + pygame-ce. Chạy độc lập, có nền ảnh/GIF/video, màu cú pháp, thụt dòng, số dòng tối thiểu hai chữ số, gợi ý tự hoàn thành và con trỏ. Lời bài hát chỉ được vẽ thành chữ, không được thực thi thành mã.

Chạy mặc định mở cửa sổ **trình chiếu** và tự phát sau khi chuẩn bị nền. Nhấn **Ctrl+S** để mở các tab **Trình diễn**, **Cài đặt thời gian** và **Display Setting**; nhấn **Ctrl+D** để ẩn cài đặt, quay lại trình chiếu và tiếp tục phát tại vị trí hiện tại. Phần trình diễn chỉ vẽ code, số dòng, con trỏ trên nền. Nền và sóng âm tải ở luồng riêng để cửa sổ vẫn dùng được khi GIF lớn đang tải.

## Display Setting

Nhấn **Ctrl+S**, chọn **Display Setting**. Chọn tỉ lệ khung hình theo cửa sổ, 16:9, 9:16, 1:1, 4:3, 3:4 hoặc 21:9. Các phần thừa ngoài khung được tô tối. Chọn cách đặt ảnh nền: hiện trọn ảnh, phủ kín khung hoặc kéo giãn.

Kéo trong khung viền xanh ôm khối code để di chuyển toàn bộ các dòng. Nắm một trong **bốn góc** để đổi chiều rộng/chiều cao như đổi kích thước cửa sổ; góc đối diện đứng yên. Cuộn chuột để phóng to/thu nhỏ. Có thể nhập vị trí và kích thước bằng phần trăm để chỉnh chính xác. Bản xem trước và trình chiếu dùng chung bố cục, không đổi timing hay nội dung lời. Tiêu đề cửa sổ luôn là **Lyric Code**.

Thay đổi áp dụng ngay. Bấm **Lưu hiển thị** để ghi vào `[display]` trong config.toml cho lần chạy sau; **Khôi phục hiển thị** đưa vị trí, kích thước và tỉ lệ về mặc định. **Ctrl+Shift+S** lưu cả thời gian, file nhạc và hiển thị. Khi đóng cửa sổ có thay đổi chưa lưu, ứng dụng hỏi lưu.

**Bộ màu code** có 7 lựa chọn: Classic, Ocean, Sakura, Amber cho nền tối; Daylight, Forest, Berry cho nền sáng. Mỗi bộ đổi cả màu cú pháp, số dòng và con trỏ gõ; ô mẫu và khung xem trước cập nhật ngay. Với ảnh sáng, giảm **Làm tối nền** để dùng các bộ chữ đậm. Bấm **Lưu hiển thị** để lưu cả bộ màu và mức làm tối nền. Trình chiếu, bản xem trước và ảnh xuất dùng cùng bộ màu.

Con trỏ gõ chuyển nhẹ giữa các ký tự. Đồng hồ phát được nội suy ngắn giữa các lần Qt cập nhật vị trí nhạc để giảm khựng, vẫn bám mốc lời; khi tạm dừng hoặc xuất ảnh, con trỏ nằm đúng vị trí ký tự.

## Chỉnh thời gian theo MP3

1. Chạy `run.bat`, nhấn **Ctrl+S**, chọn tab **Cài đặt thời gian**.
2. Bấm **Import MP3** để chọn nhạc. Lời lấy từ cấu hình hiện tại; **Import lyric** để chọn TXT/LRC/JSON khác.
3. Bấm **Phát** để nghe. Bấm lên sóng âm hoặc kéo thanh phát phía dưới để tua. **Nghe từ câu đang chọn** phát từ đầu câu; **Đặt đầu câu tại con trỏ** lấy vị trí nhạc hiện tại làm mốc bắt đầu câu.
4. Chỉnh cột **Bắt đầu lời (s)** và **Duration lyric (s)** trong bảng, hoặc kéo hai mép đoạn lyric trên timeline. Kéo giữa đoạn để di chuyển cả câu. Các đoạn ở hai hàng xen kẽ giúp dễ kéo mép khi câu nối liền nhau. Có thanh zoom và cuộn ngang.
5. **Dịch các câu sau** bật mặc định: tăng duration 0.5 giây thì các câu sau dịch 0.5 giây, giữ khoảng nghỉ cũ. Tắt nếu muốn giữ nguyên mốc các câu sau. Những chỉnh sửa làm câu đè lên câu liền kề được từ chối, có thông báo.
6. Chuyển qua tab **Trình diễn** để xem thử. Nút Phát/Tạm dừng và thanh thời gian dùng chung; đổi tab sẽ tạm dừng. Kiểu code/tab ngẫu nhiên giữ ổn định trong cùng phiên chỉnh.
7. Bấm **Lưu JSON & áp dụng** hoặc **Ctrl+Shift+S**. Nếu mở TXT/LRC, thời gian được ghi sang JSON cùng tên, cùng thư mục; TXT/LRC không bị sửa. Nếu mở JSON, cập nhật chính JSON đó. Đồng thời cập nhật `files.lyrics` và `files.music` trong config.toml để lần mở sau dùng đúng file đã lưu.

**Duration** là khoảng thời gian hiện dần một câu **lyric**, từ `at` đến `at + duration`. Khi tự chuyển lời thành code, phần code mở đầu được gõ sớm tối đa 0,18 giây; phần code kết thúc được gõ khoảng 45 ms/ký tự, tối đa 0,32 giây sau lời, tùy khoảng trống trước câu kế tiếp. Các từ lyric dùng làm tên hàm/biến cũng tính vào phần lời; code xen giữa được gõ nhanh. Hai câu nối liền nhau không bị dịch mốc: phần trang trí không có khoảng trống sẽ hoàn tất ngay tại ranh giới. Lời vẫn còn trên màn hình sau duration, theo cơ chế cuộn hiện tại.

Lần đầu với TXT dùng `default_line_seconds` và `default_type_seconds`; LRC giữ timestamp, JSON giữ mốc có sẵn. Nếu TXT có JSON cùng tên, cùng nội dung lời, Studio lấy lại timing trong JSON để không bỏ mất chỉnh sửa cũ. Nút **Thời gian mặc định** đặt lại toàn bài theo cấu hình; có xác nhận và hoàn tác. **Ctrl+Z / Ctrl+Y** hoàn tác/làm lại. Khi đóng hoặc import lời khác, phần mềm hỏi lưu nếu có thay đổi chưa lưu. Nếu tắt `auto_code`, duration vẫn dùng để gõ nguyên dòng code do bạn tự viết.

Sóng âm MP3 đọc bằng miniaudio; nghe nhạc bằng Qt Multimedia. Đồng hồ lời lấy vị trí phát nhạc, không chạy trước trong lúc audio đang đệm. Video nền không phát tiếng.

## Chạy trên Windows

Cần Python 3.11 trở lên. Mở terminal tại thư mục dự án:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Sau khi cài xong, những lần sau có thể nhấp đúp `run.bat`. Nếu cập nhật từ bản cũ, chạy lại lệnh cài requirements để thêm giao diện và bộ đọc sóng âm.

Trình chiếu tự phát sau khi chuẩn bị nền. Nhấn Space để tạm dừng/tiếp tục, R để phát lại từ đầu và F11 để bật/tắt toàn màn hình. Mở cài đặt sẽ tạm dừng; dùng nút Phát để nghe thử khi chỉnh. GIF lớn có thể mất vài giây chuẩn bị; bảng chỉnh thời gian vẫn dùng được trong lúc tải.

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

Mặc định đã bật **tự chuyển lời thành code**. Chỉ cần dán lời bình thường vào `assets/lyrics.txt`, mỗi dòng một câu, lưu UTF-8 rồi chọn **Import lyric** trong Studio (hoặc F5 trong chế độ `--player`):

```text
Một ngày thật đẹp
Nụ cười dưới ánh nắng
```

Chương trình lấy 1–3 từ đầu làm tên hàm/biến và chỉ đặt phần lời còn lại trong chuỗi, ví dụ:

```javascript
motNgay("thật đẹp");
const nuCuoi02 = "dưới ánh nắng";
```

Có 8 mẫu code gọn trên một dòng: lời gọi hàm, arrow function `=>`, object `{}`, mảng `[]`, callback và toán tử `&&` có màu riêng. Các mẫu `flags` và chuỗi `.then()` dài được thay bằng lời gọi hàm/mảng ngắn để đoạn sau lyric vẫn thấy rõ từng nhịp con trỏ. Mỗi câu lyric chỉ sinh đúng một dòng, không tự chèn xuống dòng. Ví dụ:

```javascript
motNgay(() => { return "thật đẹp"; });
```

Tên hàm/biến lấy từ lời. Các từ đã dùng trong tên không được in lặp lại trong chuỗi; tên chuyển sang camelCase không dấu, phần lời còn lại giữ dấu và dấu câu. Nếu câu bắt đầu bằng số/ký hiệu thì dùng tên dự phòng `lyric` và giữ nguyên câu trong chuỗi. Giữ nguyên `at` và `duration`. Mặc định `auto_code.random_indent = true` thêm 0–2 tab so với mức thụt gốc, mỗi câu chỉ dịch một cấp để nhìn tự nhiên. Đặt `false` để giữ nguyên thụt dòng trong file lời. Vị trí được chọn một lần khi nạp, giữ ổn định khi gõ, tạm dừng, tua hoặc nhấn R. Các câu quá sát nhau sẽ gõ nhanh hơn để kịp câu tiếp theo. File nguồn không bị sửa. Chế độ này tạo code trang trí bằng mẫu, không dùng AI phân tích ý nghĩa.

Trong config.toml:

```toml
[auto_code]
enabled = true
seed = "random"
```

`seed = "random"` tạo kiểu mới mỗi phiên Studio; chỉnh thời gian và phát lại giữ nguyên kiểu trong phiên đó. Chế độ `--player` tạo kiểu mới khi mở hoặc F5, nhấn R phát lại đúng kiểu hiện tại. Đặt `seed = 42` (hoặc số khác) để giữ cố định kết quả giữa các lần mở.

Muốn tự viết code theo ý mình, đặt `enabled = false`, đổi `files.lyrics = "assets/lyrics.json"` và dùng mẫu có sẵn:

```json
[
  {"at": 0, "duration": 1.5, "text": "function ourStory() {"},
  {"at": 2, "duration": 2, "indent": 1, "text": "heart.remember(\"nụ cười dưới ánh nắng\");"},
  {"at": 5, "duration": 0.3, "text": "}"}
]
```

- `at`: giây bắt đầu hiện phần lyric, tính từ khi nhạc bắt đầu. Code trang trí mở đầu có thể chạy sớm hơn.
- `duration`: số giây để hiện hết phần lyric khi bật `auto_code`; đoạn code kết thúc chạy nhanh sau đó. Khi tắt `auto_code`, đây là thời gian gõ nguyên dòng. Nếu mốc trong file nguồn chồng nhau, câu trước tự gõ nhanh hơn để kịp câu sau.
- `indent`: số cấp thụt dòng (mặc định 0); mỗi cấp dùng `indent_spaces` trong config.
- `text`: nội dung hiển thị. Trong JSON, dấu `"` bên trong chuỗi phải viết `\"`. Lưu file UTF-8.

Chương trình gõ tự động theo thời gian, với các khoảng dừng nhỏ ở dấu câu. Tên hàm/biến trong lời được dùng để tạo gợi ý, không gọi AI hay language server. Khi bật `auto_code`, `text` trong JSON cũng chỉ cần là lời bình thường; khi tắt thì hiển thị nguyên văn code bạn viết.

Cũng có thể đổi cấu hình sang `lyrics = "assets/song.lrc"`:

```text
[00:00.00]Dòng đầu tiên
[00:03.50]Dòng thứ hai
```

Hoặc `lyrics = "assets/song.txt"`, mỗi dòng một câu. Khoảng thời gian giữa các câu dùng `default_line_seconds`, thời gian gõ dùng `default_type_seconds`. LRC dùng thời lượng gõ mặc định; JSON cho phép chỉnh từng câu kỹ hơn. LRC hỗ trợ nhiều timestamp trên một dòng và `[offset:...]` tính bằng mili giây. Cả ba định dạng đều hỗ trợ `auto_code`. Khi tắt chế độ này, TXT giữ thụt dòng theo nhóm 4 dấu cách hoặc tab và LRC hiện nguyên văn lời.

Trong chế độ `--player`, `start_delay` cho khoảng chờ trước khi bắt đầu cả nhạc và lời. Studio dùng vị trí phát nhạc trực tiếp; muốn câu đầu xuất hiện muộn, chỉnh **Bắt đầu (s)** của câu đó. Chương trình không tự nhận diện giọng hát hay đồng bộ lời từ âm thanh.

## Điều khiển

Mặc định `python main.py` mở trình chiếu với **Ctrl+S** mở cài đặt, **Ctrl+D** trở về trình chiếu và **Ctrl+Shift+S** lưu. **Ctrl+Z / Ctrl+Y** hoàn tác/làm lại thời gian. Space, R và F11 điều khiển trình chiếu như mô tả ở trên.

Các phím trong bảng bên dưới dành cho cửa sổ trình diễn riêng (chế độ cũ), mở bằng `python main.py --player`. Chế độ này và ảnh xuất bằng `--screenshot` cũng dùng cấu hình hiển thị đã lưu.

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

Sửa `[editor]` trong config.toml rồi mở lại Studio để áp dụng (F5 nếu dùng `--player`):

- `font`: đường dẫn `.ttf` có tiếng Việt, hoặc để trống để tìm Cascadia Code / Consolas / font mono hệ thống.
- `font_size`, `line_spacing`, `indent_spaces`: cỡ chữ, giãn dòng, độ thụt.
- `vertical_offset`: khối code được căn giữa theo chiều dọc rồi đẩy lên theo tỷ lệ chiều cao cửa sổ; mặc định `0.05` (5%). Đặt `0` để giữa hẳn. Vị trí dựa trên tổng số dòng để chữ không nhảy khi gõ thêm câu; bài dài tự cuộn trong vùng này.
- `background_dim`: từ 0 đến 1.
- `background_fit`: `"contain"` (mặc định) hiện trọn nền, giữ tỷ lệ; `"cover"` phủ kín cửa sổ, có thể cắt mép; `"stretch"` kéo giãn kín cửa sổ, có thể méo hình. Áp dụng cho ảnh, GIF và video, tự cập nhật khi đổi kích thước cửa sổ.
- `active_typing_ms`: khoảng giữ con trỏ sáng sau ký tự cuối, mặc định 420 ms. Biến `is_actively_typing` nằm trong `Editor.draw()` ở main.py.
- `cursor_blink_ms`: chu kỳ một pha sáng/tắt khi nghỉ.
- `autocomplete`, `autocomplete_hold_ms`: bật gợi ý, thời gian giữ hộp sau khi hoàn tất từ.

Câu dài tự cuộn ngang để giữ con trỏ trong vùng nhìn; nhiều dòng tự cuộn dọc. Đây là cửa sổ trình diễn, chưa phải editor cho phép sửa chữ trực tiếp.

`studio.py` xử lý trình chiếu, ba tab, phát MP3 và timeline; `display_settings.py` xử lý khung hình và lưu bố cục; `audio_waveform.py` đọc sóng âm; `timing_project.py` quản lý chỉnh thời gian, hoàn tác và lưu JSON. `main.py` chứa bộ vẽ trình diễn và chế độ `--player`. `video_background.py` đọc video và lặp theo timeline. `lyric_engine.py` đọc lời, tính thời gian gõ và tách màu cú pháp.

Xuất một ảnh xem trước để kiểm tra layout (không mở cửa sổ):

```powershell
.\.venv\Scripts\python.exe main.py --screenshot preview.png --at 8
```
