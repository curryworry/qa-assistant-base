import { useCallback, useEffect, useMemo, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const normalizeAccountId = (value) => {
  const text = String(value || '').trim()
  return text.toLowerCase().startsWith('act_') ? text.slice(4) : text
}

function AccountManagement({
  apiUrl,
  accessToken,
  workspaceId,
  canEdit,
  onSessionExpired,
}) {
  const [accounts, setAccounts] = useState([])
  const [selectedIds, setSelectedIds] = useState(new Set())
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')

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
      const response = await fetch(`${apiUrl}/api/meta/accounts`, { headers })
      if (response.status === 401) {
        onSessionExpired?.()
        return
      }
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(data.error || 'Failed to load accounts')
      setAccounts(data.accounts || [])
      setSelectedIds(new Set((data.selected_account_ids || []).map((id) => normalizeAccountId(id))))
    } catch (loadError) {
      setError(loadError.message || 'Failed to load accounts')
    } finally {
      setLoading(false)
    }
  }, [workspaceId, accessToken, apiUrl, headers, onSessionExpired])

  useEffect(() => {
    load()
  }, [load])

  const toggle = (accountIdRaw) => {
    const accountId = normalizeAccountId(accountIdRaw)
    setInfo('')
    setError('')
    setSelectedIds((current) => {
      const next = new Set(current)
      if (next.has(accountId)) {
        if (next.size === 1) {
          setInfo('At least one account must remain selected.')
          return current
        }
        next.delete(accountId)
      } else {
        next.add(accountId)
      }
      return next
    })
  }

  const save = async () => {
    if (!canEdit) return
    if (!selectedIds.size) {
      setError('Select at least one account.')
      return
    }
    setSaving(true)
    setError('')
    setInfo('')
    try {
      const response = await fetch(`${apiUrl}/api/meta/accounts/selection`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ account_ids: [...selectedIds] }),
      })
      if (response.status === 401) {
        onSessionExpired?.()
        return
      }
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(data.error || 'Failed to save account selection')
      setSelectedIds(new Set((data.selected_account_ids || []).map((id) => normalizeAccountId(id))))
      setInfo('Account selection saved.')
    } catch (saveError) {
      setError(saveError.message || 'Failed to save account selection')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Account Management</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="rounded border border-blue-200 bg-blue-50 px-3 py-2 text-sm text-blue-800">
            Select the Meta ad accounts to include for rule evaluation and dashboard results.
          </div>
          {error ? <div className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div> : null}
          {info ? <div className="rounded border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{info}</div> : null}
          {!canEdit ? (
            <div className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-700">
              Your current role can view accounts but cannot change selection.
            </div>
          ) : null}
          <div className="flex gap-2">
            <Button
              type="button"
              variant="outline"
              className="border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              onClick={load}
              disabled={loading}
            >
              {loading ? 'Refreshing...' : 'Refresh Accounts'}
            </Button>
            <Button
              type="button"
              className="bg-blue-600 hover:bg-blue-700"
              disabled={!canEdit || saving}
              onClick={save}
            >
              {saving ? 'Saving...' : 'Save Selection'}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Accessible Ad Accounts</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? <div className="text-sm text-slate-600">Loading accounts...</div> : null}
          {!loading && !accounts.length ? (
            <div className="text-sm text-slate-600">No ad accounts found for this access token.</div>
          ) : null}
          <div className="space-y-2">
            {accounts.map((account) => {
              const accountId = normalizeAccountId(account.id)
              const checked = selectedIds.has(accountId)
              return (
                <label
                  key={accountId}
                  className="flex cursor-pointer items-start justify-between gap-3 rounded border border-slate-200 bg-white px-3 py-2 text-sm"
                >
                  <div>
                    <div className="font-medium text-slate-900">{account.name || accountId}</div>
                    <div className="text-xs text-slate-500">
                      {accountId} • {account.currency || 'N/A'} • {account.timezone_name || 'N/A'}
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={!canEdit}
                    onChange={() => toggle(accountId)}
                  />
                </label>
              )
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export default AccountManagement
