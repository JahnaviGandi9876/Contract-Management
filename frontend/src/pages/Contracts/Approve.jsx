import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { toast } from 'react-hot-toast';
import { FaCheckCircle, FaTimesCircle, FaFilter, FaSort, FaExternalLinkAlt, FaEye, FaDownload, FaSync, FaChartBar } from 'react-icons/fa';
import BulkApprovalPanel from '../../components/contracts/BulkApprovalPanel';
import { getVillaContracts, bulkApproveContracts } from '../../api/contractApi';
import LoadingSkeleton from '../../components/common/LoadingSkeleton';

const SolmarBulkApprovalPage = () => {
  const { brand = 'solmar' } = useParams();
  const navigate = useNavigate();
  
  const [loading, setLoading] = useState(true);
  const [contracts, setContracts] = useState([]);
  const [filteredContracts, setFilteredContracts] = useState([]);
  const [selectedContracts, setSelectedContracts] = useState([]);
  const [filters, setFilters] = useState({
    status: 'all',
    dateRange: 'last30days',
    search: '',
  });
  const [sortConfig, setSortConfig] = useState({
    key: 'submission_date',
    direction: 'desc',
  });

  useEffect(() => {
    loadContracts();
  }, []);

  useEffect(() => {
    applyFiltersAndSort();
  }, [contracts, filters, sortConfig]);

  const loadContracts = async () => {
    try {
      setLoading(true);
      const response = await getVillaContracts(brand);
      setContracts(response.data || []);
    } catch (error) {
      toast.error('Failed to load contracts');
      console.error('Error loading contracts:', error);
    } finally {
      setLoading(false);
    }
  };

  const applyFiltersAndSort = () => {
    let filtered = [...contracts];

    // Apply status filter
    if (filters.status !== 'all') {
      filtered = filtered.filter(contract => contract.status === filters.status);
    }

    // Apply date range filter
    const now = new Date();
    switch (filters.dateRange) {
      case 'last7days':
        const sevenDaysAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
        filtered = filtered.filter(contract => new Date(contract.submission_date) >= sevenDaysAgo);
        break;
      case 'last30days':
        const thirtyDaysAgo = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000);
        filtered = filtered.filter(contract => new Date(contract.submission_date) >= thirtyDaysAgo);
        break;
      case 'last90days':
        const ninetyDaysAgo = new Date(now.getTime() - 90 * 24 * 60 * 60 * 1000);
        filtered = filtered.filter(contract => new Date(contract.submission_date) >= ninetyDaysAgo);
        break;
    }

    // Apply search filter
    if (filters.search) {
      const searchLower = filters.search.toLowerCase();
      filtered = filtered.filter(contract =>
        contract.supplier_name?.toLowerCase().includes(searchLower) ||
        contract.contract_reference?.toLowerCase().includes(searchLower) ||
        contract.villa_name?.toLowerCase().includes(searchLower)
      );
    }

    // Apply sorting
    filtered.sort((a, b) => {
      const aValue = a[sortConfig.key];
      const bValue = b[sortConfig.key];
      
      if (aValue < bValue) {
        return sortConfig.direction === 'asc' ? -1 : 1;
      }
      if (aValue > bValue) {
        return sortConfig.direction === 'asc' ? 1 : -1;
      }
      return 0;
    });

    setFilteredContracts(filtered);
  };

  const handleSelectContract = (contractId) => {
    setSelectedContracts(prev =>
      prev.includes(contractId)
        ? prev.filter(id => id !== contractId)
        : [...prev, contractId]
    );
  };

  const handleSelectAll = () => {
    if (selectedContracts.length === filteredContracts.length) {
      setSelectedContracts([]);
    } else {
      setSelectedContracts(filteredContracts.map(contract => contract.id));
    }
  };

  const handleBulkApprove = async (approvalData) => {
    try {
      const contractIds = selectedContracts.length > 0 
        ? selectedContracts 
        : filteredContracts.map(contract => contract.id);
      
      const response = await bulkApproveContracts({
        contract_ids: contractIds,
        ...approvalData
      });

      if (response.success) {
        toast.success(`Successfully approved ${response.approved_count} contract(s)`);
        setSelectedContracts([]);
        loadContracts();
      } else {
        toast.error('Bulk approval failed');
      }
    } catch (error) {
      toast.error('Error during bulk approval');
      console.error('Bulk approval error:', error);
    }
  };

  const getStatusBadgeColor = (status) => {
    switch (status) {
      case 'pending_review':
        return 'bg-yellow-100 text-yellow-800';
      case 'approved':
        return 'bg-green-100 text-green-800';
      case 'rejected':
        return 'bg-red-100 text-red-800';
      case 'needs_revision':
        return 'bg-orange-100 text-orange-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  const getStatusText = (status) => {
    switch (status) {
      case 'pending_review':
        return 'Pending Review';
      case 'approved':
        return 'Approved';
      case 'rejected':
        return 'Rejected';
      case 'needs_revision':
        return 'Needs Revision';
      default:
        return status;
    }
  };

  const handleExportReport = () => {
    const csvContent = [
      ['Contract ID', 'Supplier', 'Villa', 'Reference', 'Submission Date', 'Status', 'Review Notes'],
      ...filteredContracts.map(contract => [
        contract.id,
        contract.supplier_name || 'N/A',
        contract.villa_name || 'N/A',
        contract.contract_reference || 'N/A',
        contract.submission_date || 'N/A',
        getStatusText(contract.status),
        contract.review_notes?.slice(0, 100) || ''
      ])
    ].map(row => row.join(',')).join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `solmar_contracts_${new Date().toISOString().split('T')[0]}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);

    toast.success('Report exported successfully');
  };

  if (loading) {
    return (
      <div className="p-6">
        <LoadingSkeleton count={8} />
      </div>
    );
  }

  return (
    <div className="p-6">
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center mb-8 gap-4">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Solmar Bulk Approval</h1>
          <p className="text-gray-600 mt-2">
            Review and approve multiple villa contracts in bulk. Select contracts and configure approval settings.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            onClick={loadContracts}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition"
          >
            <FaSync />
            Refresh
          </button>
          <button
            onClick={handleExportReport}
            className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition"
          >
            <FaChartBar />
            Export Report
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-xl shadow-md p-6 mb-6">
        <div className="flex items-center gap-4 mb-4">
          <FaFilter className="text-gray-500" />
          <h2 className="text-lg font-semibold">Filters & Sorting</h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Status</label>
            <select
              value={filters.status}
              onChange={(e) => setFilters({ ...filters, status: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            >
              <option value="all">All Statuses</option>
              <option value="pending_review">Pending Review</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
              <option value="needs_revision">Needs Revision</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Date Range</label>
            <select
              value={filters.dateRange}
              onChange={(e) => setFilters({ ...filters, dateRange: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            >
              <option value="all">All Dates</option>
              <option value="last7days">Last 7 Days</option>
              <option value="last30days">Last 30 Days</option>
              <option value="last90days">Last 90 Days</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Search</label>
            <input
              type="text"
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
              placeholder="Search supplier, villa, reference..."
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Sort By</label>
            <div className="flex gap-2">
              <select
                value={sortConfig.key}
                onChange={(e) => setSortConfig({ ...sortConfig, key: e.target.value })}
                className="flex-1 px-3 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="submission_date">Submission Date</option>
                <option value="supplier_name">Supplier Name</option>
                <option value="villa_name">Villa Name</option>
                <option value="status">Status</option>
              </select>
              <button
                onClick={() => setSortConfig({ ...sortConfig, direction: sortConfig.direction === 'asc' ? 'desc' : 'asc' })}
                className="px-3 py-2 border border-gray-300 rounded-md hover:bg-gray-50"
              >
                <FaSort className={sortConfig.direction === 'asc' ? 'transform rotate-180' : ''} />
              </button>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Contracts List */}
        <div className="lg:col-span-2">
          <div className="bg-white rounded-xl shadow-md overflow-hidden">
            <div className="p-6 border-b border-gray-200">
              <div className="flex justify-between items-center">
                <h2 className="text-xl font-semibold">Villa Contracts ({filteredContracts.length})</h2>
                <div className="flex items-center gap-4">
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={selectedContracts.length === filteredContracts.length && filteredContracts.length > 0}
                      onChange={handleSelectAll}
                      className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                    />
                    <span className="text-sm text-gray-700">Select All</span>
                  </label>
                  <span className="text-sm text-gray-600">
                    {selectedContracts.length} selected
                  </span>
                </div>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Select
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Supplier & Villa
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Reference
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Submission Date
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Status
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {filteredContracts.length === 0 ? (
                    <tr>
                      <td colSpan="6" className="px-6 py-8 text-center text-gray-500">
                        No contracts found matching your filters
                      </td>
                    </tr>
                  ) : (
                    filteredContracts.map((contract) => (
                      <tr key={contract.id} className="hover:bg-gray-50">
                        <td className="px-6 py-4 whitespace-nowrap">
                          <input
                            type="checkbox"
                            checked={selectedContracts.includes(contract.id)}
                            onChange={() => handleSelectContract(contract.id)}
                            className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                          />
                        </td>
                        <td className="px-6 py-4">
                          <div>
                            <div className="font-medium text-gray-900">
                              {contract.supplier_name || 'Unknown Supplier'}
                            </div>
                            <div className="text-sm text-gray-500">
                              {contract.villa_name || 'Unknown Villa'}
                            </div>
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className="text-sm font-mono text-gray-900">
                            {contract.contract_reference || 'N/A'}
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className="text-sm text-gray-900">
                            {new Date(contract.submission_date).toLocaleDateString()}
                          </div>
                          <div className="text-xs text-gray-500">
                            {new Date(contract.submission_date).toLocaleTimeString()}
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusBadgeColor(contract.status)}`}>
                            {getStatusText(contract.status)}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className="flex gap-2">
                            <button
                              onClick={() => navigate(`/contracts/${contract.id}`)}
                              className="text-blue-600 hover:text-blue-900"
                              title="View Details"
                            >
                              <FaEye />
                            </button>
                            <button
                              onClick={() => window.open(`/contracts/${contract.id}/version/latest`, '_blank')}
                              className="text-gray-600 hover:text-gray-900"
                              title="Open in New Tab"
                            >
                              <FaExternalLinkAlt />
                            </button>
                            <button
                              onClick={() => {
                                // Trigger download if there's a document URL
                                if (contract.document_url) {
                                  window.open(contract.document_url, '_blank');
                                }
                              }}
                              className="text-green-600 hover:text-green-900"
                              title="Download Document"
                            >
                              <FaDownload />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Bulk Approval Panel */}
        <div>
          <BulkApprovalPanel
            brand={brand}
            contractCount={filteredContracts.length}
            selectedCount={selectedContracts.length}
            onApprovalComplete={handleBulkApprove}
          />
        </div>
      </div>

      {/* Statistics */}
      <div className="mt-6 grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-sm text-gray-500">Total Contracts</div>
          <div className="text-2xl font-bold text-gray-900">{contracts.length}</div>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-sm text-gray-500">Pending Review</div>
          <div className="text-2xl font-bold text-yellow-600">
            {contracts.filter(c => c.status === 'pending_review').length}
          </div>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-sm text-gray-500">Approved</div>
          <div className="text-2xl font-bold text-green-600">
            {contracts.filter(c => c.status === 'approved').length}
          </div>
        </div>
        <div className="bg-white rounded-xl shadow p-4">
          <div className="text-sm text-gray-500">Selected for Approval</div>
          <div className="text-2xl font-bold text-blue-600">{selectedContracts.length}</div>
        </div>
      </div>
    </div>
  );
};

export default SolmarBulkApprovalPage;