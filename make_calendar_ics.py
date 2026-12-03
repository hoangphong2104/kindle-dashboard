"""Tạo file .ics gồm ngày lễ Việt Nam (âm + dương) và ngày giỗ, từ năm nay đến 2100.

Ngày giỗ ghi trong gio.csv:  Tên,Ngày âm,Tháng âm   (ví dụ:  Giỗ ông nội,12,3)
Quy tắc đặc biệt:            Tên,CN_DAU,Tháng âm  = Chủ nhật đầu tiên của tháng âm đó
                             (ví dụ: Chạp họ,CN_DAU,12)
Chạy:  python make_calendar_ics.py  ->  ngay_le_va_gio.ics  (import vào Google Calendar)
"""
import csv
import os
import uuid
from datetime import date, timedelta

from lunar import lunar_to_solar, lunar_year_table

START, END = date.today().year, 2100

LUNAR_HOLIDAYS = [  # (tên, ngày, tháng âm)
    ("Tết Nguyên Đán (mùng 1)", 1, 1), ("Mùng 2 Tết", 2, 1), ("Mùng 3 Tết", 3, 1),
    ("Rằm tháng Giêng", 15, 1), ("Giỗ Tổ Hùng Vương", 10, 3), ("Phật Đản", 15, 4),
    ("Tết Đoan Ngọ", 5, 5), ("Lễ Vu Lan", 15, 7), ("Tết Trung Thu", 15, 8),
    ("Ông Công Ông Táo", 23, 12),
]
SOLAR_HOLIDAYS = [  # (tên, ngày, tháng) – lặp hằng năm
    ("Tết Dương lịch", 1, 1), ("Valentine", 14, 2), ("Quốc tế Phụ nữ", 8, 3),
    ("Giải phóng miền Nam", 30, 4), ("Quốc tế Lao động", 1, 5), ("Quốc khánh", 2, 9),
    ("Phụ nữ Việt Nam", 20, 10), ("Nhà giáo Việt Nam", 20, 11), ("Giáng sinh", 25, 12),
]

NS = uuid.UUID("6f0c1c1e-0000-4000-8000-6b696e646c65")


def esc(s):
    return s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")


def vevent(name, d, rrule=None, desc=""):
    uid = uuid.uuid5(NS, f"{name}|{d if not rrule else 'yearly'}")
    lines = ["BEGIN:VEVENT", f"UID:{uid}@kindle-dashboard", "DTSTAMP:20260101T000000Z",
             f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}",
             f"SUMMARY:{esc(name)}", "TRANSP:TRANSPARENT"]
    if rrule:
        lines.append(f"RRULE:{rrule}")
    if desc:
        lines.append(f"DESCRIPTION:{esc(desc)}")
    lines.append("END:VEVENT")
    return lines


def main():
    gio = []
    if os.path.exists("gio.csv"):
        with open("gio.csv", encoding="utf-8-sig") as f:
            for row in csv.reader(f):
                if len(row) >= 3 and row[2].strip().isdigit():
                    day = row[1].strip().upper()
                    if day.isdigit() or day == "CN_DAU":
                        gio.append((row[0].strip(), int(day) if day.isdigit() else day, int(row[2])))

    table, mlen = lunar_year_table(START - 1, END + 1)
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//kindle-dashboard//VI",
           "CALSCALE:GREGORIAN", "X-WR-CALNAME:Ngày lễ & giỗ", "X-WR-TIMEZONE:Asia/Ho_Chi_Minh"]
    n = 0
    for name, dd, mm in SOLAR_HOLIDAYS:
        out += vevent(name, date(START, mm, dd), rrule="FREQ=YEARLY")
        n += 1
    for y in range(START, END + 1):
        for name, ld, lm in LUNAR_HOLIDAYS + gio:
            if ld == "CN_DAU":  # Chủ nhật đầu tiên của tháng âm lm
                d = next((lunar_to_solar(table, mlen, y, lm, k) for k in range(1, 8)
                          if (x := lunar_to_solar(table, mlen, y, lm, k)) and x.weekday() == 6), None)
                desc = f"Chủ nhật đầu tháng {lm} âm lịch"
            else:
                d = lunar_to_solar(table, mlen, y, lm, ld)
                desc = f"{ld}/{lm} âm lịch"
            if d:
                out += vevent(name, d, desc=desc)
                n += 1
        tet = lunar_to_solar(table, mlen, y, 1, 1)
        if tet:
            out += vevent("Giao thừa", tet - timedelta(days=1))
            n += 1
    out.append("END:VCALENDAR")
    with open("ngay_le_va_gio.ics", "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(out) + "\r\n")
    print(f"Đã tạo ngay_le_va_gio.ics: {n} sự kiện, {START}–{END}, {len(gio)} ngày giỗ")


if __name__ == "__main__":
    main()
