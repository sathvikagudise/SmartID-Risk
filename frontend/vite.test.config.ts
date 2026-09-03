import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

/**
 * Test harness build config (Phase 6.3).
 *
 * Bundles `RiskDashboard.test.tsx` for Node execution using react-dom/server.
 * This avoids adding a component test framework (vitest/jsdom/@testing-library),
 * which are not installed and are intentionally not added per Phase 6.3 scope.
 */
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  build: {
    ssr: process.env.TEST_ENTRY ?? "./tests/RiskDashboard.test.tsx",
    outDir: "dist-tests",
    rollupOptions: {
      output: {
        format: "es",
      },
    },
  },
  ssr: {
    noExternal: ["framer-motion", "lucide-react"],
  },
});
