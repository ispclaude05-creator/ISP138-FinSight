# FinSight marketing site

A one-page brand site that introduces FinSight and sends visitors to the live app at
<https://finsight-intake-scenario.vercel.app/>. Plain HTML, CSS and JavaScript: no framework, packages or build step,
like the rest of this repository. It is separate from the app (`Agents/`) and from the older showcase (`FinSight-website/`).

```bash
python3 -m http.server 8123 --directory marketing-site   # http://localhost:8123
python3 marketing-site/test_site.py                      # links, assets, app URL, and every figure against the real engine
```

**Deploy (Vercel):** new project → this repository → Root Directory `marketing-site`, Framework Preset *Other*, no build command.

| File | What it holds |
|---|---|
| `index.html` | All six sections, navigation, footer, walkthrough dialog |
| `styles.css` | Brand tokens, type, components, responsive and reduced-motion rules |
| `main.js` | Card and agent highlighting, what-ifs, scroll-linked scenes, pointer parallax, the WebGL glass |
| `assets/` | Halftone artwork, app screenshots, self-hosted fonts (OFL) |

## Still to supply

- **Walkthrough video:** replace the block marked `REPLACEABLE VIDEO AREA` in `index.html`.
- **Team portraits:** Shine, Zeel and Ananya still use placeholders. Diya's `<figure class="photo">` in `index.html` is the pattern to copy.
- **Artwork rights:** the hands are cut from the reference images supplied with the brief. Confirm the team may publish them.

## Numbers and screenshots

Every rupee figure is the output of the Scenario agent's engine for one synthetic person, defined in `test_site.py`.
If the engine changes, the test fails and names the figure to update. Screenshots are unedited captures of the app with that same data.
