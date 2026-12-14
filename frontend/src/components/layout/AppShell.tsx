import React, { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Briefcase,
  Cpu,
  FileCheck2,
  FileSpreadsheet,
  FileText,
  History,
  KanbanSquare,
  Layers,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Moon,
  Settings,
  Sparkles,
  Sun,
  UserCheck,
  UserCircle,
  Wand2,
  X,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useTheme } from "@/hooks/useTheme";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const PRIMARY_NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/master-resume", label: "Master Resume", icon: UserCheck },
  { to: "/analyze", label: "Job Matcher", icon: Sparkles },
  { to: "/studio", label: "AI Application Studio", icon: Wand2 },
  { to: "/generated-resumes", label: "Generated Resumes", icon: FileCheck2 },
  { to: "/emails", label: "Email Drafts", icon: Mail },
  { to: "/applications", label: "Application Tracker", icon: KanbanSquare },
  { to: "/bulk", label: "Bulk Processing", icon: FileSpreadsheet },
  { to: "/settings", label: "Settings", icon: Settings },
];

const ML_TOOL_ITEMS = [
  { to: "/resumes", label: "Resume Upload", icon: FileText },
  { to: "/jobs", label: "Job Descriptions", icon: Briefcase },
  { to: "/batch-match", label: "Job Ranking", icon: Layers },
  { to: "/skill-gaps", label: "Skill Gap Analysis", icon: BarChart3 },
  { to: "/history", label: "Analysis History", icon: History },
  { to: "/model-performance", label: "Model Performance", icon: Cpu },
  { to: "/profile", label: "Account Profile", icon: UserCircle },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { resolvedTheme, setTheme } = useTheme();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const toggleTheme = () => {
    setTheme(resolvedTheme === "dark" ? "light" : "dark");
  };

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  const renderLink = ({ to, label, icon: Icon }: { to: string; label: string; icon: typeof LayoutDashboard }) => (
    <NavLink
      key={to}
      to={to}
      onClick={() => setMobileOpen(false)}
      className={({ isActive }) =>
        cn(
          "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
          isActive
            ? "bg-primary/10 text-primary"
            : "text-muted-foreground hover:bg-muted hover:text-foreground"
        )
      }
    >
      <Icon className="h-4 w-4 shrink-0" />
      <span className="truncate">{label}</span>
    </NavLink>
  );

  const NavContent = () => (
    <div className="flex h-full flex-col justify-between p-4">
      <div className="space-y-5">
        <Link to="/dashboard" className="flex items-center gap-2.5 px-2" onClick={() => setMobileOpen(false)}>
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-blue-500 text-white shadow-sm">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight">HireMatch AI</p>
            <p className="text-[11px] text-muted-foreground">Application &amp; ML Studio</p>
          </div>
        </Link>

        <nav className="space-y-1" aria-label="Main Navigation">
          {PRIMARY_NAV_ITEMS.map(renderLink)}
        </nav>

        <div className="border-t pt-3">
          <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
            ML &amp; Matching Tools
          </p>
          <nav className="space-y-0.5" aria-label="ML Tools Navigation">
            {ML_TOOL_ITEMS.map(renderLink)}
          </nav>
        </div>
      </div>

      <div className="mt-4 space-y-3 border-t pt-4">
        <div className="px-2">
          <p className="truncate text-sm font-medium">{user?.full_name}</p>
          <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" className="flex-1" onClick={toggleTheme}>
            {resolvedTheme === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            {resolvedTheme === "dark" ? "Light" : "Dark"}
          </Button>
          <Button variant="ghost" size="sm" onClick={handleLogout} aria-label="Sign out">
            <LogOut className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r bg-card md:block">
        <div className="sticky top-0 h-screen overflow-y-auto">
          <NavContent />
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 w-64 overflow-y-auto bg-card shadow-xl">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-4 rounded-md p-1 text-muted-foreground hover:bg-muted"
              aria-label="Close navigation"
            >
              <X className="h-5 w-5" />
            </button>
            <NavContent />
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b bg-card/80 px-4 backdrop-blur md:hidden">
          <button
            onClick={() => setMobileOpen(true)}
            className="rounded-md p-2 text-muted-foreground hover:bg-muted"
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-bold">HireMatch AI</span>
          <Button variant="ghost" size="icon" onClick={toggleTheme} aria-label="Toggle theme">
            {resolvedTheme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
