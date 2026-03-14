import { useEffect, useMemo, useRef, useState } from 'react'
import {
  LayoutDashboard,
  Layers,
  ListChecks,
  Megaphone,
  FileBarChart2,
  Settings,
  Search,
  Lock,
  ShieldAlert,
  BriefcaseBusiness,
} from 'lucide-react'

import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import CampaignReport from '@/components/CampaignReport'
import GooglePlanner from '@/components/GooglePlanner'
import RulesManager from '@/components/RulesManager'
import ViolationsDashboard from '@/components/ViolationsDashboard'
import AccountManagement from '@/components/AccountManagement'
import { isSupabaseConfigured, supabase } from '@/lib/supabase'

const navItems = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'combined', label: 'Combined', icon: Layers },
  { id: 'adsets', label: 'Ad Sets', icon: ListChecks },
  { id: 'ads', label: 'Ads', icon: Megaphone },
  { id: 'google-planner', label: 'Google Planner', icon: FileBarChart2 },
  { id: 'account-management', label: 'Account Management', icon: BriefcaseBusiness },
  { id: 'rules', label: 'Rules', icon: ShieldAlert },
  { id: 'reports', label: 'Reports', icon: FileBarChart2 },
  { id: 'settings', label: 'Settings', icon: Settings },
]

function App() {
  const API_URL = useMemo(() => import.meta.env.VITE_API_URL || 'http://127.0.0.1:5001', [])
  const REPORT_RUN_ALLOWED_ROLES = useMemo(() => new Set(['owner', 'admin', 'analyst']), [])

  const [authLoading, setAuthLoading] = useState(true)
  const [session, setSession] = useState(null)
  const [email, setEmail] = useState('')
  const [otpCode, setOtpCode] = useState('')
  const [otpSent, setOtpSent] = useState(false)
  const [authInfo, setAuthInfo] = useState('')
  const [authError, setAuthError] = useState('')
  const [authSubmitting, setAuthSubmitting] = useState(false)

  const [campaignId, setCampaignId] = useState('')
  const [reportData, setReportData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [activeView, setActiveView] = useState('combined')
  const [workspaceLoading, setWorkspaceLoading] = useState(false)
  const [workspaces, setWorkspaces] = useState([])
  const [selectedWorkspaceId, setSelectedWorkspaceId] = useState('')
  const [workspaceError, setWorkspaceError] = useState('')
  const workspaceBootstrapInFlightRef = useRef(false)
  const selectedWorkspace = useMemo(
    () => workspaces.find((workspace) => workspace.id === selectedWorkspaceId) || null,
    [workspaces, selectedWorkspaceId]
  )
  const canRunReports = Boolean(selectedWorkspace && REPORT_RUN_ALLOWED_ROLES.has(selectedWorkspace.role))
  const canEditRules = Boolean(selectedWorkspace && ['owner', 'admin'].includes(selectedWorkspace.role))

  useEffect(() => {
    if (!isSupabaseConfigured || !supabase) {
      setAuthLoading(false)
      return undefined
    }

    let cancelled = false

    const initializeAuth = async () => {
      const { data, error: sessionError } = await supabase.auth.getSession()
      if (cancelled) return
      if (!sessionError) {
        setSession(data.session)
      }
      setAuthLoading(false)
    }

    initializeAuth()

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession)
      if (!nextSession) {
        setOtpSent(false)
        setOtpCode('')
      }
      setAuthLoading(false)
    })

    return () => {
      cancelled = true
      subscription.unsubscribe()
    }
  }, [])

  useEffect(() => {
    if (!supabase || !session?.user?.id) {
      setWorkspaces([])
      setSelectedWorkspaceId('')
      setWorkspaceLoading(false)
      return
    }

    let cancelled = false

    const loadOrCreateWorkspace = async () => {
      if (workspaceBootstrapInFlightRef.current) return
      workspaceBootstrapInFlightRef.current = true
      setWorkspaceLoading(true)
      setWorkspaceError('')

      try {
        const response = await fetch(`${API_URL}/api/me/workspaces`, {
          headers: {
            Authorization: `Bearer ${session.access_token}`,
          },
        })
        const workspaceData = await response.json().catch(() => ({}))
        if (!response.ok) {
          throw new Error(workspaceData.error || 'Failed to load workspaces')
        }

        const existingWorkspaces = workspaceData.workspaces || []
        if (existingWorkspaces.length) {
          if (cancelled) return
          setWorkspaces(existingWorkspaces)
          const defaultWorkspaceId = workspaceData.default_workspace_id || existingWorkspaces[0].id
          setSelectedWorkspaceId((current) => current || defaultWorkspaceId)
          return
        }

        const emailPrefix = (session.user.email || 'my').split('@')[0]
        const workspaceName = `${emailPrefix}'s Workspace`
        const createResponse = await fetch(`${API_URL}/api/me/workspaces`, {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${session.access_token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            name: workspaceName,
          }),
        })
        const createData = await createResponse.json().catch(() => ({}))
        if (!createResponse.ok) {
          throw new Error(createData.error || 'Failed to create workspace')
        }
        const createdWorkspace = createData.workspace
        if (!createdWorkspace?.id) {
          throw new Error('Workspace creation did not return a workspace id')
        }

        if (cancelled) return
        setWorkspaces([createdWorkspace])
        setSelectedWorkspaceId(createdWorkspace.id)
      } catch (workspaceLoadError) {
        if (cancelled) return
        setWorkspaceError(workspaceLoadError.message || 'Failed to load workspace')
      } finally {
        workspaceBootstrapInFlightRef.current = false
        if (!cancelled) setWorkspaceLoading(false)
      }
    }

    loadOrCreateWorkspace()

    return () => {
      cancelled = true
    }
  }, [API_URL, session?.access_token, session?.user?.id, session?.user?.email])

  const sendOtp = async () => {
    if (!supabase || !email.trim()) return

    setAuthSubmitting(true)
    setAuthInfo('')
    setAuthError('')

    try {
      const { error: otpError } = await supabase.auth.signInWithOtp({
        email: email.trim(),
        options: {
          emailRedirectTo: `${window.location.origin}/auth/callback`,
          shouldCreateUser: true,
        },
      })

      if (otpError) {
        throw otpError
      }

      setOtpSent(true)
      setAuthInfo('Check your email for a magic link or OTP code.')
    } catch (err) {
      setAuthError(err.message)
    } finally {
      setAuthSubmitting(false)
    }
  }

  const verifyOtp = async () => {
    if (!supabase || !email.trim() || !otpCode.trim()) return

    setAuthSubmitting(true)
    setAuthInfo('')
    setAuthError('')

    try {
      const { error: verifyError } = await supabase.auth.verifyOtp({
        email: email.trim(),
        token: otpCode.trim(),
        type: 'email',
      })

      if (verifyError) {
        throw verifyError
      }

      setOtpCode('')
      setAuthInfo('Signed in successfully.')
    } catch (err) {
      setAuthError(err.message)
    } finally {
      setAuthSubmitting(false)
    }
  }

  const logout = async () => {
    if (supabase) {
      await supabase.auth.signOut()
    }
    setSession(null)
    setReportData(null)
    setError('')
    setAuthInfo('')
    setAuthError('')
    setWorkspaces([])
    setSelectedWorkspaceId('')
    setWorkspaceError('')
  }

  const fetchReport = async () => {
    if (!campaignId.trim()) return
    if (!selectedWorkspaceId) {
      setError('Select a workspace before running a report.')
      return
    }
    if (!canRunReports) {
      setError('Your role in this workspace cannot run reports.')
      return
    }

    setLoading(true)
    setError('')
    setReportData(null)

    try {
      const headers = {
        ...(session?.access_token ? { Authorization: `Bearer ${session.access_token}` } : {}),
        'X-Workspace-Id': selectedWorkspaceId,
      }
      const response = await fetch(`${API_URL}/api/report/${campaignId}`, { headers })
      const data = await response.json()

      if (!response.ok) {
        if (response.status === 401) {
          logout()
          setAuthError('Session expired. Please sign in again with email OTP.')
          return
        }
        throw new Error(data.error || 'Failed to fetch report')
      }

      setReportData(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const resolvedView = activeView
  const isMetaView = resolvedView !== 'google-planner'

  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top_right,_rgba(37,99,235,0.08),_transparent_45%),linear-gradient(180deg,_#f7f9fd_0%,_#eef2f8_100%)] px-4">
        <div className="text-sm text-slate-600">Loading…</div>
      </div>
    )
  }

  if (!isSupabaseConfigured) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top_right,_rgba(37,99,235,0.08),_transparent_45%),linear-gradient(180deg,_#f7f9fd_0%,_#eef2f8_100%)] px-4">
        <Card className="w-full max-w-lg">
          <CardHeader>
            <div className="mb-2 flex items-center gap-2 text-slate-900">
              <Lock className="h-5 w-5" />
              <CardTitle>Supabase not configured</CardTitle>
            </div>
            <CardDescription>
              Set <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_PUBLISHABLE_KEY</code> in your frontend env file.
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    )
  }

  if (!session) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top_right,_rgba(37,99,235,0.08),_transparent_45%),linear-gradient(180deg,_#f7f9fd_0%,_#eef2f8_100%)] px-4">
        <Card className="w-full max-w-md">
          <CardHeader>
            <div className="mb-2 flex items-center gap-2 text-slate-900">
              <Lock className="h-5 w-5" />
              <CardTitle>Sign in</CardTitle>
            </div>
            <CardDescription>Sign in with the magic link from your email. If your template includes a code, you can verify it here too.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Input
              type="email"
              placeholder="you@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') sendOtp()
              }}
              autoFocus
            />
            <Input
              type="text"
              placeholder="Enter OTP code (only if your email includes one)"
              value={otpCode}
              onChange={(e) => setOtpCode(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && otpCode.trim()) verifyOtp()
              }}
            />
            {authInfo ? (
              <div className="rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-sm text-blue-700">
                {authInfo}
              </div>
            ) : null}
            {authError ? (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {authError}
              </div>
            ) : null}
          </CardContent>
          <CardFooter className="justify-between">
            <Button
              type="button"
              variant="outline"
              onClick={verifyOtp}
              disabled={authSubmitting || !email || !otpCode.trim()}
              className="border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
            >
              {authSubmitting ? 'Verifying…' : 'Verify Code'}
            </Button>
            <Button
              onClick={sendOtp}
              disabled={authSubmitting || !email}
              className="bg-blue-600 hover:bg-blue-700"
            >
              {authSubmitting ? 'Sending…' : otpSent ? 'Resend Link/Code' : 'Send Link/Code'}
            </Button>
          </CardFooter>
        </Card>
      </div>
    )
  }

  if (workspaceLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(circle_at_top_right,_rgba(37,99,235,0.08),_transparent_45%),linear-gradient(180deg,_#f7f9fd_0%,_#eef2f8_100%)] px-4">
        <div className="text-sm text-slate-600">Loading workspace…</div>
      </div>
    )
  }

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
                <div className="min-w-[220px]">
                  <select
                    value={selectedWorkspaceId}
                    onChange={(e) => setSelectedWorkspaceId(e.target.value)}
                    className="h-11 w-full rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-700"
                  >
                    {!workspaces.length ? <option value="">No workspace</option> : null}
                    {workspaces.map((workspace) => (
                      <option key={workspace.id} value={workspace.id}>
                        {workspace.name} ({workspace.role || 'member'})
                      </option>
                    ))}
                  </select>
                </div>
                {isMetaView ? (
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
                ) : null}
                <div className="flex gap-2">
                  {isMetaView ? (
                    <Button
                      onClick={fetchReport}
                      disabled={loading || !selectedWorkspaceId || !canRunReports}
                      className="h-11 bg-blue-600 px-5 hover:bg-blue-700"
                    >
                      {loading ? 'Analyzing...' : 'Generate Report'}
                    </Button>
                  ) : null}
                  <Button
                    type="button"
                    variant="outline"
                    onClick={logout}
                    className="h-11 border-slate-300 bg-white px-4 text-slate-700 hover:bg-slate-50"
                  >
                    Logout
                  </Button>
                </div>
              </div>
            </div>
          </header>

          {workspaceError ? (
            <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              {workspaceError}
            </div>
          ) : null}
          {selectedWorkspace && !canRunReports ? (
            <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              Current workspace role is <strong>{selectedWorkspace.role}</strong>. Only owner/admin/analyst can run reports.
            </div>
          ) : null}

          {resolvedView === 'google-planner' ? (
            <GooglePlanner
              apiUrl={API_URL}
              accessToken={session?.access_token || ''}
              workspaceId={selectedWorkspaceId}
              canRunReports={canRunReports}
              onSessionExpired={() => {
                logout()
                setAuthError('Session expired. Please sign in again with email OTP.')
              }}
            />
          ) : resolvedView === 'dashboard' ? (
            <ViolationsDashboard
              apiUrl={API_URL}
              accessToken={session?.access_token || ''}
              workspaceId={selectedWorkspaceId}
              canEdit={canEditRules}
              campaignId={campaignId}
              onSessionExpired={() => {
                logout()
                setAuthError('Session expired. Please sign in again with email OTP.')
              }}
            />
          ) : resolvedView === 'account-management' ? (
            <AccountManagement
              apiUrl={API_URL}
              accessToken={session?.access_token || ''}
              workspaceId={selectedWorkspaceId}
              canEdit={canEditRules}
              onSessionExpired={() => {
                logout()
                setAuthError('Session expired. Please sign in again with email OTP.')
              }}
            />
          ) : resolvedView === 'rules' ? (
            <RulesManager
              apiUrl={API_URL}
              accessToken={session?.access_token || ''}
              workspaceId={selectedWorkspaceId}
              canEdit={canEditRules}
              onSessionExpired={() => {
                logout()
                setAuthError('Session expired. Please sign in again with email OTP.')
              }}
            />
          ) : (
            <>
              {error ? (
                <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                  {error}
                </div>
              ) : null}
              <CampaignReport data={reportData} view={resolvedView} />
            </>
          )}
        </main>
      </div>
    </div>
  )
}

export default App
