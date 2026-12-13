import React, { useMemo } from 'react';
import type { EmailDocument } from './types';
import { buildPreviewHtml } from './previewHtml';

interface PreviewPanelProps {
  document: EmailDocument;
  mode: 'desktop' | 'mobile';
}

// The preview is untrusted content (custom HTML blocks are rendered as-is), so
// the iframe gets a unique origin and no script execution: no allow-scripts
// and no allow-same-origin. Real inboxes never run email scripts either.
// allow-popups only lets links in the email open in a new tab.
const PREVIEW_SANDBOX = 'allow-popups';

const PreviewPanel: React.FC<PreviewPanelProps> = ({ document, mode }) => {
  // In a real implementation, the backend would render the document to HTML.
  const previewHtml = useMemo(() => buildPreviewHtml(document), [document]);

  return (
    <div className={`preview-panel ${mode}`}>
      <div className="preview-frame">
        <iframe
          srcDoc={previewHtml}
          title="Email Preview"
          sandbox={PREVIEW_SANDBOX}
          referrerPolicy="no-referrer"
          style={{
            width: '100%',
            height: '100%',
            border: 'none',
            transform: mode === 'mobile' ? 'scale(0.5)' : 'none',
            transformOrigin: '0 0'
          }}
        />
      </div>
    </div>
  );
};

export default PreviewPanel;
