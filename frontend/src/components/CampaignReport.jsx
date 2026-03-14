import { useMemo } from 'react'

import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from '@/components/ui/accordion'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Separator } from '@/components/ui/separator'
import {
  formatAgeTargeting,
  formatBidStrategy,
  formatBuyingType,
  formatCallToAction,
  formatDestinationType,
  formatGenderTargeting,
  formatInterests,
  formatObjective,
  formatOptimizationGoal,
  formatStatusLabel,
} from '@/lib/metaDisplay'

const RENDER_REFERENCE_MS = Date.now()

const formatText = (value, fallback = 'N/A') => {
  if (value === null || value === undefined || value === '') return fallback
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  return JSON.stringify(value, null, 2)
}

const formatAddons = (ad) => {
  if (!ad.browser_addons_enabled) return 'None'
  if (Array.isArray(ad.browser_addons) && ad.browser_addons.length) {
    return ad.browser_addons.join(', ')
  }
  return 'Enabled'
}

const normalizeStatus = (status) => {
  if (!status) return null
  const value = status.toString().toUpperCase()
  const label = formatStatusLabel(value)

  if (['ACTIVE', 'IN_PROCESS', 'PENDING_REVIEW'].includes(value)) {
    return { label, tone: 'active' }
  }

  if (['PAUSED', 'CAMPAIGN_PAUSED', 'ADSET_PAUSED'].includes(value)) {
    return { label, tone: 'paused' }
  }

  if (['DELETED', 'ARCHIVED'].includes(value)) {
    return { label, tone: 'inactive' }
  }

  return { label, tone: 'neutral' }
}

const isFutureDate = (dateValue, referenceMs = RENDER_REFERENCE_MS) => {
  if (!dateValue) return false
  const parsed = Date.parse(dateValue)
  if (Number.isNaN(parsed)) return false
  return parsed > referenceMs
}

const badgeVariant = (tone) => {
  if (tone === 'active') return 'success'
  if (tone === 'paused') return 'warning'
  if (tone === 'inactive') return 'destructive'
  return 'secondary'
}

const adSetRows = [
  { label: 'ID', key: 'id' },
  { label: 'Conversion', key: 'conversion_location', formatter: formatDestinationType },
  { label: 'Goal', key: 'performance_goal', formatter: formatOptimizationGoal },
  { label: 'Start Date', key: 'start_date' },
  { label: 'End Date', key: 'end_date', fallback: 'Ongoing' },
  { label: 'Ad Schedule', key: 'ad_schedule' },
  { label: 'Age', key: 'age_targeting', formatter: formatAgeTargeting },
  { label: 'Gender', key: 'gender_targeting', formatter: formatGenderTargeting },
  { label: 'Locations', key: 'geo_targeting', fallback: 'Default' },
  { label: 'Interests', key: 'interest_targeting', fallback: 'None / Broad', formatter: formatInterests },
  { label: 'Placements', key: 'targeted_placements' },
]

const SummaryCell = ({ label, value }) => (
  <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
    <p className="mt-1 text-base font-semibold text-slate-900">{formatText(value)}</p>
  </div>
)

const AdCard = ({ ad }) => {
  return (
    <Card className="border-slate-200 bg-white">
      <CardHeader className="pb-4">
        <CardTitle className="text-2xl">{formatText(ad.name, 'Untitled ad')}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
          {ad.video_url ? (
            <video
              className="max-h-[420px] w-full rounded-lg border border-slate-200 bg-black object-cover"
              controls
              preload="metadata"
              src={ad.video_url}
              poster={ad.video_thumbnail_url || ad.image_url || undefined}
            />
          ) : ad.image_url ? (
            <img src={ad.image_url} alt="Ad creative" className="max-h-[420px] w-full rounded-lg border border-slate-200 object-cover" />
          ) : (
            <div className="grid min-h-[240px] place-items-center rounded-lg border border-dashed border-slate-300 bg-slate-50 text-sm font-medium text-slate-500">
              Preview unavailable
            </div>
          )}

          <div className="space-y-2 text-sm leading-6 text-slate-700">
            <p><span className="font-semibold text-slate-900">ID:</span> {formatText(ad.id)}</p>
            <p><span className="font-semibold text-slate-900">Ad Set ID:</span> {formatText(ad.ad_set_id)}</p>
            <p><span className="font-semibold text-slate-900">Identity:</span> Page {formatText(ad.page_name)}, IG {formatText(ad.instagram_handle)}</p>
            <p><span className="font-semibold text-slate-900">Pixel ID:</span> {formatText(ad.pixel_id)}</p>
            <p><span className="font-semibold text-slate-900">Enhancements:</span> {formatText(ad.enhancements)}</p>
            <p><span className="font-semibold text-slate-900">Browser Add-ons:</span> {formatAddons(ad)}</p>
            {ad.browser_addons_details?.call ? (
              <p>
                <span className="font-semibold text-slate-900">Call Add-on:</span>{' '}
                {formatText(formatDestinationType(ad.browser_addons_details.call.destination_type), 'Unknown')}
                {ad.browser_addons_details.call.phone_number ? ` (${ad.browser_addons_details.call.phone_number})` : ''}
              </p>
            ) : null}
            <Separator className="my-3" />
            <p><span className="font-semibold text-slate-900">Headline:</span> {formatText(ad.headline)}</p>
            <p><span className="font-semibold text-slate-900">Primary Text:</span> {formatText(ad.primary_text)}</p>
            <p><span className="font-semibold text-slate-900">Description:</span> {formatText(ad.description)}</p>
            <p><span className="font-semibold text-slate-900">CTA:</span> {formatText(formatCallToAction(ad.call_to_action))}</p>
            <p>
              <span className="font-semibold text-slate-900">Link:</span>{' '}
              {ad.website_url ? (
                <a className="text-blue-600 hover:text-blue-700 hover:underline" href={ad.website_url} target="_blank" rel="noreferrer">
                  {ad.website_url}
                </a>
              ) : (
                'N/A'
              )}
            </p>
            <p>
              <span className="font-semibold text-slate-900">Video:</span>{' '}
              {ad.video_url || ad.video_permalink_url ? (
                <>
                  {ad.video_url ? (
                    <a className="text-blue-600 hover:text-blue-700 hover:underline" href={ad.video_url} target="_blank" rel="noreferrer">
                      Play video
                    </a>
                  ) : null}
                  {ad.video_url && ad.video_permalink_url ? ' | ' : null}
                  {ad.video_permalink_url ? (
                    <a
                      className="text-blue-600 hover:text-blue-700 hover:underline"
                      href={ad.video_permalink_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Open on Meta
                    </a>
                  ) : null}
                </>
              ) : (
                'Preview unavailable (source not provided by API)'
              )}
            </p>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

const AdSetCard = ({ adSet, adSetAds = [], showAds }) => {
  const adSetStatus = normalizeStatus(adSet.status)
  const displayStatus =
    adSetStatus?.tone === 'active' && isFutureDate(adSet.start_time_raw)
      ? { label: 'SCHEDULED', tone: 'neutral' }
      : adSetStatus

  if (!showAds) {
    return (
      <Card className="border-slate-200 bg-white">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle className="text-3xl">{formatText(adSet.name)}</CardTitle>
            {displayStatus ? <Badge variant={badgeVariant(displayStatus.tone)}>{displayStatus.label}</Badge> : null}
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid gap-0 overflow-hidden rounded-lg border border-slate-200 sm:grid-cols-2">
            {adSetRows.map(({ label, key, fallback, formatter }) => (
              <div key={`${adSet.id}-${key}`} className="border-b border-r border-slate-200 bg-white p-3 even:border-r-0 sm:even:border-r">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
                <p className="mt-1 whitespace-pre-wrap break-words text-base font-medium text-slate-900">
                  {formatText(formatter ? formatter(adSet[key]) : adSet[key], fallback)}
                </p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className="border-slate-200 bg-white">
      <CardContent className="pt-4">
        <Accordion type="single" collapsible>
          <AccordionItem value={adSet.id} className="border-none">
            <AccordionTrigger className="py-2 hover:no-underline">
              <div className="text-left">
                <h4 className="text-3xl font-bold leading-tight text-slate-900">{formatText(adSet.name)}</h4>
                <div className="mt-1 flex items-center gap-2">
                  {displayStatus ? (
                    <>
                      <span className="text-sm text-slate-600">Status:</span>
                      <Badge variant={badgeVariant(displayStatus.tone)}>{displayStatus.label}</Badge>
                    </>
                  ) : null}
                  <Badge variant="outline">{adSetAds.length} ads</Badge>
                </div>
              </div>
            </AccordionTrigger>
            <AccordionContent className="space-y-4 pt-2">
              <div className="grid gap-0 overflow-hidden rounded-lg border border-slate-200 sm:grid-cols-2">
                {adSetRows.map(({ label, key, fallback, formatter }) => (
                  <div key={`${adSet.id}-${key}`} className="border-b border-r border-slate-200 bg-white p-3 even:border-r-0 sm:even:border-r">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
                    <p className="mt-1 whitespace-pre-wrap break-words text-base font-medium text-slate-900">
                      {formatText(formatter ? formatter(adSet[key]) : adSet[key], fallback)}
                    </p>
                  </div>
                ))}
              </div>

              {adSetAds.length ? (
                <div className="space-y-3">
                  {adSetAds.map((ad) => (
                    <AdCard key={ad.id} ad={ad} />
                  ))}
                </div>
              ) : (
                <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-600">
                  No ads linked to this ad set.
                </div>
              )}
            </AccordionContent>
          </AccordionItem>
        </Accordion>
      </CardContent>
    </Card>
  )
}

function CampaignReport({ data, view = 'combined' }) {
  const campaign = data?.campaign
  const adSets = data?.ad_sets || []
  const ads = Array.isArray(data?.ads) ? data.ads : []
  const warnings = data?.warnings || {}

  const adsByAdSetId = useMemo(() => {
    return ads.reduce((acc, ad) => {
      const key = ad.ad_set_id || '__unassigned__'
      if (!acc[key]) acc[key] = []
      acc[key].push(ad)
      return acc
    }, {})
  }, [ads])

  const inferredAdSets = useMemo(() => {
    return Object.keys(adsByAdSetId)
      .filter((key) => key !== '__unassigned__')
      .map((id) => ({
        id,
        name: `Ad Set ${id}`,
      }))
  }, [adsByAdSetId])

  const effectiveAdSets = adSets.length ? adSets : inferredAdSets

  if (!data) {
    return (
      <Card className="border-dashed border-slate-300 bg-white/70">
        <CardContent className="py-12 text-center text-slate-600">
          Enter a campaign or ad set ID to generate a report.
        </CardContent>
      </Card>
    )
  }

  const campaignStatus = normalizeStatus(campaign?.status)
  const candidateStarts = [campaign?.start_time_raw, ...effectiveAdSets.map((adSet) => adSet.start_time_raw)].filter(Boolean)
  const earliestStartMs = candidateStarts
    .map((value) => Date.parse(value))
    .filter((value) => !Number.isNaN(value))
    .sort((a, b) => a - b)[0]

  const displayCampaignStatus =
    campaignStatus?.tone === 'active' && typeof earliestStartMs === 'number' && earliestStartMs > RENDER_REFERENCE_MS
      ? { label: 'SCHEDULED', tone: 'neutral' }
      : campaignStatus

  const showCampaign = ['combined', 'reports'].includes(view)
  const showAdSets = ['combined', 'adsets', 'reports'].includes(view)
  const showAds = ['combined', 'ads', 'reports'].includes(view)

  return (
    <div className="space-y-4 pb-6">
      {warnings.ad_sets?.error ? (
        <Card className="border-amber-300 bg-amber-50">
          <CardContent className="py-3 text-sm text-amber-900">
            <span className="font-semibold">Ad set warning:</span>{' '}
            {warnings.ad_sets.error}
            {warnings.ad_sets.code && (
              <span className="ml-2 font-mono text-xs opacity-70">[{warnings.ad_sets.code}]</span>
            )}
          </CardContent>
        </Card>
      ) : null}

      {showCampaign ? (
        <Card className="border-slate-200 bg-white">
          <CardHeader className="pb-4">
            <div className="flex flex-wrap items-center gap-3">
              <CardTitle className="text-4xl">{formatText(campaign?.name, 'Campaign')}</CardTitle>
              {displayCampaignStatus ? (
                <Badge variant={badgeVariant(displayCampaignStatus.tone)}>{displayCampaignStatus.label} campaign</Badge>
              ) : null}
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-2">
              <SummaryCell label="Buying Type" value={formatBuyingType(campaign?.buying_type)} />
              <SummaryCell label="Objective" value={formatObjective(campaign?.objective)} />
              <SummaryCell label="Budget" value={`${formatText(campaign?.budget_type)} (${formatText(campaign?.budget_amount)})`} />
              <SummaryCell label="Bid Strategy" value={formatBidStrategy(campaign?.bid_strategy)} />
            </div>
          </CardContent>
        </Card>
      ) : null}

      {showAdSets ? (
        <section className="space-y-3">
          <h3 className="text-4xl font-bold tracking-tight text-slate-900">Ad sets ({effectiveAdSets.length})</h3>
          {effectiveAdSets.length === 0 ? (
            <Card className="border-slate-200 bg-white">
              <CardContent className="py-6 text-sm text-slate-600">No ad sets returned for this campaign.</CardContent>
            </Card>
          ) : (
            effectiveAdSets.map((adSet) => (
              <AdSetCard
                key={adSet.id}
                adSet={adSet}
                adSetAds={adsByAdSetId[adSet.id] || []}
                showAds={view === 'combined' || view === 'reports'}
              />
            ))
          )}
        </section>
      ) : null}

      {showAds && view === 'ads' ? (
        <section className="space-y-3">
          <h3 className="text-4xl font-bold tracking-tight text-slate-900">Ads ({ads.length})</h3>
          {ads.length === 0 ? (
            <Card className="border-slate-200 bg-white">
              <CardContent className="py-6 text-sm text-slate-600">No ads returned for this campaign.</CardContent>
            </Card>
          ) : (
            ads.map((ad) => <AdCard key={ad.id} ad={ad} />)
          )}
        </section>
      ) : null}
    </div>
  )
}

export default CampaignReport
