# Vrushabh Donge — Research Portfolio

A responsive research portfolio focused on AI, intelligent control, grid modernization, and power-electronics reliability.

## Live Website

**https://vrushabhd1.github.io**

## Local Preview

This is a buildless static website. From the repository root, run:

```powershell
python -m http.server 4173 --directory dist
```

Then open **http://localhost:4173** in your browser. Stop the preview server with `Ctrl+C`.

## Project Structure

```text
.github/
  workflows/
    deploy.yml               GitHub Pages deployment workflow
dist/
  index.html                 Main page and portfolio content
  styles.css                 Responsive visual design
  script.js                  Navigation, animation, and publication filters
  favicon.svg                Site icon
  assets/
    profile.jpg              Profile photograph
    vrushabh-donge-cv.pdf    Downloadable CV
```

## Development & Deployment

No dependency installation or build step is required. Edit the files in `dist/` and refresh the local preview server to review changes. Pushing changes to `main` or `sites-portfolio` automatically publishes `./dist` to the `gh-pages` branch via GitHub Actions.
