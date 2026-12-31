import React, { useEffect, useRef, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeftRight,
  Bell,
  Calendar,
  CheckCircle2,
  Cpu,
  FileBarChart2,
  LayoutDashboard,
  LogOut,
  Menu,
  Repeat,
  Search,
  Settings,
  Shield,
  ShieldCheck,
  TrendingUp,
  User,
  X,
} from "lucide-react";
import { useSecurityData } from "../context/SecurityDataContext";
import { ImportCsvModal } from "./ImportCsvModal";
import { SubscriptionDetailModal } from "./SubscriptionDetailModal";
import { ModalDialog } from "./ModalDialog";
import { StatusBadge } from "./StatusBadge";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/transactions", label: "Transactions", icon: ArrowLeftRight },
  { to: "/subscriptions", label: "Subscriptions", icon: Repeat },
  { to: "/suspicious", label: "Suspicious Payments", icon: AlertTriangle, badgeKey: "suspicious" },
  { to: "/price-changes", label: "Price Changes", icon: TrendingUp, badgeKey: "priceHikes" },
  { to: "/essentials", label: "Essential Payments", icon: ShieldCheck },
  { to: "/reports", label: "Reports", icon: FileBarChart2 },
  { to: "/settings", label: "Settings", icon: Settings },
];

const ROUTE_TITLES = {
  "/": "Security overview",
  "/transactions": "Transactions ledger",
  "/subscriptions": "Subscription management",
  "/suspicious": "Suspicious payment monitor",
  "/price-changes": "Price change monitor",
  "/essentials": "Essential payment protection",
  "/reports": "Security reports",
  "/settings": "Settings & monitoring rules",
};

export function Layout({ children }) {
  const location = useLocation();
  const navigate = useNavigate();
  const {
    alerts,
    subscriptions,
    isLocalMode,
    globalSearch,
    setGlobalSearch,
    dateRange,
    setDateRange,
    toast,
    setToast,
    setSelectedSubKey,
    handleMarkAlertReviewed,
    isDemoData,
  } = useSecurityData();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [logoutModalOpen, setLogoutModalOpen] = useState(false);
  const drawerRef = useRef(null);
  const notifContainerRef = useRef(null);

  const unreadAlerts = alerts.filter((a) => !a.is_read);
  const suspiciousCount = subscriptions.filter(
    (s) => s.status === "suspicious" || s.status === "trial_trap"
  ).length;
  const priceHikeCount = subscriptions.filter((s) => s.status === "price_hike").length;
  const badgeCounts = { suspicious: suspiciousCount, priceHikes: priceHikeCount };

  const pageTitle = ROUTE_TITLES[location.pathname] || "SubGuard";

  useEffect(() => {
    const dialog = drawerRef.current;
    if (!dialog) return;
    if (mobileOpen && !dialog.open) {
      dialog.showModal();
    } else if (!mobileOpen && dialog.open) {
      dialog.close();
    }
  }, [mobileOpen]);

  useEffect(() => {
    const dialog = drawerRef.current;
    if (!dialog) return undefined;
    const onClose = () => setMobileOpen(false);
    dialog.addEventListener("close", onClose);
    return () => dialog.removeEventListener("close", onClose);
  }, []);

  useEffect(() => {
    if (!notifOpen) return undefined;
    const handleClickOutside = (e) => {
      if (notifContainerRef.current && !notifContainerRef.current.contains(e.target)) {
        setNotifOpen(false);
      }
    };
    const handleEsc = (e) => {
      if (e.key === "Escape") setNotifOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleEsc);
    };
  }, [notifOpen]);

  const handleSearchKeyDown = (e) => {
    if (e.key === "Enter" && location.pathname !== "/transactions" && location.pathname !== "/") {
      navigate("/transactions");
    }
  };

  const renderSidebarInner = (isMobile = false) => (
    <div className="flex h-full flex-col bg-sidebar text-surface">
      <div className="flex items-center justify-between border-b border-sidebar-border px-5 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-control bg-accent text-surface">
            <Shield className="h-4 w-4" aria-hidden="true" />
          </div>
          <div className="min-w-0 leading-tight">
            <div className="text-sm font-semibold text-surface">SubGuard</div>
            <div className="truncate text-xs text-slate-400">Mandate Firewall</div>
          </div>
        </div>
        {isMobile ? (
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation menu"
            className="flex h-9 w-9 items-center justify-center rounded-control text-slate-300 hover:bg-sidebar-hover hover:text-surface"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        ) : null}
      </div>

      <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-3 py-4">
        <ul className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const count = item.badgeKey ? badgeCounts[item.badgeKey] : 0;
            return (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.end}
                  onClick={() => {
                    if (isMobile) setMobileOpen(false);
                  }}
                  className={({ isActive }) =>
                    `flex min-h-[40px] items-center justify-between rounded-control px-3 py-2 text-sm font-medium ${
                      isActive
                        ? "bg-accent text-surface"
                        : "text-slate-300 hover:bg-sidebar-hover hover:text-surface"
                    }`
                  }
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </span>
                  {count > 0 ? (
                    <span className="rounded-md bg-white/15 px-2 py-0.5 text-xs font-medium tabular-nums text-surface">
                      {count}
                    </span>
                  ) : null}
                </NavLink>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="border-t border-sidebar-border p-3">
        <div className="flex items-center gap-2.5 rounded-control px-2.5 py-2">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-sidebar-hover text-xs font-semibold text-surface">
            AR
          </div>
          <div className="min-w-0 flex-1 leading-tight">
            <div className="truncate text-sm font-medium text-surface">Aarav Rao</div>
            <div className="truncate text-xs text-slate-400">
              {isDemoData ? "Synthetic demo profile" : "Local security workspace"}
            </div>
          </div>
        </div>
        <div className="mt-1 grid grid-cols-2 gap-1.5">
          <button
            type="button"
            onClick={() => {
              if (isMobile) setMobileOpen(false);
              navigate("/settings");
            }}
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-control px-2.5 text-xs font-medium text-slate-300 hover:bg-sidebar-hover hover:text-surface"
          >
            <User className="h-3.5 w-3.5" aria-hidden="true" />
            Account
          </button>
          <button
            type="button"
            onClick={() => {
              if (isMobile) setMobileOpen(false);
              setLogoutModalOpen(true);
            }}
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-control px-2.5 text-xs font-medium text-slate-300 hover:bg-sidebar-hover hover:text-surface"
          >
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            Logout
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-canvas text-ink">
      {/* Desktop fixed sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:flex lg:w-64 lg:flex-col">
        {renderSidebarInner(false)}
      </aside>

      {/* Mobile native <dialog> drawer */}
      <dialog
        ref={drawerRef}
        aria-label="Navigation menu"
        className="drawer-dialog lg:hidden"
        onClick={(e) => {
          if (e.target === drawerRef.current) setMobileOpen(false);
        }}
      >
        <div className="h-full w-72 max-w-[82vw] shadow-popover">
          {renderSidebarInner(true)}
        </div>
      </dialog>

      {/* Main content shell */}
      <div className="flex min-w-0 flex-1 flex-col lg:pl-64">
        <header className="sticky top-0 z-20 border-b border-line bg-surface/95 backdrop-blur-sm">
          <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation menu"
                aria-expanded={mobileOpen}
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-control border border-line text-ink hover:bg-surface-subtle lg:hidden"
              >
                <Menu className="h-5 w-5" aria-hidden="true" />
              </button>
              <h1 className="truncate text-base font-semibold text-ink sm:text-lg">
                {pageTitle}
              </h1>
              {isLocalMode ? (
                <span
                  title="Running client-side detection engine with browser localStorage (no backend server required)"
                  className="hidden shrink-0 items-center gap-1 rounded-md border border-accent/25 bg-accent-soft px-2 py-0.5 text-[11px] font-medium text-accent sm:inline-flex"
                >
                  <Cpu className="h-3 w-3" aria-hidden="true" />
                  Local Browser Mode
                </span>
              ) : null}
            </div>

            <div className="flex items-center gap-2 sm:gap-3">
              <label className="relative hidden md:block">
                <span className="sr-live">Search transactions</span>
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={globalSearch}
                  onChange={(e) => setGlobalSearch(e.target.value)}
                  onKeyDown={handleSearchKeyDown}
                  placeholder="Search merchants or methods"
                  className="h-9 w-56 rounded-control border border-line bg-canvas pl-9 pr-3 text-sm text-ink placeholder:text-muted focus:border-accent focus:bg-surface lg:w-72"
                />
              </label>

              <label className="relative hidden sm:inline-flex items-center">
                <span className="sr-live">Date window filter</span>
                <Calendar
                  className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-muted"
                  aria-hidden="true"
                />
                <select
                  value={dateRange}
                  onChange={(e) => setDateRange(e.target.value)}
                  aria-label="Date range"
                  className="h-9 rounded-control border border-line bg-surface pl-8 pr-7 text-xs font-medium text-ink hover:bg-surface-subtle"
                >
                  <option value="7d">Last 7 days</option>
                  <option value="30d">Last 30 days</option>
                  <option value="6m">Last 6 months</option>
                  <option value="1y">Last 1 year</option>
                </select>
              </label>

              {/* Notification dropdown */}
              <div ref={notifContainerRef} className="relative">
                <button
                  type="button"
                  onClick={() => setNotifOpen((prev) => !prev)}
                  aria-label={`Notifications (${unreadAlerts.length} unread)`}
                  aria-expanded={notifOpen}
                  className="relative flex h-9 w-9 items-center justify-center rounded-control border border-line bg-surface text-ink hover:bg-surface-subtle"
                >
                  <Bell className="h-4 w-4" aria-hidden="true" />
                  {unreadAlerts.length > 0 ? (
                    <span className="absolute -right-1 -top-1 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-danger px-1 text-[10px] font-semibold tabular-nums text-surface">
                      {unreadAlerts.length}
                    </span>
                  ) : null}
                </button>

                {notifOpen ? (
                  <div className="absolute right-0 mt-2 w-80 max-w-[90vw] rounded-card border border-line bg-surface shadow-popover">
                    <div className="flex items-center justify-between border-b border-line px-4 py-3">
                      <span className="text-sm font-semibold text-ink">
                        Security alerts ({unreadAlerts.length} unread)
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          setNotifOpen(false);
                          navigate("/suspicious");
                        }}
                        className="text-xs font-medium text-accent hover:text-accent-hover"
                      >
                        View all
                      </button>
                    </div>
                    <div className="max-h-80 divide-y divide-line overflow-y-auto">
                      {alerts.length === 0 ? (
                        <div className="px-4 py-6 text-center text-xs text-muted">
                          No payment alerts right now.
                        </div>
                      ) : (
                        alerts.map((alert) => (
                          <div key={alert.id} className="px-4 py-3">
                            <div className="flex items-center justify-between gap-2">
                              <span className="truncate text-sm font-medium text-ink">
                                {alert.merchant}
                              </span>
                              <StatusBadge
                                status={alert.is_read ? "reviewed" : alert.alert_type}
                              />
                            </div>
                            <p className="mt-1 line-clamp-2 text-xs text-muted">
                              {alert.message}
                            </p>
                            <div className="mt-2 flex items-center gap-3">
                              <button
                                type="button"
                                onClick={() => {
                                  setNotifOpen(false);
                                  setSelectedSubKey(alert.merchant_key);
                                }}
                                className="text-xs font-medium text-accent hover:text-accent-hover"
                              >
                                View details
                              </button>
                              {!alert.is_read ? (
                                <button
                                  type="button"
                                  onClick={() => handleMarkAlertReviewed(alert.id, true)}
                                  className="inline-flex items-center gap-1 text-xs font-medium text-muted hover:text-ink"
                                >
                                  <CheckCircle2 className="h-3.5 w-3.5 text-success" aria-hidden="true" />
                                  Mark reviewed
                                </button>
                              ) : null}
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                ) : null}
              </div>

              <button
                type="button"
                onClick={() => navigate("/settings")}
                aria-label="Open account settings"
                className="flex h-9 w-9 items-center justify-center rounded-full bg-sidebar text-xs font-semibold text-surface hover:opacity-90"
              >
                AR
              </button>
            </div>
          </div>
        </header>

        {toast ? (
          <div className="mx-auto w-full max-w-[1440px] px-4 pt-4 sm:px-6 lg:px-8">
            <div
              role="status"
              className={`flex items-center justify-between gap-3 rounded-control border px-4 py-2.5 text-sm ${
                toast.type === "error"
                  ? "border-danger/30 bg-danger-soft text-danger"
                  : "border-success/30 bg-success-soft text-success"
              }`}
            >
              <span>{toast.message}</span>
              <button
                type="button"
                onClick={() => setToast(null)}
                aria-label="Dismiss notification"
                className="rounded p-1 hover:bg-black/5"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        ) : null}

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>

      <ImportCsvModal />
      <SubscriptionDetailModal />

      <ModalDialog
        open={logoutModalOpen}
        onClose={() => setLogoutModalOpen(false)}
        title="Local session mode"
        subtitle="Authentication status"
        maxWidthClass="max-w-md"
      >
        <p className="text-sm text-muted">
          SubGuard is currently running in local single-user workspace mode against your local SQLite
          database. Multi-user authentication and sign-out sessions are in development and not
          enabled in this build.
        </p>
        <div className="mt-5 flex justify-end">
          <button
            type="button"
            onClick={() => setLogoutModalOpen(false)}
            className="inline-flex h-9 items-center rounded-control bg-accent px-4 text-sm font-medium text-surface hover:bg-accent-hover"
          >
            Stay in workspace
          </button>
        </div>
      </ModalDialog>
    </div>
  );
}
