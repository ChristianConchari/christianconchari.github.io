/**
 * Inlines `.svg` images of a Markdown post, so the figure can use the page's
 * fonts and theme variables (an SVG loaded through <img> can use neither).
 * The image alt text becomes the accessible name.
 *
 * Note: Astro caches rendered Markdown, so after editing only an SVG, touch the
 * post (or restart the dev server) to see the change locally.
 */
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';

const escapeAttr = (s) =>
  s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');

export default function rehypeInlineFigures() {
  return (tree, file) => {
    const visit = (node) => {
      node.children?.forEach((child, i) => {
        const src = child.tagName === 'img' ? String(child.properties.src) : '';
        if (!src.startsWith('.') || !src.endsWith('.svg')) return visit(child);
        const svg = readFileSync(
          resolve(dirname(file.path), decodeURI(src)),
          'utf8'
        );
        const label = escapeAttr(String(child.properties.alt ?? ''));
        node.children[i] = {
          type: 'raw',
          value: svg
            .trim()
            .replace('<svg ', `<svg role="img" aria-label="${label}" `),
        };
      });
    };
    visit(tree);
  };
}
