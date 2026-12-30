import { useEffect, useRef } from "react";
import { createChart, ColorType } from "lightweight-charts";

/**
 * Interactive candlestick + volume + MA20/MA50 chart with user's BUY/SELL trade markers.
 * Uses ResizeObserver so charts never render blank when switching tabs.
 */
export default function StockChart({ history = [], trades = [], height = 380 }) {
  const containerRef = useRef(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !history.length) return;

    const chart = createChart(el, {
      width: el.clientWidth || 600,
      height,
      layout: {
        background: { type: ColorType.Solid, color: "#0b0f19" },
        textColor: "#94a3b8",
        fontFamily: "'JetBrains Mono', monospace",
      },
      grid: {
        vertLines: { color: "rgba(35,48,71,0.4)" },
        horzLines: { color: "rgba(35,48,71,0.4)" },
      },
      rightPriceScale: { borderColor: "#233047" },
      timeScale: { borderColor: "#233047", timeVisible: false },
      crosshair: { mode: 1 },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#10b981",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#10b981",
      wickDownColor: "#ef4444",
    });

    const volSeries = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "vol",
    });
    chart.priceScale("vol").applyOptions({
      scaleMargins: { top: 0.82, bottom: 0 },
    });

    const ma20Series = chart.addLineSeries({
      color: "#f59e0b",
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: false,
    });
    const ma50Series = chart.addLineSeries({
      color: "#6366f1",
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: false,
    });

    // Deduplicate and sort ascending by time
    const seen = new Set();
    const sorted = [];
    for (const row of history) {
      if (!row.time || seen.has(row.time)) continue;
      seen.add(row.time);
      sorted.push(row);
    }
    sorted.sort((a, b) => (a.time < b.time ? -1 : 1));

    const validDates = new Set(sorted.map((d) => d.time));

    candleSeries.setData(
      sorted.map((d) => ({
        time: d.time,
        open: Number(d.open),
        high: Number(d.high),
        low: Number(d.low),
        close: Number(d.close),
      }))
    );

    volSeries.setData(
      sorted.map((d) => ({
        time: d.time,
        value: Number(d.volume || 0),
        color: Number(d.close) >= Number(d.open) ? "rgba(16,185,129,0.28)" : "rgba(239,68,68,0.28)",
      }))
    );

    ma20Series.setData(
      sorted.filter((d) => d.ma20 != null).map((d) => ({ time: d.time, value: Number(d.ma20) }))
    );
    ma50Series.setData(
      sorted.filter((d) => d.ma50 != null).map((d) => ({ time: d.time, value: Number(d.ma50) }))
    );

    // Overlay BUY / SELL markers from trading journal
    const markers = trades
      .filter((tr) => tr.trade_date && validDates.has(tr.trade_date.slice(0, 10)) && (tr.side === "BUY" || tr.side === "SELL"))
      .map((tr) => ({
        time: tr.trade_date.slice(0, 10),
        position: tr.side === "BUY" ? "belowBar" : "aboveBar",
        color: tr.side === "BUY" ? "#10b981" : "#ef4444",
        shape: tr.side === "BUY" ? "arrowUp" : "arrowDown",
        text: `${tr.side === "BUY" ? "MUA" : "BÁN"} ${tr.shares}`,
      }))
      .sort((a, b) => (a.time < b.time ? -1 : 1));

    if (markers.length) {
      candleSeries.setMarkers(markers);
    }

    chart.timeScale().fitContent();

    const ro = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const w = entry.contentRect.width;
        if (w > 0) chart.applyOptions({ width: w });
      }
    });
    ro.observe(el);

    return () => {
      ro.disconnect();
      chart.remove();
    };
  }, [history, trades, height]);

  return (
    <div>
      <div ref={containerRef} style={{ width: "100%", height }} />
      <div style={{ display: "flex", gap: 16, fontSize: 11, color: "var(--text-2)", marginTop: 8, flexWrap: "wrap" }}>
        <span><span style={{ color: "#f59e0b" }}>━</span> MA20</span>
        <span><span style={{ color: "#6366f1" }}>━</span> MA50</span>
        <span><span style={{ color: "#10b981" }}>▲</span> Điểm MUA (nhật ký)</span>
        <span><span style={{ color: "#ef4444" }}>▼</span> Điểm BÁN (nhật ký)</span>
      </div>
    </div>
  );
}
