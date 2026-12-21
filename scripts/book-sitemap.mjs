import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fromHtml } from "hast-util-from-html";
import { visit } from "unist-util-visit";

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

// GitHub Pages can serve the legacy .html redirect for a slashless link.
// Only rewrite known book routes, preserving the original HTML and React data.
const routes = new Set([...canonicalPages.values()].map((url) => new URL(url).pathname));
function normalizeLinks(html) {
  const offsets = [];
  visit(fromHtml(html), { tagName: "a" }, ({ properties, position }) => {
    const href = properties.href;
    if (!href || !(href.startsWith("/") || href.startsWith(origin + "/"))) return;
    const target = href.split(/[?#]/, 1)[0];
    const pathname = target.startsWith(origin) ? target.slice(origin.length) : target;
    if (!routes.has(pathname + "/")) return;
    const start = position.start.offset;
    const tag = html.slice(start, position.end.offset);
    const match = /\shref\s*=\s*["']/i.exec(tag);
    if (!match) return;
    const value = start + match.index + match[0].length;
    if (html.startsWith(target, value)) offsets.push(value + target.length);
  });
  for (const offset of offsets.reverse()) {
    html = html.slice(0, offset) + "/" + html.slice(offset);
  }
  return html;
}

// The rendered chapter and its aliases should declare the same preferred URL.
await Promise.all([...canonicalPages].map(async ([page, url]) => {
  const html = await readFile(page, "utf8");
  const canonical = `<link rel="canonical" href="${url.replaceAll("&", "&amp;")}">`;
  const updated = normalizeLinks(html).replace(/(<head\b[^>]*>)([\s\S]*?)(<\/head>)/i, (_, open, head, close) => {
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
