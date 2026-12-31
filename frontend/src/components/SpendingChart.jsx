import React, { useMemo, useState } from "react";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Tooltip,
  Legend,
  Filler,
} from "chart.js";
import { Bar, Line } from "react-chartjs-2";
import { BarChart3, TrendingUp } from "lucide-react";
import { daysBetweenIso, formatInrFromPaise } from "../services/format";

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  Tooltip,
  Legend,
  Filler
);

const RANGE_OPTIONS = [
  { id: "7d", label: "7 days", days: 7 },
  { id: "30d", label: "30 days", days: 30 },
  { id: "6m", label: "6 months", days: 185 },
  { id: "1y", label: "1 year", days: 366 },
];

function formatBucketLabel(key, isDaily) {
  if (isDaily) {
    const [, m, d] = key.split("-");
    const dt = new Date(Date.UTC(2026, Number(m) - 1, Number(d)));
    return new Intl.DateTimeFormat("en-IN", {
      day: "2-digit",
      month: "short",
      timeZone: "UTC",
    }).format(dt);
  }
  const [y, m] = key.split("-");
  const dt = new Date(Date.UTC(Number(y), Number(m) - 1, 1));
  return new Intl.DateTimeFormat("en-IN", {
    month: "short",
    year: "2-digit",
    timeZone: "UTC",
  }).format(dt);
}

export function SpendingChart({ transactions, range, onRangeChange, latestDate }) {
  const [chartMode, setChartMode] = useState("line");

  const activeRange = RANGE_OPTIONS.find((r) => r.id === range) || RANGE_OPTIONS[2];
  const isDaily = activeRange.days <= 30;

  const series = useMemo(() => {
    if (!transactions.length || !latestDate) {
      return { labels: [], total: [], subscriptions: [], essentials: [], other: [] };
    }

    const filtered = transactions.filter((tx) => {
      const diff = daysBetweenIso(tx.txn_date, latestDate);
      return diff !== null && diff >= 0 && diff <= activeRange.days;
    });

    const buckets = new Map();
    for (const tx of filtered) {
      const key = isDaily ? tx.txn_date : tx.txn_date.slice(0, 7);
      if (!buckets.has(key)) {
        buckets.set(key, { total: 0, subscriptions: 0, essentials: 0, other: 0 });
      }
      const b = buckets.get(key);
      const paise = Number(tx.amount_paise) || 0;
      b.total += paise;
      if (tx.classification === "essential") {
        b.essentials += paise;
      } else if (
        tx.classification === "subscription" ||
        tx.classification === "price_hike" ||
        tx.classification === "trial_trap" ||
        tx.classification === "suspicious"
      ) {
        b.subscriptions += paise;
      } else {
        b.other += paise;
      }
    }

    const sortedKeys = Array.from(buckets.keys()).sort();
    return {
      labels: sortedKeys.map((k) => formatBucketLabel(k, isDaily)),
      total: sortedKeys.map((k) => buckets.get(k).total / 100),
      subscriptions: sortedKeys.map((k) => buckets.get(k).subscriptions / 100),
      essentials: sortedKeys.map((k) => buckets.get(k).essentials / 100),
      other: sortedKeys.map((k) => buckets.get(k).other / 100),
    };
  }, [transactions, latestDate, activeRange.days, isDaily]);

  const data = useMemo(() => {
    if (chartMode === "line") {
      return {
        labels: series.labels,
        datasets: [
          {
            label: "Total spending",
            data: series.total,
            borderColor: "#635BFF",
            backgroundColor: "rgba(99, 91, 255, 0.08)",
            borderWidth: 2,
            pointRadius: 3,
            pointHoverRadius: 5,
            tension: 0.25,
            fill: true,
          },
          {
            label: "Essential payments",
            data: series.essentials,
            borderColor: "#16A36A",
            backgroundColor: "transparent",
            borderWidth: 2,
            pointRadius: 2.5,
            tension: 0.25,
          },
          {
            label: "Subscriptions & recurring traps",
            data: series.subscriptions,
            borderColor: "#F59E0B",
            backgroundColor: "transparent",
            borderWidth: 2,
            pointRadius: 2.5,
            tension: 0.25,
          },
          {
            label: "Other spending",
            data: series.other,
            borderColor: "#64748B",
            backgroundColor: "transparent",
            borderWidth: 1.5,
            borderDash: [4, 4],
            pointRadius: 2,
            tension: 0.25,
          },
        ],
      };
    }

    return {
      labels: series.labels,
      datasets: [
        {
          label: "Essential payments",
          data: series.essentials,
          backgroundColor: "#16A36A",
          borderRadius: 4,
          stack: "spend",
        },
        {
          label: "Subscriptions & recurring traps",
          data: series.subscriptions,
          backgroundColor: "#635BFF",
          borderRadius: 4,
          stack: "spend",
        },
        {
          label: "Other spending",
          data: series.other,
          backgroundColor: "#CBD5E1",
          borderRadius: 4,
          stack: "spend",
        },
      ],
    };
  }, [series, chartMode]);

  const options = useMemo(
    () => ({
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: {
          position: "bottom",
          labels: {
            boxWidth: 10,
            boxHeight: 10,
            usePointStyle: true,
            padding: 16,
            color: "#64748B",
            font: { size: 12, family: "Inter, system-ui, sans-serif" },
          },
        },
        tooltip: {
          backgroundColor: "#101828",
          titleColor: "#FFFFFF",
          bodyColor: "#E2E8F0",
          padding: 12,
          cornerRadius: 8,
          callbacks: {
            label(ctx) {
              const paise = Math.round((ctx.parsed.y || 0) * 100);
              return ` ${ctx.dataset.label}: ${formatInrFromPaise(paise)}`;
            },
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: "#64748B", font: { size: 12 } },
        },
        y: {
          stacked: chartMode === "bar",
          grid: { color: "#F1F5F9" },
          ticks: {
            color: "#64748B",
            font: { size: 12 },
            callback(value) {
              return formatInrFromPaise(Math.round(Number(value) * 100), {
                showDecimals: false,
              });
            },
          },
        },
      },
    }),
    [chartMode]
  );

  return (
    <section className="rounded-card border border-line bg-surface p-5 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-ink">Spending analytics</h2>
          <p className="text-sm text-muted">
            Trend split across subscriptions, essential bills, and regular spending
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Time window"
            className="inline-flex rounded-control border border-line bg-canvas p-0.5"
          >
            {RANGE_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => onRangeChange(opt.id)}
                className={`rounded-md border px-2.5 py-1.5 text-xs font-medium ${
                  range === opt.id
                    ? "border-line bg-surface text-ink"
                    : "border-transparent text-muted hover:text-ink"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <div
            role="group"
            aria-label="Chart type"
            className="inline-flex rounded-control border border-line bg-canvas p-0.5"
          >
            <button
              type="button"
              onClick={() => setChartMode("line")}
              aria-label="Line chart"
              className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1.5 text-xs font-medium ${
                chartMode === "line"
                  ? "border-line bg-surface text-ink"
                  : "border-transparent text-muted hover:text-ink"
              }`}
            >
              <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
              Trend
            </button>
            <button
              type="button"
              onClick={() => setChartMode("bar")}
              aria-label="Stacked bar chart"
              className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1.5 text-xs font-medium ${
                chartMode === "bar"
                  ? "border-line bg-surface text-ink"
                  : "border-transparent text-muted hover:text-ink"
              }`}
            >
              <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
              Breakdown
            </button>
          </div>
        </div>
      </div>

      <div className="mt-4 h-[252px] w-full">
        {series.labels.length === 0 ? (
          <div className="flex h-full items-center justify-center rounded-control border border-dashed border-line bg-canvas text-sm text-muted">
            No transactions in the selected window yet. Import a CSV to render spending analytics.
          </div>
        ) : chartMode === "line" ? (
          <Line data={data} options={options} />
        ) : (
          <Bar data={data} options={options} />
        )}
      </div>
    </section>
  );
}
