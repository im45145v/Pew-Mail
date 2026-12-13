import { useState } from 'react';
import EmailEditor from './features/email-editor/EmailEditor';
import TestingLab from './features/testing-lab/TestingLab';
import ContactsPage from './features/contacts/ContactsPage';
import ContactDetailPage from './features/contacts/ContactDetailPage';
import GroupsPage from './features/contacts/GroupsPage';
import ImportPage from './features/contacts/ImportPage';
import type { EmailDocument } from './features/email-editor/types';
import './features/email-editor/EmailEditor.css';
import './App.css';

type Screen = 'editor' | 'testing-lab' | 'contacts' | 'groups' | 'import';

const SCREENS: { id: Screen; label: string }[] = [
  { id: 'editor', label: 'Email Editor' },
  { id: 'testing-lab', label: 'Testing Lab' },
  { id: 'contacts', label: 'Contacts' },
  { id: 'groups', label: 'Groups' },
  { id: 'import', label: 'Import' },
];

// In a real app, this would come from the signed-in user's context.
const ORGANIZATION_ID = 'org-placeholder';

function App() {
  const [screen, setScreen] = useState<Screen>('editor');
  const [openContactId, setOpenContactId] = useState<string | null>(null);

  const handleSave = (emailDocument: EmailDocument) => {
    console.log('Saving email:', emailDocument);
    // In a real implementation, this would call the backend API
  };

  const goTo = (next: Screen) => {
    setScreen(next);
    setOpenContactId(null);
  };

  const renderScreen = () => {
    switch (screen) {
      case 'editor':
        return <EmailEditor projectId="test-project-id" onSave={handleSave} />;
      case 'testing-lab':
        return <TestingLab />;
      case 'contacts':
        return openContactId ? (
          <ContactDetailPage
            contactId={openContactId}
            onBack={() => setOpenContactId(null)}
            onContactUpdated={() => {}}
          />
        ) : (
          <ContactsPage organizationId={ORGANIZATION_ID} onOpenContact={setOpenContactId} />
        );
      case 'groups':
        return <GroupsPage organizationId={ORGANIZATION_ID} />;
      case 'import':
        return <ImportPage organizationId={ORGANIZATION_ID} onViewContacts={() => goTo('contacts')} />;
    }
  };

  return (
    <div className="App">
      <nav className="main-navigation">
        <ul>
          {SCREENS.map(({ id, label }) => (
            <li key={id}>
              <button
                type="button"
                className={screen === id ? 'active' : ''}
                aria-current={screen === id ? 'page' : undefined}
                onClick={() => goTo(id)}
              >
                {label}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      {renderScreen()}
    </div>
  );
}

export default App;
