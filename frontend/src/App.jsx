import { useEffect, useMemo, useState } from 'react'
import { LayoutDashboard, Layers, ListChecks, Megaphone, FileBarChart2, Search, Lock } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import CampaignReport from '@/components/CampaignReport'

const navItems = [
  { id: 'combined', label: 'Combined', icon: Layers },
  { id: 'adsets', label: 'Ad Sets', icon: ListChecks },
  { id: 'ads', label: 'Ads', icon: Megaphone },
  { id: 'reports', label: 'Reports', icon: FileBarChart2 },
]

const STORAGE_KEY = 'qa_assistant_auth_token'

function App() {
  const API_URL = useMemo(() => import.meta.env.VITE_API_URL || 'http://127.0.0.1:5001', [])

  const [authLoading, setAuthLoading] = useState(true)
  const [authEnabled, setAuthEnabled] = useState(true)
  const [token, setToken] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [authError, setAuthError] = useState('')
  const [authSubmitting, setAuthSubmitting] = useState(false)

  const [campaignId, setCampaignId] = useState('')
  const [reportData, setReportData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [activeView, setActiveView] = useState('combined')

  useEffect(() => {
    let cancelled = false

    const initializeAuth = async () => {
      const savedToken = window.localStorage.getItem(STORAGE_KEY) || ''

      try {
        const response = await fetch(`${API_URL}/api/auth/status`)
        const data = await response.json().catch(() => ({}))
        if (cancelled) return

        const enabled = Boolean(data.enabled)
        setAuthEnabled(enabled)

        if (!enabled) {
          setToken('')
          window.localStorage.removeItem(STORAGE_KEY)
        } else if (savedToken) {
          setToken(savedToken)
        }
      } catch (_err) {
        if (cancelled) return
        setAuthError('Unable to reach backend auth status endpoint.')
      } finally {
        if (!cancelled) setAuthLoading(false)
      }
    }

    initializeAuth()

    return () => {
      cancelled = true
    }
  }, [API_URL])

  const login = async () => {
    if (!username.trim() || !password) return

    setAuthSubmitting(true)
    setAuthError('')

    try {
      const response = await fetch(`${API_URL}/api/auth/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ username: username.trim(), password }),
      })

      const data = await response.json().catch(() => ({}))
      if (!response.ok) {
        throw new Error(data.error || 'Login failed')
      }

      const nextToken = data.token || ''
      if (!nextToken) {
        throw new Error('Login response missing token')
      }

      setToken(nextToken)
      window.localStorage.setItem(STORAGE_KEY, nextToken)
      setPassword('')
    } catch (err) {
      setAuthError(err.message || 'Login failed')
    } finally {
      setAuthSubmitting(false)
    }
  }

  const logout = () => {
    setToken('')
    window.localStorage.removeItem(STORAGE_KEY)
    setReportData(null)
    setError('')
    setAuthError('')
    setPassword('')
  }

  const fetchReport = async () => {
    if (!campaignId.trim()) return

    setLoading(true)
    setError('')
    setReportData(null)

    try {
      const headers = {
        ...(authEnabled && token ? { Authorization: `Bearer ${token}` } : {}),
      }

      const response = await fetch(`${API_URL}/api/report/${campaignId.trim()}`, { headers })
      const data = await response.json().catch(() => ({}))

      if (!response.ok) {
        if (response.status === 401) {
          logout()
          setAuthError('Session expired. Log in again.')
          return
        }
        throw new Error(data.error || 'Failed to fetch report')
      }

      setReportData(data)
    } catch (err) {
      setError(err.message || 'Failed to fetch report')
    } finally {
      setLoading(false)
    }
  }

  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top_right,_rgba(37,99,235,0.08),_transparent_45%),linear-gradient(180deg,_#f7f9fd_0%,_#eef2f8_100%)] px-4">
        <div className="text-sm text-slate-600">Loading…</div>
      </div>
    )
  }

  if (authEnabled && !token) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top_right,_rgba(37,99,235,0.08),_transparent_45%),linear-gradient(180deg,_#f7f9fd_0%,_#eef2f8_100%)] px-4">
        <Card className="w-full max-w-md">
          <CardHeader>
            <div className="mb-2 flex items-center gap-2 text-slate-900">
              <Lock className="h-5 w-5" />
              <CardTitle>Sign in</CardTitle>
            </div>
            <CardDescription>Use internal credentials to access manual QA reports.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Input
              type="text"
              placeholder="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') login()
              }}
              autoFocus
            />
            <Input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') login()
              }}
            />
            {authError ? (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{authError}</div>
            ) : null}
          </CardContent>
          <CardFooter className="justify-end">
            <Button onClick={login} disabled={authSubmitting || !username.trim() || !password} className="bg-blue-600 hover:bg-blue-700">
              {authSubmitting ? 'Signing in…' : 'Sign in'}
            </Button>
          </CardFooter>
        </Card>
      </div>
    )
  }

  const resolvedView = activeView

  return (
    <div className="min-h-screen bg-[radial-gradient(circle_at_top_right,_rgba(37,99,235,0.08),_transparent_45%),linear-gradient(180deg,_#f7f9fd_0%,_#eef2f8_100%)]">
      <div className="mx-auto flex min-h-screen max-w-[1500px] p-4 lg:p-6">
        <aside className="hidden w-64 shrink-0 rounded-2xl border border-slate-700/70 bg-[#12243d] text-slate-200 shadow-2xl lg:block">
          <div className="border-b border-slate-700/70 px-5 py-4 text-sm font-semibold tracking-wide text-slate-100">
            <div className="flex items-center gap-2">
              <LayoutDashboard className="h-4 w-4" />
              Dashboard
            </div>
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
                <div className="relative min-w-[320px] flex-1 lg:w-[420px] lg:flex-none">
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
                <div className="flex gap-2">
                  <Button onClick={fetchReport} disabled={loading || !campaignId.trim()} className="h-11 bg-blue-600 px-5 hover:bg-blue-700">
                    {loading ? 'Analyzing...' : 'Generate Report'}
                  </Button>
                  {authEnabled ? (
                    <Button
                      type="button"
                      variant="outline"
                      onClick={logout}
                      className="h-11 border-slate-300 bg-white px-4 text-slate-700 hover:bg-slate-50"
                    >
                      Logout
                    </Button>
                  ) : null}
                </div>
              </div>
            </div>
          </header>

          {authError ? (
            <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">{authError}</div>
          ) : null}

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
