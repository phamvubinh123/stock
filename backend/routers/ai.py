"""AI Report router: synthesizes fundamental, technical, news, and user's own thesis/notes."""

import asyncio
from fastapi import APIRouter, Body, Request

from backend.auth import get_current_user
from backend.db import db_exec
from backend.services.ai import call_claude, fetch_news
from backend.services.fundamental import fetch_fundamental_sync
from backend.services.technical import calc_combined_signal, compute_technical_sync
from backend.utils import normalize_ticker, ok

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.post("/report/{ticker}")
async def generate_report(ticker: str, request: Request):
    u = get_current_user(request)
    t = normalize_ticker(ticker)
    loop = asyncio.get_event_loop()

    # Gather fundamental, technical, news, and user's own research notes
    fundamental = {}
    try:
        fundamental = await loop.run_in_executor(None, fetch_fundamental_sync, t, "year", 5, False)
    except BaseException as e:
        fundamental = {"ok": False, "error": str(e)}

    technical = {}
    try:
        technical = await loop.run_in_executor(None, compute_technical_sync, t, 120, False)
    except BaseException as e:
        technical = {"error": str(e)}

    news = await fetch_news(t)

    comp = db_exec("SELECT thesis_md, target_buy, target_sell, stop_loss FROM companies WHERE username = %s AND ticker = %s", (u, t), fetch="one") or {}
    notes = db_exec(
        "SELECT title, content_md, category FROM company_notes WHERE username = %s AND ticker = %s ORDER BY created_at DESC LIMIT 5",
        (u, t),
        fetch="all",
    ) or []

    buffett = (fundamental.get("buffett") or {})
    km = buffett.get("key_metrics") or {}
    lat = technical.get("latest") or {}
    ichi = technical.get("ichimoku") or {}
    vol = technical.get("volume_signal") or {}
    signal = calc_combined_signal(buffett.get("score", 0), technical)

    notes_text = "\n".join(f"- [{n['category']}] {n['title']}: {n['content_md'][:200]}" for n in notes) or "(Chưa có ghi chú)"

    prompt = f"""Bạn là chuyên gia phân tích chứng khoán Việt Nam. Hãy tổng hợp báo cáo ngắn gọn, thực chiến cho cổ phiếu {t}.

=== DỮ LIỆU CƠ BẢN ===
- Điểm Buffett: {buffett.get('score', 0)}/14
- ROE: {km.get('roe', 'N/A')}% | ROA: {km.get('roa', 'N/A')}% | Biên gộp: {km.get('gross_margin', 'N/A')}%
- P/E: {km.get('pe', 'N/A')} | Tỷ lệ nợ/TS: {km.get('debt_ratio', 'N/A')}% | CAGR LNTT: {km.get('cagr_lntt', 'N/A')}%

=== DỮ LIỆU KỸ THUẬT ===
- Giá hiện tại: {lat.get('price_vnd', 0):,.0f} VND | RSI(14): {lat.get('rsi', 'N/A')} | MACD: {lat.get('macd', 'N/A')}
- MA20: {lat.get('ma20', 'N/A')} | MA50: {lat.get('ma50', 'N/A')}
- Ichimoku: {ichi.get('position', 'N/A')} ({ichi.get('tk_cross') or 'không cross'})
- Volume: {vol.get('warning') or f"Tỷ lệ {vol.get('vol_ratio', 1)}x TB20"}

=== LUẬN ĐIỂM & GHI CHÚ CỦA NHÀ ĐẦU TƯ ===
Luận điểm: {comp.get('thesis_md') or '(Chưa nhập)'}
Mục tiêu mua: {comp.get('target_buy') or '—'} | Mục tiêu bán: {comp.get('target_sell') or '—'} | Cắt lỗ: {comp.get('stop_loss') or '—'}
Ghi chú gần đây:
{notes_text}

=== TIN TỨC GẦN ĐÂY ===
{news}

Hãy trả lời bằng tiếng Việt, dùng Markdown rõ ràng gồm 4 mục:
1. **Đánh giá Cơ bản & Luận điểm** (đối chiếu với luận điểm của nhà đầu tư nếu có)
2. **Đánh giá Kỹ thuật & Xu hướng**
3. **Kế hoạch giao dịch gợi ý** (Vùng mua, Mục tiêu, Cắt lỗ, Risk/Reward)
4. **Rủi ro chính cần theo dõi**
"""

    report_md = await call_claude(prompt, max_tokens=1000)
    return ok({
        "ticker": t,
        "signal": signal,
        "fundamental": {"score": buffett.get("score", 0), "max": 14, "key_metrics": km},
        "technical": {"verdict": technical.get("verdict"), "latest": lat, "ichimoku": ichi},
        "news": news,
        "report": report_md,
    })


@router.post("/chat")
async def ai_chat(request: Request, body: dict = Body(...)):
    get_current_user(request)
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        return ok({"reply": ""})
    reply = await call_claude(prompt, max_tokens=1000)
    return ok({"reply": reply})
