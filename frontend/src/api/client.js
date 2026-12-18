import axios from 'axios';

// Create axios instance with base configuration
const apiClient = axios.create({
  baseURL: 'http://localhost:8000/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Navigation callback - set by the application
let globalNavigateCallback = null;

/**
 * Set a global navigation callback for handling auth redirects
 * This should be called by the React app during initialization
 */
export const setNavigationCallback = (callback) => {
  globalNavigateCallback = callback;
};

// Request interceptor to add auth token
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor for handling common errors
apiClient.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (error.response?.status === 401) {
      // Handle unauthorized access
      localStorage.removeItem('access_token');
      
      // Use navigation callback if available, otherwise show a message
      if (globalNavigateCallback) {
        globalNavigateCallback('/login', { replace: true });
      } else {
        console.warn('Unauthorized access detected, but no navigation callback is set.');
        // Don't use window.location.href to avoid sandbox escape
      }
    }
    return Promise.reject(error);
  }
);

// Contract API functions
export const contractApi = {
  // Upload a contract file
  uploadContract: async (file, onUploadProgress) => {
    const formData = new FormData();
    formData.append('file', file);
    
    return apiClient.post('/contracts/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress,
    });
  },

  // Get processing job status
  getProcessingJob: async (jobId) => {
    return apiClient.get(`/contracts/processing-jobs/${jobId}`);
  },

  // Get all contracts
  getContracts: async (params = {}) => {
    return apiClient.get('/contracts', { params });
  },

  // Get contract by ID
  getContractById: async (contractId) => {
    return apiClient.get(`/contracts/${contractId}`);
  },

  // Get contract version
  getContractVersion: async (contractId, versionId) => {
    return apiClient.get(`/contracts/${contractId}/version/${versionId}`);
  },
};

// Mock data for development/testing
export const mockProcessingJobs = [
  {
    id: 1,
    job_id: 'JOB-001',
    original_filename: 'Supplier_Hotel_Rates_Q2_2027.pdf',
    status: 'completed',
    uploaded_at: '2024-01-15T10:30:00Z',
    error_message: null,
    extraction_log: 'PDF processed successfully, 5 clauses extracted',
    citations: ['Clause 3.2: Payment terms', 'Clause 5.1: Termination rights'],
    confidence_score: 0.92,
  },
  {
    id: 2,
    job_id: 'JOB-002',
    original_filename: 'Villa_Contract_S12345.xlsx',
    status: 'processing',
    uploaded_at: '2024-01-15T11:15:00Z',
    error_message: null,
    extraction_log: 'Processing spreadsheet data...',
    citations: [],
    confidence_score: null,
  },
  {
    id: 3,
    job_id: 'JOB-003',
    original_filename: 'Airline_Agreement_2024.csv',
    status: 'queued',
    uploaded_at: '2024-01-15T11:45:00Z',
    error_message: null,
    extraction_log: 'Waiting in queue...',
    citations: [],
    confidence_score: null,
  },
  {
    id: 4,
    job_id: 'JOB-004',
    original_filename: 'Car_Rental_Master_Agreement.pdf',
    status: 'failed',
    uploaded_at: '2024-01-15T09:20:00Z',
    error_message: 'File format not supported',
    extraction_log: 'Failed to parse PDF - corrupted file',
    citations: [],
    confidence_score: null,
  },
  {
    id: 5,
    job_id: 'JOB-005',
    original_filename: 'Cruise_Line_Partnership.xlsx',
    status: 'completed',
    uploaded_at: '2024-01-14T14:30:00Z',
    error_message: null,
    extraction_log: 'Spreadsheet processed, 12 clauses extracted',
    citations: ['Clause 2.1: Commission rates', 'Clause 4.3: Booking windows'],
    confidence_score: 0.85,
  },
  {
    id: 6,
    job_id: 'JOB-006',
    original_filename: 'Tour_Operator_Terms.pdf',
    status: 'processing',
    uploaded_at: '2024-01-15T12:00:00Z',
    error_message: null,
    extraction_log: 'Extracting text from pages...',
    citations: [],
    confidence_score: null,
  },
  {
    id: 7,
    job_id: 'JOB-007',
    original_filename: 'Hotel_Chain_Agreement_2024.csv',
    status: 'queued',
    uploaded_at: '2024-01-15T12:15:00Z',
    error_message: null,
    extraction_log: 'Waiting in queue...',
    citations: [],
    confidence_score: null,
  },
  {
    id: 8,
    job_id: 'JOB-008',
    original_filename: 'Travel_Insurance_Master_Contract.pdf',
    status: 'completed',
    uploaded_at: '2024-01-14T16:45:00Z',
    error_message: null,
    extraction_log: 'PDF processed successfully, 8 clauses extracted',
    citations: ['Clause 1.4: Coverage limits', 'Clause 3.7: Claims process'],
    confidence_score: 0.91,
  },
];

// Check if we should use mock data (for development)
const USE_MOCK_DATA = process.env.NODE_ENV === 'development';

export const useMockData = USE_MOCK_DATA;

export default apiClient;