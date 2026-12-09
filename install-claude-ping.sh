#!/bin/bash
# Cài job Mac gửi Claude usage lên Kindle: mỗi giờ + khi đăng nhập / máy thức dậy (launchd tự chạy bù lần lỡ khi máy ngủ).
# Gỡ: launchctl bootout gui/$(id -u)/com.grindershop.kindle-claude-usage; rm ~/Library/LaunchAgents/com.grindershop.kindle-claude-usage.plist
set -e
RAW=https://raw.githubusercontent.com/hoangphong2104/kindle-dashboard/main
mkdir -p "$HOME/.claude" "$HOME/Library/LaunchAgents"
curl -fsSL "$RAW/claude-usage-ping.sh" -o "$HOME/.claude/kindle-claude-ping.sh"
chmod +x "$HOME/.claude/kindle-claude-ping.sh"
P="$HOME/Library/LaunchAgents/com.grindershop.kindle-claude-usage.plist"
cat > "$P" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.grindershop.kindle-claude-usage</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$HOME/.claude/kindle-claude-ping.sh</string></array>
  <key>StartInterval</key><integer>3600</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>/tmp/kindle-claude-ping.log</string>
  <key>StandardErrorPath</key><string>/tmp/kindle-claude-ping.log</string>
</dict></plist>
PL
launchctl bootout "gui/$(id -u)/com.grindershop.kindle-claude-usage" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$P"
echo "Đã cài. Lần chạy đầu: ngay bây giờ (khoảng 1 phút). Nhật ký: /tmp/kindle-claude-ping.log"
