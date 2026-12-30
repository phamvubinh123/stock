# Stock Hub (v2)

Không gian tập trung quản lý **Hồ sơ doanh nghiệp**, **Nhật ký giao dịch (Mua/Bán/Cổ tức)**, **Phân tích cơ bản (14 tiêu chí Buffett)**, **Biểu đồ & Kỹ thuật** và **Báo cáo AI (Claude)** cho chứng khoán Việt Nam.

## Kiến trúc 3 tầng (Monorepo — Deploy 1 service)
- `frontend/` — React 18 + Vite + `lightweight-charts`
- `backend/` — FastAPI modular (`routers/`, `services/`, `db.py`, `auth.py`)
- `PostgreSQL` — Lưu trữ dữ liệu bền vững + cache `vnstock` (tự fallback SQLite ở local nếu không set `DATABASE_URL`)

## Bảo toàn dữ liệu cũ
Khi khởi động với `DATABASE_URL` (Railway PostgreSQL), hệ thống **không xóa** bất kỳ bảng cũ nào (`users`, `sessions`, `watchlists`, `dca_transactions`, `portfolio`, `alerts`, `calc_history`) và tự động đồng bộ (idempotent) sang các bảng mới (`companies`, `trades`).

## Chạy ở máy local
```bash
# 1. Cài Python deps & chạy backend
pip install -r requirements.txt
uvicorn server:app --reload --port 8000

# 2. Chạy frontend (terminal khác)
cd frontend && npm install && npm run dev
```

## Deploy lên Railway
- Push lên GitHub → Railway tự nhận `Dockerfile`, build `frontend/dist` và chạy `uvicorn server:app`.
- Biến môi trường cần có: `DATABASE_URL` (Railway Postgres), `ANTHROPIC_API_KEY` (tuỳ chọn cho AI report).
