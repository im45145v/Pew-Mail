import React, { useState, useRef, useEffect } from 'react';
import type { EmailDocument } from './types';
import { API_BASE_URL } from '../../config';

/** Turn a failed response from the backend into a sentence for the chat. */
async function describeFailure(response: Response): Promise<string> {
  let detail = '';
  try {
    const body: unknown = await response.json();
    const raw = typeof body === 'object' && body !== null && 'detail' in body
      ? (body as { detail: unknown }).detail
      : undefined;
    if (typeof raw === 'string') {
      detail = raw;
    } else if (Array.isArray(raw)) {
      // FastAPI validation errors: [{ loc: [...], msg: '...' }, ...]
      detail = raw
        .map((item: { loc?: unknown[]; msg?: string }) => {
          const field = Array.isArray(item.loc) ? item.loc.filter((part) => part !== 'body').join('.') : '';
          return field ? `${field}: ${item.msg ?? 'invalid'}` : item.msg ?? 'invalid value';
        })
        .join('; ');
    }
  } catch {
    // Body was not JSON; fall back to the status line.
  }
  const status = `${response.status}${response.statusText ? ` ${response.statusText}` : ''}`;
  return detail ? `${detail} (HTTP ${status})` : `The server answered HTTP ${status}.`;
}

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

interface AIChatPanelProps {
  emailDocument: EmailDocument;
  projectId: string;
  organizationId: string;
  emailId?: string;
  onApplyOperations: (operations: any[], explanation: string) => void;
}

const AIChatPanel: React.FC<AIChatPanelProps> = ({
  emailDocument,
  projectId,
  organizationId,
  emailId,
  onApplyOperations
}) => {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '1',
      role: 'assistant',
      content: 'Hi! I\'m PewPew, your AI email design assistant. How can I help you create or improve this email?',
      timestamp: new Date()
    }
  ]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [proposedOperations, setProposedOperations] = useState<any[] | null>(null);
  const [proposalExplanation, setProposalExplanation] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSendMessage = async () => {
    if (!inputValue.trim() || isLoading) return;

    // Add user message
    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: inputValue,
      timestamp: new Date()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);

    try {
      // The backend modifies the document it is sent, or writes a new email
      // from the brief when no document is sent. Only send a document that has
      // something to modify.
      const isNewEmail = emailDocument.sections.length === 0;

      const response = await fetch(`${API_BASE_URL}/ai/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          user_request: userMessage.content,
          email_document: isNewEmail ? undefined : emailDocument,
          email_id: emailId || undefined,
          organization_id: organizationId,
          project_id: projectId,
        }),
      });

      if (!response.ok) {
        throw new Error(await describeFailure(response));
      }

      const data: { operations?: any[]; explanation?: string } = await response.json();

      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: isNewEmail
          ? "I'll create a professional email based on your request. Here's what I'm proposing:"
          : "I'll help modify your email based on your request. Here's what I'm suggesting:",
        timestamp: new Date()
      };

      setMessages(prev => [...prev, assistantMessage]);
      setProposedOperations(Array.isArray(data.operations) ? data.operations : []);
      setProposalExplanation(data.explanation ?? '');
    } catch (error) {
      console.error('AI request failed:', error);
      const reason = error instanceof TypeError
        ? `I couldn't reach the server at ${API_BASE_URL}. Check that the backend is running.`
        : error instanceof Error && error.message
          ? error.message
          : 'Something went wrong.';
      const errorMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: `Sorry, that request failed. ${/[.!?]$/.test(reason) ? reason : `${reason}.`} Please try again.`,
        timestamp: new Date()
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleApplyChanges = () => {
    if (proposedOperations) {
      onApplyOperations(proposedOperations, proposalExplanation);
      setProposedOperations(null);
      setProposalExplanation('');
      
      const confirmationMessage: Message = {
        id: Date.now().toString(),
        role: 'assistant',
        content: 'Changes applied successfully! Is there anything else you\'d like me to help with?',
        timestamp: new Date()
      };
      setMessages(prev => [...prev, confirmationMessage]);
    }
  };

  const handleRejectChanges = () => {
    setProposedOperations(null);
    setProposalExplanation('');
    
    const rejectionMessage: Message = {
      id: Date.now().toString(),
      role: 'assistant',
      content: 'Changes discarded. Let me know if you\'d like me to suggest something else!',
      timestamp: new Date()
    };
    setMessages(prev => [...prev, rejectionMessage]);
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  return (
    <div className="ai-chat-panel">
      <div className="chat-header">
        <h3>PewPew AI Assistant</h3>
        <p>Ask me to create or improve your email</p>
      </div>
      
      <div className="chat-messages">
        {messages.map((message) => (
          <div 
            key={message.id} 
            className={`message ${message.role}`}
          >
            <div className="message-content">
              {message.content}
            </div>
            <div className="message-timestamp">
              {message.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
            </div>
          </div>
        ))}
        
        {proposedOperations && (
          <div className="proposal-card">
            <div className="proposal-header">
              <h4>Proposed Changes</h4>
              <p>{proposalExplanation}</p>
            </div>
            
            <div className="proposal-details">
              <ul>
                {proposedOperations.map((op, index) => (
                  <li key={index}>
                    <strong>{String(op.operation_type ?? 'change').replace(/_/g, ' ')}</strong>: {op.description}
                  </li>
                ))}
              </ul>
            </div>
            
            <div className="proposal-actions">
              <button 
                className="apply-btn"
                onClick={handleApplyChanges}
              >
                Apply Changes
              </button>
              <button 
                className="reject-btn"
                onClick={handleRejectChanges}
              >
                Reject
              </button>
            </div>
          </div>
        )}
        
        {isLoading && (
          <div className="message assistant">
            <div className="message-content">
              <div className="typing-indicator">
                <span></span>
                <span></span>
                <span></span>
              </div>
            </div>
          </div>
        )}
        
        <div ref={messagesEndRef} />
      </div>
      
      <div className="chat-input">
        <textarea
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyPress={handleKeyPress}
          placeholder="Ask PewPew to create or modify your email..."
          disabled={isLoading}
          rows={3}
        />
        <button 
          onClick={handleSendMessage}
          disabled={!inputValue.trim() || isLoading}
          className="send-btn"
        >
          Send
        </button>
      </div>
    </div>
  );
};

export default AIChatPanel;