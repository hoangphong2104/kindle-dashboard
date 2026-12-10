#!/bin/bash
# Mac (launchd, mỗi giờ + khi Mac thức dậy / đăng nhập): mở Claude Code ẩn trong 1 terminal ảo, hỏi 1 câu rất ngắn bằng
# Haiku ⇒ status line (kindle-statusline.sh) nhận rate_limits và gửi Claude usage lên Kindle. Status line chỉ chạy ở chế
# độ tương tác (không chạy với `claude -p`) nên phải dùng expect (có sẵn trên macOS). Tốn rất ít usage (1 câu Haiku / giờ).
# Cài: xem README Bước 4e (install-claude-ping.sh).
export PATH="$HOME/.local/bin:$HOME/.claude/local:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
command -v claude >/dev/null || { echo "$(date) không tìm thấy lệnh claude"; exit 0; }
# Không có mạng (máy vừa thức) ⇒ đợi tối đa 60 giây
for _ in 1 2 3 4 5 6; do curl -s -m 5 -o /dev/null https://api.anthropic.com && break; sleep 10; done
dir="$HOME/.cache/kindle-claude-ping"; mkdir -p "$dir"; cd "$dir" || exit 0
rm -f "${XDG_CACHE_HOME:-$HOME/.cache}/kindle-claude-usage"   # bỏ giới hạn 2 phút của status line ⇒ lần này chắc chắn gửi
/usr/bin/expect <<'EXP'
log_user 0
encoding system utf-8
set timeout 45
spawn claude --model haiku "Reply with one word."
# Thư mục lạ lần đầu ⇒ Claude Code hỏi có tin thư mục không. Mặc định giờ là "No, exit" ⇒ phải chọn "Yes":
# đợi tới chữ "confirm" rồi mũi tên xuống (sang Yes) và Enter.
expect {
  -re {confirm} {
    # Phím mũi tên xuống ở chế độ "application cursor" (\033OB) - dạng \033[B bị hiểu là Esc ⇒ huỷ
    sleep 1; send "\033OB"; sleep 1; send "\r"; sleep 2
  }
  timeout {}
  eof { exit 0 }
}
sleep 5
send "/exit\r"
expect { timeout { send "\003\003" } eof {} }
EXP
echo "$(date) đã chạy"
