import os
import sys
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

def convert_doc_to_docx(raw_dir: str = "data/raw"):
    """
    Scans raw_dir for legacy .doc files and converts them to .docx format
    using win32com (MS Word COM interface).
    """
    raw_path = Path(raw_dir)
    if not raw_path.exists():
        print(f"Error: Path {raw_dir} does not exist.")
        return

    doc_files = list(raw_path.glob("**/*.doc"))
    # Filter out .docx files (since .docx matches *.doc in glob sometimes)
    doc_files = [f for f in doc_files if f.suffix.lower() == ".doc"]

    if not doc_files:
        print("No legacy .doc files found.")
        return

    print(f"Found {len(doc_files)} .doc files to inspect/convert.")

    try:
        import win32com.client
    except ImportError:
        print("Error: pywin32 / win32com is required for MS Word conversion on Windows.")
        return

    word = None
    try:
        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False

        for doc_file in doc_files:
            docx_target = doc_file.with_suffix(".docx")
            if docx_target.exists():
                print(f"[SKIP] {docx_target.name} already exists.")
                continue

            abs_doc = str(doc_file.resolve())
            abs_docx = str(docx_target.resolve())

            print(f"[CONVERTING] {doc_file.name} -> {docx_target.name}...")
            # FileFormat=16 corresponds to wdFormatXMLDocument (.docx)
            doc_obj = word.Documents.Open(abs_doc)
            doc_obj.SaveAs2(abs_docx, FileFormat=16)
            doc_obj.Close()
            print(f"[SUCCESS] Saved {docx_target.name}")

    except Exception as e:
        print(f"Error during conversion: {e}")
    finally:
        if word:
            word.Quit()

if __name__ == "__main__":
    convert_doc_to_docx()
