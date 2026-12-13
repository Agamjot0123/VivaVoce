# Frontend techniques — research notes and where they are used

Researched 2026-12-09 to move the UI past the "default AI template" look. Every technique below is
**progressive**: without browser support, or with `prefers-reduced-motion: reduce`, the page shows its
final state and nothing is hidden. All CSS lives in the "Motion & depth layer" at the end of
`apps/web/app/globals.css`.

## Sources read
- WebKit — *A guide to scroll-driven animations with just CSS*: https://webkit.org/blog/17101/a-guide-to-scroll-driven-animations-with-just-css/
- Josh W. Comeau — *Scroll-Driven Animations*: https://joshwcomeau.com/animation/scroll-driven-animations
- Chrome for Developers — *Animate elements on scroll with Scroll-driven animations*: https://developer.chrome.com/docs/css-ui/scroll-driven-animations
- Chrome — *Scroll entry and exit effects*: https://developer.chrome.com/docs/modern-web-guidance/guides/ui-behaviors/scroll-entry-exit-effects
- Next.js — *View transitions* guide: https://nextjs.org/docs/app/guides/view-transitions
- React — `<ViewTransition>` reference: https://react.dev/reference/react/ViewTransition
- Motion — *React scroll animations*: https://motion.dev/docs/react-scroll-animations
- Josh W. Comeau — *Designing beautiful shadows*: https://www.joshwcomeau.com/css/designing-shadows/
- CSS-Tricks — `@property` almanac: https://css-tricks.com/almanac/rules/p/property/ and *Exploring @property and its animating powers*
- CSS-Tricks — `scroll-state()` almanac: https://css-tricks.com/almanac/functions/s/scroll-state/

## Techniques → implementation

| Technique | How | Where |
|---|---|---|
| Scroll progress bar | `animation-timeline: scroll(root)` scaling a fixed bar | `.scroll-progress` — landing, report |
| Header that solidifies on scroll | `scroll(root)` + `animation-range: 0 140px` animating background, blur and border | `.header-solidify` — landing header |
| Reveal on enter | `animation-timeline: view()`, `animation-range: entry …`, `backwards` fill | `.reveal`, `.reveal-scale`, `.reveal-clip` (clip-path wipe) |
| Parallax | `view()` timeline translating by `--parallax` | `.parallax` — hero demo card |
| Scroll-lit copy (word by word) | Named view timeline `view-timeline: --lit`; each word gets `--p` (0…1) and its own `animation-range: cover calc(22% + var(--p)*32%) …`, so words light up in reading order — pure CSS | `components/marketing/lit-copy.tsx` |
| Sticky scrollytelling | motion `useScroll({target, offset})` + `useMotionValueEvent` picks the active step; a sticky panel swaps visuals with `AnimatePresence` (blur/slide); a spring-smoothed progress rail (`useSpring`) | `components/marketing/scrolly.tsx` |
| Pinned horizontal gallery | Pure CSS: tall wrapper with `view-timeline: --hs`, sticky 100dvh child with `container-type: inline-size`, track translated to `calc(-100% + 100cqw)` over `contain 0%…100%`. Fallback (no support, reduced motion, < 1024px): a scroll-snap carousel | `.hscroll*` — landing "Questions" |
| Cursor spotlight cards | One delegated `pointermove` listener writes `--mx/--my` on the hovered `.spotlight`; `::before` radial glow + `::after` masked border glow (`mask-composite: exclude`) | `components/motion/spotlight-tracker.tsx`; bento, question cards, vivas list, revision items |
| Rotating gradient border | `@property --angle` (typed `<angle>`) animated in a `conic-gradient`, masked to the border | `.glow-border` — hero CTA, hero demo |
| Animated gradient text | `background-clip: text` + shifting `background-position` | `.text-gradient` — hero headline |
| Layered, hue-matched shadows | 2–6 stacked shadows, doubling offset/blur, tinted by the brand hue | `--shadow-sm/md/lg`, `.shadow-layered-*` |
| Spring easing in CSS | `linear()` easing function approximating a spring | `--ease-spring` — bento icon hover |
| Texture | Dot grid with radial `mask-image`, SVG `feTurbulence` film grain, blurred aurora gradients | `.bg-dot-grid`, `.bg-grain`, `.aurora` |
| Infinite marquee | Duplicated list (`aria-hidden` copy), `translate: -50%`, edge-fade mask, pauses on hover; wraps statically for reduced motion | `.marquee` — "Built with" |
| Count-up numbers | motion `useInView` + `animate()` writing `textContent`; final value server-rendered and exposed via `sr-only` | `components/motion/count-up.tsx` |
| Page transitions | React 19.3 `<ViewTransition enter exit default="none">` in each `page.tsx` (no Next config needed in 16.5) | `components/motion/page-transition.tsx` |
| Shared-element morph | Same `name` (`viva-code-<id>`) on the list row and the report header; `share="morph"` | vivas list → report |
| Intent prefetch | Hover/focus on a completed viva prefetches its report into React Query, so the report renders in the same commit and the morph pairs | `prefetchReport()` in `lib/api/hooks.ts` |
| Sticky bar that knows it's stuck | `container-type: scroll-state` + `@container scroll-state(stuck: top)` adds shadow/blur | `.stuck-bar` — report question bar |
| Scroll-spy | IntersectionObserver with a band `rootMargin` marks the question in view (`aria-current`) | report `QuestionNav` |
| Height-auto animation | motion `height: "auto"` + global `interpolate-size: allow-keywords` | report question expand |
| SVG ring draw | `stroke-dashoffset` keyframes from `--from` to `--to` | `ScoreRing` |
| Staggered entrance | `.rise` with `animation-delay: calc(var(--i) * 60ms)` | hero, vivas list rows |
| Colour themes | OKLCH tokens per theme × mode under `:root[data-theme]` / `.dark`, values generated from a contrast-checked table; an inline head script applies them before paint; shiki dual themes via `--shiki-dark` | `globals.css` themes block, `lib/theme.ts`, `components/patterns/theme-picker.tsx` (D74) |
| Typography polish | `text-wrap: balance` (headings) / `pretty` (paragraphs), smooth scroll + `scroll-padding-top` | `globals.css` |

## Accessibility and performance rules followed
- Only `transform`/`translate`/`scale`/`opacity`/`clip-path` are scroll-animated; `animation-timeline` is always set **after** the `animation` shorthand.
- All motion is inside `@media (prefers-reduced-motion: no-preference)` and, for scroll timelines, `@supports ((animation-timeline: view()) and (animation-range: entry))`. motion respects the OS setting via `<MotionConfig reducedMotion="user">`.
- Dimmed states use **colour**, never opacity, so they keep WCAG AA contrast (scrollytelling steps, scroll-lit copy uses `--dim` ≥ 3:1 on large text).
- `::view-transition { pointer-events: none }`; view transitions collapse to 0 s for reduced motion.
- Print disables every animation.
- The axe check in E2E emulates reduced motion and waits for finite animations, so it measures the settled page rather than text mid-fade (D53).
