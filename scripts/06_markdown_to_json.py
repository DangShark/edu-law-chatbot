import os
import re
import json
from pathlib import Path

def parse_markdown_to_ast_json(combined_dir: str = "data/interim_markdown/combined", final_dir: str = "data/final"):
    """
    Parses combined Markdown files into structured JSON AST nodes according to
    the Legal AST Schema compatible with GraphRAG / Vector indexing.
    """
    combined_path = Path(combined_dir)
    final_path = Path(final_dir)
    final_path.mkdir(parents=True, exist_ok=True)

    if not combined_path.exists():
        print(f"Error: {combined_dir} does not exist.")
        return

    md_files = list(combined_path.glob("*.md"))
    print(f"Found {len(md_files)} combined Markdown files to parse into JSON.")

    for md_file in md_files:
        doc_key = md_file.stem
        print(f"\nParsing Legal AST: {md_file.name}")

        with open(md_file, "r", encoding="utf-8") as f:
            content = f.read()

        doc_json = convert_md_text_to_json(doc_key, content)
        out_json_file = final_path / f"{doc_key}.json"

        with open(out_json_file, "w", encoding="utf-8") as f_out:
            json.dump(doc_json, f_out, ensure_ascii=False, indent=2)

        print(f"  [SUCCESS] Saved JSON AST -> {out_json_file.name}")

def convert_md_text_to_json(doc_key: str, content: str) -> dict:
    """
    Parses markdown text into structured nodes (Preamble, Articles, Tables, Forms).
    """
    lines = content.splitlines()

    title = doc_key
    if lines and lines[0].startswith("#"):
        title = lines[0].lstrip("#").strip()

    doc_json = {
        "doc_id": doc_key,
        "metadata": {
            "title": title,
            "so_hieu": doc_key.replace("_final", "").replace("_", "/"),
            "source_file": f"{doc_key}.pdf",
            "parsed_by": "Legal AST Parser v1.0"
        },
        "nodes": []
    }

    current_chapter = "General"
    current_article = None

    # Splitting into blocks based on Headers (## Điều ...)
    article_blocks = re.split(r"(?m)^(##\s+Điều\s+\d+[\.\:]\s+[^\n]+)", content)

    # First block is preamble / căn cứ / title
    preamble_text = article_blocks[0].strip()
    if preamble_text:
        doc_json["nodes"].append({
            "id": f"{doc_key}_CAN_CU",
            "type": "preamble",
            "chapter": "Căn cứ pháp lý",
            "article_number": "CAN_CU",
            "article_title": "Các căn cứ ban hành",
            "full_text": preamble_text,
            "has_tables": "<!-- BEGIN_TABLE" in preamble_text,
            "has_forms": "<!-- BEGIN_FORM_TEMPLATE" in preamble_text
        })

    # Process pairs of (Article Header, Article Body)
    for i in range(1, len(article_blocks), 2):
        art_header = article_blocks[i].strip()
        art_body = article_blocks[i+1].strip() if i+1 < len(article_blocks) else ""

        # Match Article number
        match_num = re.search(r"Điều\s+(\d+)", art_header)
        art_num = match_num.group(1) if match_num else f"A_{i}"

        node_id = f"{doc_key}_D{art_num}"
        full_art_text = f"{art_header}\n{art_body}".strip()

        # Parse clauses
        clauses = []
        clause_matches = re.findall(r"(?m)^(\d+)\.\s+([^\n]+)", art_body)
        for c_num, c_text in clause_matches:
            clauses.append({
                "clause_number": c_num,
                "text": c_text
            })

        # Check for embedded tables
        tables = []
        if "<!-- BEGIN_TABLE" in full_art_text or "|" in full_art_text:
            table_matches = re.findall(r"(\|[^\n]+\|\n\|[\s\:\-\|]+\|\n(?:\|[^\n]+\|\n?)+)", full_art_text)
            for tbl_str in table_matches:
                tables.append({"raw_markdown": tbl_str})

        # Check for forms
        is_form = "<!-- BEGIN_FORM_TEMPLATE" in full_art_text or "HỢP ĐỒNG" in art_header.upper() or "MẪU" in art_header.upper()

        node_type = "form_template" if is_form else "article"

        node_data = {
            "id": node_id,
            "type": node_type,
            "chapter": current_chapter,
            "article_number": art_num,
            "article_title": art_header.replace("## ", "").strip(),
            "full_text": full_art_text,
            "clauses": clauses,
            "tables": tables
        }

        doc_json["nodes"].append(node_data)

    return doc_json

if __name__ == "__main__":
    parse_markdown_to_ast_json()
