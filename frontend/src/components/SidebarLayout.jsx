import { useState } from "react";
import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  History,
  Cpu,
  FileSpreadsheet,
  Leaf,
  Menu,
  X,
  ShieldCheck,
  AlertTriangle,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/history", label: "Inspection History", icon: History },
  { to: "/about", label: "Model & Metrics", icon: Cpu },
];

export default function SidebarLayout({ modelReady, children }) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen flex bg-forest-50 text-slate-800">
      {/* Mobile Sidebar Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/60 backdrop-blur-sm lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Dark Forest Navigation Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-forest-950 text-white flex flex-col justify-between transition-transform duration-300 ease-out lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div>
          <div className="flex items-center justify-between px-5 py-5 border-b border-white/10">
            <NavLink
              to="/"
              onClick={() => setMobileOpen(false)}
              className="flex items-center gap-3"
            >
              <span className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-400 to-forest-500 flex items-center justify-center shadow-lg shadow-emerald-950/50">
                <Leaf className="w-5 h-5 text-white" />
              </span>
              <div>
                <div className="font-bold text-lg leading-tight tracking-tight">
                  FreshVision <span className="text-emerald-400">AI</span>
                </div>
                <div className="text-[11px] text-emerald-200/70">Quality Inspection</div>
              </div>
            </NavLink>
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="lg:hidden p-1.5 rounded-lg text-slate-300 hover:bg-white/10"
              aria-label="Close sidebar"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          <nav className="px-3 py-5 space-y-1.5">
            {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors duration-150 ${
                    isActive
                      ? "bg-emerald-500/20 text-emerald-300 border border-emerald-400/30"
                      : "text-slate-300 hover:bg-white/5 hover:text-white"
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{label}</span>
              </NavLink>
            ))}

            <div className="pt-4 mt-4 border-t border-white/10">
              <a
                href="/download/csv"
                className="flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium bg-emerald-500 text-forest-950 hover:bg-emerald-400 transition-colors"
              >
                <FileSpreadsheet className="w-4 h-4 shrink-0" />
                <span>Export CSV History</span>
              </a>
            </div>
          </nav>
        </div>

        {/* Sidebar Model Status Footer */}
        <div className="p-4 m-3 rounded-2xl bg-white/5 border border-white/10">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
            {modelReady ? (
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
            ) : (
              <AlertTriangle className="w-4 h-4 text-amber-400" />
            )}
            <span>AI Engine Status</span>
          </div>
          <div className="flex items-center gap-2 text-sm font-semibold">
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                modelReady ? "bg-emerald-400 animate-pulse" : "bg-amber-400"
              }`}
            />
            <span>{modelReady ? "EfficientNet-B0 Ready" : "Model Training Required"}</span>
          </div>
          <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">
            {modelReady
              ? "Grad-CAM & SQLite audit trail active."
              : "Train model via `python -m model.train` to enable live inference."}
          </p>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Mobile Header */}
        <header className="sticky top-0 z-20 bg-white/90 backdrop-blur border-b border-emerald-100 px-4 py-3 flex items-center justify-between lg:hidden">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="p-2 rounded-lg text-forest-900 hover:bg-emerald-50"
            aria-label="Open menu"
          >
            <Menu className="w-5 h-5" />
          </button>
          <span className="font-bold text-forest-900">
            FreshVision <span className="text-emerald-600">AI</span>
          </span>
          <a
            href="/download/csv"
            className="text-xs font-semibold px-2.5 py-1.5 rounded-lg bg-emerald-600 text-white"
          >
            CSV
          </a>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
