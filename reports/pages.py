"""Hujjat sahifalarini brauzerda (A4) ko'rsatish uchun tayyorlash — talaba, tyutor va dekan uchun umumiy."""
from .docgen import _image_layout, _image_size_cm, fits_one_page
from .marks import entry_mark, qr_data_uri


def build_pages(entries):
    pages = []
    for e in entries:
        imgs = [im for im in e.images.all() if im.image]
        rows = []
        w = h = 0
        if imgs:
            layout, max_w = _image_layout(len(imgs))
            w, h = _image_size_cm(e, layout, max_w)
            start = 0
            for n in layout:
                rows.append(imgs[start:start + n])
                start += n
        mark = entry_mark(e)
        pages.append({
            "entry": e,
            "paragraphs": [x.strip() for x in e.summary.replace("\r", "").split("\n") if x.strip()],
            "rows": rows,
            "img_w": f"{w:.2f}",
            "img_h": f"{h:.2f}",
            "fits": fits_one_page(e, len(imgs)),
            "mark": mark,
            "qr": qr_data_uri(mark.url) if mark and mark.approved else "",
        })
    return pages
