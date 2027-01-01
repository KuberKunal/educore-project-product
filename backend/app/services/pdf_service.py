"""
EduCore SaaS ERP - Lightweight Pure-Python PDF Generator
Produces standard PDF 1.4 documents for academic report cards and fee payment receipts
with zero heavy C-library dependencies.
"""

from typing import List


def _escape_pdf_text(text: str) -> str:
    ascii_safe = (text or "").encode("latin-1", "replace").decode("latin-1")
    return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def render_document_pdf(title: str, subtitle: str, lines: List[str]) -> bytes:
    """Render a clean multi-line A4 PDF document."""
    # Paginate conservatively (~42 lines per page)
    lines_per_page = 40
    chunks = [lines[i : i + lines_per_page] for i in range(0, max(1, len(lines)), lines_per_page)]
    if not chunks:
        chunks = [[]]

    objects: List[bytes] = []

    # 1: Catalog, 2: Pages placeholder, 3: Helvetica, 4: Helvetica-Bold
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(b"")  # filled after page count known
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    page_obj_ids: List[int] = []
    for page_idx, chunk in enumerate(chunks):
        cmds: List[str] = ["BT"]
        if page_idx == 0:
            cmds.append("/F2 16 Tf 50 790 Td (" + _escape_pdf_text(title) + ") Tj")
            cmds.append("/F1 10 Tf 0 -20 Td (" + _escape_pdf_text(subtitle) + ") Tj")
            cmds.append("0 -18 Td (------------------------------------------------------------------------------------------) Tj")
            y_step = -16
        else:
            cmds.append("/F2 11 Tf 50 790 Td (" + _escape_pdf_text(f"{title} (Page {page_idx + 1})") + ") Tj")
            y_step = -20

        cmds.append("/F1 10 Tf")
        for line in chunk:
            cmds.append(f"0 {y_step} Td (" + _escape_pdf_text(line) + ") Tj")
            y_step = -15
        cmds.append("ET")

        stream_bytes = "\n".join(cmds).encode("latin-1")
        content_obj_id = len(objects) + 1
        objects.append(f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii") + stream_bytes + b"\nendstream")

        page_obj_id = len(objects) + 1
        page_obj_ids.append(page_obj_id)
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {content_obj_id} 0 R >>".encode("ascii")
        )

    kids = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_obj_ids)} >>".encode("ascii")

    # Assemble PDF with accurate byte offsets
    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{idx} 0 obj\n".encode("ascii"))
        buf.extend(obj)
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(buf)
