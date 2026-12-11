# sebastian.blue: static backup

This is a plain HTML/CSS/JS copy of www.sebastian.blue, exported from Readymag on 2026-12-10.

## What's here

- `site/` is the website. It's published with GitHub Pages from the `gh-pages` branch, which is just the contents of `site/` (after changing something, update it with `git subtree push --prefix site origin gh-pages`). It works as-is on any other static host too. Page URLs match the old ones (`/film/`, `/music/`, `/huppet/`…).
  - `index.html` + one folder per page (23 pages, including unlisted ones like `home-old`, `theater1`, `port-pourri-pitch`)
  - `assets/img`: every image, downloaded at its highest available resolution
  - `assets/media`: the sound-design videos, converted from Readymag's stream to normal `.mp4`
  - `assets/fonts`: Playfair Display + your two uploaded custom fonts (OCR-A Std, PF Pixelscript and Stratos load from Adobe Fonts, see below)
  - `assets/css/readymag.css`: Readymag's styles and the per-page text styles
  - `assets/css/emotion.css`: the text styles Readymag's viewer adds at runtime (text columns, ligature and kerning settings)
  - `assets/css/site.css`, `assets/js/site.js`: the small wrapper that replaces Readymag's viewer
- `source-data/` is the raw backup: every page's widget data straight from Readymag's API (`widgets/*.json`: positions, text, image URLs, animation settings), the page list, and screenshots of the live site for comparison.
- `tools/` holds the scripts that made this (headless-Chrome capture, build, and the live-vs-copy screenshot comparison), if you ever want to re-export.

## Preview locally

From this folder run:

```
python3 -m http.server 8000
```

then visit http://localhost:8000/site/.

## How it works

Readymag lays every page out on a fixed canvas (1024px wide on desktop, 320px for pages that have a phone layout) and scales it to the window. `site.js` does the same thing with a CSS `transform: scale()` (which renders the same in Chrome, Safari and Firefox), and centers short pages vertically like Readymag does. It also switches to the phone layout under 768px and handles the in-page "jump to section" links, the "<" back links, the slideshows on the musicals page, and the hover, scroll-fade and on-load animations (rebuilt from the original settings).

## Things to know

1. **Fonts.** OCR-A Std, PF Pixelscript and Stratos come from your Adobe Fonts web project "sebastian.blue" (kit `gay0edb`, linked in every page's `<head>`). Keep that project in your Adobe account or those three fonts fall back to plain ones. Adobe added Stratos Lights to the project by default; it isn't used and can be removed.
2. **Videos.** The sound-design videos are local `.mp4`s with Readymag's play-button-only control; the two reels also get the normal progress bar once they're playing, as on the original. YouTube and Vimeo videos are still embeds (film, musicals, huppet photos); where you'd set a custom thumbnail, that image shows first and the player loads when it's clicked. The Vimeo video on the film page is set to only play on allowed domains, so it shows an error anywhere else (localhost, github.io). It works on sebastian.blue as long as that domain stays on its allow-list in Vimeo's embed settings; add the GitHub Pages address there too if you want it to play there.
3. **The dice roller** (`dice/embed-*.html`) still loads jQuery and a Google Font from the web, like the original did.
4. **Not carried over:** Readymag's page-view counter and Google Analytics. Add your own snippet if you want stats.
5. **Size:** about 150 MB for `site/`, mostly full-resolution images and the videos.
6. **Timing on the 48-hour musical pages** follows the original animation settings, but the intro sequence's pacing differs slightly from Readymag's player.
