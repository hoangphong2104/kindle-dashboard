#!/bin/bash
# Mac (launchd gọi 10 phút / lần khi Mac thức; chỉ hỏi Claude khi lần gửi trước đã quá ~1 giờ): mở Claude Code ẩn trong 1 terminal ảo, hỏi 1 câu rất ngắn bằng
# Haiku ⇒ status line (kindle-statusline.sh) nhận rate_limits và gửi Claude usage lên Kindle. Status line chỉ chạy ở chế
# độ tương tác (không chạy với `claude -p`) nên phải dùng expect (có sẵn trên macOS). Tốn rất ít usage (1 câu Haiku / giờ).
# Cài: xem README Bước 4e (install-claude-ping.sh).
export PATH="$HOME/.local/bin:$HOME/.claude/local:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
command -v claude >/dev/null || { echo "$(date) không tìm thấy lệnh claude"; exit 0; }
dir="$HOME/.cache/kindle-claude-ping"; mkdir -p "$dir"; cd "$dir" || exit 0
stamp="${XDG_CACHE_HOME:-$HOME/.cache}/kindle-claude-usage"
age() { local t; t=$(cut -d';' -f1 "$1" 2>/dev/null); echo $(( $(date +%s) - ${t:-0} )); }
# StartInterval của launchd không tính lúc Mac ngủ ⇒ gọi dày (10 phút) rồi tự bỏ qua ở đây, Mac vừa dậy vẫn có số mới sớm
[ "$(age "$stamp")" -lt 3300 ] && exit 0      # đã gửi trong vòng 55 phút (kể cả do tự dùng claude trong Terminal)
[ "$(age last-try)" -lt 1500 ] && exit 0      # vừa thử mà không được ⇒ 25 phút sau mới thử lại, khỏi tốn usage
# Không có mạng (máy vừa thức) ⇒ đợi tối đa 60 giây, vẫn không có thì để lượt sau
for i in 1 2 3 4 5 6; do curl -s -m 5 -o /dev/null https://api.anthropic.com && break; [ "$i" = 6 ] && exit 0; sleep 10; done
date +%s > last-try
rm -f "$stamp"   # bỏ giới hạn 2 phút của status line ⇒ lần này chắc chắn gửi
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
if [ -s "$stamp" ]; then
  echo "$(date) đã gửi usage"
  # Lịch */15 của GitHub thực tế chỉ chạy vài lần / ngày ⇒ nhờ vẽ lại ngay (nếu máy có gh đã đăng nhập)
  command -v gh >/dev/null && sleep 5 && gh workflow run "Kindle dashboard" -R hoangphong2104/kindle-dashboard >/dev/null 2>&1 \
    && echo "$(date) đã nhờ GitHub vẽ lại"
else
  echo "$(date) CHƯA gửi được usage (status line không có số)"
fi
