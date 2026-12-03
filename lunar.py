"""Âm lịch Việt Nam (thuật toán Hồ Ngọc Đức, múi giờ +7)."""
import math
from datetime import date, timedelta

PI = math.pi
TZ = 7


def jd_from_date(dd, mm, yy):
    a = (14 - mm) // 12
    y = yy + 4800 - a
    m = mm + 12 * a - 3
    jd = dd + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    if jd < 2299161:
        jd = dd + (153 * m + 2) // 5 + 365 * y + y // 4 - 32083
    return jd


def new_moon_day(k, tz=TZ):
    T = k / 1236.85
    T2, T3 = T * T, T * T * T
    dr = PI / 180
    jd1 = 2415020.75933 + 29.53058868 * k + 0.0001178 * T2 - 0.000000155 * T3
    jd1 += 0.00033 * math.sin((166.56 + 132.87 * T - 0.009173 * T2) * dr)
    M = 359.2242 + 29.10535608 * k - 0.0000333 * T2 - 0.00000347 * T3
    Mpr = 306.0253 + 385.81691806 * k + 0.0107306 * T2 + 0.00001236 * T3
    F = 21.2964 + 390.67050646 * k - 0.0016528 * T2 - 0.00000239 * T3
    C1 = (0.1734 - 0.000393 * T) * math.sin(M * dr) + 0.0021 * math.sin(2 * dr * M)
    C1 = C1 - 0.4068 * math.sin(Mpr * dr) + 0.0161 * math.sin(dr * 2 * Mpr)
    C1 = C1 - 0.0004 * math.sin(dr * 3 * Mpr)
    C1 = C1 + 0.0104 * math.sin(dr * 2 * F) - 0.0051 * math.sin(dr * (M + Mpr))
    C1 = C1 - 0.0074 * math.sin(dr * (M - Mpr)) + 0.0004 * math.sin(dr * (2 * F + M))
    C1 = C1 - 0.0004 * math.sin(dr * (2 * F - M)) - 0.0006 * math.sin(dr * (2 * F + Mpr))
    C1 = C1 + 0.0010 * math.sin(dr * (2 * F - Mpr)) + 0.0005 * math.sin(dr * (2 * Mpr + M))
    if T < -11:
        deltat = 0.001 + 0.000839 * T + 0.0002261 * T2 - 0.00000845 * T3 - 0.000000081 * T * T3
    else:
        deltat = -0.000278 + 0.000265 * T + 0.000262 * T2
    return math.floor(jd1 + C1 - deltat + 0.5 + tz / 24)


def sun_longitude(jdn, tz=TZ):
    T = (jdn - 2451545.5 - tz / 24) / 36525
    T2 = T * T
    dr = PI / 180
    M = 357.52910 + 35999.05030 * T - 0.0001559 * T2 - 0.00000048 * T * T2
    L0 = 280.46645 + 36000.76983 * T + 0.0003032 * T2
    DL = (1.914600 - 0.004817 * T - 0.000014 * T2) * math.sin(dr * M)
    DL += (0.019993 - 0.000101 * T) * math.sin(dr * 2 * M) + 0.000290 * math.sin(dr * 3 * M)
    L = (L0 + DL) * dr
    L = L - PI * 2 * math.floor(L / (PI * 2))
    return math.floor(L / PI * 6)


def lunar_month11(yy, tz=TZ):
    off = jd_from_date(31, 12, yy) - 2415021
    k = math.floor(off / 29.530588853)
    nm = new_moon_day(k, tz)
    if sun_longitude(nm, tz) >= 9:
        nm = new_moon_day(k - 1, tz)
    return nm


def leap_month_offset(a11, tz=TZ):
    k = math.floor((a11 - 2415021.076998695) / 29.530588853 + 0.5)
    i = 1
    arc = sun_longitude(new_moon_day(k + i, tz), tz)
    while True:
        last = arc
        i += 1
        arc = sun_longitude(new_moon_day(k + i, tz), tz)
        if arc == last or i >= 14:
            break
    return i - 1


def solar_to_lunar(d: date, tz=TZ):
    """Trả về (ngày, tháng, năm, nhuận) âm lịch."""
    dd, mm, yy = d.day, d.month, d.year
    day_number = jd_from_date(dd, mm, yy)
    k = math.floor((day_number - 2415021.076998695) / 29.530588853)
    month_start = new_moon_day(k + 1, tz)
    if month_start > day_number:
        month_start = new_moon_day(k, tz)
    a11 = lunar_month11(yy, tz)
    b11 = a11
    if a11 >= month_start:
        lunar_year = yy
        a11 = lunar_month11(yy - 1, tz)
    else:
        lunar_year = yy + 1
        b11 = lunar_month11(yy + 1, tz)
    lunar_day = day_number - month_start + 1
    diff = math.floor((month_start - a11) / 29)
    leap = False
    lunar_month = diff + 11
    if b11 - a11 > 365:
        leap_diff = leap_month_offset(a11, tz)
        if diff >= leap_diff:
            lunar_month = diff + 10
            if diff == leap_diff:
                leap = True
    if lunar_month > 12:
        lunar_month -= 12
    if lunar_month >= 11 and diff < 4:
        lunar_year -= 1
    return lunar_day, lunar_month, lunar_year, leap


CAN = ["Giáp", "Ất", "Bính", "Đinh", "Mậu", "Kỷ", "Canh", "Tân", "Nhâm", "Quý"]
CHI = ["Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi"]


def can_chi_year(y):
    return f"{CAN[(y + 6) % 10]} {CHI[(y + 8) % 12]}"


def days_to_tet(today: date):
    """Số ngày tới mùng 1 Tết kế tiếp (0 nếu hôm nay là mùng 1)."""
    for i in range(0, 400):
        d = today + timedelta(days=i)
        ld, lm, _, leap = solar_to_lunar(d)
        if ld == 1 and lm == 1 and not leap:
            return i, d
    return None, None


def lunar_year_table(year_from, year_to):
    """{(năm_âm, tháng, ngày): date} cho các tháng KHÔNG nhuận, kèm số ngày mỗi tháng."""
    table, month_len = {}, {}
    d = date(year_from, 1, 1)
    end = date(year_to + 1, 3, 1)
    while d < end:
        ld, lm, ly, leap = solar_to_lunar(d)
        if not leap:
            table[(ly, lm, ld)] = d
            month_len[(ly, lm)] = max(month_len.get((ly, lm), 0), ld)
        d += timedelta(days=1)
    return table, month_len


def lunar_to_solar(table, month_len, ly, lm, ld):
    """Đổi âm -> dương; tháng thiếu (29 ngày) thì ngày 30 lùi về 29."""
    n = month_len.get((ly, lm))
    if n is None:
        return None
    return table.get((ly, lm, min(ld, n)))


def day_can_chi(d: date):
    jd = jd_from_date(d.day, d.month, d.year)
    return f"{CAN[(jd + 9) % 10]} {CHI[(jd + 1) % 12]}"


# Bảng giờ hoàng đạo theo chi của ngày (Tý/Ngọ, Sửu/Mùi, Dần/Thân, Mão/Dậu, Thìn/Tuất, Tỵ/Hợi)
_GIO_HD = ["110100101100", "001101001011", "110011010010",
           "101100110100", "001011001101", "010010110011"]


def gio_hoang_dao(d: date):
    """[(tên chi, giờ bắt đầu, giờ kết thúc)] – ví dụ ('Thìn', 7, 9)."""
    jd = jd_from_date(d.day, d.month, d.year)
    mask = _GIO_HD[((jd + 1) % 12) % 6]
    return [(CHI[i], (i * 2 + 23) % 24, (i * 2 + 1) % 24) for i, c in enumerate(mask) if c == "1"]
