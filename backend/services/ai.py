"""AI analysis service: DuckDuckGo news scraping + Claude report integrating user thesis & notes."""

import logging
import httpx

from backend.config import ANTHROPIC_API_KEY, CLAUDE_MODEL

log = logging.getLogger("stock-hub.ai")


async def fetch_news(ticker: str) -> str:
    try:
        from bs4 import BeautifulSoup
        query = f"{ticker} cổ phiếu tin tức 2025 2026"
        url = f"https://html.duckduckgo.com/html/?q={query}"
        async with httpx.AsyncClient(timeout=12, follow_redirects=True) as client:
            r = await client.get(url, headers={"User-Agent": "Mozilla/5.0 (compatible)"})
        soup = BeautifulSoup(r.text, "html.parser")
        snippets = [el.get_text(strip=True) for el in soup.select(".result__snippet")][:5]
        titles = [el.get_text(strip=True) for el in soup.select(".result__title")][:5]
        lines = []
        for i, s in enumerate(snippets):
            t = titles[i] if i < len(titles) else ""
            lines.append(f"- {t}: {s}" if t else f"- {s}")
        return "\n".join(lines) if lines else "Không tìm thấy tin tức gần đây."
    except Exception as e:
        return f"Không thể tải tin tức: {e}"


async def call_claude(prompt: str, max_tokens: int = 1000) -> str:
    if not ANTHROPIC_API_KEY:
        return "Chưa cấu hình `ANTHROPIC_API_KEY` trên server để chạy phân tích AI."
    try:
        async with httpx.AsyncClient(timeout=40) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": CLAUDE_MODEL,
                    "max_tokens": max_tokens,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
        data = resp.json()
        if resp.status_code >= 400:
            return f"Lỗi Claude API ({resp.status_code}): {data.get('error', {}).get('message', str(data))}"
        return data["content"][0]["text"]
    except Exception as e:
        log.error(f"Claude API call error: {e}")
        return f"Lỗi gọi AI: {e}"
