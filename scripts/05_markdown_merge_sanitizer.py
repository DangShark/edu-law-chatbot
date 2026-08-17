import os
import re
from pathlib import Path

def merge_and_sanitize_markdown(interim_dir: str = "data/interim_markdown"):
    """
    Combines individual page markdown files into unified document markdown files,
    merges multi-page tables, and normalizes tags.
    """
    base_path = Path(interim_dir)
    vlm_dir = base_path / "vlm_output"
    text_dir = base_path / "text_output"
    combined_dir = base_path / "combined"
    combined_dir.mkdir(parents=True, exist_ok=True)

    # Collect all doc keys from both vlm_output and text_output
    doc_keys = set()
    if vlm_dir.exists():
        doc_keys.update([d.name for d in vlm_dir.iterdir() if d.is_dir()])
    if text_dir.exists():
        doc_keys.update([d.name for d in text_dir.iterdir() if d.is_dir()])

    print(f"Found {len(doc_keys)} documents to combine and sanitize.")

    for doc_key in sorted(doc_keys):
        page_files = {}

        # Read pages from vlm_dir first
        doc_vlm_dir = vlm_dir / doc_key
        if doc_vlm_dir.exists():
            for f in doc_vlm_dir.glob("page_*.md"):
                page_num = f.stem.replace("page_", "")
                page_files[page_num] = f

        # Read pages from text_dir
        doc_text_dir = text_dir / doc_key
        if doc_text_dir.exists():
            for f in doc_text_dir.glob("page_*.md"):
                page_num = f.stem.replace("page_", "")

                # VLM output takes precedence over text extraction if both exist for a page
                if page_num not in page_files:
                    page_files[page_num] = f

            # Also check for full_document.md (from DOCX)
            full_doc_file = doc_text_dir / "full_document.md"
            if full_doc_file.exists():
                page_files["full"] = full_doc_file

        if not page_files:
            continue

        print(f"\nCombining: {doc_key} ({len(page_files)} parts)")
        combined_content = []

        if "full" in page_files:
            with open(page_files["full"], "r", encoding="utf-8") as f:
                combined_content.append(f.read())
        else:
            sorted_pages = sorted(page_files.keys(), key=lambda x: int(x))
            for page_num in sorted_pages:
                page_path = page_files[page_num]
                with open(page_path, "r", encoding="utf-8") as f:
                    content = f.read().strip()
                combined_content.append(f"<!-- PAGE_BREAK: Page {page_num} -->\n" + content)

        raw_md = "\n\n".join(combined_content)

        # Sanitize Markdown Tags & Format
        sanitized_md = sanitize_markdown_text(raw_md, doc_key)

        out_combined_file = combined_dir / f"{doc_key}.md"
        with open(out_combined_file, "w", encoding="utf-8") as f:
            f.write(sanitized_md)

        print(f"  [SUCCESS] Saved combined Markdown -> {out_combined_file.name}")

def sanitize_markdown_text(text: str, doc_title: str) -> str:
    """
    Applies regex sanitization and normalization rules to raw markdown text.
    """
    # Fix repeated newlines
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Normalize Vietnamese Law Headings if missing '#'
    # e.g., "Điều 1. Phạm vi điều chỉnh" -> "## Điều 1. Phạm vi điều chỉnh"
    text = re.sub(r"(?m)^(Điều\s+\d+[\.\:]\s+[^\n]+)$", r"## \1", text)
    text = re.sub(r"(?m)^(CHƯƠNG\s+[I|V|X|\d]+[^\n]*)$", r"# \1", text)

    # Ensure document title header at start if missing
    if not text.startswith("#"):
        text = f"# {doc_title}\n\n" + text

    return text

if __name__ == "__main__":
    merge_and_sanitize_markdown()
