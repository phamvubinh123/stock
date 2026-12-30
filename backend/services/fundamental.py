"""Fundamental analysis service: vnstock VCI financials, bank detection, 14-point Buffett Score & DCF."""

import datetime
import logging
import math
from typing import Any

from fastapi import HTTPException

from backend.services.market_cache import cache_get, cache_set
from backend.utils import safe_float

log = logging.getLogger("stock-hub.fundamental")


def _get_finance():
    try:
        from vnstock import Finance
        return Finance
    except (ImportError, ModuleNotFoundError):
        raise HTTPException(503, "vnstock chưa được cài đặt trên server")


def _pad(arr, n: int = 5):
    arr = list(arr)
    while len(arr) < n:
        arr.insert(0, 0)
    return arr[-n:]


def _find_row(df, *keywords):
    for col in ["item_en", "item"]:
        if col not in df.columns:
            continue
        for kw in keywords:
            mask = df[col].astype(str).str.contains(kw, case=False, na=False, regex=False)
            if mask.any():
                return df[mask].iloc[0]
    return None


def _get_year_cols(df):
    skip = {"item", "item_en", "item_id", "period"}
    seen = set()
    cols = []
    for c in df.columns:
        if c in skip:
            continue
        s = str(c)
        if len(s) == 4 and s.isdigit() and s not in seen:
            cols.append(c)
            seen.add(s)
    return sorted(cols, key=str)


def _row_cell(row, col) -> float:
    if row is None:
        return 0.0
    try:
        val = row[col]
        return safe_float(val, 0.0)
    except (KeyError, TypeError):
        return 0.0


def _ratio_row_values(df, n: int, *keywords):
    row = _find_row(df, *keywords)
    if row is None:
        return [0.0] * n
    vals = [safe_float(v, 0.0) for v in row.iloc[3:]]
    if not vals:
        return [0.0] * n
    period = 4
    chunk = vals[-period:] if len(vals) >= period else vals[-n:]
    while len(vals) > period and chunk == vals[-2 * period : -period]:
        vals = vals[:-period]
        chunk = vals[-period:]
    return _pad(chunk, n)


def _to_mil(vals):
    return [round(v / 1_000_000, 2) for v in vals]


def compute_buffett_score(data: dict, n: int = 5) -> dict:
    """Compute 14 Buffett criteria and key financial metrics (units in million VND)."""
    N = n - 1

    def g(key):
        arr = data.get(key, [0] * n)
        return _pad(arr, n)

    dt = g("dt")
    lng = g("lng")
    lv = g("lv")
    cpbh = g("cpbh")
    cpql = g("cpql")
    lntt = g("lntt")
    lnst = g("lnst")
    lnst_parent = g("lnst_parent")
    pe = g("pe")
    tien = g("tien")
    htk = g("htk")
    tsnh = g("tsnh")
    ts = g("ts")
    nnh = g("nnh")
    ndh = g("ndh")
    phcp = g("phcp")
    vcsh_direct = g("vcsh")

    tot_no = [nnh[i] + ndh[i] for i in range(n)]
    vcsh = [vcsh_direct[i] if vcsh_direct[i] != 0 else ts[i] - tot_no[i] for i in range(n)]

    def div(a, b):
        return a / b if b and b != 0 else float("nan")

    lnst_for_roa = [lnst_parent[i] if lnst_parent[i] != 0 else lnst[i] for i in range(n)]
    avg_vcsh = [(vcsh[i] + vcsh[i - 1]) / 2 if i > 0 and vcsh[i - 1] != 0 else vcsh[i] for i in range(n)]
    avg_ts = [(ts[i] + ts[i - 1]) / 2 if i > 0 and ts[i - 1] != 0 else ts[i] for i in range(n)]

    roe = [div(lnst[i], avg_vcsh[i]) for i in range(n)]
    roa = [div(lnst_for_roa[i], avg_ts[i]) for i in range(n)]
    gm = [div(lng[i], dt[i]) for i in range(n)]
    lv_r = [div(abs(lv[i]), lng[i]) for i in range(n)]
    cpbh_r = [div(abs(cpbh[i]), dt[i]) for i in range(n)]
    cpql_r = [div(abs(cpql[i]), lng[i]) for i in range(n)]
    htk_r = [div(htk[i], tsnh[i]) for i in range(n)]
    no_r = [div(tot_no[i], ts[i]) for i in range(n)]
    ttn_r = [div(tien[i], nnh[i]) for i in range(n)]

    def is_consistent(arr):
        drops = sum(1 for i in range(1, len(arr)) if arr[i] < arr[i - 1])
        return drops <= 1

    score = 0
    details = []

    def add(num, label, threshold, result, passed, remark):
        nonlocal score
        if passed:
            score += 1
        details.append({
            "num": num,
            "label": label,
            "threshold": threshold,
            "result": result,
            "passed": bool(passed),
            "remark": remark,
        })

    dc, lc = is_consistent(dt), is_consistent(lng)
    add(1, "Tăng trưởng nhất quán DT & LNG", "Nhất quán", f"DT:{'✓' if dc else '✗'} LNG:{'✓' if lc else '✗'}",
        dc or lc, "Cả hai nhất quán" if dc and lc else "Một chỉ số nhất quán" if dc or lc else "Thiếu nhất quán")

    gm_l = gm[N] if not math.isnan(gm[N]) else 0
    add(2, "Biên LN Gộp ≥20%", "≥20%", f"{gm_l*100:.1f}%", gm_l >= 0.20,
        "Siêu hạng ≥30%" if gm_l >= 0.30 else "Đạt chuẩn" if gm_l >= 0.20 else "Thấp")

    lv_l = lv_r[N] if not math.isnan(lv_r[N]) else 999
    add(3, "Lãi vay / LNG ≤40%", "≤40%", f"{lv_l*100:.1f}%" if lv_l < 999 else "—", lv_l <= 0.40,
        "Ít phụ thuộc vốn vay" if lv_l <= 0.10 else "OK" if lv_l <= 0.40 else "Lãi vay cao")

    roa_l = roa[N] if not math.isnan(roa[N]) else 0
    roe_l = roe[N] if not math.isnan(roe[N]) else 0
    add(4, "ROA < ROE", "ROA < ROE", f"ROA:{roa_l*100:.1f}% ROE:{roe_l*100:.1f}%",
        roa_l < roe_l, "Cấu trúc vốn hợp lý" if roa_l < roe_l else "Bất thường")

    add(5, "ROE ≥ 20%", "≥20%", f"{roe_l*100:.1f}%", roe_l >= 0.20,
        "Đạt chuẩn Buffett" if roe_l >= 0.20 else "Dưới chuẩn")

    cpbh_l = cpbh_r[N] if not math.isnan(cpbh_r[N]) else 999
    add(6, "CPBH / DT nhất quán", "Ổn định", f"{cpbh_l*100:.1f}%" if cpbh_l < 999 else "—",
        is_consistent([-v for v in cpbh_r if not math.isnan(v)]),
        "Thương hiệu mạnh" if cpbh_l < 0.05 else "Theo dõi xu hướng")

    pe_l = pe[N] if pe[N] and not math.isnan(pe[N]) else 0
    add(7, "P/E ≤ 10", "≤10", f"{pe_l:.1f}x" if pe_l > 0 else "—", 0 < pe_l <= 10,
        "Vùng mua vào" if 0 < pe_l <= 10 else "Định giá cao" if pe_l > 15 else "Trung bình")

    cpql_l = cpql_r[N] if not math.isnan(cpql_r[N]) else 999
    add(8, "CPQLDN / LNG ≤20%", "≤20%", f"{cpql_l*100:.1f}%" if cpql_l < 999 else "—", cpql_l <= 0.20,
        "QLDN tốt" if cpql_l <= 0.20 else "Cần cải thiện")

    nh_l = tsnh[N] >= nnh[N]
    add(9, "TSNH ≥ Nợ Ngắn Hạn", "TSNH≥NNH",
        f"Dư {round(tsnh[N]-nnh[N]):,}tr" if nh_l else f"Thiếu {round(nnh[N]-tsnh[N]):,}tr",
        nh_l, "OK" if nh_l else "Theo dõi thanh khoản")

    ttn_l = ttn_r[N] if not math.isnan(ttn_r[N]) else 0
    add(10, "Tiền / NNH ≥ 1x", "≥1x", f"{ttn_l:.2f}x", ttn_l >= 1,
        "Tiền mặt đủ trả NNH" if ttn_l >= 1 else "Rủi ro thanh khoản")

    ndh_l = ndh[N] <= 4 * lntt[N] if lntt[N] > 0 else False
    add(11, "NDH ≤ 4× LNTT", "≤4×LNTT", "Trả được" if ndh_l else "Không trả được",
        ndh_l, "OK" if ndh_l else "NDH quá lớn")

    tm_l = tien[N] >= tot_no[N]
    add(12, "Tiền ≥ Tổng Nợ", "Tiền≥Nợ", "An toàn" if tm_l else "Cần theo dõi",
        tm_l, "Cực kỳ an toàn" if tm_l else "Bình thường")

    htk_l = htk_r[N] if not math.isnan(htk_r[N]) else 999
    add(13, "HTK / TSNH ≤40%", "≤40%", f"{htk_l*100:.1f}%" if htk_l < 999 else "—", htk_l <= 0.40,
        "Xuất sắc" if htk_l <= 0.10 else "Chấp nhận" if htk_l <= 0.40 else "Cao")

    no_ph = all(v == 0 for v in phcp)
    add(14, "Không phát hành CP", "Không PH",
        "Không PH" if no_ph else f"{sum(1 for v in phcp if v > 0)} năm có PH",
        no_ph, "Không pha loãng" if no_ph else "Có phát hành CP")

    roe_ratio = g("roe_ratio")
    roa_ratio = g("roa_ratio")
    if (roe_l == 0 or math.isnan(roe_l)) and roe_ratio[N] and abs(roe_ratio[N]) < 5:
        roe_l = roe_ratio[N]
    if (roa_l == 0 or math.isnan(roa_l)) and roa_ratio[N] and abs(roa_ratio[N]) < 5:
        roa_l = roa_ratio[N]

    # Simple CAGR LNTT
    first_idx = next((i for i, v in enumerate(lntt) if v and v > 0), None)
    cagr_lntt = None
    if first_idx is not None and first_idx < N and lntt[N] > 0:
        span = N - first_idx
        cagr_lntt = round((math.pow(lntt[N] / lntt[first_idx], 1 / span) - 1) * 100, 1)

    key_metrics = {
        "score": score,
        "roe": round(roe_l * 100, 1) if abs(roe_l) < 5 else round(roe_l, 1),
        "roa": round(roa_l * 100, 1) if abs(roa_l) < 5 else round(roa_l, 1),
        "gross_margin": round(gm_l * 100, 1),
        "pe": round(pe_l, 1),
        "debt_ratio": round((no_r[N] if not math.isnan(no_r[N]) else 0) * 100, 1),
        "quick_ratio": round(ttn_l, 2),
        "cagr_lntt": cagr_lntt,
    }

    def pct(v):
        return round(v * 100, 2) if not math.isnan(v) else None

    return {
        "score": score,
        "max": 14,
        "details": details,
        "key_metrics": key_metrics,
        "roe_arr": [pct(v) for v in roe],
        "roa_arr": [pct(v) for v in roa],
    }


def fetch_fundamental_sync(ticker: str, period: str = "year", n: int = 5, force_refresh: bool = False) -> dict[str, Any]:
    """Fetch financial statements from vnstock VCI and compute Buffett score (with DB cache)."""
    ticker = ticker.upper().strip()
    cache_key = f"fundamental:{ticker}:{period}:{n}"
    if not force_refresh:
        cached = cache_get(cache_key, "fundamental")
        if cached:
            return cached

    Finance = _get_finance()
    result: dict[str, Any] = {
        "ticker": ticker,
        "ok": True,
        "errors": [],
        "data": {},
        "years": [],
        "is_bank": False,
    }

    fin = Finance(symbol=ticker, source="VCI")
    inc = bal = None

    # 1. Income statement
    try:
        inc = fin.income_statement(period=period)
        assert inc is not None and not inc.empty
        year_cols = _get_year_cols(inc)[-n:]
        yc = list(year_cols)
        while len(yc) < n:
            yc.insert(0, "")
        result["years"] = yc[-n:]

        def gv(*kws):
            row = _find_row(inc, *kws)
            if row is None:
                return [0] * n
            return _to_mil(_pad([_row_cell(row, c) for c in year_cols], n))

        is_bank = _find_row(inc, "Net Interest Income", "Thu nhập lãi thuần") is not None
        result["is_bank"] = is_bank

        if is_bank:
            result["data"]["dt"] = gv("Total Operating Income", "Tổng thu nhập hoạt động")
            result["data"]["lng"] = gv("Net Interest Income", "Thu nhập lãi thuần")
            result["data"]["lv"] = gv("Interest and Similar Expenses")
            result["data"]["cpbh"] = gv("Fees and Commission Expenses")
            result["data"]["cpql"] = gv("General and Admin")
            result["data"]["lntt"] = gv("Net Accounting Profit", "Tổng lợi nhuận/lỗ trước thuế")
            result["data"]["lnst"] = gv("Net profit", "Lợi nhuận sau thuế")
            result["data"]["lnst_parent"] = gv("Attributable to parent company", "Cổ đông của Công ty mẹ", "Profit attributable to owners")
        else:
            result["data"]["dt"] = gv("Net sales", "Doanh thu thuần", "Net revenue", "Total revenue")
            result["data"]["lng"] = gv("Gross Profit", "Gross profit", "Lợi nhuận gộp")
            result["data"]["lv"] = gv("Interest expenses", "Interest expense", "Chi phí lãi vay")
            result["data"]["cpbh"] = gv("Selling expenses", "Selling expense", "Chi phí bán hàng")
            result["data"]["cpql"] = gv("General and admin expenses", "General", "Chi phí quản lý doanh nghiệp", "Chi phí quản lý")
            result["data"]["lntt"] = gv("Net accounting profit/(loss) before tax", "Profit before tax", "Lãi/(lỗ) trước thuế", "Lợi nhuận trước thuế")
            result["data"]["lnst"] = gv("Net profit/(loss) after tax", "Profit after tax", "Lãi/(lỗ) thuần sau thuế", "Lợi nhuận sau thuế")
            result["data"]["lnst_parent"] = gv("Attributable to parent company", "Lợi nhuận của Cổ đông của Công ty mẹ", "Profit attributable to owners")

        result["data"]["thue"] = [
            max(0, round(a - b, 2)) for a, b in zip(result["data"]["lntt"], result["data"]["lnst"])
        ]
        result["income_ok"] = True
    except Exception as e:
        result["income_ok"] = False
        result["errors"].append(f"Income: {str(e)[:150]}")
        for k in ["dt", "lng", "lv", "cpbh", "cpql", "lntt", "lnst", "lnst_parent", "thue"]:
            result["data"][k] = [0] * n

    # 2. Balance sheet
    try:
        bal = fin.balance_sheet(period=period)
        assert bal is not None and not bal.empty
        year_cols_b = _get_year_cols(bal)[-n:]

        def gvb(*kws):
            row = _find_row(bal, *kws)
            if row is None:
                return [0] * n
            return _to_mil(_pad([_row_cell(row, c) for c in year_cols_b], n))

        if result["is_bank"]:
            result["data"]["tien"] = gvb("Cash and precious", "Tiền mặt, vàng bạc")
            result["data"]["htk"] = [0] * n
            result["data"]["tsnh"] = [0] * n
            result["data"]["ts"] = gvb("Total Assets", "TOTAL ASSETS", "TỔNG CỘNG TÀI SẢN", "TỔNG TÀI SẢN")
            result["data"]["nnh"] = gvb("Deposits from customers", "Tiền gửi của khách hàng")
            result["data"]["ndh"] = gvb("Convertible bonds", "Phát hành giấy tờ có giá")
        else:
            result["data"]["tien"] = gvb("Cash and cash equivalents", "Cash", "Tiền và tương đương tiền")
            result["data"]["htk"] = gvb("Inventories, Net", "Inventories", "Hàng tồn kho", "Hàng tồn kho, ròng")
            result["data"]["tsnh"] = gvb("CURRENT ASSETS", "Total current assets", "TÀI SẢN NGẮN HẠN", "Tổng tài sản ngắn hạn")
            result["data"]["ts"] = gvb("Total Assets", "TOTAL ASSETS", "TỔNG CỘNG TÀI SẢN", "TỔNG TÀI SẢN", "Tổng cộng tài sản")
            result["data"]["nnh"] = gvb("Current liabilities", "Total current liabilities", "Nợ ngắn hạn")
            result["data"]["ndh"] = gvb("Long-term liabilities", "Long.term liabilities", "Nợ dài hạn")

        equity_arr = gvb("Owner's Equity", "Vốn chủ sở hữu", "Vốn và các quỹ", "Capital and reserves")
        minority_arr = gvb("Minority interests", "Lợi ích cổ đông thiểu số", "Minority interest")
        result["data"]["vcsh"] = [max(0, e - m) if e > 0 else e for e, m in zip(equity_arr, minority_arr)]
        result["balance_ok"] = True
    except Exception as e:
        result["balance_ok"] = False
        result["errors"].append(f"Balance: {str(e)[:150]}")
        for k in ["tien", "htk", "tsnh", "ts", "nnh", "ndh", "vcsh"]:
            result["data"][k] = [0] * n

    # 3. Cash flow (share issuance check)
    try:
        cf = fin.cash_flow(period=period)
        if cf is not None and not cf.empty:
            year_cols_c = _get_year_cols(cf)[-n:]
            row = _find_row(cf, "Issue", "Phát hành", "issuedShare", "cổ phiếu")
            result["data"]["phcp"] = (
                _to_mil(_pad([safe_float(row.get(c, 0)) for c in year_cols_c], n))
                if row is not None
                else [0] * n
            )
        else:
            result["data"]["phcp"] = [0] * n
    except Exception:
        result["data"]["phcp"] = [0] * n

    # 4. Ratios
    try:
        ratio = fin.ratio(period=period)
        if ratio is not None and not ratio.empty:
            result["data"]["roe_ratio"] = _ratio_row_values(ratio, n, "ROE (%)", "ROE", "roe")
            result["data"]["roa_ratio"] = _ratio_row_values(ratio, n, "ROA (%)", "ROA", "roa")
            result["data"]["eps_ratio"] = _ratio_row_values(ratio, n, "EPS (VND)", "EPS", "eps")
            result["data"]["bvps_ratio"] = _ratio_row_values(ratio, n, "BVPS (VND)", "BVPS", "bvps")
        else:
            for k in ["roe_ratio", "roa_ratio", "eps_ratio", "bvps_ratio"]:
                result["data"][k] = [0] * n
    except Exception:
        for k in ["roe_ratio", "roa_ratio", "eps_ratio", "bvps_ratio"]:
            result["data"][k] = [0] * n

    # 5. Latest price + P/E calculation
    pe_list = [0.0] * n
    price_vnd = 0.0
    try:
        from vnstock import Quote
        today = str(datetime.date.today())
        m_ago = str(datetime.date.today() - datetime.timedelta(days=20))
        quote = Quote(symbol=ticker, source="KBS").history(start=m_ago, end=today)
        if quote is not None and not quote.empty:
            raw_p = safe_float(quote["close"].iloc[-1])
            price_vnd = raw_p if raw_p > 1000 else raw_p * 1000.0
    except Exception as e:
        result["errors"].append(f"Price: {str(e)[:80]}")

    if price_vnd > 0 and bal is not None and inc is not None:
        try:
            pc_row = _find_row(bal, "Paid-in capital", "Vốn góp", "Common shares")
            ln_row = _find_row(inc, "Attributable to parent company", "Lợi nhuận của Cổ đông của Công ty mẹ")
            yr_b, yr_i = _get_year_cols(bal), _get_year_cols(inc)
            if pc_row is not None and ln_row is not None and yr_b and yr_i:
                paid = safe_float(pc_row.get(yr_b[-1], 0))
                lnst_last = safe_float(ln_row.get(yr_i[-1], 0))
                if paid > 0 and lnst_last > 0:
                    eps = lnst_last / (paid / 10_000)
                    pe_calc = round(price_vnd / eps, 1)
                    if 1 < pe_calc < 500:
                        pe_list[-1] = pe_calc
        except Exception:
            pass

    eps_arr = result["data"].get("eps_ratio", [0] * n)
    if price_vnd > 0:
        for i in range(n):
            if pe_list[i] == 0 and eps_arr[i] and eps_arr[i] > 0:
                pe_c = round(price_vnd / eps_arr[i], 1)
                if 1 < pe_c < 500:
                    pe_list[i] = pe_c
    result["data"]["pe"] = pe_list

    buffett = compute_buffett_score(result["data"], n)
    result["buffett"] = buffett
    result["data"]["roe_arr"] = buffett["roe_arr"]
    result["data"]["roa_arr"] = buffett["roa_arr"]
    result["overview"] = {
        "ticker": ticker,
        "price_vnd": round(price_vnd, 0),
        "price_k": round(price_vnd / 1000, 2) if price_vnd else 0,
    }

    if not result.get("income_ok") and not result.get("balance_ok"):
        result["ok"] = False
        result["message"] = f"Không tìm thấy BCTC cho {ticker}"
    else:
        cache_set(cache_key, ticker, "fundamental", result)

    return result
