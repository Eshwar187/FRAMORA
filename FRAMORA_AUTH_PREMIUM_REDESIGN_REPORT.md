# FRAMORA — Premium Authentication Experience Redesign Report

**Date:** November 23, 2026  
**Status:** Complete & Fully Validated  
**Target:** Login (`/login`) & Register (`/register`)  
**Design Philosophy:** World-Class Creative SaaS (Linear / Frame.io aesthetic)

---

## 1. Executive Summary

The FRAMORA authentication interfaces (`/login` and `/register`) have been redesigned from a terminal-styled interface with heavy scanline grids, monospace headers, and harsh neon borders into a restrained, cinematic, world-class creative SaaS authentication experience.

The redesigned experience preserves **100% of underlying security and functional architecture** (Svelte 5 runes, HttpOnly cookie exchange, Argon2id hashing, single-use refresh token rotation with family revocation, CSRF/open-redirect defenses, and client route guards) while establishing an editorial aesthetic suited for a premier AI video editing studio.

---

## 2. Design System & Aesthetic Overhaul

### 2.1 Color Palette & Atmosphere
- **Canvas Base:** Shifted from harsh void black (`#050507`) to warm, deep obsidian and charcoal tones (`#0d0d12` to `#111118`).
- **Subtle Atmospheric Lighting:** Layered soft radial gradients with wide blur radiuses (`blur(80px)`) in deep indigo (`rgba(100, 80, 200, 0.05)`) and muted lime (`rgba(212, 255, 0, 0.055)`), replacing intrusive geometric scanlines.
- **Acid Lime Restraint:** Restrained `#D4FF00` to high-value focal points: primary CTA action surfaces, active playhead accents, focused input rings, and active capability badges. All shouting fluorescent banners, full-card neon borders, and pulsating status rings were eliminated.

### 2.2 Typography & Editorial Layout
- **Display Typography:** High-contrast editorial titles leveraging Barlow Condensed (`clamp(2.2rem, 3.5vw, 3rem)`) for bold creative headlines (*"Your next great edit starts here."* and *"Create without creative limits."*).
- **Form Typography:** Clean Plus Jakarta Sans body typography with proportional sizing (14px–15px) and relaxed line heights (1.4–1.65). Monospace fonts are now reserved exclusively for precise technical metrics rather than field labels.
- **Generous Whitespace:** Expanded padding (48px–52px desktop gutters, 20px–24px form gaps) providing breathing room and visual poise.

### 2.3 Split-Screen Composition
- **Left Panel (55% desktop width):** Brand identity anchor, editorial narrative block, and interactive timeline visual showing multi-track clips, audio waveform canvas, and playhead accents.
- **Right Panel (45% desktop width):** Focused, distraction-free authentication container with subtle frosted border (`rgba(255, 255, 255, 0.08)`), refined inputs with 180ms cubic transitions, and integrated password visibility toggles.

---

## 3. Responsive Architecture

The layout adapts fluidly across device form factors without vertical awkwardness or clipped controls:

| Form Factor | Screen Width | Left Panel | Right Panel | Layout Details |
| :--- | :--- | :--- | :--- | :--- |
| **Desktop** | `>= 1024px` | Visible (55% width) | Visible (45% width) | Full editorial showcase, timeline visual, feature tags |
| **Tablet** | `768px – 1023px` | Visible (42% width) | Visible (58% width) | Simplified editorial block, timeline visual hidden to preserve form spacing |
| **Mobile** | `< 768px` | Hidden (`display: none`) | 100% width | Compact form panel, inline studio logo, zero horizontal scroll |

---

## 4. Preserved Functional & Security Contracts

The visual overhaul made zero compromises on backend communication and frontend security standards:

1. **Svelte 5 Runes Architecture:** Strict usage of `$state`, `$derived`, and modern Svelte 5 component syntax.
2. **Safe Open-Redirect Defense:** Sanitization via `getSafeRedirect()` blocks protocol-relative and backslash URLs, safely defaulting to `/editor`.
3. **Password Entropy & Strength Metering:** Real-time evaluator with inline criterion indicators (8+ chars, uppercase, digits, symbols) and progressive color transitions.
4. **Credential Obfuscation:** Accessible SVG eye toggles for passwords and confirm-password fields with aria labels and `-1` tab indices.
5. **Remember-Me Handling:** Configurable session lifetime (7 days) piped cleanly to the backend refresh token rotation controller.
6. **Route Guard Compliance:** Synchronized with `hooks.server.ts` protected routes (`/editor`, `/captions`, `/export`, `/ingest`, `/review`).
7. **HttpOnly Cookie Handling:** Fully transparent client proxy via `/api/auth/*` preserving cookie isolation against XSS.

---

## 5. Verification & Test Results

All verification suites were executed against the redesigned files:

```bash
# 1. SvelteKit Type & Diagnostic Check
npx svelte-check --tsconfig ./tsconfig.json
# Result: svelte-check found 0 errors and 0 warnings

# 2. Production Build Execution (@sveltejs/adapter-node)
npm run build
# Result: built in 52.20s (Client + SSR bundles rendered, adapter-node done)

# 3. Frontend Auth Verification Suite
node --experimental-strip-types tests/phase2i1_auth_frontend.test.js
# Result: 5/5 PASSED
#   [Test 1] Password Strength Evaluator ... PASSED
#   [Test 2] Safe Redirect Security Guard ... PASSED
#   [Test 3] Registration Validation Rules ... PASSED
#   [Test 4] Server Route Guard Contract (hooks.server.ts) ... PASSED
#   [Test 5] User Initials and Quota Formatting ... PASSED

# 4. Backend Auth Integration Suite
pytest backend/test_phase2i1_auth_integration.py -v
# Result: 5/5 PASSED

# 5. Full Backend Test Suite
pytest backend/ -q
# Result: 109 passed in 61.86s
```

---

## 6. Deliverable Files
- `src/routes/login/+page.svelte` (Redesigned Login Page)
- `src/routes/register/+page.svelte` (Redesigned Register Page)
- `FRAMORA_AUTH_PREMIUM_REDESIGN_REPORT.md` (Architecture & Verification Report)
