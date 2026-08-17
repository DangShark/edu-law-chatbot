import os
import json
import base64
import time
from pathlib import Path
from dotenv import load_dotenv
import requests

# Load environment variables from .env
load_dotenv()

QWEN_API_KEY = os.getenv("QWEN_API_KEY", "")
QWEN_API_BASE = os.getenv("QWEN_API_BASE", "https://dashscope.aliyuncs.com/compatible-mode/v1")
QWEN_VL_MODEL = os.getenv("QWEN_VL_MODEL", "qwen-vl-max")

SYSTEM_PROMPT = """Bạn là một chuyên gia Số hóa Tài liệu Pháp lý Tiếng Việt hàng đầu.
Nhiệm vụ của bạn là phân tích hình ảnh trang tài liệu scan pháp luật giáo dục và chuyển đổi toàn bộ sang định dạng Markdown chuẩn hóa.

YÊU CẦU BẮC BUỘC:
1. Giữ nguyên cấu trúc văn bản: Tiêu đề (#, ##, ###), Chương, Điều, Khoản (1, 2, 3), Điểm (a, b, c).
2. Xử lý Bảng biểu: Chuyển toàn bộ bảng sang định dạng Pipe Table Markdown (| Header | Header |). Không được bỏ sót ô hay nội dung trong ô. Nếu ô gộp dòng, hãy lặp lại nội dung hoặc giữ phẳng bảng. Bọc bảng trong tag <!-- BEGIN_TABLE: <tiêu đề bảng> --> ... <!-- END_TABLE -->.
3. Xử lý Mẫu đơn & Hợp đồng: Giữ nguyên bố cục hợp đồng/đơn từ. Thay thế các đường chấm chấm dài bằng `[________________]`. Giữ nguyên các ô chọn `[ ]` hoặc `[x]`. Bọc mẫu đơn trong tag <!-- BEGIN_FORM_TEMPLATE: <tên mẫu> --> ... <!-- END_FORM_TEMPLATE -->.
4. Xử lý Chữ viết tay: Nếu phát hiện chữ viết tay (bút phê, ghi chú), hãy đặt trong khối quote: `> **[Chữ viết tay]:** <Nội dung trích xuất>`.
5. Xử lý Con dấu & Chữ ký: Trích xuất thành `> **[Con dấu & Chữ ký]:** <Thông tin>`.
6. Chỉ xuất ra nội dung Markdown thuần, không kèm lời giải thích hay bọc trong markdown code block.
"""

def encode_image_to_base64(image_path: Path) -> str:
    with open(image_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode("utf-8")

def call_qwen_vl_api(image_path: Path) -> str:
    """
    Calls Qwen-VL Vision API via OpenAI-compatible endpoint.
    """
    if not QWEN_API_KEY or QWEN_API_KEY == "your_qwen_api_key_here":
        raise ValueError("QWEN_API_KEY is not configured in .env file.")

    base64_img = encode_image_to_base64(image_path)
    data_url = f"data:image/png;base64,{base64_img}"

    headers = {
        "Authorization": f"Bearer {QWEN_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": QWEN_VL_MODEL,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": data_url
                        }
                    },
                    {
                        "type": "text",
                        "text": "Hãy chuyển đổi trang tài liệu scan này sang định dạng Markdown theo đúng các yêu cầu trên."
                    }
                ]
            }
        ],
        "temperature": 0.1
    }

    url = f"{QWEN_API_BASE.rstrip('/')}/chat/completions"
    response = requests.post(url, headers=headers, json=payload, timeout=60)

    if response.status_code != 200:
        raise Exception(f"API Error {response.status_code}: {response.text}")

    result = response.json()
    content = result["choices"][0]["message"]["content"]
    return content

def process_scanned_pages_with_vlm(
    interim_dir: str = "data/interim_markdown",
    limit_docs: int = None
):
    """
    Processes all scanned PDF pages registered in pdf_analysis_manifest.json using Qwen-VL API.
    """
    base_path = Path(interim_dir)
    manifest_file = base_path / "pdf_analysis_manifest.json"

    if not manifest_file.exists():
        print(f"Error: Manifest file {manifest_file} not found. Please run 02_pdf_router_and_renderer.py first.")
        return

    with open(manifest_file, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    vlm_out_dir = base_path / "vlm_output"
    vlm_out_dir.mkdir(parents=True, exist_ok=True)

    doc_keys = list(manifest.keys())
    if limit_docs:
        doc_keys = doc_keys[:limit_docs]

    print(f"Starting VLM processing for {len(doc_keys)} documents...")

    for doc_key in doc_keys:
        doc_info = manifest[doc_key]
        scanned_pages = doc_info.get("scanned_pages", [])

        if not scanned_pages:
            continue

        print(f"\nProcessing {doc_key} ({len(scanned_pages)} scanned pages)...")
        doc_vlm_dir = vlm_out_dir / doc_key
        doc_vlm_dir.mkdir(parents=True, exist_ok=True)

        for detail in doc_info["page_details"]:
            if not detail["is_scanned"]:
                continue

            page_num = detail["page_num"]
            rel_img_path = detail["image_path"]
            if not rel_img_path:
                continue

            img_path = base_path / rel_img_path
            out_md_file = doc_vlm_dir / f"page_{page_num:03d}.md"

            if out_md_file.exists():
                print(f"  [SKIP] Page {page_num} already processed.")
                continue

            print(f"  [VLM OCR] Processing Page {page_num}...")
            try:
                md_content = call_qwen_vl_api(img_path)
                with open(out_md_file, "w", encoding="utf-8") as f_out:
                    f_out.write(md_content)
                print(f"  [SUCCESS] Saved page_{page_num:03d}.md")
                time.sleep(1) # Rate limit protection
            except Exception as e:
                print(f"  [ERROR] Page {page_num} failed: {e}")

if __name__ == "__main__":
    process_scanned_pages_with_vlm()
