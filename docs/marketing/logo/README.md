# Digital Orbit logo directions (06-12-2026)

Three directions, each as SVG with transparent background (`svg/`):
- **A Twin Orbit**: the current two-ring mark, refined (heavier line, curved spark, one satellite).
- **B Orbit D**: a bold D with an orbit ring woven through it.
- **C Open Ring**: one orbit ring that opens for a spark.

File names: `<a|b|c>-<mark|horizontal|stacked>-<dark|light|white|navy>.svg`, plus `<a|b|c>-icon.svg` (rounded-square app icon / favicon source).
`dark` is for dark backgrounds, `light` for white, `white` and `navy` are one-colour versions.

Colours (from the website): blue #367EE9, violet #7159E8, ice #DCE9FF, navy #080F20, ink #0B1530.
Wordmark: Inter SemiBold (SIL Open Font Licence 1.1), converted to outlines, so no font is needed.
`build_logo.py` regenerates everything; it reads Inter from a local JetBrains Runtime folder, so adjust `FONT_DIR` on another machine.

Not done yet: PNG exports, favicon files, and applying the chosen logo to the website. No trademark or similar-mark search has been made; have that checked (Legal or a trademark agent) before relying on any of these.
