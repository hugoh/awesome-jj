import { defineConfig } from "astro/config";
import sitemap from "@astrojs/sitemap";
import pagefind from "astro-pagefind";
import site from "./src/data/site.json" with { type: "json" };

// build.format "file" emits books.html rather than books/index.html, keeping
// the URLs the site has always had. The sitemap drops the extension, so put it back
// to match each page's canonical URL.
export default defineConfig({
  site: site.url,
  build: { format: "file" },
  integrations: [
    sitemap({
      serialize: (item) => ({
        ...item,
        url: item.url.endsWith("/") ? item.url : `${item.url}.html`,
        ...(site.updated_at && { lastmod: site.updated_at }),
      }),
    }),
    pagefind(),
  ],
});
