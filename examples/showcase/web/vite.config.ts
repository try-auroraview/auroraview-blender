import type { Plugin } from "vite";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

/**
 * Strip ES module CORS attributes and emit a single classic `<script defer>`
 * bundle so sandboxed Chromium `file://` offscreen surfaces and Core
 * `https://auroraview.localhost/` / `auroraview://` hosts load identically.
 */
function auroraProtocolCompatPlugin(): Plugin {
  return {
    name: "aurora-protocol-compat",
    transformIndexHtml(html) {
      return html
        .replace(/<script\s+type="module"\s+crossorigin\s+/g, "<script defer ")
        .replace(/<script\s+type="module"\s+/g, "<script defer ")
        .replace(/\s+crossorigin(?=>|\s)/g, "");
    },
  };
}

export default defineConfig({
  base: "./",
  plugins: [react(), auroraProtocolCompatPlugin()],
  build: {
    target: "es2022",
    cssCodeSplit: false,
    rollupOptions: {
      output: {
        format: "iife",
        name: "NeoGridWeb",
        inlineDynamicImports: true,
        entryFileNames: "assets/neogrid-app.js",
        assetFileNames: "assets/[name][extname]",
      },
    },
  },
});
