import os
import sys
import json
import fitz  # PyMuPDF
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

def analyze_and_render_pdfs(raw_dir: str = "data/raw", output_dir: str = "data/interim_markdown"):
    """
    Scans PDF files in raw_dir, classifies each page as SCANNED or VECTOR,
    and renders SCANNED pages to 300 DPI images for VLM OCR processing.
    """
    raw_path = Path(raw_dir)
    out_path = Path(output_dir)
    img_base_dir = out_path / "page_images"
    img_base_dir.mkdir(parents=True, exist_ok=True)

    pdf_files = list(raw_path.glob("**/*.pdf")) + list(raw_path.glob("**/*.PDF"))
    # Remove duplicates if any (due to case sensitivity on some systems)
    pdf_files = list(set(pdf_files))

    print(f"Found {len(pdf_files)} PDF files to analyze.")

    manifest = {}

    for pdf_path in pdf_files:
        doc_key = pdf_path.stem
        rel_path = str(pdf_path.relative_to(raw_path))
        print(f"\nAnalyzing: {rel_path}")

        try:
            doc = fitz.open(pdf_path)
        except Exception as e:
            print(f"Error opening {pdf_path}: {e}")
            continue

        doc_manifest = {
            "file_name": pdf_path.name,
            "rel_path": rel_path,
            "total_pages": len(doc),
            "scanned_pages": [],
            "vector_pages": [],
            "page_details": []
        }

        doc_img_dir = img_base_dir / doc_key
        doc_img_dir.mkdir(parents=True, exist_ok=True)

        for page_idx in range(len(doc)):
            page = doc[page_idx]
            page_num = page_idx + 1
            text = page.get_text()
            clean_text = text.strip()

            # Classify page: < 50 characters is considered scanned / image page
            is_scanned = len(clean_text) < 50

            img_path_str = None
            if is_scanned:
                doc_manifest["scanned_pages"].append(page_num)
                # Render 300 DPI image (zoom factor 300/72 = 4.1667)
                zoom = 300 / 72
                mat = fitz.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=mat)
                img_file = doc_img_dir / f"page_{page_num:03d}.png"
                pix.save(str(img_file))
                img_path_str = str(img_file.relative_to(out_path))
            else:
                doc_manifest["vector_pages"].append(page_num)

            doc_manifest["page_details"].append({
                "page_num": page_num,
                "text_length": len(clean_text),
                "is_scanned": is_scanned,
                "image_path": img_path_str
            })

        print(f"  Summary: Total {len(doc)} pages | Vector: {len(doc_manifest['vector_pages'])} | Scanned: {len(doc_manifest['scanned_pages'])}")
        manifest[doc_key] = doc_manifest

    manifest_file = out_path / "pdf_analysis_manifest.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"\nSaved analysis manifest to {manifest_file}")

if __name__ == "__main__":
    analyze_and_render_pdfs()
