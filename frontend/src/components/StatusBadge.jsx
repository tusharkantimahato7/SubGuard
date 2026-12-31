import React from "react";

const STATUS_STYLES = {
  subscription: {
    label: "Active subscription",
    classes: "bg-accent-soft text-accent border-accent/20",
  },
  price_hike: {
    label: "Price increased",
    classes: "bg-warning-soft text-warning border-warning/30",
  },
  trial_trap: {
    label: "Trial trap",
    classes: "bg-danger-soft text-danger border-danger/25",
  },
  suspicious: {
    label: "Needs review",
    classes: "bg-danger-soft text-danger border-danger/25",
  },
  essential: {
    label: "Essential",
    classes: "bg-success-soft text-success border-success/25",
  },
  regular: {
    label: "Regular",
    classes: "bg-surface-subtle text-muted border-line",
  },
  high: {
    label: "High priority",
    classes: "bg-danger-soft text-danger border-danger/25",
  },
  medium: {
    label: "Medium priority",
    classes: "bg-warning-soft text-warning border-warning/30",
  },
  upcoming: {
    label: "Upcoming",
    classes: "bg-accent-soft text-accent border-accent/20",
  },
  reviewed: {
    label: "Reviewed",
    classes: "bg-success-soft text-success border-success/25",
  },
  review_hold: {
    label: "Marked for review",
    classes: "bg-warning-soft text-warning border-warning/30",
  },
};

export function StatusBadge({ status, labelOverride }) {
  const cfg = STATUS_STYLES[status] || STATUS_STYLES.regular;
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${cfg.classes}`}
    >
      {labelOverride || cfg.label}
    </span>
  );
}
