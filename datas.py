"""Heurísticas de data e localização do revisor."""

import re
import datetime


def value(d, keys):
    for k in keys:
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def clean_date(s):
    try:
        return datetime.date.fromisoformat(s[:10].replace(":", "-")).isoformat()
    except (ValueError, TypeError, AttributeError):
        return ""


def title_date(title):
    match = re.search(
        r"(?<!\d)((?:19|20)\d{2})[ ._-]?(\d\d)[ ._-]?(\d\d)(?!\d)(?:[ T._-]+(\d\d)[ .:_-]?(\d\d)(?:[ .:_-]?(\d\d))?(?!\d))?",
        title,
    )
    if not match:
        return "", ""
    y, m, d, H, M, S = match.groups()
    day = clean_date("-".join((y, m, d)))
    time = ""
    if day and H and M:
        try:
            time = datetime.time(int(H), int(M), int(S or 0)).isoformat(
                timespec="seconds" if S else "minutes"
            )
        except ValueError:
            pass
    return day, time


def pair(a, b):
    try:
        lat, lon = float(a), float(b)
    except (ValueError, TypeError):
        return None
    if not (abs(lat) <= 90 and abs(lon) <= 180 and (lat or lon)):
        return None
    return [round(lat, 6), round(lon, 6)]


def location(tags, tracks):
    point = None
    for name in (
        "Composite",
        "GPS",
        "Keys",
        "UserData",
        "ItemList",
        "QuickTime",
        "XMP-exif",
        "H264",
        "Track3",
    ):
        a, b = tags.get(name + ":GPSLatitude"), tags.get(name + ":GPSLongitude")
        point = pair(a, b)
        if point:
            if name == "GPS":
                if str(tags.get("GPS:GPSLatitudeRef", "")).upper().startswith("S"):
                    point[0] = -abs(point[0])
                if str(tags.get("GPS:GPSLongitudeRef", "")).upper().startswith("W"):
                    point[1] = -abs(point[1])
            break
    if not point:
        for k, v in tags.items():
            if k.endswith((":GPSPosition", ":GPSCoordinates", ":LocationISO6709")):
                m = re.match(
                    r"\s*([+-]?\d{1,2}(?:\.\d+)?)\s*[, ]?\s*([+-]?\d{1,3}(?:\.\d+)?)",
                    str(v),
                )
                if m:
                    point = pair(*m.groups())
                    if point:
                        break
    if not point and tracks.get("first"):
        point = pair(*tracks["first"][0])
    recorded = value(
        tags,
        [
            "Keys:LocationName",
            "UserData:LocationName",
            "ItemList:LocationName",
            "XMP-iptcCore:Location",
            "XMP-photoshop:City",
            "IPTC:Sub-location",
            "IPTC:City",
            "QuickTime:LocationName",
        ],
    )
    nearest = (
        value(tags, ["Composite:GeolocationCity", "ExifTool:GeolocationCity"])
        if point
        else ""
    )
    region = value(tags, ["Composite:GeolocationRegion", "ExifTool:GeolocationRegion"])
    if not recorded and not point:
        return None
    place = {"nome": recorded, "gps": point}
    if nearest and not recorded:
        place["proximidade"] = ", ".join(filter(None, [nearest, region]))
    return place
