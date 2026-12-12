# Kindle Dashboard – quầy cà phê

Kindle Paperwhite 4 (1072×1448) đặt ở quầy pha cà phê.

**Chế độ thường** (luôn hiện, chụp ảnh cối cho khách không lộ gì):
- Ngày dương + âm lịch, ngày can chi, giờ hoàng đạo, **nhắc Rằm/Mùng 1** từ hôm trước
- **Quầy cà phê**: hạt đang pha (lấy từ gói), thanh tuổi hạt (vùng xám = cửa sổ ngon), mỗi cách pha 1 dòng: công thức + cỡ xay từng cối (VD: Espresso 18g → 36g · 28s · 93°C · K Ultra 2.3 click · DF64 16; Pour over; Phin), báo khi đã bấm Hết túi, ghi chú chỉnh xay
- **Nhắc việc**: Lời nhắc iPhone chưa xong (Bước 4c)
- **Thời tiết**: nhiệt độ, trời (nắng / mây / mưa…), AQI (+ "Đeo khẩu trang" khi > 150), giờ mặt trời mọc/lặn
- **Sắp tới**: Google Calendar (pick, hẹn cà phê, ngày lễ, ngày giỗ) có đếm ngược
- **Claude**: mức dùng gói Claude Pro / Max – phiên 5 giờ và tuần (% đã dùng + giờ reset), gửi lên từ status line của Claude Code
- 1 câu tiếng Anh business mỗi ngày

**Chế độ bán hàng** (bấm nút trên điện thoại): số liệu lấy thẳng từ Supabase của Grinder Shop
- Lãi tháng (số to) + thanh mục tiêu, so cùng kỳ tháng trước
- Doanh thu Hôm nay / 7 ngày / 28 ngày, ▲▼ so kỳ trước
- Cối đang về: dự kiến ngày về, **trễ** thì tô đen, đánh dấu cối khách đã đặt
- Kho · lãi dự kiến/cối · giá Goofish gần nhất (▲▼ so lần trước) · tỷ giá ¥ của lô gần nhất · COD chờ về

```
Google Calendar ─┐
Supabase (Grinder Shop) ─┼─> GitHub Actions (15 phút/lần hoặc khi bấm nút) ─> dashboard.png ─> Kindle
Open-Meteo ──────┘
```

Xem trước: `docs/preview_thuong.png`, `docs/preview_banhang.png`.

---

## Bước 1 – Grinder Shop (PR #11)

1. Merge PR **hoangphong2104/grinder-shop#11** (CR-014). CI tự áp `012_kindle.sql` lên Supabase rồi publish app.
   Migration tạo `coffee_bar` (Quầy cà phê), `private.kindle_config` (chỉ lưu **sha256** của token), các hàm `kindle_*`.
2. Mở app → **Menu → Quầy cà phê**:
   - Nhập hạt đang dùng, ngày rang, túi, công thức, cối + cỡ xay → Lưu.
   - **Tạo token Kindle** → token chỉ hiện 1 lần → bấm *Chép token*.
   - (Tuỳ chọn) Mục tiêu lãi tháng.
   - Công tắc **Chế độ bán hàng** đổi luôn ở đây (Kindle cập nhật trong ~15 phút).

## Bước 2 – GitHub repo dashboard

1. Tạo repo **public** `kindle-dashboard`, upload toàn bộ thư mục này (giữ đúng `.github/workflows/dashboard.yml`).
2. **Settings → Pages → Source: GitHub Actions.**
3. **Settings → Secrets and variables → Actions → New repository secret**:
   | Secret | Giá trị |
   |---|---|
   | `SUPABASE_URL` | `https://vhbsjgkeoqtrvwnsfyic.supabase.co` |
   | `SUPABASE_KEY` | publishable key `sb_publishable_…` (giống `VITE_SUPABASE_PUBLISHABLE_KEY` trong `.env` của Grinder Shop) |
   | `KINDLE_TOKEN` | token ở Bước 1.2 |
   | `CAL_ICS_URLS` | link iCal bí mật (Bước 3), cách nhau bằng dấu phẩy |
   | `DASH_PATH` | chuỗi ngẫu nhiên ≥ 24 ký tự (chữ / số / `-` `_`) - thư mục bí mật chứa ảnh |

   Repo + Pages công khai: ảnh có số liệu bán hàng và lịch nên **chỉ đặt ở đường dẫn bí mật** `DASH_PATH`
   (thiếu secret này workflow dừng, không đăng ảnh).
4. Tab **Actions** → *Kindle dashboard* → **Run workflow**. Mở `https://<tên-github>.github.io/kindle-dashboard/<DASH_PATH>/dashboard.png` để xem.

## Bước 3 – Google Calendar

1. `ngay_le_va_gio.ics` trong gói **đã có**: ngày lễ VN + giỗ ông nội (13/9 ÂL), bà nội (22/11 ÂL), bà cả (11/2 ÂL),
   cụ nội (12/2 ÂL), **Chạp họ** (Chủ nhật đầu tiên tháng Chạp), tự đổi âm → dương tới năm 2100.
   Thêm / sửa: sửa `gio.csv` (`Tên,ngày âm,tháng âm`; `Tên,CN_DAU,tháng` = Chủ nhật đầu tháng) → `python make_calendar_ics.py`.
2. Google Calendar (máy tính) → tạo lịch mới "Ngày lễ & giỗ" → **Import** file `.ics` vào lịch đó.
3. Lịch pick: tạo sự kiện **Repeat** hằng tuần; dashboard chỉ hiện buổi gần nhất.
4. Settings → từng lịch → **Integrate calendar → Secret address in iCal format** → dán vào `CAL_ICS_URLS`.

## Bước 4 – Nút bật/tắt chế độ bán hàng trên điện thoại

**Cách đơn giản nhất:** bật / tắt *Chế độ bán hàng* trong app (Quầy cà phê → Kindle) - app tự nhờ GitHub vẽ lại ngay (~1–2 phút),
khi Supabase có secret `KINDLE_DISPATCH_TOKEN`:
1. GitHub → Settings → Developer settings → **Fine-grained tokens** → Generate: chỉ repo `kindle-dashboard`,
   Repository permissions → **Contents: Read and write**.
2. Supabase Dashboard → **Edge Functions → Secrets** → Add: tên `KINDLE_DISPATCH_TOKEN`, giá trị = token trên.

Hoặc làm nút riêng trên màn hình chính điện thoại:

iPhone – app **Phím tắt**, tạo phím tắt gồm 2 hành động *Get Contents of URL*:

1. Đổi chế độ:
   - URL `https://vhbsjgkeoqtrvwnsfyic.supabase.co/rest/v1/rpc/kindle_set_mode`, Method **POST**
   - Headers: `apikey: <publishable key>`, `Content-Type: application/json` (**không** thêm `Authorization`)
   - Body JSON: `{"p_token": "<KINDLE_TOKEN>", "p_mode": "toggle"}`
2. Vẽ lại ngay (không có bước này thì chậm tối đa ~15 phút):
   - URL `https://api.github.com/repos/<tên-github>/kindle-dashboard/dispatches`, Method **POST**
   - Headers: `Authorization: Bearer <GitHub fine-grained token, chỉ repo này, Contents: Read and write>`, `Accept: application/vnd.github+json`
   - Body JSON: `{"event_type": "refresh"}`
3. *Show Notification* (kết quả của bước 1 là `"ban_hang"` hoặc `"thuong"`) → Add to Home Screen.

Android: app **HTTP Shortcuts** làm tương tự (2 request liên tiếp). Bấm xong khoảng 1–3 phút Kindle đổi.

## Bước 4b – Mức dùng gói Claude (Pro / Max) lên Kindle

Gói Claude không có API chính thức để đọc % đã dùng. Claude Code thì đưa số này cho **status line** (thanh trạng thái)
của nó, nên script `claude-statusline.sh` vừa hiện thanh trạng thái, vừa gửi số lên Supabase để Kindle vẽ.
Số chỉ cập nhật khi bạn đang dùng Claude Code (sau câu trả lời đầu tiên của phiên); Kindle ghi "cập nhật hh:mm" khi số đã cũ.

1. Cần `jq` và `curl` (macOS 15 trở lên có sẵn cả hai; bản cũ hơn: `brew install jq`).
2. Chép script về máy:
   ```bash
   mkdir -p ~/.claude && curl -fsSL https://raw.githubusercontent.com/hoangphong2104/kindle-dashboard/main/claude-statusline.sh -o ~/.claude/kindle-statusline.sh && chmod +x ~/.claude/kindle-statusline.sh
   ```
3. Tạo `~/.config/kindle-dashboard/claude.env` (giống 3 secret của bước 2):
   ```
   SUPABASE_URL=https://xxxx.supabase.co
   SUPABASE_KEY=sb_publishable_...
   KINDLE_TOKEN=...
   ```
4. Thêm vào `~/.claude/settings.json`:
   ```json
   { "statusLine": { "type": "command", "command": "~/.claude/kindle-statusline.sh" } }
   ```
   Đã có status line riêng thì gọi script này từ status line của bạn (nó đọc JSON từ stdin, in 1 dòng).
5. Mở Claude Code, hỏi 1 câu → Kindle hiện khối **Claude** ở lần vẽ kế tiếp (~15 phút).

Script gửi tối đa 1 lần / 2 phút khi số đổi (30 phút khi số giữ nguyên), chạy nền nên không làm chậm Claude Code.

## Bước 4c – Lời nhắc (Reminders) iPhone lên Kindle

Apple không cho đọc Lời nhắc từ ngoài iPhone, nên dùng app **Phím tắt** (Shortcuts) trên iPhone gửi danh sách việc chưa xong
lên Supabase. Kindle hiện khối **Nhắc việc**: việc không hạn, việc quá hạn và có hạn trong 3 tuần tới (hạn xa hơn không hiện), 4 việc đầu (quá hạn / hôm nay in đậm), còn lại ghi "+N việc nữa".

**Tạo phím tắt** (Phím tắt → + → đặt tên "Nhắc việc lên Kindle"):

1. **Tìm lời nhắc** (Find Reminders): bộ lọc *Đã hoàn tất* (Is Completed) **là sai**; Sắp xếp theo *Ngày đến hạn*; tắt Giới hạn.
2. **Lặp lại với từng mục** (Repeat with Each) trong *Lời nhắc*. Bên trong:
   - **Nếu** (If) *Mục lặp lại → Ngày đến hạn* **có giá trị bất kỳ** (has any value):
     - **Định dạng ngày** (Format Date): *Mục lặp lại → Ngày đến hạn*, Định dạng ngày = *Tùy chỉnh* `yyyy-MM-dd HH:mm`
     - **Văn bản**: `[Ngày đã định dạng]|[Mục lặp lại → Danh sách]|[Mục lặp lại → Tiêu đề]`
   - **Nếu không** (Otherwise):
     - **Văn bản**: `|[Mục lặp lại → Danh sách]|[Mục lặp lại → Tiêu đề]`
   - **Kết thúc Nếu**
3. **Kết thúc lặp lại** → **Kết hợp văn bản** (Combine Text): *Kết quả lặp lại*, tách bằng **Dòng mới**.
4. **Nhận nội dung của URL** (Get Contents of URL):
   - URL: `https://xxxx.supabase.co/rest/v1/rpc/kindle_set_reminders`
   - Phương thức: **POST**
   - Tiêu đề (Headers): `apikey` = `sb_publishable_...` (SUPABASE_KEY)
   - Phần thân yêu cầu: **JSON**, 2 trường kiểu Văn bản: `p_token` = KINDLE_TOKEN, `p_text` = *Văn bản đã kết hợp*
5. Bấm ▶ chạy thử 1 lần, cho phép truy cập Lời nhắc + kết nối supabase.co. Kết quả là 1 con số (số việc đã gửi).

**Tự chạy** (Phím tắt → Tự động hoá → +):
- **Ứng dụng** → Lời nhắc → **Đã đóng** (Is Closed) → *Chạy ngay* (Run Immediately) → chọn phím tắt trên.
  Mỗi lần thêm / xong việc rồi thoát app Lời nhắc là Kindle có số mới ở lần vẽ kế tiếp (~15 phút).
- Thêm **Thời gian trong ngày** 22:00 hằng ngày (Chạy ngay) để danh sách được gửi lại mỗi tối (lời nhắc lặp, việc thêm từ máy khác). "Quá hạn / Hôm nay" Kindle tự tính theo ngày nên luôn đúng.

Kindle ghi "cập nhật dd/mm hh:mm" khi danh sách cũ hơn 26 giờ. Hết việc ⇒ gửi danh sách rỗng ⇒ khối Nhắc việc tự ẩn.

## Bước 4d – Nhập tay mức dùng Claude bằng phím tắt iPhone

Khi chủ yếu chat trên web / app (status line không chạy): mở **claude.ai → Settings → Usage**, xem % rồi chạy phím tắt này.

1. **Ask for Input** – Input Type: **Number**, Prompt: `Phiên 5 giờ (%)`
2. **Ask for Input** – Input Type: **Number**, Prompt: `Tuần (%)`
3. **Get Contents of URL** – URL `https://<project>.supabase.co/rest/v1/rpc/kindle_set_claude_usage`, Method **POST**,
   Header `apikey` = publishable key, Request Body **JSON**: `p_token` (Text) = KINDLE_TOKEN,
   `p_five_pct` (Number) = *Provided Input* của bước 1, `p_week_pct` (Number) = *Provided Input* của bước 2.
4. (tuỳ chọn) **Show Notification**: `Đã gửi Claude usage`.

Không có giờ reset ⇒ Kindle chỉ hiện %. Bấm "Cập nhật Kindle ngay" trong app để vẽ lại luôn.

## Bước 4e – Mac tự gửi Claude usage (không cần mở Claude Code)

Job launchd kiểm tra **10 phút / lần khi Mac đang thức**, lần gửi trước đã quá ~1 giờ thì mở Claude Code ẩn, hỏi 1 câu rất ngắn
bằng Haiku ⇒ status line (Bước 4b, phải cài trước) gửi số lên Kindle. Tốn rất ít usage. Cài (Terminal, 1 lần):

```bash
curl -fsSL https://raw.githubusercontent.com/hoangphong2104/kindle-dashboard/main/install-claude-ping.sh | bash
```

Nhật ký: `/tmp/kindle-claude-ping.log`. Gỡ: `launchctl bootout gui/$(id -u)/com.grindershop.kindle-claude-usage`.

## Bước 5 – Kindle

1. **Giữ Kindle ở chế độ máy bay** tới khi jailbreak xong.
2. Xem firmware (Settings → Device Options → Device Info), jailbreak theo **kindlemodding.org**, cài **KUAL**, chặn OTA.
3. Cài **kindle-dash** (github.com/pascalw/kindle-dash), sửa phần tải ảnh:
   ```sh
   curl -s -o "$1" "https://<tên-github>.github.io/kindle-dashboard/<DASH_PATH>/dashboard.png?t=$(date +%s)"
   ```
   Ảnh mới được vẽ 15 phút/lần, nên Kindle chỉ cần tải 15 phút/lần khoảng 6h–23h (tải dày hơn chỉ tốn pin). Phần này tuỳ model/firmware, làm tới đâu hỏi tới đó.

---

### Lưu ý
- GitHub tắt lịch chạy nếu repo không có thay đổi 60 ngày → vào Actions bấm *Enable workflow* (có email báo trước).
- Thử giao diện: `SAMPLE=1 python generate.py` (thêm `MODE=ban_hang` để xem chế độ bán hàng, `FAKE_NOW=2026-12-08T07:30` để giả giờ).
