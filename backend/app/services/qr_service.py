import io

import qrcode

from ..config import settings


def table_qr_url(table_number: int) -> str:
    base = settings.PUBLIC_BASE_URL.rstrip("/")
    return f"{base}/t/{table_number}"


def generate_qr_png_bytes(data: str) -> bytes:
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
