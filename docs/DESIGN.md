# Design: "Modern Vice"

The kiosk UI takes its cues from GTA VI's Vice City art direction — sunset
gradients, art-deco detailing, warm "vacation colors" — refined into a dark,
premium photo-booth look rather than neon overload.

## Palette

| Role | Color | Hex |
| --- | --- | --- |
| Background | Midnight navy | `#0E1526` |
| Panels | Deep navy | `#16213A` / `#0A0F1E` |
| Text | Warm ivory | `#F5EDE0` |
| Accent gradient | Sunset (amber → orange → coral → pink → violet) | `#FFC46B → #FF9347 → #FE6477 → #DD39B8 → #A55EEA` |
| Details | Champagne gold | `#C9B07E` |
| Labels | Soft turquoise | `#8FD8CF` |

The sunset stops are sampled from GTA VI's published branding gradients.
Gold is used sparingly (thin frames, dividers, the photo frame) so it reads as
premium instead of flashy. Warm sunset accents also flatter skin tones on
camera, which matters for a photo booth.

## Typography

- **Cinzel** (display): wordmark, screen titles, character names, countdown
  numerals — elegant roman capitals with an art-deco feel.
- **Jost** (body): labels, buttons, quotes — an open Futura-style geometric
  sans, matching the Miami art-deco tradition.

Both are SIL Open Font License fonts, bundled locally in
`photobooth/ui/static/fonts/` (licenses included) so the kiosk works offline.

## Principles

- One gradient "moment" per screen (wordmark, tagline, countdown, character
  name, primary button) — never everywhere at once.
- Generous letterspacing on small uppercase labels; large touch targets.
- Thin champagne frame around the viewport and around the captured photo.
- Camera preview stays fullscreen and uninterrupted between intro and
  countdown; content sits on a blurred navy glass panel.

## Inspiration

- [Forbes: Why We Can't Quit The GTA Vice City Aesthetic](https://www.forbes.com/sites/rdaniel-foster/2026/11/17/why-we-cant-quit-the-gta-vice-city-aesthetic/) — "vacation colors": pink, coral, turquoise, lavender
- [GTA VI Design: logo, font & color palette](https://gtavi-designs.com/) — sampled gradient stops
- [DesignRush: GTA 6 logo design analysis](https://www.designrush.com/best-designs/logo/gta-6-logo-design) — cobalt → magenta → burnt orange sunset grading
- [Media.io: Art Deco color palettes](https://www.media.io/color-palette/art-deco-color-palette.html) — near-black + ivory + champagne, gold under 10–15%
