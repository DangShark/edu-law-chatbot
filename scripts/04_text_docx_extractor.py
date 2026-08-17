import os
import json
import fitz  # PyMuPDF
import pdfplumber
import docx
from pathlib import Path

def table_to_markdown(table_matrix) -> str:
    """
    Converts a 2D list matrix into a GFM pipe table string.
    """
    if not table_matrix or not any(table_matrix):
        return ""

    # Clean cell text
    cleaned_rows = []
    for row in table_matrix:
        cleaned_row = []
        for cell in row:
            text = (cell or "").strip().replace("\n", " ")
            cleaned_row.append(text)
        cleaned_rows.append(cleaned_row)

    if not cleaned_rows:
        return ""

    headers = cleaned_rows[0]
    num_cols = len(headers)

    lines = []
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * num_cols) + " |")

    for row in cleaned_rows[1:]:
        # Adjust row length to match headers
        if len(row) < num_cols:
            row.extend([""] * (num_cols - len(row)))
        elif len(row) > num_cols:
            row = row[:num_cols]
        lines.append("| " + " | ".join(row) + " |")

    return "\n".join(lines)

def process_vector_pdf(pdf_path: Path, doc_manifest: dict, out_dir: Path):
    """
    Extracts text and tables from a vector PDF file.
    """
    doc_key = pdf_path.stem
    doc_out = out_dir / doc_key
    doc_out.mkdir(parents=True, exist_ok=True)

    print(f"\nProcessing Vector PDF: {pdf_path.name}")

    try:
        fitz_doc = fitz.open(pdf_path)
        with pdfplumber.open(pdf_path) as plumber_pdf:
            for detail in doc_manifest["page_details"]:
                if detail["is_scanned"]:
                    continue  # Skip scanned pages

                page_num = detail["page_num"]
                page_idx = page_num - 1
                out_md_file = doc_out / f"page_{page_num:03d}.md"

                if out_md_file.exists():
                    continue

                fitz_page = fitz_doc[page_idx]
                plumber_page = plumber_pdf.pages[page_idx]

                # Extract tables using pdfplumber
                tables = plumber_page.extract_tables()
                page_text = fitz_page.get_text()

                md_lines = []
                md_lines.append(f"<!-- PAGE: {page_num} -->\n")
                md_lines.append(page_text.strip())

                if tables:
                    md_lines.append("\n<!-- TABLES DETECTED -->\n")
                    for t_idx, table in enumerate(tables):
                        md_table = table_to_markdown(table)
                        if md_table:
                            md_lines.append(f"<!-- BEGIN_TABLE: Bảng {t_idx + 1} -->")
                            md_lines.append(md_table)
                            md_lines.append("<!-- END_TABLE -->\n")

                with open(out_md_file, "w", encoding="utf-8") as f:
                    f.write("\n".join(md_lines))

                print(f"  Saved page_{page_num:03d}.md")

    except Exception as e:
        print(f"  Error processing {pdf_path.name}: {e}")

def process_docx_file(docx_path: Path, out_dir: Path):
    """
    Converts a DOCX file to Markdown.
    """
    doc_key = docx_path.stem
    doc_out = out_dir / doc_key
    doc_out.mkdir(parents=True, exist_ok=True)
    out_md_file = doc_out / "full_document.md"

    if out_md_file.exists():
        print(f"[SKIP] DOCX {docx_path.name} already processed.")
        return

    print(f"\nProcessing DOCX: {docx_path.name}")
    try:
        doc = docx.Document(str(docx_path))
        md_lines = []

        for p in doc.paragraphs:
            text = p.text.strip()
            if not text:
                continue

            # Format heading levels if present
            if p.style.name.startswith("Heading 1"):
                md_lines.append(f"# {text}")
            elif p.style.name.startswith("Heading 2"):
                md_lines.append(f"## {text}")
            elif p.style.name.startswith("Heading 3"):
                md_lines.append(f"### {text}")
            else:
                md_lines.append(text)

        # Process tables in DOCX
        if doc.tables:
            md_lines.append("\n<!-- TABLES DETECTED IN DOCX -->\n")
            for t_idx, table in enumerate(doc.tables):
                matrix = []
                for row in table.rows:
                    matrix.append([cell.text.strip() for cell in row.cells])
                md_table = table_to_markdown(matrix)
                if md_table:
                    md_lines.append(f"<!-- BEGIN_TABLE: Bảng {t_idx + 1} -->")
                    md_lines.append(md_table)
                    md_lines.append("<!-- END_TABLE -->\n")

        with open(out_md_file, "w", encoding="utf-8") as f:
            f.write("\n\n".join(md_lines))

        print(f"  Saved full_document.md for {docx_path.name}")

    except Exception as e:
        print(f"  Error processing DOCX {docx_path.name}: {e}")

def extract_text_and_docx(raw_dir: str = "data/raw", interim_dir: str = "data/interim_markdown"):
    raw_path = Path(raw_dir)
    base_path = Path(interim_dir)
    manifest_file = base_path / "pdf_analysis_manifest.json"
    text_out_dir = base_path / "text_output"
    text_out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Process Vector PDFs
    if manifest_file.exists():
        with open(manifest_file, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        pdf_files = list(raw_path.glob("**/*.pdf")) + list(raw_path.glob("**/*.PDF"))
        pdf_map = {f.stem: f for f in pdf_files}

        for doc_key, doc_info in manifest.items():
            if doc_key in pdf_map and doc_info.get("vector_pages"):
                process_vector_pdf(pdf_map[doc_key], doc_info, text_out_dir)

    # 2. Process DOCX Files
    docx_files = list(raw_path.glob("**/*.docx"))
    print(f"\nFound {len(docx_files)} DOCX files to process.")
    for docx_file in docx_files:
        process_docx_file(docx_file, text_out_dir)

if __name__ == "__main__":
    extract_text_and_docx()
