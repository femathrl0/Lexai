import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// Separado do vite.config.ts para os testes não carregarem o Tailwind.
export default defineConfig({
  plugins: [react()],
  test: { include: ["tests/**/*.test.{ts,tsx}"], environment: "node" },
});
