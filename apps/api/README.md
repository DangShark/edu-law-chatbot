# Apps - API Backend Service (FastAPI)

Thư mục chứa ứng dụng Backend FastAPI xử lý các REST API endpoints, quản lý người dùng, giao tiếp RAG Engine và Streaming SSE cho Chatbot.

## Cấu trúc thư mục:
- `app/core/`: Cấu hình hệ thống, JWT security, kết nối CSDL (Postgres, Redis, Qdrant, Neo4j).
- `app/api/v1/`: Controllers cho auth, chat, search, admin, eval endpoints.
- `app/schemas/`: Pydantic models cho Request/Response.
- `app/services/`: Nghiệp vụ giao tiếp RAG Orchestrator và vLLM.
