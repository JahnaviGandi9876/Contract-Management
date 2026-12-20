import React, { useState } from 'react';
import { FaPaperPlane, FaTimes, FaEnvelope, FaUser } from 'react-icons/fa';
import './SupplierCommunicationModal.css';

const SupplierCommunicationModal = ({ 
  isOpen, 
  onClose, 
  onSend, 
  checklistItem,
  contractId,
  recipient = 'Supplier',
  defaultSubject = ''
}) => {
  const [message, setMessage] = useState('');
  const [subject, setSubject] = useState(defaultSubject || `Communication regarding contract ${contractId}`);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!message.trim()) {
      setError('Message cannot be empty');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      await onSend(message, recipient);
      onClose();
    } catch (err) {
      setError('Failed to send message. Please try again.');
      console.error('Error sending communication:', err);
    } finally {
      setLoading(false);
    }
  };

  const templates = [
    { id: 1, name: 'Clarification Request', text: 'Dear Supplier,\n\nWe require clarification on the following contract item:\n\n[Please provide clarification]\n\nBest regards,\nContract Management Team' },
    { id: 2, name: 'Issue Notification', text: 'Dear Supplier,\n\nWe have identified an issue with the following contract requirement:\n\n[Describe issue]\n\nPlease address this matter promptly.\n\nBest regards,\nContract Management Team' },
    { id: 3, name: 'Approval Request', text: 'Dear Supplier,\n\nPlease review and approve the following contract item:\n\n[Item details]\n\nWe look forward to your confirmation.\n\nBest regards,\nContract Management Team' }
  ];

  if (!isOpen) return null;

  return (
    <div className="supplier-communication-modal-overlay">
      <div className="supplier-communication-modal">
        <div className="modal-header">
          <div className="header-content">
            <FaEnvelope className="header-icon" />
            <h2>Supplier Communication</h2>
            <p className="modal-subtitle">
              Send a message to {recipient} regarding contract #{contractId}
              {checklistItem && ` - Item ${checklistItem.code}`}
            </p>
          </div>
          <button className="close-button" onClick={onClose}>
            <FaTimes />
          </button>
        </div>

        <div className="modal-content">
          <div className="communication-info">
            <div className="info-row">
              <FaUser className="info-icon" />
              <span className="info-label">Recipient:</span>
              <span className="info-value">{recipient}</span>
            </div>
            {checklistItem && (
              <div className="info-row">
                <span className="info-label">Checklist Item:</span>
                <span className="info-value">{checklistItem.code} - {checklistItem.title}</span>
              </div>
            )}
          </div>

          <form onSubmit={handleSubmit} className="communication-form">
            <div className="form-group">
              <label htmlFor="subject">Subject</label>
              <input
                type="text"
                id="subject"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="Enter message subject"
                className="subject-input"
              />
            </div>

            <div className="form-group">
              <label htmlFor="message">Message</label>
              <textarea
                id="message"
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Type your message here..."
                rows={8}
                className="message-textarea"
              />
            </div>

            <div className="template-section">
              <h3 className="template-title">Quick Templates</h3>
              <div className="template-buttons">
                {templates.map((template) => (
                  <button
                    key={template.id}
                    type="button"
                    className="template-button"
                    onClick={() => setMessage(template.text)}
                  >
                    {template.name}
                  </button>
                ))}
              </div>
            </div>

            {error && (
              <div className="error-message">
                <span className="error-icon">⚠️</span>
                {error}
              </div>
            )}

            <div className="form-actions">
              <button
                type="button"
                className="cancel-button"
                onClick={onClose}
                disabled={loading}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="send-button"
                disabled={loading || !message.trim()}
              >
                {loading ? (
                  <span className="loading-spinner"></span>
                ) : (
                  <>
                    <FaPaperPlane className="send-icon" />
                    Send Message
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default SupplierCommunicationModal;