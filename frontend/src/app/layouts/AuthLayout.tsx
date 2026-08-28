import { Outlet, Navigate, Link } from "react-router-dom";
import { isAuthenticated } from "@/lib/auth-storage";
import { ShieldCheck, Moon, Sun } from "lucide-react";
import { useTheme } from "@/lib/theme-provider";
import { APP_NAME } from "@/lib/constants";

export default function AuthLayout() {
  const { theme, toggle } = useTheme();

  if (isAuthenticated()) {
    return <Navigate to="/dashboard" replace />;
  }

  return (
    <div className="relative min-h-screen overflow-hidden bg-gradient-to-br from-background via-background to-primary/5">
      {/* Background decoration */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -right-40 -top-40 h-80 w-80 rounded-full bg-primary/5 blur-3xl" />
        <div className="absolute -bottom-40 -left-40 h-80 w-80 rounded-full bg-primary/10 blur-3xl" />
      </div>

      {/* Header */}
      <header className="relative z-10 flex h-16 items-center justify-between px-6">
        <Link to="/" className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary">
            <ShieldCheck className="h-4 w-4 text-primary-foreground" />
          </div>
          <span className="text-sm font-semibold">{APP_NAME}</span>
        </Link>
        <button
          onClick={toggle}
          className="rounded-lg p-2 text-muted-foreground transition-colors hover:bg-accent"
        >
          {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>
      </header>

      {/* Content */}
      <main className="relative z-10 flex items-center justify-center px-4 pb-16" style={{ minHeight: "calc(100vh - 4rem)" }}>
        <Outlet />
      </main>
    </div>
  );
}
