#!/usr/bin/env python3
"""
DOCX to HTML converter
- Reads .docx files from ./docx-pages
- Writes .html files to ./html-pages
- Extracts embedded images to ./html-pages/images and rewrites <img src> accordingly

Usage:
  python convert_docx_to_html.py

Optional args:
  python convert_docx_to_html.py --input ./docx-pages --output ./html-pages --clean

Requires: mammoth (pip install -r requirements.txt)
"""
from __future__ import annotations
import argparse
import os
import sys
import uuid
from pathlib import Path
import mimetypes
import json

try:
    import mammoth
except ImportError as e:
    print("Missing dependency 'mammoth'. Run: pip install -r requirements.txt", file=sys.stderr)
    raise


def ensure_dirs(out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    images_dir = out_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    return out_dir, images_dir


def ext_from_mime(content_type: str) -> str:
    # Map common Office media content types to usable extensions
    mapping = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
        "image/bmp": ".bmp",
        "image/tiff": ".tif",
        "image/x-wmf": ".wmf",
        "image/svg+xml": ".svg",
        # Fallbacks
        "application/octet-stream": "",
    }
    if content_type in mapping:
        return mapping[content_type]
    # Try best-effort using mimetypes
    guess = mimetypes.guess_extension(content_type) or ""
    return guess


def make_image_converter(images_dir: Path, images_rel: str):
    """Return a mammoth images.img_element callback that writes images to disk and sets relative src."""
    def convert_image(image):
        # image has attributes like content_type and open() returning a binary stream
        content_type = getattr(image, "content_type", None) or getattr(image, "contentType", None) or "application/octet-stream"
        ext = ext_from_mime(content_type) or ""
        filename = f"img-{uuid.uuid4().hex}{ext}"
        dest_path = images_dir / filename
        # Write bytes
        open_method = getattr(image, "open", None)
        if callable(open_method):
            with image.open() as image_bytes:
                data = image_bytes.read()
        else:
            # Fallback if API differs
            data = getattr(image, "blob", None) or getattr(image, "data", None)
            if data is None:
                # Last resort: try read()
                read = getattr(image, "read", None)
                data = read() if callable(read) else b""
        with open(dest_path, "wb") as f:
            f.write(data)
        # Return attributes for the <img> tag
        return {"src": f"{images_rel}/{filename}"}

    return mammoth.images.img_element(convert_image)


def convert_one(docx_path: Path, out_dir: Path, images_dir: Path, add_navbar: bool = False) -> Path:
    images_rel = os.path.relpath(images_dir, out_dir)
    image_converter = make_image_converter(images_dir, images_rel)
    with open(docx_path, "rb") as docx_file:
        result = mammoth.convert_to_html(docx_file, convert_image=image_converter)
    html = result.value  # The generated HTML
    warnings = result.messages or []

    out_file = out_dir / (docx_path.stem + ".html")

    # Minimal wrapper with UTF-8 and a simple style reset. Optionally inject a small navbar.
    navbar_css = """
/* navbar injected by converter */
.site-nav{background:#f8f9fb;border-bottom:1px solid #e5e7eb;padding:.5rem 1rem;margin:-2rem -2rem 1.25rem;position:sticky;top:0;z-index:1000}
.site-nav .nav-inner{max-width:60rem;margin:0 auto;display:flex;align-items:center;gap:1rem}
.site-nav a.logo{font-weight:700;color:#111;text-decoration:none}
.site-nav .nav-right{margin-left:auto}
.site-nav .nav-button{background:#0366d6;color:#fff;padding:0.35rem 0.6rem;border-radius:6px;text-decoration:none;font-size:0.95rem}
"""

    navbar_html = """
  <header class=\"site-nav\" role=\"navigation\">\n    <div class=\"nav-inner\">\n      <a class=\"logo\" href=\"index.html\">DOCX to HTML Converter</a>\n      <div class=\"nav-right\">\n        <a class=\"nav-button\" href=\"index.html\">Home</a>\n      </div>\n    </div>\n  </header>\n"""

    extra_style = navbar_css if add_navbar else ""
    extra_header = navbar_html if add_navbar else ""

    # Build HTML document
    html_doc = f"""<!DOCTYPE html>
<html lang=\"en\">\n<head>\n  <meta charset=\"utf-8\" />\n  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />\n  <title>{docx_path.stem}</title>\n  <style>\n    body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;line-height:1.5;margin:2rem;}}\n    img{{max-width:100%;height:auto;}}\n    table{{border-collapse:collapse;}}\n    table, th, td{{border:1px solid #ddd;}}\n    th, td{{padding:0.5rem;}}\n{extra_style}\n  </style>\n</head>\n<body>\n{extra_header}\n{html}\n</body>\n</html>\n"""
    out_file.write_text(html_doc, encoding="utf-8")

    if warnings:
        print(f"[WARN] {docx_path.name}: {len(warnings)} message(s)")
        for m in warnings:
            print(f"  - {m}")
    else:
        print(f"[OK] Converted {docx_path.name} -> {out_file.relative_to(out_dir.parent)}")

    return out_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert .docx files to HTML with images extracted.")
    parser.add_argument("--input", "-i", type=Path, default=Path("./docx-pages"), help="Input folder containing .docx files")
    parser.add_argument("--output", "-o", type=Path, default=Path("./html-pages"), help="Output folder for .html files")
    parser.add_argument("--clean", action="store_true", help="Clean output HTML files before converting (keeps images folder)")
    # Navbar is enabled by default. Use --no-navbar to disable injection when desired.
    parser.add_argument("--no-navbar", action="store_true", help="Disable injecting the navbar (enabled by default)")
    args = parser.parse_args(argv)

    in_dir: Path = args.input.resolve()
    out_dir: Path = args.output.resolve()
    out_dir, images_dir = ensure_dirs(out_dir)

    if args.clean:
        # Remove existing HTML files in output (not images)
        removed = 0
        for p in out_dir.glob("*.html"):
            p.unlink(missing_ok=True)
            removed += 1
        print(f"[CLEAN] Removed {removed} HTML file(s) from {out_dir}")

    if not in_dir.exists():
        print(f"[INFO] Input dir {in_dir} does not exist. Creating it.")
        in_dir.mkdir(parents=True, exist_ok=True)

    docx_files = sorted(in_dir.glob("*.docx"))
    if not docx_files:
        print(f"[INFO] No .docx files found in {in_dir}. Drop files there and re-run.")
        return 0

    converted = 0
    for docx_path in docx_files:
        try:
            # Inject navbar by default; allow disabling with --no-navbar
            convert_one(docx_path, out_dir, images_dir, add_navbar=not bool(getattr(args, "no_navbar", False)))
            converted += 1
        except Exception as e:
            print(f"[ERROR] Failed to convert {docx_path.name}: {e}", file=sys.stderr)
    # After conversion, write a pages.json listing HTML files in the output directory
    try:
        pages = []
        for p in sorted(out_dir.glob("*.html")):
            # Exclude the index page itself from the generated list
            if p.name == "index.html":
                continue
            pages.append({
                "filename": p.name,
                "title": p.stem,
                "modified": int(p.stat().st_mtime),
            })
        pages_json = out_dir / "pages.json"
        with open(pages_json, "w", encoding="utf-8") as f:
            json.dump(pages, f, ensure_ascii=False, indent=2)
        print(f"[INFO] Wrote pages list to {pages_json.relative_to(out_dir.parent)}")
    except Exception as e:
        print(f"[WARN] Failed to write pages.json: {e}")

    print(f"[DONE] Converted {converted}/{len(docx_files)} file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
