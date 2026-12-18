# rainhater.com

The website for rainhater. It's a plain static site: just HTML, CSS, a little JavaScript, and images. No build step.

## Files
- `index.html`, `coaching.html`, `merch.html`, `about.html`, `contact.html`: the five pages
- `assets/css/style.css`: all the colors, fonts and layout (colors are at the top)
- `assets/js/main.js`: small extras (phone menu, header glass on scroll, fade-ins)
- `assets/img/`: images. `scene.jpg`/`scene.webp` is the sky + glass skyscraper, painted by `deploy/make-scene.py`
- `assets/img/og.jpg`: the preview picture shown when the site is shared in a text or on social media
- `CONTENT-NEEDED.md`: the list of placeholders still waiting on real content

## Preview on your computer
Open `index.html` in a browser, or run `python3 -m http.server 8080` in this folder and visit http://localhost:8080.

When you change `style.css` or `main.js`, bump the `?v=` number in the page `<link>`/`<script>` tags so visitors get the new version right away.
