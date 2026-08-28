export const APP_NAME = "VerifID";
export const APP_TAGLINE = "AI-Powered Identity Verification";

export const ROUTES = {
  HOME: "/",
  LOGIN: "/login",
  REGISTER: "/register",
  DASHBOARD: "/dashboard",
  VERIFY: "/verify",
  HISTORY: "/history",
  ADMIN: "/admin",
  SETTINGS: "/settings",
} as const;

export const VERIFICATION_THRESHOLD = 0.6;

export const NAV_ITEMS = [
  { href: ROUTES.DASHBOARD, label: "Dashboard", icon: "LayoutDashboard" },
  { href: ROUTES.VERIFY, label: "Verify", icon: "ShieldCheck" },
  { href: ROUTES.HISTORY, label: "History", icon: "Clock" },
] as const;

export const ADMIN_NAV_ITEMS = [
  { href: ROUTES.ADMIN, label: "Admin", icon: "Users" },
] as const;
