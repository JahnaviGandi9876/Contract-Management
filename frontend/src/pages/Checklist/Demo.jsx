import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import ChecklistDisplay from '../../components/contracts/ChecklistDisplay';
import SupplierCommunicationModal from '../../components/communication/SupplierCommunicationModal';
import './Results.css';

const ChecklistDemo = () => {
  const [contractId] = useState('CTR-2024-KUONI-001');
  const [checklistItems, setChecklistItems] = useState([
    {
      id: 'K-01',
      code: 'K-01',
      title: 'Supplier credentials verification',
      description: 'Verify supplier has valid business registration and credentials',
      result: 'yes',
      notes: 'All documents verified on 2024-01-15',
      status: 'completed'
    },
    {
      id: 'K-02',
      code: 'K-02',
      title: 'Insurance coverage confirmation',
      description: 'Confirm insurance coverage meets minimum requirements',
      result: 'pending',
      notes: 'Waiting for updated certificate',
      status: 'pending'
    },
    {
      id: 'K-03',
      code: 'K-03',
      title: 'Compliance with local regulations',
      description: 'Ensure supplier complies with all local business regulations',
      result: 'no',
      notes: 'Missing environmental compliance certificate',
      status: 'needs_attention'
    },
    {
      id: 'K-04',
      code: 'K-04',
      title: 'Payment terms agreement',
      description: 'Payment terms aligned with company policy',
      result: 'yes',
      notes: '30-day payment terms confirmed',
      status: 'completed'
    },
    {
      id: 'K-05',
      code: 'K-05',
      title: 'Service level agreements',
      description: 'SLAs documented and agreed upon',
      result: 'pending',
      notes: 'Under review by legal team',
      status: 'pending'
    },
    {
      id: 'K-06',
      code: 'K-06',
      title: 'Termination clauses',
      description: 'Termination conditions clearly defined',
      result: 'yes',
      notes: 'Standard 90-day notice period',
      status: 'completed'
    },
    {
      id: 'K-07',
      code: 'K-07',
      title: 'Confidentiality agreement',
      description: 'NDA or confidentiality clause included',
      result: 'yes',
      notes: 'Standard NDA clause included',
      status: 'completed'
    },
    {
      id: 'K-08',
      code: 'K-08',
      title: 'Intellectual property rights',
      description: 'IP ownership clearly defined',
      result: 'pending',
      notes: 'Needs legal review',
      status: 'pending'
    },
    {
      id: 'K-09',
      code: 'K-09',
      title: 'Liability limitations',
      description: 'Liability caps and exclusions documented',
      result: 'no',
      notes: 'Limits exceed company policy',
      status: 'needs_attention'
    },
    {
      id: 'K-10',
      code: 'K-10',
      title: 'Dispute resolution mechanism',
      description: 'Process for resolving disputes',
      result: 'yes',
      notes: 'Arbitration clause included',
      status: 'completed'
    }
  ]);

  const [showCommunicationModal, setShowCommunicationModal] = useState(false);
  const [selectedItem, setSelectedItem] = useState(null);

  const handleItemUpdate = (itemId, result, notes = '') => {
    setChecklistItems(prev => prev.map(item => 
      item.id === itemId ? { ...item, result, notes } : item
    ));
    console.log(`Updated item ${itemId}: result=${result}, notes=${notes}`);
  };

  const handleOpenCommunication = (item) => {
    setSelectedItem(item);
    setShowCommunicationModal(true);
  };

  const handleSendCommunication = async (message, recipient) => {
    console.log('Sending communication:', {
      contractId,
      message,
      recipient,
      checklistItemId: selectedItem?.id
    });
    alert(`Message sent to ${recipient}!`);
    setShowCommunicationModal(false);
  };

  const handleDocusignRedirect = () => {
    alert('Redirecting to Docusign integration (placeholder)');
    // In a real implementation, this would redirect to Docusign
    // window.location.href = `https://app.docusign.com/envelopes?contract=${contractId}`;
  };

  const completedItems = checklistItems.filter(item => item.result === 'yes').length;
  const pendingItems = checklistItems.filter(item => item.result === 'pending').length;
  const noItems = checklistItems.filter(item => item.result === 'no').length;

  return (
    <div className="kuoni-checklist-container">
      <div className="checklist-header">
        <h1>Kuoni Checklist Engine Demo</h1>
        <p className="demo-description">
          This demo shows the Kuoni checklist interface with 15 checklist items (K-01 to K-15)
          and integrated supplier communication tools.
        </p>
        
        <div className="demo-navigation">
          <Link to="/" className="nav-link">Back to Dashboard</Link>
          <Link to="/checklist/CTR-2024-KUONI-001" className="nav-link">View Full Checklist</Link>
        </div>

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
        <button 
          className="action-button communication-btn"
          onClick={() => handleOpenCommunication({ code: 'DEMO', title: 'General Communication' })}
        >
          Open Communication Modal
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

      {showCommunicationModal && (
        <SupplierCommunicationModal
          isOpen={showCommunicationModal}
          onClose={() => setShowCommunicationModal(false)}
          onSend={handleSendCommunication}
          checklistItem={selectedItem}
          contractId={contractId}
        />
      )}

      <div className="integration-features">
        <h2>Integration Features Demonstrated</h2>
        <div className="features-grid">
          <div className="feature-card">
            <h3>Checklist Display</h3>
            <p>Interactive checklist with green/red/gray indicators for results</p>
          </div>
          <div className="feature-card">
            <h3>Item Updates</h3>
            <p>Real-time updates for checklist items (yes/no/pending)</p>
          </div>
          <div className="feature-card">
            <h3>Supplier Communication</h3>
            <p>Modal for sending messages to suppliers with templates</p>
          </div>
          <div className="feature-card">
            <h3>Docusign Integration</h3>
            <p>Placeholder for e-signature workflow integration</p>
          </div>
        </div>
      </div>

      <div className="checklist-note">
        <p className="note-text">
          <strong>Note:</strong> This is a demo of the Kuoni checklist interface. In production, 
          checklist items would be fetched from the API and communication would be sent to actual suppliers.
        </p>
      </div>
    </div>
  );
};

export default ChecklistDemo;