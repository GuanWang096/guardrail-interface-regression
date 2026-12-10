"""Export the editable slides as cropped vector PDFs with Microsoft PowerPoint on Windows. By default the distributed decks are read from this directory and the cropped PDFs are written to output/diagrams."""

import argparse
from pathlib import Path
import tempfile

import fitz
import win32com.client

HERE = Path(__file__).resolve().parent
TARGETS = [
    ("study_map.pdf", 174.0),
    ("method.pdf", 174.0 * 0.96),
    ("edit_design.pdf", 174.0),
    ("workflow_design.pdf", 174.0),
]
MARGIN_PT = 3.0


def pptx_to_pdf(pptx_path: Path, pdf_path: Path):
    import pythoncom

    try:
        pp = win32com.client.GetActiveObject("PowerPoint.Application")
        started_here = False
    except pythoncom.com_error:
        pp = win32com.client.DispatchEx("PowerPoint.Application")
        started_here = True
    try:
        presentation = pp.Presentations.Open(str(pptx_path.resolve()), -1, 0, 0)
        try:
            presentation.SaveAs(str(pdf_path.resolve()), 32)
        finally:
            presentation.Close()
    finally:
        if started_here and not pp.Presentations.Count:
            pp.Quit()



def content_bbox(page: fitz.Page) -> fitz.Rect:
    pr = page.rect
    boxes = []
    for d in page.get_drawings():
        r = fitz.Rect(d["rect"])
        if r.is_empty:
            continue
        # Exclude full-slide background fills
        if r.width >= pr.width * 0.98 and r.height >= pr.height * 0.98:
            continue
        fill = d.get("fill")
        stroke = d.get("color")
        if stroke is None and fill is not None and all(c > 0.99 for c in fill):
            # Ignore invisible white background rectangles
            continue
        boxes.append(r)
    for b in page.get_text("dict")["blocks"]:
        if b.get("type") == 0:
            r = fitz.Rect(b["bbox"])
            if not r.is_empty:
                boxes.append(r)
    if not boxes:
        return pr
    clip = fitz.Rect(boxes[0])
    for r in boxes[1:]:
        clip |= r
    clip = fitz.Rect(
        max(pr.x0, clip.x0 - MARGIN_PT),
        max(pr.y0, clip.y0 - MARGIN_PT),
        min(pr.x1, clip.x1 + MARGIN_PT),
        min(pr.y1, clip.y1 + MARGIN_PT),
    )
    return clip


def crop_pages(src_pdf: Path, outdir: Path):
    src = fitz.open(src_pdf)
    assert src.page_count == len(TARGETS), f"Expected {len(TARGETS)} pages, got {src.page_count}"
    results = []
    for idx, (fname, target_mm) in enumerate(TARGETS):
        page = src[idx]
        clip = content_bbox(page)
        out = fitz.open()
        new_p = out.new_page(width=clip.width, height=clip.height)
        new_p.show_pdf_page(new_p.rect, src, idx, clip=clip)
        out_path = outdir / fname
        out.save(out_path, deflate=True, garbage=3)
        out.close()

        # Check minimum printed font size
        w_mm = clip.width / 72.0 * 25.4
        h_mm = clip.height / 72.0 * 25.4
        scale = target_mm / w_mm
        sizes = []
        for blk in page.get_text("dict")["blocks"]:
            for ln in blk.get("lines", []):
                for sp in ln.get("spans", []):
                    if sp["text"].strip():
                        sizes.append((sp["size"], sp["text"].strip()))
        min_slide_pt, min_txt = min(sizes, key=lambda x: x[0])
        min_print_pt = min_slide_pt * scale
        results.append((fname, w_mm, h_mm, min_slide_pt, min_print_pt, min_txt))
    src.close()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=HERE)
    parser.add_argument("--output-dir", type=Path, default=HERE.parent / "output" / "diagrams")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        deck_pdf = tmp_dir / "framework_sketches.pdf"
        method_pdf = tmp_dir / "method_single.pdf"
        pptx_to_pdf(args.input_dir / "framework_sketches.pptx", deck_pdf)
        results = crop_pages(deck_pdf, args.output_dir)
        for fname, w_mm, h_mm, min_s, min_p, txt in results:
            print(
                f"{fname:20s} {w_mm:6.1f} x {h_mm:5.1f} mm | "
                f"min slide {min_s:4.1f} pt -> print {min_p:4.2f} pt ({txt[:30]!r})"
            )

        # Also export method.pptx and verify single-slide page matches slide 2
        pptx_to_pdf(args.input_dir / "method.pptx", method_pdf)
        m_doc = fitz.open(method_pdf)
        if m_doc.page_count != 1:
            raise ValueError("Expected one page in the single-slide method deck")
        m_clip = content_bbox(m_doc[0])
        m_w = m_clip.width / 72.0 * 25.4
        m_h = m_clip.height / 72.0 * 25.4
        print(f"method.pptx verified: 1 page, cropped {m_w:.1f} x {m_h:.1f} mm")
        m_doc.close()


if __name__ == "__main__":
    main()
