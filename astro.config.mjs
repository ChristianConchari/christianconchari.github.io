// @ts-check
import { defineConfig } from "astro/config";
import tailwindcss from "@tailwindcss/vite";
import rehypeInlineFigures from "./src/plugins/rehype-inline-figures.mjs";

// https://astro.build/config
export default defineConfig({
  site: "https://christianconchari.github.io",
  markdown: {
    rehypePlugins: [rehypeInlineFigures],
  },
  vite: {
    plugins: [tailwindcss()],
  },
});