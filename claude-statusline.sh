#!/usr/bin/env bash
# Status line cho Claude Code (Grinder Shop CR-019): hiện model · context · phiên 5 giờ · tuần, và gửi mức dùng gói
# Claude (Pro / Max) lên Supabase để Kindle ở quầy hiện. Claude Code chỉ đưa rate_limits cho tài khoản Pro / Max / Ultra,
# sau phản hồi đầu tiên của phiên. Gửi chạy nền, tối đa 1 lần / 2 phút khi số đổi (30 phút khi số giữ nguyên).
# Cần: jq, curl. Cấu hình (không đưa vào git): ~/.config/kindle-dashboard/claude.env với
#   SUPABASE_URL=https://xxxx.supabase.co
#   SUPABASE_KEY=sb_publishable_...
#   KINDLE_TOKEN=...            (Grinder Shop → Menu → Quầy cà phê → token Kindle)
input=$(cat)
j() { printf '%s' "$input" | jq -r "$1 // empty" 2>/dev/null; }

model=$(j '.model.display_name')
ctx=$(j '.context_window.used_percentage')
five=$(j '.rate_limits.five_hour.used_percentage'); five_at=$(j '.rate_limits.five_hour.resets_at')
week=$(j '.rate_limits.seven_day.used_percentage'); week_at=$(j '.rate_limits.seven_day.resets_at')

line="[${model:-Claude}]"
[ -n "$ctx" ] && line+=" ${ctx%.*}% context"
[ -n "$five" ] && line+=" · 5h ${five%.*}%"
[ -n "$week" ] && line+=" · tuần ${week%.*}%"
printf '%s\n' "$line"

conf="${KINDLE_CLAUDE_CONF:-$HOME/.config/kindle-dashboard/claude.env}"
[ -n "$five$week" ] && [ -f "$conf" ] || exit 0
# shellcheck disable=SC1090
. "$conf"
[ -n "$SUPABASE_URL" ] && [ -n "$SUPABASE_KEY" ] && [ -n "$KINDLE_TOKEN" ] || exit 0

stamp="${XDG_CACHE_HOME:-$HOME/.cache}/kindle-claude-usage"
key="$five|$five_at|$week|$week_at"
now=$(date +%s)
last=$(cat "$stamp" 2>/dev/null); last_t=${last%%;*}; last_k=${last#*;}
age=$(( now - ${last_t:-0} ))
if { [ "$key" != "$last_k" ] && [ "$age" -ge 120 ]; } || [ "$age" -ge 1800 ]; then
  mkdir -p "$(dirname "$stamp")" && printf '%s;%s' "$now" "$key" > "$stamp"
  body=$(jq -nc --arg t "$KINDLE_TOKEN" --arg f "$five" --arg fa "$five_at" --arg w "$week" --arg wa "$week_at" \
    '{p_token: $t, p_five_pct: ($f | tonumber? // null), p_five_reset: ($fa | tonumber? // null),
      p_week_pct: ($w | tonumber? // null), p_week_reset: ($wa | tonumber? // null)}')
  ( curl -s -m 10 -o /dev/null -X POST "${SUPABASE_URL%/}/rest/v1/rpc/kindle_set_claude_usage" \
      -H "apikey: $SUPABASE_KEY" -H "Content-Type: application/json" -d "$body" & ) >/dev/null 2>&1
fi
