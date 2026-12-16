import { defineConfig } from "vite";

// Static site, built into ../docs for GitHub Pages. ../docs also holds the results data, so the build must not empty it.
export default defineConfig({
  base: "./",
  build: { outDir: "../docs", emptyOutDir: false, target: "es2022", rollupOptions: { input: { try: "try.html", main: "index.html" } } },
});
