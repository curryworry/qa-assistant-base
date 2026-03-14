import { useCallback, useEffect, useMemo, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'

function ViolationsDashboard({
  apiUrl,
  accessToken,
  workspaceId,
  canEdit,
  campaignId,
  onSessionExpired,
}) {
  const [snapshot, setSnapshot] = useState({ campaigns: [], meta: {} })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')
  const [runCampaignId, setRunCampaignId] = useState('')
  const [running, setRunning] = useState(false)
  const [actingKey, setActingKey] = useState('')

  const headers = useMemo(
    () => ({
      Authorization: `Bearer ${accessToken}`,
      'X-Workspace-Id': workspaceId,
      'Content-Type': 'application/json',
    }),
    [accessToken, workspaceId]
  )

  const load = useCallback(async () => {
    if (!workspaceId || !accessToken) return
    setLoading(true)
    setError('')
    try {
      const response = await fetch(`${apiUrl}/api/meta/violations`, { headers })
      if (response.status === 401) {
        onSessionExpired?.()
        return
      }
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(data.error || 'Failed to load violations')
      setSnapshot({
        campaigns: data.campaigns || [],
        meta: data.meta || {},
      })
    } catch (loadError) {
      setError(loadError.message || 'Failed to load violations')
    } finally {
      setLoading(false)
    }
  }, [workspaceId, accessToken, apiUrl, headers, onSessionExpired])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    if (campaignId?.trim()) {
      setRunCampaignId(campaignId.trim())
    }
  }, [campaignId])

  const forceEvaluate = async () => {
    if (!canEdit || !runCampaignId.trim()) return
    setRunning(true)
    setError('')
    setInfo('')
    try {
      const response = await fetch(`${apiUrl}/api/meta/rules/evaluate`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ campaign_id: runCampaignId.trim() }),
      })
      if (response.status === 401) {
        onSessionExpired?.()
        return
      }
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(data.error || 'Forced evaluation failed')
      setInfo('Forced evaluation completed.')
      await load()
    } catch (runError) {
      setError(runError.message || 'Forced evaluation failed')
    } finally {
      setRunning(false)
    }
  }

  const violationAction = async (payload, successMessage) => {
    if (!canEdit) return
    const key = `${payload.rule_id}-${payload.entity_level}-${payload.entity_id}-${payload.action}`
    setActingKey(key)
    setError('')
    setInfo('')
    try {
      const response = await fetch(`${apiUrl}/api/meta/violations/action`, {
        method: 'POST',
        headers,
        body: JSON.stringify(payload),
      })
      if (response.status === 401) {
        onSessionExpired?.()
        return
      }
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(data.error || 'Action failed')
      setInfo(successMessage)
      await load()
    } catch (actionError) {
      setError(actionError.message || 'Action failed')
    } finally {
      setActingKey('')
    }
  }

  const createOverride = async (violation) => {
    const mode = window.prompt('Override mode: replace or append', 'replace')
    if (!mode) return
    const field = window.prompt('Field key for override condition', 'country')
    if (!field) return
    const operator = window.prompt('Operator for override condition', 'contains')
    if (!operator) return
    const value = window.prompt('Value for override condition', '')
    if (value === null) return

    await violationAction(
      {
        action: 'override',
        rule_id: violation.rule_id,
        entity_level: violation.entity_level,
        entity_id: violation.entity_id,
        mode: mode.trim().toLowerCase(),
        append_operator: 'AND',
        logic: {
          op: 'AND',
          conditions: [{ field, operator, value }],
        },
      },
      'Override saved.'
    )
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Rule Violations Dashboard</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="rounded border border-blue-200 bg-blue-50 px-3 py-2 text-sm text-blue-800">
            Evaluations are run daily at 1:00 AM America/New_York and on report ingest/sync. Forced run is available for testing.
          </div>
          <div className="rounded border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
            Current focus: active campaigns with spend in the last 7 days.
          </div>
          {error ? <div className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div> : null}
          {info ? <div className="rounded border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{info}</div> : null}
          {!canEdit ? (
            <div className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-700">
              Your current role can view violations but cannot run forced evaluation or actions.
            </div>
          ) : null}
          <div className="grid gap-2 sm:grid-cols-[1fr_auto_auto]">
            <Input
              placeholder="Campaign ID for forced evaluation"
              value={runCampaignId}
              onChange={(e) => setRunCampaignId(e.target.value)}
            />
            <Button
              variant="outline"
              className="border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              onClick={load}
              disabled={loading}
            >
              Refresh
            </Button>
            <Button
              className="bg-blue-600 hover:bg-blue-700"
              onClick={forceEvaluate}
              disabled={running || !canEdit || !runCampaignId.trim()}
            >
              {running ? 'Evaluating...' : 'Evaluate Now'}
            </Button>
          </div>
          <div className="text-xs text-slate-500">
            Last run: {snapshot.meta?.last_run_at || 'never'} | Next run: {snapshot.meta?.next_run_at || 'scheduled'}
          </div>
          {snapshot.meta?.requires_account_selection ? (
            <div className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
              Select at least one account in Account Management to enable rule evaluation.
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Campaign Alerts</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? <div className="text-sm text-slate-600">Loading violations...</div> : null}
          {!loading && !(snapshot.campaigns || []).length ? (
            <div className="text-sm text-slate-600">No current rule violations.</div>
          ) : null}
          <div className="space-y-3">
            {(snapshot.campaigns || []).map((campaign) => (
              <div key={campaign.campaign_id} className="rounded border border-slate-200 bg-white p-3">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="text-sm font-semibold text-slate-900">{campaign.campaign_name}</div>
                  <div className="flex gap-2">
                    <span className="rounded-full border border-amber-300 bg-amber-50 px-2 py-1 text-xs text-amber-800">
                      {campaign.warning_count} warnings
                    </span>
                    <span className="rounded-full border border-red-300 bg-red-50 px-2 py-1 text-xs text-red-800">
                      {campaign.threat_count} threats
                    </span>
                  </div>
                </div>
                <div className="space-y-2">
                  {(campaign.violations || []).map((violation) => (
                    <div
                      key={violation.id}
                      className="rounded border border-slate-100 bg-slate-50 px-3 py-2 text-xs text-slate-700"
                    >
                      <div className="mb-2">
                        <strong>{violation.rule_name}</strong> on {violation.entity_level}:{' '}
                        {violation.entity_name}
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          className="h-8 border-slate-300 bg-white px-2 text-xs"
                          disabled={!canEdit || Boolean(actingKey)}
                          onClick={() =>
                            violationAction(
                              {
                                action: 'dismiss',
                                rule_id: violation.rule_id,
                                entity_level: violation.entity_level,
                                entity_id: violation.entity_id,
                              },
                              'Violation dismissed.'
                            )
                          }
                        >
                          Dismiss
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          className="h-8 border-slate-300 bg-white px-2 text-xs"
                          disabled={!canEdit || Boolean(actingKey)}
                          onClick={() =>
                            violationAction(
                              {
                                action: 'snooze',
                                rule_id: violation.rule_id,
                                entity_level: violation.entity_level,
                                entity_id: violation.entity_id,
                                snooze_days: 7,
                              },
                              'Violation snoozed for 7 days.'
                            )
                          }
                        >
                          Snooze 7d
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          className="h-8 border-slate-300 bg-white px-2 text-xs"
                          disabled={!canEdit || Boolean(actingKey)}
                          onClick={() => createOverride(violation)}
                        >
                          Override
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          className="h-8 border-slate-300 bg-white px-2 text-xs"
                          disabled={!canEdit || Boolean(actingKey)}
                          onClick={() =>
                            violationAction(
                              {
                                action: 'reset',
                                rule_id: violation.rule_id,
                                entity_level: violation.entity_level,
                                entity_id: violation.entity_id,
                              },
                              'Suppression reset.'
                            )
                          }
                        >
                          Reset
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export default ViolationsDashboard
