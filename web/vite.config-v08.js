import { defineConfig } from "vite";

// v0.8 try page only, built into ../docs next to the v0.7 pages (which are left as they are).
export default defineConfig({
  base: "./",
  build: { outDir: "../docs", emptyOutDir: false, target: "es2022", rollupOptions: { input: { "try-v08": "try-v08.html" } } },
});
