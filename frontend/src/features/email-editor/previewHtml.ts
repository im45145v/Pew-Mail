import type { EmailDocument, EmailSection } from './types';

/**
 * Escape text so it can be placed safely inside HTML element content or a
 * quoted attribute value.
 */
export function escapeHtml(value: unknown): string {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

const SAFE_URL_PROTOCOLS = new Set(['http:', 'https:', 'mailto:']);

/**
 * Return an escaped URL for href/src attributes, or the fallback when the URL
 * uses anything other than http(s) or mailto (e.g. javascript: or data:).
 */
export function safeUrl(value: unknown, fallback = '#'): string {
  const raw = String(value ?? '').trim();
  if (!raw) return fallback;
  try {
    const parsed = new URL(raw);
    return SAFE_URL_PROTOCOLS.has(parsed.protocol) ? escapeHtml(raw) : fallback;
  } catch {
    return fallback;
  }
}

/**
 * Keep a CSS value from closing its declaration, rule or <style> element.
 */
function cssValue(value: unknown, fallback: string): string {
  const cleaned = String(value ?? '').replace(/[<>"'{};\\]/g, '').trim();
  return cleaned || fallback;
}

/** CSS value for use inside a quoted style="" attribute. */
function styleValue(value: unknown, fallback: string): string {
  return escapeHtml(cssValue(value, fallback));
}

const ALIGNMENTS = new Set(['left', 'center', 'right', 'justify']);

function alignment(value: unknown, fallback: string): string {
  return typeof value === 'string' && ALIGNMENTS.has(value) ? value : fallback;
}

function headingLevel(value: unknown): number {
  const level = Math.trunc(Number(value));
  return level >= 1 && level <= 6 ? level : 2;
}

interface SocialLink {
  platform?: string;
  url?: string;
}

function renderSection(section: EmailSection): string {
  const { type, props = {} } = section;

  switch (type) {
    case 'header':
      return `<h2>${escapeHtml(props.text || 'Header Text')}</h2>`;

    case 'hero':
      return `
        <div style="text-align: ${alignment(props.alignment, 'center')};">
          <h1>${escapeHtml(props.title || 'Hero Title')}</h1>
          ${props.subtitle ? `<p>${escapeHtml(props.subtitle)}</p>` : ''}
        </div>
      `;

    case 'heading': {
      const level = headingLevel(props.level);
      return `<h${level}>${escapeHtml(props.text || 'Heading Text')}</h${level}>`;
    }

    case 'paragraph':
      return `<p style="text-align: ${alignment(props.alignment, 'left')};">${escapeHtml(props.content || 'Paragraph text...')}</p>`;

    case 'image': {
      const src = safeUrl(props.src, '');
      if (src) {
        return `<img src="${src}" alt="${escapeHtml(props.alt || 'Image')}" style="width: ${styleValue(props.width, '100%')};" />`;
      }
      return `<div style="background: #f0f0f0; padding: 20px; text-align: center;">[Image Placeholder]</div>`;
    }

    case 'button':
      return `
        <a href="${safeUrl(props.url)}" target="_blank" rel="noopener noreferrer" class="button" style="
          background-color: ${styleValue(props.background_color, '#007bff')};
          color: ${styleValue(props.text_color, '#ffffff')};
          border-radius: ${styleValue(props.border_radius, '4px')};
          display: inline-block;
        ">
          ${escapeHtml(props.label || 'Button')}
        </a>
      `;

    case 'divider':
      return `<hr style="
        border-width: ${styleValue(props.border_width, '1px')};
        border-style: ${styleValue(props.border_style, 'solid')};
        border-color: ${styleValue(props.border_color, '#cccccc')};
        margin: 20px 0;
      ">`;

    case 'spacer':
      return `<div style="height: ${styleValue(props.height, '20px')};"></div>`;

    case 'columns': {
      const columns: unknown[] = Array.isArray(props.columns) ? props.columns : [];
      return `
        <div class="columns">
          ${columns.map(() => `
            <div class="column">
              <p>Column content placeholder</p>
            </div>
          `).join('')}
        </div>
      `;
    }

    case 'social': {
      const links: SocialLink[] = Array.isArray(props.links) ? props.links : [];
      return `
        <div>
          <p>Social Links (${links.length} platforms):</p>
          ${links.map((link) => `
            <a href="${safeUrl(link.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(link.platform || 'Link')}</a>
          `).join(' | ')}
        </div>
      `;
    }

    case 'footer':
      return `<div style="text-align: center; padding: 20px; border-top: 1px solid #eee;">
        <p>${escapeHtml(props.text || 'Footer text')}</p>
      </div>`;

    case 'html':
      // Raw HTML on purpose: authors use this block for custom markup. It is
      // rendered in a sandboxed iframe without allow-scripts or
      // allow-same-origin, so any script in it cannot run.
      return typeof props.html === 'string' && props.html
        ? props.html
        : '<p>Custom HTML content</p>';

    default:
      return `<p>Unsupported section type: ${escapeHtml(type)}</p>`;
  }
}

/**
 * Build the HTML shown in the preview iframe. All user text is escaped except
 * the custom HTML block, which is rendered as-is inside the sandbox.
 */
export function buildPreviewHtml(document: EmailDocument): string {
  const { metadata, settings, sections } = document;
  const subject = escapeHtml(metadata.subject);
  const width = Number.isFinite(Number(settings.width)) ? Number(settings.width) : 600;

  return `<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>${subject}</title>
  <style>
    body {
      margin: 0;
      padding: 20px;
      background-color: ${cssValue(settings.background_color, '#F5F5F5')};
      font-family: Arial, sans-serif;
    }
    .email-container {
      max-width: ${width}px;
      margin: 0 auto;
      background-color: ${cssValue(settings.content_background, '#FFFFFF')};
      border-radius: 8px;
      overflow: hidden;
      box-shadow: 0 0 10px rgba(0,0,0,0.1);
    }
    .section {
      padding: 20px;
      border-bottom: 1px solid #eee;
    }
    .section:last-child {
      border-bottom: none;
    }
    h1, h2, h3, h4, h5, h6 {
      margin-top: 0;
    }
    img {
      max-width: 100%;
      height: auto;
    }
    .button {
      display: inline-block;
      padding: 12px 24px;
      text-decoration: none;
      border-radius: 4px;
      font-weight: bold;
    }
    .columns {
      display: flex;
      gap: 20px;
    }
    .column {
      flex: 1;
    }
    @media (max-width: 600px) {
      .columns {
        flex-direction: column;
      }
      .email-container {
        border-radius: 0;
      }
    }
  </style>
</head>
<body>
  <div class="email-container">
    <div class="section">
      <h1>${subject}</h1>
      ${metadata.preheader ? `<p>${escapeHtml(metadata.preheader)}</p>` : ''}
    </div>
    ${sections.map((section) => `
      <div class="section">
        ${renderSection(section)}
      </div>
    `).join('')}
  </div>
</body>
</html>`;
}
