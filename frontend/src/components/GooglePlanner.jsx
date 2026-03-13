import { useState } from 'react'

import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'

function parseLines(value) {
  return value
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
}

function linesFromArray(value) {
  if (!Array.isArray(value)) return ''
  return value.filter(Boolean).join('\n')
}

function toKeywordTexts(keywords) {
  if (!Array.isArray(keywords)) return []
  return keywords
    .map((keyword) => {
      if (keyword && typeof keyword === 'object') return keyword.text || ''
      return ''
    })
    .filter(Boolean)
}

function countAdGroups(campaigns) {
  if (!Array.isArray(campaigns)) return 0
  return campaigns.reduce(
    (count, campaign) => count + (Array.isArray(campaign.ad_groups) ? campaign.ad_groups.length : 0),
    0
  )
}

export default function GooglePlanner({
  apiUrl,
  accessToken,
  workspaceId,
  canRunReports,
  onSessionExpired,
}) {
  const [provider, setProvider] = useState('gemini')
  const [model, setModel] = useState('')
  const [useWebSearch, setUseWebSearch] = useState(true)

  const [advertiserName, setAdvertiserName] = useState('')
  const [websiteUrl, setWebsiteUrl] = useState('')
  const [advertiserDescription, setAdvertiserDescription] = useState('')
  const [geo, setGeo] = useState('New Zealand')
  const [language, setLanguage] = useState('English')
  const [currency, setCurrency] = useState('NZD')
  const [conversionGoal, setConversionGoal] = useState('Leads')
  const [budgetRange, setBudgetRange] = useState('')
  const [servicesRaw, setServicesRaw] = useState('')
  const [competitorsRaw, setCompetitorsRaw] = useState('')

  const [autofillLoading, setAutofillLoading] = useState(false)
  const [planLoading, setPlanLoading] = useState(false)
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')
  const [planData, setPlanData] = useState(null)
  const [planWarnings, setPlanWarnings] = useState([])

  const callApi = async (path, body) => {
    const response = await fetch(`${apiUrl}${path}`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${accessToken}`,
        'X-Workspace-Id': workspaceId,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(body),
    })

    const data = await response.json().catch(() => ({}))
    if (!response.ok) {
      if (response.status === 401) {
        onSessionExpired?.()
        throw new Error('Session expired. Please sign in again.')
      }
      throw new Error(data.error || 'Request failed')
    }
    return data
  }

  const handleAutofill = async () => {
    if (!workspaceId) {
      setError('Select a workspace before running autofill.')
      return
    }
    if (!canRunReports) {
      setError('Your role in this workspace cannot run planner workflows.')
      return
    }
    if (!websiteUrl.trim()) {
      setError('Website URL is required for autofill.')
      return
    }

    setAutofillLoading(true)
    setError('')
    setInfo('')
    try {
      const data = await callApi('/api/google/autofill', {
        provider,
        model: model.trim(),
        website_url: websiteUrl.trim(),
        advertiser_description: advertiserDescription.trim(),
        services_or_products: parseLines(servicesRaw),
        competitors: parseLines(competitorsRaw),
      })
      const autofill = data.autofill || {}
      setAdvertiserDescription(autofill.advertiser_description || '')
      setServicesRaw(linesFromArray(autofill.services_or_products))
      setCompetitorsRaw(linesFromArray(autofill.competitors))
      setInfo('Auto-fill complete.')
    } catch (err) {
      setError(err.message || 'Autofill failed.')
    } finally {
      setAutofillLoading(false)
    }
  }

  const handleGeneratePlan = async () => {
    if (!workspaceId) {
      setError('Select a workspace before running planner workflows.')
      return
    }
    if (!canRunReports) {
      setError('Your role in this workspace cannot run planner workflows.')
      return
    }
    if (!advertiserName.trim()) {
      setError('Advertiser name is required.')
      return
    }
    if (!websiteUrl.trim() && !advertiserDescription.trim()) {
      setError('Provide at least website URL or advertiser description.')
      return
    }

    setPlanLoading(true)
    setError('')
    setInfo('')
    setPlanWarnings([])

    try {
      const data = await callApi('/api/google/plan', {
        provider,
        model: model.trim(),
        use_web_search: useWebSearch,
        advertiser_name: advertiserName.trim(),
        website_url: websiteUrl.trim(),
        advertiser_description: advertiserDescription.trim(),
        geo: geo.trim(),
        language: language.trim(),
        currency: currency.trim(),
        conversion_goal: conversionGoal,
        budget_range: budgetRange.trim(),
        services_or_products: parseLines(servicesRaw),
        competitors: parseLines(competitorsRaw),
      })
      setPlanData(data.plan || null)
      setPlanWarnings(data.warnings || [])
      setInfo('Campaign plan generated.')
    } catch (err) {
      setError(err.message || 'Plan generation failed.')
    } finally {
      setPlanLoading(false)
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Google Ads Planner</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 md:grid-cols-2">
            <Input
              value={advertiserName}
              onChange={(event) => setAdvertiserName(event.target.value)}
              placeholder="Advertiser name"
            />
            <Input
              value={websiteUrl}
              onChange={(event) => setWebsiteUrl(event.target.value)}
              placeholder="Website URL"
            />
            <Input value={geo} onChange={(event) => setGeo(event.target.value)} placeholder="Target geo" />
            <Input
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              placeholder="Target language"
            />
            <Input value={currency} onChange={(event) => setCurrency(event.target.value)} placeholder="Currency" />
            <Input
              value={budgetRange}
              onChange={(event) => setBudgetRange(event.target.value)}
              placeholder="Budget range"
            />
            <select
              value={conversionGoal}
              onChange={(event) => setConversionGoal(event.target.value)}
              className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-700"
            >
              <option value="Leads">Leads</option>
              <option value="Purchases">Purchases</option>
              <option value="Calls">Calls</option>
              <option value="Bookings">Bookings</option>
            </select>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={provider}
                onChange={(event) => setProvider(event.target.value)}
                className="h-10 rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-700"
              >
                <option value="gemini">Gemini</option>
                <option value="openai">OpenAI</option>
              </select>
              <Input
                value={model}
                onChange={(event) => setModel(event.target.value)}
                placeholder="Model (optional)"
              />
            </div>
          </div>

          <textarea
            value={advertiserDescription}
            onChange={(event) => setAdvertiserDescription(event.target.value)}
            placeholder="Advertiser description"
            className="min-h-28 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="grid gap-3 md:grid-cols-2">
            <textarea
              value={servicesRaw}
              onChange={(event) => setServicesRaw(event.target.value)}
              placeholder="Services or products (one per line)"
              className="min-h-32 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
            <textarea
              value={competitorsRaw}
              onChange={(event) => setCompetitorsRaw(event.target.value)}
              placeholder="Competitors (one per line)"
              className="min-h-32 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={useWebSearch}
              onChange={(event) => setUseWebSearch(event.target.checked)}
            />
            Use search/url-context augmentation
          </label>

          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={handleAutofill}
              disabled={autofillLoading || planLoading}
            >
              {autofillLoading ? 'Auto-filling...' : 'Auto-fill Fields'}
            </Button>
            <Button
              type="button"
              onClick={handleGeneratePlan}
              disabled={planLoading || autofillLoading}
              className="bg-blue-600 hover:bg-blue-700"
            >
              {planLoading ? 'Generating...' : 'Generate Campaign Plan'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {error ? <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div> : null}
      {info ? <div className="rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-700">{info}</div> : null}
      {planWarnings.map((warning, index) => (
        <div key={`${warning}-${index}`} className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {warning}
        </div>
      ))}

      {planData ? (
        <Card>
          <CardHeader>
            <CardTitle>Generated Plan</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            {planData.strategic_scratchpad ? (
              <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
                <h3 className="text-base font-semibold text-slate-900">Strategic Summary</h3>
                <div>
                  <h4 className="font-medium text-slate-900">Website Audit Summary</h4>
                  <p className="mt-1 whitespace-pre-wrap text-slate-700">
                    {planData.strategic_scratchpad.website_audit_summary || ''}
                  </p>
                </div>
                <div>
                  <h4 className="font-medium text-slate-900">Intent Mapping</h4>
                  <p className="mt-1 whitespace-pre-wrap text-slate-700">
                    {planData.strategic_scratchpad.intent_mapping || ''}
                  </p>
                </div>
                <div>
                  <h4 className="font-medium text-slate-900">Landing Page Synergy Plan</h4>
                  <p className="mt-1 whitespace-pre-wrap text-slate-700">
                    {planData.strategic_scratchpad.landing_page_synergy_plan || ''}
                  </p>
                </div>
              </div>
            ) : null}

            {Array.isArray(planData.assumptions) && planData.assumptions.length > 0 ? (
              <div>
                <h3 className="mb-2 text-base font-semibold text-slate-900">Assumptions</h3>
                <ul className="list-disc space-y-1 pl-5">
                  {planData.assumptions.map((assumption, index) => (
                    <li key={`${assumption}-${index}`}>{assumption}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            {Array.isArray(planData.strategy_notes) && planData.strategy_notes.length > 0 ? (
              <div>
                <h3 className="mb-2 text-base font-semibold text-slate-900">Strategy Notes</h3>
                <ul className="list-disc space-y-1 pl-5">
                  {planData.strategy_notes.map((note, index) => (
                    <li key={`${note}-${index}`}>{note}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div className="space-y-3 rounded-lg border border-slate-200 p-4">
              <h3 className="text-base font-semibold text-slate-900">Plan Summary</h3>
              <div className="grid gap-2 md:grid-cols-2">
                <div>Campaign count: {Array.isArray(planData.campaigns) ? planData.campaigns.length : 0}</div>
                <div>Ad group count: {countAdGroups(planData.campaigns)}</div>
              </div>
              {Array.isArray(planData.campaigns) && planData.campaigns.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-700">
                        <th className="px-2 py-2 font-medium">Campaign</th>
                        <th className="px-2 py-2 font-medium">Type</th>
                        <th className="px-2 py-2 font-medium">Ad Groups</th>
                        <th className="px-2 py-2 font-medium">Rationale</th>
                      </tr>
                    </thead>
                    <tbody>
                      {planData.campaigns.map((campaign, campaignIndex) => (
                        <tr key={`${campaign.campaign_name || 'campaign'}-${campaignIndex}`} className="border-b border-slate-100 align-top">
                          <td className="px-2 py-2">{campaign.campaign_name || ''}</td>
                          <td className="px-2 py-2">{campaign.campaign_type || ''}</td>
                          <td className="px-2 py-2">
                            {Array.isArray(campaign.ad_groups) ? campaign.ad_groups.length : 0}
                          </td>
                          <td className="px-2 py-2">{campaign.rationale || ''}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </div>

            {Array.isArray(planData.campaigns)
              ? planData.campaigns.map((campaign, campaignIndex) => (
                  <Accordion
                    key={`${campaign.campaign_name || 'campaign'}-${campaignIndex}`}
                    type="single"
                    collapsible
                    className="rounded-lg border border-slate-200 px-3"
                  >
                    <AccordionItem value={`campaign-${campaignIndex}`} className="border-b-0">
                      <AccordionTrigger className="py-3 text-left no-underline hover:no-underline">
                        {campaign.campaign_name || 'Campaign'} ({campaign.campaign_type || 'Unknown'})
                      </AccordionTrigger>
                      <AccordionContent className="space-y-3 pb-4">
                        <div>
                          <h4 className="font-medium text-slate-900">Campaign Rationale</h4>
                          <p className="mt-1 text-slate-700">{campaign.rationale || ''}</p>
                        </div>

                        {Array.isArray(campaign.ad_groups) && campaign.ad_groups.length > 0 ? (
                          <Accordion type="multiple" className="rounded-md border border-slate-200 px-3">
                            {campaign.ad_groups.map((adGroup, adGroupIndex) => {
                              const keywordTexts = toKeywordTexts(adGroup.keywords)
                              const rsa = adGroup.rsa && typeof adGroup.rsa === 'object' ? adGroup.rsa : {}
                              const headlines = Array.isArray(rsa.headlines) ? rsa.headlines : []
                              const descriptions = Array.isArray(rsa.descriptions) ? rsa.descriptions : []
                              const negatives = Array.isArray(adGroup.negatives) ? adGroup.negatives : []

                              return (
                                <AccordionItem key={`${adGroup.ad_group_name || 'adgroup'}-${adGroupIndex}`} value={`adgroup-${campaignIndex}-${adGroupIndex}`}>
                                  <AccordionTrigger className="py-3 text-left no-underline hover:no-underline">
                                    Ad group: {adGroup.ad_group_name || 'Ad group'}
                                  </AccordionTrigger>
                                  <AccordionContent className="space-y-3 pb-3">
                                    <div>Theme: {adGroup.theme || ''}</div>
                                    <div>Rationale: {adGroup.rationale || ''}</div>
                                    <div>
                                      Final URL Suggestion:{' '}
                                      {adGroup.final_url_suggestion ? (
                                        <a
                                          href={adGroup.final_url_suggestion}
                                          target="_blank"
                                          rel="noreferrer"
                                          className="text-blue-700 underline"
                                        >
                                          {adGroup.final_url_suggestion}
                                        </a>
                                      ) : (
                                        ''
                                      )}
                                    </div>
                                    <div>Keyword count: {keywordTexts.length}</div>
                                    {keywordTexts.length > 0 ? (
                                      <div>
                                        Keywords: {keywordTexts.join(', ')}
                                      </div>
                                    ) : null}
                                    {negatives.length > 0 ? (
                                      <div>Ad Group Negatives: {negatives.join(', ')}</div>
                                    ) : null}

                                    {(headlines.length > 0 || descriptions.length > 0) ? (
                                      <Accordion type="single" collapsible className="rounded-md border border-slate-200 px-3">
                                        <AccordionItem value={`rsa-${campaignIndex}-${adGroupIndex}`}>
                                          <AccordionTrigger className="py-3 no-underline hover:no-underline">
                                            RSA Ad Copy
                                          </AccordionTrigger>
                                          <AccordionContent className="space-y-3 pb-3">
                                            <div>Path 1: {rsa.path_1 || ''}</div>
                                            <div>Path 2: {rsa.path_2 || ''}</div>
                                            {headlines.length > 0 ? (
                                              <div>
                                                <h5 className="font-medium text-slate-900">Headlines</h5>
                                                <ol className="list-decimal space-y-1 pl-5">
                                                  {headlines.map((headline, headlineIndex) => (
                                                    <li key={`${headline}-${headlineIndex}`}>{headline}</li>
                                                  ))}
                                                </ol>
                                              </div>
                                            ) : null}
                                            {descriptions.length > 0 ? (
                                              <div>
                                                <h5 className="font-medium text-slate-900">Descriptions</h5>
                                                <ol className="list-decimal space-y-1 pl-5">
                                                  {descriptions.map((description, descriptionIndex) => (
                                                    <li key={`${description}-${descriptionIndex}`}>{description}</li>
                                                  ))}
                                                </ol>
                                              </div>
                                            ) : null}
                                          </AccordionContent>
                                        </AccordionItem>
                                      </Accordion>
                                    ) : null}
                                  </AccordionContent>
                                </AccordionItem>
                              )
                            })}
                          </Accordion>
                        ) : null}
                      </AccordionContent>
                    </AccordionItem>
                  </Accordion>
                ))
              : null}

            {Array.isArray(planData.campaign_level_negatives) && planData.campaign_level_negatives.length > 0 ? (
              <div>
                <h3 className="mb-2 text-base font-semibold text-slate-900">Campaign-Level Negatives</h3>
                <p>{planData.campaign_level_negatives.join(', ')}</p>
              </div>
            ) : null}

            {Array.isArray(planData.sources) && planData.sources.length > 0 ? (
              <div>
                <h3 className="mb-2 text-base font-semibold text-slate-900">Sources</h3>
                <ul className="list-disc space-y-1 pl-5">
                  {planData.sources.map((source, sourceIndex) => (
                    <li key={`${source.type || 'source'}-${sourceIndex}`}>
                      {source.type || 'source'}: {source.detail || ''}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}
