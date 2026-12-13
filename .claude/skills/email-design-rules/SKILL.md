---
name: email-design-rules
description: Concise email-safe HTML/CSS and content rules that PewPew output, Pew Mail's renderer and templates must follow (600px tables, inline styles, bulletproof buttons, alt text, preheader, unsubscribe footer, dark mode, brand use). Use when writing or changing PewPew prompts or skills, rendering.py, section defaults, templates, or when judging whether a generated email is ready to test-send.
---

# Email design rules for Pew Mail

These rules turn the guidance in `ai_skills/*.yaml` and `backend/app/ai/skills.py`
(fundamentals, responsive design, accessibility, brand consistency, professional writing) into
checkable rules. Pew Mail users cannot fix HTML themselves, so PewPew and the renderer must get
it right by default.

## Work through the document model, not raw HTML

- PewPew changes emails only through operations on the document JSON (`add_section`,
  `update_section`, `remove_section`, `reorder_sections`, `update_global_style`,
  `update_metadata`, `duplicate_section`). The renderer, not the model, owns the HTML.
- Use the built-in section types: header, hero, heading, paragraph, image, button, divider,
  spacer, columns, social, footer. Use `html` only when nothing else fits; it bypasses every
  safety rule below.
- URLs in props (`url`, `*_url`) must be absolute `https://`. Colours must be hex, `rgb()`,
  `rgba()` or a common named colour.

## Layout

- Content width **600px** (`settings.width` ≤ 600). Single column by default; at most 2 to 3
  columns, which must stack on mobile.
- Table-based layout (MJML produces this). No flexbox, grid, floats, `position` or negative
  margins. Spacing comes from padding and spacer sections, not margins.
- Generous white space; one idea per section; clear visual hierarchy: hero or heading, short
  body, one primary call to action above the fold.

## Styling

- Inline CSS for everything that matters. `<style>` in `<head>` only for media queries and
  dark mode. No external stylesheets, no `<script>`, `<form>`, `<iframe>`, video or SVG.
- Fonts: web-safe stack with fallbacks (`Arial, Helvetica, sans-serif` or
  `Georgia, 'Times New Roman', serif`), or the brand font followed by such a stack.
- Body text 16px (never below 14px), line-height 1.5, headings 22 to 32px. Left-align body
  text; centre only short headings and buttons.
- Text contrast at least 4.5:1 against its background (3:1 for text ≥ 24px).
- Colours come from the brand profile (`app/ai/context.py`: `brand.colors`, `brand.typography`).
  One primary colour for buttons and links, used consistently.

## Buttons and links

- Bulletproof buttons: padded link in a table cell with a background colour (`mj-button`), at
  least 44px tall, label of 2 to 5 words that says the action ("Register now", "View the
  schedule"). Never an image-only button.
- One primary CTA per email; secondary actions as text links.
- Link text describes the destination; no "click here". No `#`, `localhost` or `javascript:`
  links in anything sent.

## Images

- Every image has `alt`; decorative images get `alt=""`; the logo's alt is the organisation name.
- Set explicit width (≤ 600, or 100% of its column); host on https; keep each image small
  (aim under 200 KB). The email must make sense with images turned off: never put key facts
  (date, venue, price) only inside an image.

## Required content

- **Subject**: specific, under ~60 characters, no all caps, no "FREE!!!".
- **Preheader**: 40 to 110 characters that add to the subject (set via `update_metadata`).
- **Footer**: organisation name, why the reader got the email, contact, and for any bulk or
  marketing send an **unsubscribe link** (and a postal address where the law requires it).
- Never invent facts: event dates, times, venues, speakers, prices, deadlines, links and
  sponsor names come from the user, the project or the brand profile. Ask when missing.
- Plain, friendly, concise copy in the brand's tone; short paragraphs (2 to 3 sentences);
  bullet lists for details like date, time and venue.

## Accessibility

- Logical heading order (one h1 or hero title, then h2...).
- `lang` on `<html>`; layout tables marked `role="presentation"`.
- Meaning never carried by colour alone; avoid text inside images.

## Dark mode

- Declare `color-scheme: light dark`. Use logos with a transparent background and a light
  outline or a version that works on dark; avoid pure black text on transparent images and
  light-grey text on white.

## Deliverability

- Keep the HTML under ~100 KB (Gmail clips longer messages, hiding the footer and unsubscribe).
- Balanced text and images; no image-only emails; no URL shorteners.
- Test-send to Mailpit or the organisation's test recipients first; production sends only after
  approval (staging rules in `app/services/email/staging.py`).

## Known renderer limits (December 2026)

`backend/app/services/email/rendering.py` does not yet meet all of this: HTML compile fails on
the `mjml2html` import, `columns` nests `mj-section` inside `mj-column`, values are not
HTML-escaped, there is no unsubscribe or dark-mode support, and `validation.py` has no
unsubscribe or size check. Fix or flag these instead of working around them in prompts. The
`email-html-reviewer` agent applies these rules to real output.
