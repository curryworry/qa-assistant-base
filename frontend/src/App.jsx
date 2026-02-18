import { useState } from 'react'
import {
  LayoutDashboard,
  Layers,
  ListChecks,
  Megaphone,
  FileBarChart2,
  Settings,
  Search,
} from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import CampaignReport from '@/components/CampaignReport'

const navItems = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'combined', label: 'Combined', icon: Layers },
  { id: 'adsets', label: 'Ad Sets', icon: ListChecks },
  { id: 'ads', label: 'Ads', icon: Megaphone },
  { id: 'reports', label: 'Reports', icon: FileBarChart2 },
  { id: 'settings', label: 'Settings', icon: Settings },
]

function App() {
  const [campaignId, setCampaignId] = useState('')
  const [reportData, setReportData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [activeView, setActiveView] = useState('combined')

  const fetchReport = async () => {
    if (!campaignId.trim()) return

    setLoading(true)
    setError('')
    setReportData(null)

    try {
      const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:5001'
      const response = await fetch(`${API_URL}/api/report/${campaignId}`)
      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.error || 'Failed to fetch report')
      }

      setReportData(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const resolvedView = activeView === 'dashboard' ? 'combined' : activeView

  return (
    <div className="min-h-screen bg-[radial-gradient(circle_at_top_right,_rgba(37,99,235,0.08),_transparent_45%),linear-gradient(180deg,_#f7f9fd_0%,_#eef2f8_100%)]">
      <div className="mx-auto flex min-h-screen max-w-[1500px] p-4 lg:p-6">
        <aside className="hidden w-64 shrink-0 rounded-2xl border border-slate-700/70 bg-[#12243d] text-slate-200 shadow-2xl lg:block">
          <div className="border-b border-slate-700/70 px-5 py-4 text-sm font-semibold tracking-wide text-slate-100">
            Dashboard
          </div>
          <nav className="space-y-1 px-3 py-4">
            {navItems.map((item) => {
              const Icon = item.icon
              const isActive = activeView === item.id
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveView(item.id)}
                  className={[
                    'flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm transition-colors',
                    isActive
                      ? 'bg-slate-100/10 text-white ring-1 ring-slate-400/30'
                      : 'text-slate-300 hover:bg-white/5 hover:text-white',
                  ].join(' ')}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </button>
              )
            })}
          </nav>
        </aside>

        <main className="min-w-0 flex-1 px-0 lg:px-6">
          <header className="mb-4 rounded-2xl border border-slate-200/80 bg-white/90 p-4 shadow-sm backdrop-blur">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <h1 className="text-3xl font-bold tracking-tight text-slate-900">Meta Ads QA Assistant</h1>
              <div className="flex w-full flex-col gap-2 sm:flex-row lg:w-auto">
                <div className="relative min-w-[320px] flex-1 lg:w-[360px] lg:flex-none">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <Input
                    type="text"
                    placeholder="Enter Campaign or Ad Set ID"
                    value={campaignId}
                    onChange={(e) => setCampaignId(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') fetchReport()
                    }}
                    className="h-11 border-slate-300 bg-white pl-10"
                  />
                </div>
                <Button onClick={fetchReport} disabled={loading} className="h-11 bg-blue-600 px-5 hover:bg-blue-700">
                  {loading ? 'Analyzing...' : 'Generate Report'}
                </Button>
              </div>
            </div>
          </header>

          {error ? (
            <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
          ) : null}

          <CampaignReport data={reportData} view={resolvedView} />
        </main>
      </div>
    </div>
  )
}

export default App
