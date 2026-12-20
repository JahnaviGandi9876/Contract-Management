import React, { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import ChecklistDisplay from '../../components/contracts/ChecklistDisplay';
import SupplierCommunicationModal from '../../components/communication/SupplierCommunicationModal';
import { getChecklist, updateChecklistItem, sendCommunication } from '../../api/checklist';
import './Results.css';

const KuoniChecklistResults = () => {
  const { contractId } = useParams();
  const [checklistItems, setChecklistItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showCommunicationModal, setShowCommunicationModal] = useState(false);
  const [selectedItem, setSelectedItem] = useState(null);

  useEffect(() => {
    fetchChecklist();
  }, [contractId]);

  const fetchChecklist = async () => {
    try {
      setLoading(true);
      const data = await getChecklist(contractId);
      setChecklistItems(data.items || []);
    } catch (err) {
      setError('Failed to load checklist. Please try again.');
      console.error('Error fetching checklist:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleItemUpdate = async (itemId, result, notes = '') => {
    try {
      await updateChecklistItem(contractId, itemId, result, notes);
      // Update local state
      setChecklistItems(prev => prev.map(item => 
        item.id === itemId ? { ...item, result, notes } : item
      ));
    } catch (err) {
      console.error('Error updating checklist item:', err);
      alert('Failed to update checklist item. Please try again.');
    }
  };

  const handleOpenCommunication = (item) => {
    setSelectedItem(item);
    setShowCommunicationModal(true);
  };

  const handleSendCommunication = async (message, recipient) => {
    try {
      await sendCommunication(contractId, {
        message,
        recipient,
        checklistItemId: selectedItem?.id
      });
      alert('Message sent successfully!');
      setShowCommunicationModal(false);
    } catch (err) {
      console.error('Error sending communication:', err);
      alert('Failed to send message. Please try again.');
    }
  };

  const handleDocusignRedirect = () => {
    // Placeholder for Docusign integration
    alert('Redirecting to Docusign integration (placeholder)');
  };

  if (loading) {
    return (
      <div className="checklist-loading">
        <div className="loading-spinner"></div>
        <p>Loading Kuoni checklist...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="checklist-error">
        <div className="error-icon">⚠️</div>
        <h3>Error Loading Checklist</h3>
        <p>{error}</p>
        <button onClick={fetchChecklist} className="retry-button">
          Retry
        </button>
      </div>
    );
  }

  // Calculate statistics
  const completedItems = checklistItems.filter(item => item.result === 'yes').length;
  const pendingItems = checklistItems.filter(item => !item.result).length;
  const noItems = checklistItems.filter(item => item.result === 'no').length;

  return (
    <div className="kuoni-checklist-container">
      <div className="checklist-header">
        <h1>Kuoni Contract Checklist</h1>
        <p className="contract-id">Contract ID: {contractId}</p>
        
        <div className="stats-grid">
          <div className="stat-card completed">
            <span className="stat-number">{completedItems}</span>
            <span className="stat-label">Completed</span>
          </div>
          <div className="stat-card pending">
            <span className="stat-number">{pendingItems}</span>
            <span className="stat-label">Pending</span>
          </div>
          <div className="stat-card no-items">
            <span className="stat-number">{noItems}</span>
            <span className="stat-label">"No" Items</span>
          </div>
          <div className="stat-card total">
            <span className="stat-number">{checklistItems.length}</span>
            <span className="stat-label">Total Items</span>
          </div>
        </div>
      </div>

      <div className="checklist-actions">
        <button 
          className="action-button docusign-btn"
          onClick={handleDocusignRedirect}
          disabled={completedItems !== checklistItems.length}
        >
          {completedItems === checklistItems.length ? 
            'Proceed to Docusign' : 
            'Complete All Items for Docusign'}
        </button>
      </div>

      <div className="checklist-content">
        <ChecklistDisplay 
          items={checklistItems}
          onItemUpdate={handleItemUpdate}
          onOpenCommunication={handleOpenCommunication}
          kuoniMode={true}
        />
      </div>

      {showCommunicationModal && selectedItem && (
        <SupplierCommunicationModal
          isOpen={showCommunicationModal}
          onClose={() => setShowCommunicationModal(false)}
          onSend={handleSendCommunication}
          checklistItem={selectedItem}
          contractId={contractId}
        />
      )}

      <div className="checklist-note">
        <p className="note-text">
          <strong>Note:</strong> K-01 through K-15 checklist items are required for Kuoni contract approval.
          All items must be marked "yes" before proceeding to Docusign.
        </p>
      </div>
    </div>
  );
};

export default KuoniChecklistResults;