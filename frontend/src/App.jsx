import { useState } from 'react'
import './App.css'
import CampaignReport from './components/CampaignReport'

function App() {
  const [campaignId, setCampaignId] = useState('')
  const [reportData, setReportData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const fetchReport = async () => {
    if (!campaignId) return;

    setLoading(true);
    setError('');
    setReportData(null);

    try {
      const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:5001';
      const response = await fetch(`${API_URL}/api/report/${campaignId}`);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Failed to fetch report');
      }

      setReportData(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="container">
      <header className="header">
        <h1>Meta Ads QA Assistant</h1>
      </header>

      <main>
        <div className="input-group">
          <input
            type="text"
            placeholder="Enter Campaign ID"
            value={campaignId}
            onChange={(e) => setCampaignId(e.target.value)}
          />
          <button onClick={fetchReport} disabled={loading}>
            {loading ? 'Analyzing...' : 'Generate Report'}
          </button>
        </div>

        {error && <div className="error">{error}</div>}

        <CampaignReport data={reportData} />
      </main>
    </div>
  )
}

export default App
