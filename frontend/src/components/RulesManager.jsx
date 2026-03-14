import { useCallback, useEffect, useMemo, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'

const LOGICAL_OPTIONS = ['AND', 'OR']
const RULE_OPERATORS = [
  'contains',
  'equals',
  'in',
  'not_contains',
  'not_equals',
  'not_in',
  'is_empty',
  'is_not_empty',
]

const normalizeAccountId = (value) => {
  const text = String(value || '').trim()
  return text.toLowerCase().startsWith('act_') ? text.slice(4) : text
}

const newCondition = () => ({
  field: 'country',
  operator: 'contains',
  value: '',
  second_value: '',
})

const newGroup = () => ({
  match: 'AND',
  conditions: [newCondition()],
})

const emptyBuilder = () => ({
  name: '',
  description: '',
  scope_level: 'platform',
  account_id: '',
  target_level: 'campaign',
  severity: 'warning',
  groups: [newGroup()],
  between_groups: [],
})

const logicForGroup = (group) => ({
  op: group.match || 'AND',
  conditions: (group.conditions || [])
    .filter((condition) => condition.field && condition.operator)
    .map((condition) => ({
      field: condition.field,
      operator: condition.operator,
      value: condition.value,
      second_value: condition.second_value || undefined,
    })),
})

const composeLogic = (groups, betweenGroups) => {
  if (!groups.length) {
    return { op: 'AND', conditions: [] }
  }
  let expression = logicForGroup(groups[0])
  for (let index = 1; index < groups.length; index += 1) {
    expression = {
      op: betweenGroups[index - 1] || 'AND',
      groups: [expression, logicForGroup(groups[index])],
      conditions: [],
    }
  }
  return expression
}

const canRepresentWithBuilder = (logic) => {
  if (!logic || typeof logic !== 'object') return false
  const groups = Array.isArray(logic.groups) ? logic.groups : []
  if (!groups.length) return true
  if (groups.length !== 2) return false
  return groups.every((group) => canRepresentWithBuilder(group))
}

const flattenLogicToBuilder = (logic) => {
  if (!logic || typeof logic !== 'object') return { groups: [newGroup()], between_groups: [] }
  const groups = []
  const betweenGroups = []

  const walk = (node) => {
    const nestedGroups = Array.isArray(node.groups) ? node.groups : []
    if (nestedGroups.length === 2) {
      walk(nestedGroups[0])
      betweenGroups.push((node.op || 'AND').toUpperCase())
      walk(nestedGroups[1])
      return
    }
    const conditions = Array.isArray(node.conditions) ? node.conditions : []
    groups.push({
      match: (node.op || 'AND').toUpperCase(),
      conditions:
        conditions.length > 0
          ? conditions.map((condition) => {
              const op = condition.operator || 'contains'
              return {
                field: condition.field || 'country',
                operator: op,
                value: condition.value ?? '',
                second_value: condition.second_value ?? '',
              }
            })
          : [newCondition()],
    })
  }

  walk(logic)
  return { groups: groups.length ? groups : [newGroup()], between_groups: betweenGroups }
}

function RulesManager({ apiUrl, accessToken, workspaceId, canEdit, onSessionExpired }) {
  const [rules, setRules] = useState([])
  const [fields, setFields] = useState([])
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [selectedRuleId, setSelectedRuleId] = useState('')
  const [editing, setEditing] = useState(false)
  const [builder, setBuilder] = useState(emptyBuilder())

  const headers = useMemo(
    () => ({
      Authorization: `Bearer ${accessToken}`,
      'X-Workspace-Id': workspaceId,
      'Content-Type': 'application/json',
    }),
    [accessToken, workspaceId]
  )

  const selectedRule = useMemo(
    () => rules.find((rule) => rule.id === selectedRuleId) || null,
    [rules, selectedRuleId]
  )

  const visibleFields = useMemo(
    () => fields.filter((field) => (field.levels || []).includes(builder.target_level)),
    [fields, builder.target_level]
  )

  const load = useCallback(async () => {
    if (!workspaceId || !accessToken) return
    setLoading(true)
    setError('')
    try {
      const [fieldsResp, rulesResp] = await Promise.all([
        fetch(`${apiUrl}/api/meta/rules/fields`, { headers }),
        fetch(`${apiUrl}/api/meta/rules`, { headers }),
      ])
      if (fieldsResp.status === 401 || rulesResp.status === 401) {
        onSessionExpired?.()
        return
      }
      const fieldsData = await fieldsResp.json().catch(() => ({}))
      const rulesData = await rulesResp.json().catch(() => ({}))
      if (!fieldsResp.ok) throw new Error(fieldsData.error || 'Failed to load rule fields')
      if (!rulesResp.ok) throw new Error(rulesData.error || 'Failed to load rules')
      setFields(fieldsData.fields || [])
      setRules(rulesData.rules || [])
    } catch (loadError) {
      setError(loadError.message || 'Failed to load rules')
    } finally {
      setLoading(false)
    }
  }, [workspaceId, accessToken, apiUrl, headers, onSessionExpired])

  useEffect(() => {
    load()
  }, [load])

  const resetBuilder = () => {
    setBuilder(emptyBuilder())
    setSelectedRuleId('')
    setEditing(false)
  }

  const openRuleDetails = (rule) => {
    setSelectedRuleId(rule.id)
    setEditing(false)
    const logic = rule.logic || { op: 'AND', conditions: [] }
    const builderLogic = canRepresentWithBuilder(logic)
      ? flattenLogicToBuilder(logic)
      : { groups: [newGroup()], between_groups: [] }
    setBuilder({
      name: rule.name || '',
      description: rule.description || '',
      scope_level: rule.scope?.level || 'platform',
      account_id: normalizeAccountId(rule.scope?.account_id || ''),
      target_level: rule.target_level || 'campaign',
      severity: rule.severity || 'warning',
      groups: builderLogic.groups,
      between_groups: builderLogic.between_groups,
    })
    if (!canRepresentWithBuilder(logic)) {
      setInfo('This rule uses advanced nested logic. Builder shows a simplified representation.')
    }
  }

  const updateGroup = (groupIndex, patch) => {
    setBuilder((current) => {
      const groups = [...current.groups]
      groups[groupIndex] = { ...groups[groupIndex], ...patch }
      return { ...current, groups }
    })
  }

  const updateCondition = (groupIndex, conditionIndex, patch) => {
    setBuilder((current) => {
      const groups = [...current.groups]
      const conditions = [...groups[groupIndex].conditions]
      conditions[conditionIndex] = { ...conditions[conditionIndex], ...patch }
      groups[groupIndex] = { ...groups[groupIndex], conditions }
      return { ...current, groups }
    })
  }

  const addCondition = (groupIndex) => {
    setBuilder((current) => {
      const groups = [...current.groups]
      groups[groupIndex] = {
        ...groups[groupIndex],
        conditions: [...groups[groupIndex].conditions, newCondition()],
      }
      return { ...current, groups }
    })
  }

  const removeCondition = (groupIndex, conditionIndex) => {
    setBuilder((current) => {
      const groups = [...current.groups]
      if (groups[groupIndex].conditions.length <= 1) return current
      groups[groupIndex] = {
        ...groups[groupIndex],
        conditions: groups[groupIndex].conditions.filter((_, idx) => idx !== conditionIndex),
      }
      return { ...current, groups }
    })
  }

  const addGroup = () => {
    setBuilder((current) => ({
      ...current,
      groups: [...current.groups, newGroup()],
      between_groups: [...current.between_groups, 'AND'],
    }))
  }

  const removeGroup = (groupIndex) => {
    setBuilder((current) => {
      if (current.groups.length <= 1) return current
      const groups = current.groups.filter((_, idx) => idx !== groupIndex)
      const between = [...current.between_groups]
      if (groupIndex === 0) {
        between.splice(0, 1)
      } else {
        between.splice(groupIndex - 1, 1)
      }
      return { ...current, groups, between_groups: between }
    })
  }

  const updateBetweenGroup = (index, value) => {
    setBuilder((current) => {
      const next = [...current.between_groups]
      next[index] = value
      return { ...current, between_groups: next }
    })
  }

  const submitRule = async (mode) => {
    if (!canEdit) return
    setSaving(true)
    setError('')
    setInfo('')
    try {
      const payload = {
        name: builder.name || 'Untitled Rule',
        description: builder.description || '',
        severity: builder.severity,
        target_level: builder.target_level,
        scope: {
          level: builder.scope_level,
          platform: 'meta',
          account_id: builder.scope_level === 'account' ? normalizeAccountId(builder.account_id) : '',
        },
        logic: composeLogic(builder.groups, builder.between_groups),
      }
      const url = mode === 'create' ? `${apiUrl}/api/meta/rules` : `${apiUrl}/api/meta/rules/${selectedRuleId}`
      const method = 'POST'
      const response = await fetch(url, { method, headers, body: JSON.stringify(payload) })
      if (response.status === 401) {
        onSessionExpired?.()
        return
      }
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(data.error || `Failed to ${mode} rule`)
      setInfo(mode === 'create' ? 'Rule created.' : 'Rule updated.')
      await load()
      if (mode === 'create' && data.rule?.id) {
        setSelectedRuleId(data.rule.id)
      }
      setEditing(false)
    } catch (submitError) {
      setError(submitError.message || 'Failed to save rule')
    } finally {
      setSaving(false)
    }
  }

  const deleteRule = async (rule) => {
    if (!canEdit) return
    if (!window.confirm(`Hard-delete rule "${rule.name}"? This cannot be undone.`)) return
    setSaving(true)
    setError('')
    setInfo('')
    try {
      const response = await fetch(`${apiUrl}/api/meta/rules/${rule.id}`, { method: 'DELETE', headers })
      if (response.status === 401) {
        onSessionExpired?.()
        return
      }
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(data.error || 'Failed to delete rule')
      setInfo('Rule deleted.')
      resetBuilder()
      await load()
    } catch (deleteError) {
      setError(deleteError.message || 'Failed to delete rule')
    } finally {
      setSaving(false)
    }
  }

  const toggleRule = async (ruleId, enabled) => {
    if (!canEdit) return
    setError('')
    setInfo('')
    try {
      const response = await fetch(`${apiUrl}/api/meta/rules/${ruleId}/toggle`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ enabled }),
      })
      if (response.status === 401) {
        onSessionExpired?.()
        return
      }
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(data.error || 'Failed to toggle rule')
      setRules((current) =>
        current.map((rule) => (rule.id === ruleId ? { ...rule, enabled: Boolean(enabled) } : rule))
      )
    } catch (toggleError) {
      setError(toggleError.message || 'Failed to toggle rule')
    }
  }

  const showBuilder = !selectedRule || editing

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>{showBuilder ? (selectedRule ? 'Edit Rule' : 'Create Rule') : 'Rule Details'}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {error ? <div className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div> : null}
          {info ? <div className="rounded border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{info}</div> : null}

          {!showBuilder && selectedRule ? (
            <div className="space-y-3">
              <div className="rounded border border-slate-200 bg-slate-50 p-3 text-sm">
                <div><strong>Name:</strong> {selectedRule.name}</div>
                <div><strong>Description:</strong> {selectedRule.description || 'N/A'}</div>
                <div><strong>Scope:</strong> {selectedRule.scope?.level || 'platform'}</div>
                <div><strong>Level:</strong> {selectedRule.target_level}</div>
                <div><strong>Type:</strong> {selectedRule.severity}</div>
              </div>
              <pre className="max-h-64 overflow-auto rounded border border-slate-200 bg-white p-3 text-xs text-slate-700">
                {JSON.stringify(selectedRule.logic || {}, null, 2)}
              </pre>
              <div className="flex gap-2">
                <Button type="button" className="bg-blue-600 hover:bg-blue-700" disabled={!canEdit} onClick={() => setEditing(true)}>
                  Edit Rule
                </Button>
                <Button type="button" variant="outline" className="border-red-300 text-red-700" disabled={!canEdit} onClick={() => deleteRule(selectedRule)}>
                  Hard Delete
                </Button>
                <Button type="button" variant="outline" className="border-slate-300" onClick={resetBuilder}>
                  Create New Rule
                </Button>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="space-y-1">
                <div className="text-sm font-medium text-slate-700">Rule Name</div>
                <Input value={builder.name} onChange={(e) => setBuilder((c) => ({ ...c, name: e.target.value }))} placeholder="Rule name" />
              </div>
              <div className="space-y-1">
                <div className="text-sm font-medium text-slate-700">Rule Description (optional)</div>
                <textarea
                  className="h-20 w-full rounded-md border border-slate-300 bg-white p-3 text-sm"
                  value={builder.description}
                  onChange={(e) => setBuilder((c) => ({ ...c, description: e.target.value }))}
                  placeholder="Describe what this rule is checking."
                />
              </div>
              <div className="space-y-1">
                <div className="text-sm font-medium text-slate-700">Scope</div>
                <select className="h-10 w-full rounded-md border border-slate-300 bg-white px-3 text-sm" value={builder.scope_level} onChange={(e) => setBuilder((c) => ({ ...c, scope_level: e.target.value }))}>
                  <option value="global">Global</option>
                  <option value="platform">Platform</option>
                  <option value="account">Account</option>
                </select>
              </div>
              {builder.scope_level === 'account' ? (
                <div className="space-y-1">
                  <div className="text-sm font-medium text-slate-700">Account ID</div>
                  <Input value={builder.account_id} onChange={(e) => setBuilder((c) => ({ ...c, account_id: e.target.value }))} placeholder="Meta account id" />
                </div>
              ) : null}
              <div className="space-y-1">
                <div className="text-sm font-medium text-slate-700">Level</div>
                <select className="h-10 w-full rounded-md border border-slate-300 bg-white px-3 text-sm" value={builder.target_level} onChange={(e) => setBuilder((c) => ({ ...c, target_level: e.target.value }))}>
                  <option value="campaign">Campaign</option>
                  <option value="ad_set">Ad Set</option>
                  <option value="ad">Ad</option>
                </select>
              </div>
              <div className="space-y-1">
                <div className="text-sm font-medium text-slate-700">Type</div>
                <select className="h-10 w-full rounded-md border border-slate-300 bg-white px-3 text-sm" value={builder.severity} onChange={(e) => setBuilder((c) => ({ ...c, severity: e.target.value }))}>
                  <option value="warning">Warning</option>
                  <option value="threat">Threat</option>
                </select>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="mb-4 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="inline-flex h-6 items-center rounded-full bg-slate-900 px-2 text-[11px] font-semibold uppercase tracking-wide text-white">
                      Logic
                    </span>
                    <div className="text-sm font-semibold text-slate-900">Conditions</div>
                  </div>
                  <Button type="button" variant="outline" className="border-slate-300" onClick={addGroup}>
                    + Add Group
                  </Button>
                </div>
                <div className="space-y-4">
                  {builder.groups.map((group, groupIndex) => (
                    <div key={`group-${groupIndex}`} className="space-y-3">
                      <div className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
                        <div className="mb-3 flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="inline-flex h-6 items-center rounded-full border border-slate-300 bg-slate-100 px-2 text-[11px] font-semibold uppercase text-slate-700">
                              Group {groupIndex + 1}
                            </span>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className="rounded border border-blue-200 bg-blue-50 px-2 py-1 text-[11px] font-medium text-blue-800">
                              Inside Group
                            </span>
                            <select
                              className="h-8 rounded-md border border-slate-300 bg-white px-2 text-xs font-semibold"
                              value={group.match}
                              onChange={(e) => updateGroup(groupIndex, { match: e.target.value })}
                            >
                              {LOGICAL_OPTIONS.map((option) => (
                                <option key={option} value={option}>
                                  {option}
                                </option>
                              ))}
                            </select>
                            <Button type="button" variant="outline" className="h-8 border-slate-300 px-2 text-xs" onClick={() => removeGroup(groupIndex)}>
                              Remove Group
                            </Button>
                          </div>
                        </div>

                        <div className="space-y-2">
                          {group.conditions.map((condition, conditionIndex) => (
                            <div key={`group-${groupIndex}-cond-${conditionIndex}`} className="rounded-lg border border-slate-100 bg-slate-50 p-2">
                              <div className="grid gap-2 md:grid-cols-4">
                                <select
                                  className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm"
                                  value={condition.field}
                                  onChange={(e) => updateCondition(groupIndex, conditionIndex, { field: e.target.value })}
                                >
                                  {visibleFields.map((field) => (
                                    <option key={field.key} value={field.key}>
                                      {field.label}
                                    </option>
                                  ))}
                                </select>
                                <select
                                  className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm"
                                  value={condition.operator}
                                  onChange={(e) => updateCondition(groupIndex, conditionIndex, { operator: e.target.value })}
                                >
                                  {RULE_OPERATORS.map((operator) => (
                                    <option key={operator} value={operator}>
                                      {operator}
                                    </option>
                                  ))}
                                </select>
                                {['is_empty', 'is_not_empty'].includes(condition.operator) ? (
                                  <div className="flex h-10 items-center rounded-md border border-slate-200 bg-slate-100 px-3 text-sm text-slate-500">
                                    No value needed
                                  </div>
                                ) : (
                                  <Input
                                    value={condition.value}
                                    onChange={(e) => updateCondition(groupIndex, conditionIndex, { value: e.target.value })}
                                    placeholder="Value"
                                  />
                                )}
                              </div>
                              <div className="mt-2">
                                <Button type="button" variant="outline" className="border-slate-300" onClick={() => removeCondition(groupIndex, conditionIndex)}>
                                  Remove Condition
                                </Button>
                              </div>
                            </div>
                          ))}
                        </div>

                        <div className="mt-3">
                          <Button type="button" variant="outline" className="border-slate-300" onClick={() => addCondition(groupIndex)}>
                            + Add Condition
                          </Button>
                        </div>
                      </div>

                      {groupIndex < builder.groups.length - 1 ? (
                        <div className="flex items-center justify-center gap-2">
                          <div className="h-6 w-px bg-slate-300" />
                          <span className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700">
                            Between Groups
                          </span>
                          <select
                            className="h-8 rounded-full border border-slate-300 bg-white px-3 text-xs font-semibold"
                            value={builder.between_groups[groupIndex] || 'AND'}
                            onChange={(e) => updateBetweenGroup(groupIndex, e.target.value)}
                          >
                            {LOGICAL_OPTIONS.map((option) => (
                              <option key={option} value={option}>
                                {option}
                              </option>
                            ))}
                          </select>
                          <div className="h-6 w-px bg-slate-300" />
                        </div>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex gap-2">
                <Button type="button" className="bg-blue-600 hover:bg-blue-700" disabled={!canEdit || saving} onClick={() => submitRule(selectedRule ? 'update' : 'create')}>
                  {saving ? 'Saving...' : selectedRule ? 'Save Rule' : 'Create Rule'}
                </Button>
                {selectedRule ? (
                  <Button type="button" variant="outline" className="border-slate-300" onClick={() => setEditing(false)}>
                    Cancel
                  </Button>
                ) : null}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Existing Rules</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? <div className="text-sm text-slate-600">Loading rules...</div> : null}
          {!loading && !rules.length ? <div className="text-sm text-slate-600">No rules yet.</div> : null}
          <div className="space-y-2">
            {rules.map((rule) => (
              <button
                key={rule.id}
                type="button"
                onClick={() => openRuleDetails(rule)}
                className={[
                  'w-full rounded border p-3 text-left transition',
                  selectedRuleId === rule.id ? 'border-blue-300 bg-blue-50' : 'border-slate-200 bg-white hover:bg-slate-50',
                ].join(' ')}
              >
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <div className="text-sm font-semibold text-slate-900">{rule.name}</div>
                    <div className="text-xs text-slate-500">
                      {rule.target_level} • {rule.scope?.level || 'platform'} • {rule.severity || 'warning'}
                    </div>
                  </div>
                  <label className="flex items-center gap-2 text-xs text-slate-600">
                    <input
                      type="checkbox"
                      checked={Boolean(rule.enabled)}
                      disabled={!canEdit}
                      onChange={(e) => {
                        e.stopPropagation()
                        toggleRule(rule.id, e.target.checked)
                      }}
                      onClick={(e) => e.stopPropagation()}
                    />
                    Enabled
                  </label>
                </div>
              </button>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export default RulesManager
