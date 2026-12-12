"""Vẽ ảnh dashboard cho Kindle Paperwhite 4 (PNG xám 1072x1448).

Biến môi trường:
  CAL_ICS_URLS       link iCal bí mật của Google Calendar (nhiều link cách nhau bằng dấu phẩy)
  SUPABASE_URL       https://xxxx.supabase.co
  SUPABASE_KEY       publishable key (sb_publishable_…, giống VITE_SUPABASE_PUBLISHABLE_KEY của Grinder Shop)
  KINDLE_TOKEN       token Kindle (Grinder Shop → Menu → Quầy cà phê → Tạo token Kindle)
  LAT, LON           vị trí (mặc định Hà Nội)
  MODE               ép chế độ: thuong | ban_hang (để thử)
  SAMPLE=1           dữ liệu mẫu, không gọi mạng

Mức dùng gói Claude (Pro / Max) do claude-statusline.sh trên máy gửi lên Supabase (xem README).
"""
import json
import re
import os
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone

from PIL import Image, ImageDraw, ImageFont

from lunar import can_chi_year, day_can_chi, gio_hoang_dao, solar_to_lunar

VN = timezone(timedelta(hours=7))
W = int(os.getenv("KINDLE_W", 1072))
H = int(os.getenv("KINDLE_H", 1448))
S = W / 1072
LAT = os.getenv("LAT", "21.0285")
LON = os.getenv("LON", "105.8542")
SAMPLE = os.getenv("SAMPLE") == "1"
OUT = os.getenv("OUT", "public/dashboard.png")
HERE = os.path.dirname(os.path.abspath(__file__))
HORIZON_DAYS = 21          # Upcoming: lịch Google 3 tuần tới
REMINDER_DAYS = 21         # Reminders: việc có hạn trong 3 tuần tới
NOW = datetime.now(VN)
if os.getenv("FAKE_NOW"):
    NOW = datetime.fromisoformat(os.getenv("FAKE_NOW")).replace(tzinfo=VN)
TODAY = NOW.date()

_fc = {}


def font(size, bold=False):
    k = (size, bold)
    if k not in _fc:
        name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        _fc[k] = ImageFont.load_default()
        for d in (os.path.join(HERE, "fonts"), "/usr/share/fonts/truetype/dejavu"):
            if os.path.exists(os.path.join(d, name)):
                _fc[k] = ImageFont.truetype(os.path.join(d, name), int(size * S))
                break
    return _fc[k]


def http(url, data=None, headers=None):
    h = {"User-Agent": "kindle-dashboard", **(headers or {})}
    for attempt in range(3):   # máy chủ thời tiết hay timeout lúc bắt tay TLS ⇒ thử lại 2 lần
        try:
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
            time.sleep(3)


def safe(fn, default=None):
    try:
        return fn()
    except Exception as e:
        print(f"[warn] {fn.__name__}: {e}")
        return default


# ======================= DỮ LIỆU =======================
WMO = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Cloudy", 45: "Fog", 48: "Fog",
       51: "Drizzle", 53: "Drizzle", 55: "Drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain",
       80: "Light showers", 81: "Showers", 82: "Heavy showers", 95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm"}


def weather():
    if SAMPLE:
        return {"temp": 19, "code": 3, "sunrise": "06:24", "sunset": "17:16"}
    u = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
         "&current=temperature_2m,weather_code&daily=sunrise,sunset&timezone=Asia%2FBangkok&forecast_days=1")
    try:
        j = json.loads(http(u))
    except Exception as e:  # Open-Meteo đôi lúc timeout từ máy GitHub ⇒ dự phòng MET Norway (không có giờ mặt trời)
        print(f"[warn] open-meteo: {e} - dùng MET Norway")
        return weather_met()
    return {"temp": round(j["current"]["temperature_2m"]), "code": j["current"]["weather_code"],
            "sunrise": j["daily"]["sunrise"][0][-5:], "sunset": j["daily"]["sunset"][0][-5:]}


MET_DESC = {"clearsky": "Clear", "fair": "Mostly clear", "partlycloudy": "Partly cloudy", "cloudy": "Cloudy", "fog": "Fog",
            "lightrain": "Light rain", "rain": "Rain", "heavyrain": "Heavy rain", "lightrainshowers": "Light showers",
            "rainshowers": "Showers", "heavyrainshowers": "Heavy showers", "drizzle": "Drizzle"}


def weather_met():
    u = f"https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={float(LAT):.4f}&lon={float(LON):.4f}"
    j = json.loads(http(u, headers={"User-Agent": "kindle-dashboard github.com/hoangphong2104/kindle-dashboard"}))
    ts = j["properties"]["timeseries"][0]["data"]
    sym = (ts.get("next_1_hours") or ts.get("next_6_hours") or {}).get("summary", {}).get("symbol_code", "")
    base = sym.split("_")[0]
    desc = "Thunderstorm" if "thunder" in base else MET_DESC.get(base, "")
    return {"temp": round(ts["instant"]["details"]["air_temperature"]), "code": None, "desc": desc}


def aqi():
    if SAMPLE:
        return 156
    u = (f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={LAT}&longitude={LON}"
         "&current=us_aqi&timezone=Asia%2FBangkok")
    return round(json.loads(http(u))["current"]["us_aqi"])


def aqi_label(v):
    for lim, t in [(50, "Good"), (100, "Moderate"), (150, "Unhealthy (sensitive)"), (200, "Unhealthy"), (300, "Very unhealthy")]:
        if v <= lim:
            return t
    return "Hazardous"


def events():
    if SAMPLE:
        return [(TODAY, "19:00", "Đánh pick sân Mỹ Đình"),
                (TODAY + timedelta(days=2), "09:30", "Hẹn cà phê anh Tuấn"),
                (TODAY + timedelta(days=12), None, "Giỗ ông nội"),
                (TODAY + timedelta(days=21), None, "Giáng sinh"),
                (TODAY + timedelta(days=28), None, "Tết Dương lịch"),
                (TODAY + timedelta(days=63), None, "Giao thừa"),
                (TODAY + timedelta(days=64), None, "Tết Nguyên Đán (mùng 1)")]
    import icalendar
    import recurring_ical_events
    out = []
    for url in [u.strip() for u in os.getenv("CAL_ICS_URLS", "").replace("\n", ",").split(",") if u.strip()]:
        try:
            cal = icalendar.Calendar.from_ical(http(url))
            for ev in recurring_ical_events.of(cal).between(TODAY, TODAY + timedelta(days=HORIZON_DAYS)):
                st = ev["DTSTART"].dt
                title = str(ev.get("SUMMARY", "")).strip()
                if isinstance(st, datetime):
                    st = st.astimezone(VN) if st.tzinfo else st.replace(tzinfo=VN)
                    if st < NOW - timedelta(hours=2):
                        continue
                    out.append((st.date(), st.strftime("%H:%M"), title))
                else:
                    # sự kiện cả ngày kéo dài nhiều ngày, đã bắt đầu trước hôm nay ⇒ coi như hôm nay
                    out.append((max(st, TODAY), None, title))
        except Exception as e:
            print(f"[warn] lịch: {e}")
    seen, uniq = set(), []
    for e in sorted(out, key=lambda x: (x[0], x[1] or "")):
        if e[2].lower() not in seen:  # lịch lặp (pick…) chỉ giữ lần gần nhất
            seen.add(e[2].lower())
            uniq.append(e)
    return uniq


def snapshot():
    if SAMPLE:
        with open(os.path.join(HERE, "sample_snapshot.json"), encoding="utf-8") as f:
            return json.load(f)
    url, key, tok = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"), os.getenv("KINDLE_TOKEN")
    if not (url and key and tok):
        return {}
    body = json.dumps({"p_token": tok}).encode()
    # Key publishable (sb_publishable_…) chỉ gửi ở header apikey - không đặt vào Authorization.
    return json.loads(http(f"{url.rstrip('/')}/rest/v1/rpc/kindle_snapshot", data=body,
                           headers={"apikey": key, "Content-Type": "application/json"}))


# ======================= TIỆN ÍCH VẼ =======================
THU = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
THU_NGAN = THU


def dm(d):
    """5 Dec"""
    return f"{d.day} {d:%b}"


def ascii_vn(s):
    """Bính Ngọ -> Binh Ngo (tên can chi trên bản tiếng Anh)"""
    import unicodedata
    return unicodedata.normalize("NFD", s.replace("Đ", "D").replace("đ", "d")).encode("ascii", "ignore").decode()
BLACK, DARK, MID, LIGHT, PALE = 0, 40, 90, 150, 215


def money(v):
    """4.800.000 -> 4.8M ; 824.000 -> 824k (VND)"""
    if v is None:
        return "—"
    v = float(v)
    sign = "−" if v < 0 else ""
    v = abs(v)
    if v >= 1e9:
        s = f"{v / 1e9:.1f}B"
    elif v >= 1e6:
        s = f"{v / 1e6:.2f}".rstrip("0").rstrip(".") + "M"
    elif v >= 1e3:
        s = f"{v / 1e3:.0f}k"
    else:
        s = f"{v:.0f}"
    return sign + s


def pct_change(cur, prev):
    if not prev:
        return None
    return round((float(cur or 0) - float(prev)) / abs(float(prev)) * 100)


class Canvas:
    def __init__(self, extra=0):
        self.img = Image.new("L", (W, H), 255)
        self.g = ImageDraw.Draw(self.img)
        self.M = int(48 * S)
        self.y = int(36 * S)
        self.extra = extra   # khoảng trống thêm sau mỗi đường kẻ (chia đều chỗ trống còn lại)
        self.rules = 0

    def text(self, x, y, s, f, fill=BLACK, right=False, center=False, maxw=None):
        s = str(s)
        if maxw:
            s = self.fit(s, f, maxw)
        w = self.g.textlength(s, font=f)
        if right:
            x -= w
        elif center:
            x -= w / 2
        self.g.text((x, y), s, font=f, fill=fill)
        return w

    def fit(self, s, f, maxw):
        if self.g.textlength(s, font=f) <= maxw:
            return s
        while s and self.g.textlength(s + "…", font=f) > maxw:
            s = s[:-1]
        return s.rstrip() + "…"

    def rule(self, thick=3, gap=26):
        self.g.rectangle([self.M, self.y, W - self.M, self.y + int(thick * S)], fill=BLACK)
        self.y += int(gap * S) + self.extra
        self.rules += 1

    def label(self, s, right_text=None):
        self.text(self.M, self.y, s.upper(), font(22, True), fill=MID)
        if right_text:
            self.text(W - self.M, self.y, right_text, font(22), fill=MID, right=True)
        self.y += int(34 * S)

    def bar(self, x, y, w, h, frac, time_frac=None, ticks=0, window=None):
        """Thanh kiểu bài viết: xám = thời gian đã trôi, đen = mức đã đạt, vạch mờ chia đoạn."""
        g = self.g
        r = h // 2
        g.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=255, outline=BLACK, width=max(2, int(3 * S)))
        if window:
            g.rectangle([x + w * window[0], y, x + w * window[1], y + h], fill=PALE)
        if time_frac:
            g.rounded_rectangle([x, y, x + max(h, w * min(time_frac, 1)), y + h], radius=r, fill=PALE)
        if frac:
            g.rounded_rectangle([x, y, x + max(h, w * min(frac, 1)), y + h], radius=r, fill=BLACK)
        for i in range(1, ticks):
            tx = x + w * i / ticks
            g.line([tx, y + 4, tx, y + h - 4], fill=LIGHT, width=max(1, int(2 * S)))
        g.rounded_rectangle([x, y, x + w, y + h], radius=r, outline=BLACK, width=max(2, int(3 * S)))

    def pill(self, x, y, s, f, inverted=True, pad=12):
        w = self.g.textlength(s, font=f) + 2 * pad * S
        hh = f.size + int(14 * S)
        self.g.rounded_rectangle([x, y, x + w, y + hh], radius=int(hh / 2),
                                 fill=BLACK if inverted else 255, outline=BLACK, width=int(3 * S))
        self.text(x + pad * S, y + int(5 * S), s, f, fill=255 if inverted else BLACK)
        return w


# ======================= CÁC KHỐI =======================
def draw_header(c):
    M = c.M
    ld, lm, ly, leap = solar_to_lunar(TODAY)
    lw = c.text(W - M, c.y + int(4 * S), f"Lunar {ld}/{lm}{'L' if leap else ''}", font(44, True), right=True)
    head, fs = f"{THU[TODAY.weekday()]}, {dm(TODAY)}", 70   # thu nhỏ ngày nếu đụng ô âm lịch khi phóng to
    while fs > 44 and c.g.textlength(head, font=font(fs, True)) > W - 2 * M - lw - int(24 * S):
        fs -= 2
    c.text(M, c.y, head, font(fs, True))
    c.text(W - M, c.y + int(56 * S), f"Year of {ascii_vn(can_chi_year(ly))}", font(24), fill=MID, right=True)
    c.y += int(96 * S)

    # Rằm / Mùng 1: hôm nay hoặc ngày mai -> băng đen nhắc
    tmr = TODAY + timedelta(days=1)
    tl = solar_to_lunar(tmr)
    note = None
    if ld in (1, 15):
        note = f"Today is {'the 1st' if ld == 1 else 'full moon'} · burn incense"
    elif tl[0] in (1, 15):
        note = f"Tomorrow is {'the 1st' if tl[0] == 1 else 'full moon'} · buy fruit, incense"
    gio = gio_hoang_dao(TODAY)
    day_gio = [f"{ascii_vn(n)} {a}–{b}h" for n, a, b in gio if 5 <= a <= 19]
    gtxt = f"Day {ascii_vn(day_can_chi(TODAY))} · lucky hours " + ", ".join(day_gio)
    if note:
        w = c.pill(M, c.y, note, font(26, True))
        c.text(M + w + int(16 * S), c.y + int(6 * S), gtxt, font(24), fill=DARK, maxw=W - 2 * M - w - int(16 * S))
    else:
        fs = 24   # khi phóng to mà dài quá thì thu nhỏ chữ cho vừa thay vì cắt mất giờ tốt
        while fs > 16 and c.g.textlength(gtxt, font=font(fs)) > W - 2 * M:
            fs -= 1
        c.text(M, c.y + int(4 * S), gtxt, font(fs), fill=DARK, maxw=W - 2 * M)
    c.y += int(52 * S)
    c.rule()


def draw_coffee(c, cb):
    # Cối / máy xay là dữ liệu gốc của quầy (Grinder Shop CR-016): có cối hoặc có hạt là vẽ
    if not cb or not (cb.get("bean_name") or cb.get("grinder")):
        return
    M, g = c.M, c.g
    rest, peak = int(cb.get("rest_days") or 7), int(cb.get("peak_days") or 35)
    age = (TODAY - date.fromisoformat(cb["roast_date"])).days if cb.get("roast_date") else None
    stage = None if age is None else ("resting" if age < rest else ("at peak" if age <= peak else "getting stale"))
    c.label("Coffee bar", cb.get("roaster") or None)

    # Dòng 1: tên hạt | Ngày 13 · đang ngon
    right = f"Day {age} · {stage}" if age is not None else ""
    rw = c.text(W - M, c.y, right, font(34, True), right=True) if right else 0
    c.text(M, c.y, cb.get("bean_name") or "No beans selected", font(38, True), fill=BLACK if cb.get("bean_name") else MID,
           maxw=W - 2 * M - rw - int(24 * S))
    c.y += int(60 * S)

    # Dòng 2: thanh tuổi hạt (vùng xám = cửa sổ ngon, vạch mỗi 7 ngày, tam giác = hôm nay)
    if age is not None:
        span = peak + 7
        bx, bw, bh = M, W - 2 * M, int(24 * S)
        by = c.y
        c.bar(bx, by, bw, bh, None, None, ticks=span // 7, window=(rest / span, peak / span))
        mx = bx + bw * min(age, span) / span
        g.polygon([(mx - 12 * S, by - 14 * S), (mx + 12 * S, by - 14 * S), (mx, by + 4)], fill=BLACK)
        for lbl, d in (("roasted", 0), (f"{rest} days", rest), (f"{peak} days", peak)):
            c.text(bx + bw * d / span, by + bh + int(4 * S), lbl, font(20), fill=MID, center=d > 0)
        c.y = by + bh + int(36 * S)

    # Dòng 3+: mỗi cách pha 1 dòng (Grinder Shop CR-017) - "Espresso  18g → 36g · 28s · 93°C · K Ultra 2.3 click · DF64 16".
    # grind = [{brew, grinder, setting}] cho loại hạt đang pha; snapshot cũ chưa có grind ⇒ dùng grinder + grind_setting như trước.
    grind = cb.get("grind")
    if grind is None and cb.get("grinder"):
        grind = [{"brew": "Espresso", "grinder": cb["grinder"], "setting": cb.get("grind_setting") or ""}]
    grind = grind or []
    lx = M + int(170 * S)
    for brew, key in (("Espresso", None), ("Pour over", "pour"), ("Phin", "phin")):
        rec = _recipe(cb, key)
        # mỗi cối / máy xay 1 dòng: tên (bỏ mã cối trong kho "M47P-001 ") + "grind" + cỡ xay
        gs = [f"{re.sub(r'^[A-Z0-9]{1,8}-[0-9]{2,4}\s+', '', x.get('grinder') or '').strip()}  grind {x.get('setting', '')}".strip()
              for x in grind if (x.get("brew") or "Espresso").strip().lower() == brew.lower()]
        if key and not rec and not gs:
            continue
        c.text(M, c.y, brew, font(28, True), fill=DARK)
        f, avail = font(32, key is None), W - M - lx
        c.text(lx, c.y - int(4 * S), rec or "—", f, maxw=avail)
        for g in gs:
            c.y += int(42 * S)
            c.text(lx, c.y - int(4 * S), g, font(30), maxw=avail)
        c.y += int(48 * S)
    c.y += int(4 * S)

    # Dòng cuối: báo hết túi + ghi chú chỉnh xay (Grinder Shop CR-018: không đếm shot - hết thì bấm Hết túi trong app)
    x = M
    if cb.get("finished_at"):
        x += c.pill(x, c.y - int(4 * S), "Bag empty · pick a new one in the app", font(24, True)) + int(16 * S)
    if cb.get("note"):
        c.text(x, c.y, "✎ " + cb["note"], font(26), fill=DARK, maxw=W - M - x)
    if cb.get("finished_at") or cb.get("note"):
        c.y += int(44 * S)
    c.rule()




def draw_claude(c, cu):
    """Mức dùng gói Claude (Pro / Max): phiên 5 giờ + tuần, % đã dùng và giờ reset (Grinder Shop CR-019).
    Số do status line Claude Code gửi lên lần gần nhất - cửa sổ đã qua giờ reset thì ghi "đã reset"."""
    if not cu or not (cu.get("five_hour") or cu.get("seven_day")):
        return
    M = c.M
    upd = None
    if cu.get("updated_at"):
        upd = datetime.fromisoformat(cu["updated_at"].replace("Z", "+00:00")).astimezone(VN)
    right = None
    if upd and (NOW - upd) > timedelta(hours=1):
        right = f"updated {upd:%H:%M}" + ("" if upd.date() == TODAY else f" {dm(upd)}")
    c.label("Claude", right)
    lw = int(190 * S)
    rows = []
    for name, key, weekly in (("5-hour", "five_hour", False), ("Weekly", "seven_day", True)):
        win = cu.get(key)
        if win:
            pct = float(win.get("used_percentage") or 0)
            at = datetime.fromtimestamp(int(win["resets_at"]), VN) if win.get("resets_at") else None
            done = at is not None and at <= NOW
            txt = "reset · no new data" if done else f"{pct:.0f}%" + (
                (" · reset " + (f"{at:%H:%M}" if not weekly or at.date() == TODAY else f"{THU[at.weekday()]} {dm(at)} {at:%H:%M}")) if at else "")
            rows.append(c.g.textlength(txt, font=font(28, True)))
    # thanh dài tối đa 330 (cỡ gốc) nhưng nhường chỗ cho chữ bên phải khi phóng to
    bw = int(max(120 * S, min(330 * S, W - 2 * M - lw - int(24 * S) - max(rows or [0]))))
    for name, key, weekly in (("5-hour", "five_hour", False), ("Weekly", "seven_day", True)):
        win = cu.get(key)
        if not win:
            continue
        pct = float(win.get("used_percentage") or 0)
        at = datetime.fromtimestamp(int(win["resets_at"]), VN) if win.get("resets_at") else None
        done = at is not None and at <= NOW
        c.text(M, c.y, name, font(28, True), fill=DARK)
        bh = int(24 * S)
        c.bar(M + lw, c.y + int(6 * S), bw, bh, 0 if done else pct / 100)
        if done:   # đã qua giờ reset mà chưa có số mới (chưa dùng Claude Code trong Terminal) ⇒ không biết % mới
            txt = "reset · no new data"
        else:
            txt = f"{pct:.0f}%"
            if at:
                txt += " · reset " + (f"{at:%H:%M}" if not weekly or at.date() == TODAY else f"{THU[at.weekday()]} {dm(at)} {at:%H:%M}")
        c.text(M + lw + bw + int(24 * S), c.y, txt, font(28, not done and pct >= 80), maxw=W - M - (M + lw + bw + int(24 * S)))
        c.y += int(46 * S)
    c.rule()


def _recipe(cb, key):
    """Công thức 1 cách pha: espresso (key None) luôn có; pour / phin None khi chưa đặt."""
    if key is None:
        return f"{_n(cb.get('dose_g'))}g → {_n(cb.get('yield_g'))}g · {cb.get('time_s') or '—'}s · {_n(cb.get('temp_c'))}°C"
    dose, water, t, temp = (cb.get(f"{key}_{k}") for k in ("dose_g", "water_g", "time_s", "temp_c"))
    if dose is None and water is None and t is None and temp is None:
        return None
    parts = []
    if dose is not None or water is not None:
        parts.append(f"{_n(dose)}g / {_n(water)}g water")
    if t is not None:
        t = int(t)
        parts.append(f"{t // 60}:{t % 60:02d}" if t >= 60 else f"{t}s")
    if temp is not None:
        parts.append(f"{_n(temp)}°C")
    return " · ".join(parts)


def _n(v):
    if v is None:
        return "—"
    f = float(v)
    return str(int(f)) if f == int(f) else f"{f:g}".replace(".", ",")


def draw_weather(c, w, a, compact=False):
    M = c.M
    c.label("Weather")
    big = font(48 if compact else 56, True)
    if w:
        x = M + c.text(M, c.y, f"{w['temp']}°", big)
        c.text(x + int(20 * S), c.y + int((14 if compact else 18) * S), w.get('desc') or WMO.get(w['code'], ''), font(34))
        if w.get("sunrise"):
            c.text(W - M, c.y + int((18 if compact else 22) * S), f"☀ {w['sunrise']}–{w['sunset']}", font(26), fill=DARK, right=True)
    else:
        c.text(M, c.y, "Weather unavailable", font(30))
    c.y += int((66 if compact else 76) * S)
    if a is not None:
        x = M + c.text(M, c.y + int(4 * S), f"AQI {a} {aqi_label(a)}", font(30))
        if a > 150:
            c.pill(x + int(16 * S), c.y, "Wear a mask", font(24, True))
        c.y += int(56 * S)
    c.rule()


def day_label(d):
    n = (d - TODAY).days
    return "Today" if n == 0 else ("Tomorrow" if n == 1 else f"{THU_NGAN[d.weekday()]} {dm(d)}")


def draw_events(c, evs, bottom):
    M = c.M
    rowh = int(54 * S)
    if c.y + int(40 * S) + rowh > bottom:   # không đủ chỗ cho tiêu đề + 1 dòng ⇒ bỏ khối (tránh đè lên câu cuối trang)
        return
    # Vẫn không đủ chỗ dù đã thu nhỏ ⇒ ghi rõ còn bao nhiêu lịch chưa hiện
    fits = (bottom - c.y - int(34 * S)) // rowh
    c.label("Upcoming", f"+{len(evs) - fits} more" if len(evs) > fits else None)
    if not evs:
        c.text(M, c.y, f"Nothing in the next {HORIZON_DAYS} days", font(28), fill=MID)
        c.y += rowh
        return
    for d, hm, title in evs:
        if c.y + rowh > bottom:
            break
        n = (d - TODAY).days
        near = n <= 1
        c.text(M, c.y, day_label(d), font(30, near), fill=BLACK if near else DARK)
        right = hm if (hm and near) else (f"in {n} days" if n > 1 else (hm or ""))
        rw = c.text(W - M, c.y, right, font(30, near), fill=BLACK if near else MID, right=True) if right else 0
        x = M + int(210 * S)
        if hm and not near:
            title = f"{hm} {title}"
        c.text(x, c.y, title, font(32, near), maxw=W - M - rw - x - int(16 * S))
        c.y += rowh


def draw_reminders(c, rm, limit=4):
    """Lời nhắc (Reminders) iPhone chưa xong - phím tắt iPhone gửi lên (Grinder Shop CR-020).
    Quá hạn / hôm nay in đậm; có hạn xếp trước, không hạn sau; quá `limit` thì ghi "+N việc nữa"."""
    if not rm or not rm.get("items"):
        return
    # Hiện việc không hạn + việc quá hạn / có hạn trong REMINDER_DAYS ngày tới; chỉ ẩn việc có hạn xa.
    items = [it for it in rm["items"]
             if not it.get("due") or (date.fromisoformat(it["due"]) - TODAY).days <= REMINDER_DAYS]
    if not items:
        return
    M = c.M
    more = len(items) - limit
    right = f"+{more} more" if more > 0 else None
    if rm.get("updated_at"):
        upd = datetime.fromisoformat(rm["updated_at"].replace("Z", "+00:00")).astimezone(VN)
        if (NOW - upd) > timedelta(hours=26):   # phím tắt chạy mỗi tối 22:00
            right = ((right + " · ") if right else "") + f"updated {dm(upd)} {upd:%H:%M}"
    c.label("Reminders", right)
    rowh = int(50 * S)
    # không việc nào có hạn ⇒ bỏ cột ngày, tên việc dùng cả bề ngang
    has_due = any(it.get("due") for it in items[:limit])
    for it in items[:limit]:
        d = date.fromisoformat(it["due"]) if it.get("due") else None
        late = d is not None and (d < TODAY or (d == TODAY and it.get("time") and it["time"] < f"{NOW:%H:%M}"))
        near = d is not None and (d - TODAY).days <= 0
        lab = "Overdue" if late else ("" if not d else (day_label(d) if (d - TODAY).days < 60 else f"{dm(d)} {d:%Y}"))
        c.text(M, c.y, lab, font(28, near), fill=BLACK if near else DARK)
        rt = it.get("time") if (it.get("time") and (d - TODAY).days <= 1) else (it.get("list") or "")
        rw = c.text(W - M, c.y + int(2 * S), rt, font(26, near), fill=BLACK if near else MID, right=True) if rt else 0
        x = M + int(210 * S) if has_due else M
        c.text(x, c.y, it["title"], font(30, near), maxw=W - M - rw - x - int(16 * S))
        c.y += rowh
    c.rule()


def draw_english(c):
    try:
        with open(os.path.join(HERE, "english.json"), encoding="utf-8") as f:
            phrases = json.load(f)
    except Exception:
        return
    en, _vi = phrases[TODAY.toordinal() % len(phrases)]
    y = H - int(108 * S)
    c.g.rectangle([c.M, y - int(14 * S), W - c.M, y - int(12 * S)], fill=LIGHT)
    c.text(c.M, y, f"“{en}”", font(28, True), maxw=W - 2 * c.M)
    # Dòng nghĩa tiếng Việt bỏ đi: chỗ đó Kindle in mức pin ("Battery xx%")


# ---------------- Chế độ bán hàng ----------------
def draw_business(c, snap):
    M, g = c.M, c.g
    mo = snap.get("month") or {}
    win = snap.get("windows") or {}

    # Hàng 1: Lãi tháng (số to) + thanh mục tiêu (đen = đạt, xám = thời gian tháng đã trôi)
    c.label(f"{TODAY:%B} profit", f"day {mo.get('day', '—')}/{mo.get('days_in_month', '—')}")
    top = c.y
    profit = mo.get("profit") or 0
    c.text(M, top - int(8 * S), money(profit), font(88, True))
    ch = pct_change(profit, mo.get("prev_profit_same_day"))
    sub = f"last month {money(mo.get('prev_profit'))}"
    if ch is not None:
        sub = f"{'▲' if ch >= 0 else '▼'} {abs(ch)}% vs same day · " + sub
    c.text(M, top + int(92 * S), sub, font(24), fill=DARK)
    tgt = mo.get("profit_target")
    rx = W * 0.47
    rw = W - M - rx
    tf = (mo.get("day") or 0) / (mo.get("days_in_month") or 30)
    if tgt:
        frac = profit / tgt if tgt else 0
        c.text(rx, top, f"Target {money(tgt)}", font(26, True))
        c.text(W - M, top, f"{round(frac * 100)}%", font(26, True), right=True)
        c.bar(rx, top + int(40 * S), rw, int(30 * S), frac, tf, ticks=4)
        need = max(0, tgt - profit)
        days_left = max(1, (mo.get("days_in_month") or 30) - (mo.get("day") or 0) + 1)
        c.text(rx, top + int(80 * S), f"{money(need)} to go · ~{money(need / days_left)}/day", font(24), fill=DARK)
    else:
        c.text(rx, top + int(10 * S), f"Revenue {money(mo.get('rev'))}", font(30, True))
        c.text(rx, top + int(52 * S), f"{mo.get('units', 0)} grinders sold", font(26), fill=DARK)
    c.y = top + int(132 * S)

    # Hàng 2: dòng tiền Ngày / 7 ngày / 28 ngày
    cols = [("Today", win.get("today") or {}), ("7 days", win.get("d7") or {}), ("28 days", win.get("d28") or {})]
    cw = (W - 2 * M) / 3
    for i, (name, d) in enumerate(cols):
        x = M + i * cw
        if i:
            g.line([x - int(12 * S), c.y, x - int(12 * S), c.y + int(100 * S)], fill=LIGHT, width=2)
        c.text(x, c.y, name, font(22), fill=MID)
        c.text(x, c.y + int(26 * S), money(d.get("rev") or 0), font(42, True))
        chg = pct_change(d.get("rev"), d.get("prev_rev"))
        t = "—" if chg is None else f"{'▲' if chg >= 0 else '▼'} {abs(chg)}% vs prior"
        c.text(x, c.y + int(76 * S), t, font(22), fill=DARK)
    c.y += int(112 * S)
    c.rule(2, 20)

    # Hàng 3: hàng đang về
    inc = snap.get("incoming") or []
    lead = snap.get("avg_lead_days")
    c.label(f"Incoming · {len(inc)} grinders", f"avg {_n(lead)} days" if lead else None)
    for u in inc[:4]:
        eta = date.fromisoformat(u["eta"]) if u.get("eta") else None
        late = u.get("late")
        left = f"{u['model']}" + (" · reserved" if u.get("reserved") else "")
        if eta:
            dd = (eta - TODAY).days
            right = f"{-dd} days late" if dd < 0 else ("arrives today" if dd == 0 else f"~{dd} days · {dm(eta)}")
        else:
            right = "—"
        if late:
            pw = g.textlength(right, font=font(24, True)) + int(24 * S)
            c.pill(W - M - pw, c.y - int(3 * S), right, font(24, True))
        else:
            pw = c.text(W - M, c.y, right, font(26), fill=DARK, right=True)
        c.text(M, c.y, left, font(28, bool(u.get("reserved"))), maxw=W - 2 * M - pw - int(20 * S))
        c.y += int(42 * S)
    if len(inc) > 4:
        c.text(M, c.y, f"+{len(inc) - 4} more", font(22), fill=MID)
        c.y += int(30 * S)
    c.y += int(4 * S)
    c.rule(2, 20)

    # Hàng 4: kho · lãi dự kiến · giá Goofish
    fx = (snap.get("fx") or {}).get("cny_vnd")
    c.label("Stock · profit/unit · Goofish", f"¥1 = {fmt_int(fx)}₫" if fx else None)
    gf = {x["model"]: x for x in (snap.get("goofish") or [])}
    stock = sorted(snap.get("stock") or [], key=lambda s: (s.get("sellable", 0) <= 0, s["model"]))
    xs = [M, W * 0.50, W * 0.66, W - M]
    for s in stock[:5]:
        sell = s.get("sellable", 0)
        c.text(M, c.y, s["model"], font(28, sell > 0), fill=BLACK if sell > 0 else MID, maxw=xs[1] - M - 10)
        stk = f"×{sell}" + (f" +{s['incoming']}" if s.get("incoming") else "")
        if sell <= 0:
            c.pill(xs[1] - int(10 * S), c.y - int(3 * S), "out", font(22, True))
        else:
            c.text(xs[1], c.y, stk, font(28, True))
        c.text(xs[2], c.y, money(s.get("exp_profit")) if s.get("exp_profit") else "", font(26), fill=DARK)
        gfx = gf.get(s["model"])
        if gfx and gfx.get("last_cny") is not None:
            last, prev = float(gfx["last_cny"]), gfx.get("prev_cny")
            arrow = ""
            if prev is not None and float(prev) != last:
                arrow = ("▲" if last > float(prev) else "▼") + f"{abs(last - float(prev)):.0f}"
            c.text(xs[3], c.y, f"¥{last:g} {arrow}".strip(), font(26), right=True)
        c.y += int(42 * S)
    od = snap.get("orders") or {}
    if od.get("cod_pending"):
        c.text(M, c.y + int(2 * S), f"COD pending: {money(od['cod_pending'])} ({od.get('cod_count', 0)} order{'' if od.get('cod_count', 0) == 1 else 's'})",
               font(26, True))
        c.y += int(38 * S)
    c.y += int(8 * S)
    g.rectangle([M, c.y, W - M, c.y + int(8 * S)], fill=BLACK)
    c.y += int(28 * S)


def fmt_int(v):
    return f"{float(v):,.0f}".replace(",", ".")


ZOOM_MAX = float(os.getenv("ZOOM_MAX", 1.4))   # phóng to tối đa khi ít thông tin
ZOOM_MIN = 0.82                                  # thu nhỏ tối đa để hiện đủ lịch trong HORIZON_DAYS ngày
FOOTER = 130                                     # phần câu tiếng Anh + "cập nhật" ở đáy (cỡ gốc)


def set_zoom(z):
    """Đổi hệ số phóng to: mọi cỡ chữ / khoảng cách đều nhân S nên chỉ cần đổi S và xoá cache font."""
    global S
    S = W / 1072 * z
    _fc.clear()


def compose(snap, w, a, evs, mode, extra=0, bottom=None):
    business = mode == "ban_hang"
    c = Canvas(extra)
    if business:
        draw_business(c, snap)
    draw_header(c)
    if not business:
        draw_coffee(c, snap.get("coffee_bar"))
        draw_claude(c, snap.get("claude_usage"))
    draw_weather(c, w, a, compact=business)
    if not business:
        draw_reminders(c, snap.get("reminders"))
    draw_english(c)
    draw_events(c, evs, bottom=H - int(FOOTER * S) if bottom is None else bottom)
    return c


def main():
    w, a, evs, snap = safe(weather), safe(aqi), safe(events, []), safe(snapshot, {}) or {}
    mode = os.getenv("MODE") or snap.get("mode", "thuong")

    # Ít thông tin ⇒ phóng to cho đầy màn hình: đo chiều cao nội dung ở cỡ gốc (không cắt lịch),
    # phóng to tới khi vừa (tối đa ZOOM_MAX), rồi chia đều chỗ trống còn lại vào các khoảng giữa khối.
    NOLIMIT = 10 ** 6
    z = 1.0
    set_zoom(z)
    c = compose(snap, w, a, evs, mode, bottom=NOLIMIT)
    if c.y < H - int(FOOTER * S):
        z = max(1.0, min(ZOOM_MAX, H / (c.y + FOOTER * S)))
        set_zoom(z)
        c = compose(snap, w, a, evs, mode, bottom=NOLIMIT)
        while z > 1.0 and c.y > H - int(FOOTER * S):   # chữ xuống dòng khi to ra ⇒ lùi dần cho vừa
            z = max(1.0, z - 0.03)
            set_zoom(z)
            c = compose(snap, w, a, evs, mode, bottom=NOLIMIT)
        spare = H - int(FOOTER * S) - c.y
        extra = max(0, spare // (c.rules + 1)) if spare > 0 else 0
        c = compose(snap, w, a, evs, mode, extra=extra)
    else:
        # Nhiều thông tin ⇒ thu nhỏ dần tới khi hiện đủ lịch (màn bán hàng giữ cỡ gốc, lịch thừa ghi "+N more")
        while mode != "ban_hang" and z > ZOOM_MIN and c.y > H - int(FOOTER * S):
            z = max(ZOOM_MIN, z - 0.02)
            set_zoom(z)
            c = compose(snap, w, a, evs, mode, bottom=NOLIMIT)
        if c.y > H - int(FOOTER * S) and mode == "ban_hang":
            z = 1.0
            set_zoom(z)
        spare = H - int(FOOTER * S) - c.y
        c = compose(snap, w, a, evs, mode, extra=max(0, spare // (c.rules + 1)))
    print(f"Phóng to ×{z:.2f} · lịch {HORIZON_DAYS} ngày tới: {len(evs)}")

    c.text(W - c.M, H - int(34 * S), f"updated {NOW:%H:%M}", font(20), fill=LIGHT, right=True)
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    c.img.save(OUT, optimize=True)
    rm, cu = snap.get("reminders") or {}, snap.get("claude_usage") or {}
    print(f"Đã lưu {OUT} – chế độ {mode} · dữ liệu app: {'có' if snap else 'KHÔNG (token sai / lỗi mạng?)'}"
          f" · nhắc việc: {len(rm.get('items') or []) if rm else 'chưa gửi'}"
          f"{' (gửi lúc ' + rm['updated_at'][:16] + ' UTC)' if rm.get('updated_at') else ''}"
          f" · Claude: {'có' if cu else 'chưa gửi'}")


if __name__ == "__main__":
    main()
