import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";

const htmlRoot = process.argv[2] ?? "_build/html";
const origin = "https://orbital-mechanics.space";
const replaceBuildOrigin = (text) => text.replaceAll(/http:\/\/(?:pre\.render|localhost:3000)\b/g, origin);

const sitemapPath = path.join(htmlRoot, "sitemap.xml");
const robotsPath = path.join(htmlRoot, "robots.txt");
const [sitemap, robots] = await Promise.all([
  readFile(sitemapPath, "utf8"),
  readFile(robotsPath, "utf8"),
]);

// GitHub Pages serves the generated directory index at the slash URL.
const canonicalPages = new Map();
const formatted = replaceBuildOrigin(sitemap).replaceAll(/<loc>([^<]+)<\/loc>/g, (entry, url) => {
  const location = new URL(url);
  if (location.origin !== origin) return entry;
  if (!location.pathname.endsWith("/")) location.pathname += "/";
  const page = path.join(htmlRoot, location.pathname.slice(1), "index.html");
  canonicalPages.set(page, location.href);
  return `<loc>${location.href}</loc>`;
});

// The rendered chapter and its aliases should declare the same preferred URL.
await Promise.all([...canonicalPages].map(async ([page, url]) => {
  const html = await readFile(page, "utf8");
  const canonical = `<link rel="canonical" href="${url.replaceAll("&", "&amp;")}">`;
  const updated = html.replace(/(<head\b[^>]*>)([\s\S]*?)(<\/head>)/i, (_, open, head, close) => {
    const withoutCanonical = head.replace(
      /<link\b(?=[^>]*\srel\s*=\s*(?:"canonical"|'canonical'|canonical(?=[\s/>])))[^>]*>/gi, "",
    );
    return open + canonical + withoutCanonical + close;
  });
  if (!updated.includes(canonical)) throw new Error(`Missing HTML head in ${page}`);
  if (updated !== html) await writeFile(page, updated);
}));

await Promise.all([
  writeFile(sitemapPath, formatted),
  writeFile(robotsPath, replaceBuildOrigin(robots)),
]);
