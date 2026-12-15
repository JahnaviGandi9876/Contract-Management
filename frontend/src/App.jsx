import { useEffect, useState } from "react";
import {
  createContract,
  deleteContract,
  fetchContracts,
  updateContract,
} from "./api/contracts.js";

const STATUS_OPTIONS = ["draft", "active", "expired", "terminated"];

const INITIAL_FORM = {
  title: "",
  counterparty: "",
  value: "",
  status: "draft",
};

export default function App() {
  const [contracts, setContracts] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [form, setForm] = useState(INITIAL_FORM);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadContracts(filter = statusFilter) {
    setLoading(true);
    setError("");
    try {
      const data = await fetchContracts(filter);
      setContracts(data);
    } catch (err) {
      setError(
        `Could not reach the FastAPI backend. Start it on port 8000. (${err.message})`
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadContracts(statusFilter);
  }, [statusFilter]);

  async function handleCreate(event) {
    event.preventDefault();
    setError("");
    try {
      await createContract({
        title: form.title.trim(),
        counterparty: form.counterparty.trim(),
        value: Number(form.value || 0),
        status: form.status,
      });
      setForm(INITIAL_FORM);
      await loadContracts();
    } catch (err) {
      setError(`Failed to create contract: ${err.message}`);
    }
  }

  async function handleStatusChange(id, nextStatus) {
    setError("");
    try {
      await updateContract(id, { status: nextStatus });
      await loadContracts();
    } catch (err) {
      setError(`Failed to update contract: ${err.message}`);
    }
  }

  async function handleDelete(id) {
    setError("");
    try {
      await deleteContract(id);
      await loadContracts();
    } catch (err) {
      setError(`Failed to delete contract: ${err.message}`);
    }
  }

  return (
    <main className="page">
      <header className="header">
        <div>
          <h1>Contract Management</h1>
          <p className="subtitle">FastAPI + React starter workspace</p>
        </div>

        <label className="field">
          <span>Filter by status</span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            {STATUS_OPTIONS.map((status) => (
              <option key={status} value={status}>
                {status}
              </option>
            ))}
          </select>
        </label>
      </header>

      {error && <div className="error">{error}</div>}

      <section className="card">
        <h2>New Contract</h2>
        <form className="form-grid" onSubmit={handleCreate}>
          <label className="field">
            <span>Title</span>
            <input
              type="text"
              required
              placeholder="e.g. SaaS Subscription"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
            />
          </label>

          <label className="field">
            <span>Counterparty</span>
            <input
              type="text"
              required
              placeholder="e.g. Globex Inc."
              value={form.counterparty}
              onChange={(e) =>
                setForm({ ...form, counterparty: e.target.value })
              }
            />
          </label>

          <label className="field">
            <span>Value (USD)</span>
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder="0.00"
              value={form.value}
              onChange={(e) => setForm({ ...form, value: e.target.value })}
            />
          </label>

          <label className="field">
            <span>Status</span>
            <select
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value })}
            >
              {STATUS_OPTIONS.map((status) => (
                <option key={status} value={status}>
                  {status}
                </option>
              ))}
            </select>
          </label>

          <div className="form-actions">
            <button type="submit" className="btn btn-primary">
              Add Contract
            </button>
          </div>
        </form>
      </section>

      <section className="card">
        <h2>Contracts ({contracts.length})</h2>
        {loading ? (
          <p className="empty">Loading contracts...</p>
        ) : contracts.length === 0 ? (
          <p className="empty">No contracts found.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Title</th>
                  <th>Counterparty</th>
                  <th>Value</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {contracts.map((contract) => (
                  <tr key={contract.id}>
                    <td>{contract.title}</td>
                    <td>{contract.counterparty}</td>
                    <td>${Number(contract.value).toLocaleString()}</td>
                    <td>
                      <select
                        aria-label={`Status for ${contract.title}`}
                        className={`badge badge-${contract.status}`}
                        value={contract.status}
                        onChange={(e) =>
                          handleStatusChange(contract.id, e.target.value)
                        }
                      >
                        {STATUS_OPTIONS.map((status) => (
                          <option key={status} value={status}>
                            {status}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-danger"
                        onClick={() => handleDelete(contract.id)}
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}
