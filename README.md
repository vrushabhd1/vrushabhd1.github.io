# Vrushabh Donge — Research Portfolio

A responsive research portfolio and Markdown-powered technical blog focused on AI, intelligent control, grid modernization, and power-electronics reliability.

## Live Website

**https://vrushabhd1.github.io**

## Local Preview

Build the blog pages from Markdown (`posts/`) and start the local server:

```powershell
python scripts/build_blogs.py --drafts
python -m http.server 4173 --directory dist
```

Then open **http://localhost:4173** (or **http://localhost:4173/blogs/**) in your browser. Stop the preview server with `Ctrl+C`.

For a production build (omitting `draft: true` posts), run:

```powershell
python scripts/build_blogs.py
```

## Project Structure

```text
.github/
  workflows/
    deploy.yml               GitHub Actions build and Pages deployment workflow
posts/
  *.md                       Markdown blog articles with YAML frontmatter
  assets/                    Optional article figures and images
scripts/
  build_blogs.py             Compiles posts/*.md into dist/blogs/ and feed.xml
dist/
  index.html                 Main portfolio page
  styles.css                 Shared portfolio and blog styles (dark/light themes)
  script.js                  Theme toggle, interactive chart, filters, and reader UX
  favicon.svg                Site icon
  blogs/                     Generated blog hub, article pages, and RSS feed
  assets/
    profile.jpg              Profile photograph
    vrushabh-donge-cv.pdf    Downloadable CV
```

## Publishing a New Blog Post

1. Add a Markdown file in `posts/` (for example `posts/2026-12-28-my-topic.md`) with frontmatter:

   ```yaml
   ---
   title: "Article Title"
   date: 2026-12-28
   tags: [Grid Modernization, Control]
   summary: "One-sentence overview shown on the blog index and social previews."
   draft: false
   ---
   ```

2. Commit and push to `sites-portfolio` or `main`—GitHub Actions compiles `posts/` into `dist/blogs/` and deploys `./dist` to `gh-pages`.
