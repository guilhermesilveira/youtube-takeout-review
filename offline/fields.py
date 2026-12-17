"""Datas e locais opcionais a partir de títulos, campos do ExifTool e GPS de trilhas CAMM."""

import re
from datas import clean_date, location, title_date, value


def fields(r, tags, tracks):
    name_day, name_time = title_date(r["title"])
    camera = value(
        tags,
        [
            "ExifIFD:DateTimeOriginal",
            "XMP-exif:DateTimeOriginal",
            "H264:DateTimeOriginal",
            "Keys:CreationDate",
            "UserData:DateTimeOriginal",
            "QuickTime:DateTimeOriginal",
        ],
    )
    camera_day = clean_date(camera)
    creation = clean_date(tags.get("QuickTime:CreateDate"))
    photo = clean_date(r.get("date")) if r.get("existing") else ""
    partial = (
        re.search(r"(?<!\d)((?:19|20)\d\d)(?!\d)", r["title"]) if not name_day else None
    )
    year = partial.group(1) if partial else ""
    day, source, time = "", "", ""
    if camera_day:
        day, source, time = (
            camera_day,
            ("EXIF" if "ExifIFD:DateTimeOriginal" in tags else "Câmera"),
            camera[11:19],
        )
    elif name_day:
        day, source, time = name_day, "Título", name_time
    elif photo and photo != r.get("sent"):
        day, source = photo, "Estimativa no Fotos"
    info = dict(
        date=day,
        source=source,
        time=time,
        fileDate=creation,
        photoDate=photo,
        titleYear=year,
        location=location(tags, tracks),
    )
    if name_day and camera_day and name_day != camera_day:
        info["titleDate"] = name_day
    if year and creation and creation[:4] != year:
        info["differentYear"] = True
    if name_day and creation and name_day[:4] != creation[:4]:
        info["differentYear"] = True
    return {k: v for k, v in info.items() if v}
