import React, { useMemo, useState } from 'react';

const RENDER_REFERENCE_MS = Date.now();

const formatText = (value, fallback = 'N/A') => {
  if (value === null || value === undefined || value === '') return fallback;
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return JSON.stringify(value, null, 2);
};

const formatAddons = (ad) => {
  if (!ad.browser_addons_enabled) return 'None';
  if (Array.isArray(ad.browser_addons) && ad.browser_addons.length) {
    return ad.browser_addons.join(', ');
  }
  return 'Enabled';
};

const normalizeStatus = (status) => {
  const value = (status || 'UNKNOWN').toString().toUpperCase();
  const activeStatuses = new Set(['ACTIVE', 'IN_PROCESS', 'PENDING_REVIEW']);
  const pausedStatuses = new Set(['PAUSED', 'CAMPAIGN_PAUSED', 'ADSET_PAUSED']);

  if (activeStatuses.has(value)) return { label: value.replaceAll('_', ' '), tone: 'active' };
  if (pausedStatuses.has(value)) return { label: value.replaceAll('_', ' '), tone: 'paused' };
  if (value === 'DELETED' || value === 'ARCHIVED') return { label: value, tone: 'inactive' };
  return { label: value.replaceAll('_', ' '), tone: 'neutral' };
};

const isFutureDate = (dateValue, referenceMs = RENDER_REFERENCE_MS) => {
  if (!dateValue) return false;
  const parsed = Date.parse(dateValue);
  if (Number.isNaN(parsed)) return false;
  return parsed > referenceMs;
};

const CampaignReport = ({ data }) => {
  const [expandedAdSets, setExpandedAdSets] = useState(new Set());
  const [activeTab, setActiveTab] = useState('combined');
  const campaign = data?.campaign;
  const ad_sets = data?.ad_sets || [];
  const ads = data?.ads;

  const adsByAdSetId = useMemo(() => {
    const adList = Array.isArray(ads) ? ads : [];
    return adList.reduce((acc, ad) => {
      const key = ad.ad_set_id || '__unassigned__';
      if (!acc[key]) acc[key] = [];
      acc[key].push(ad);
      return acc;
    }, {});
  }, [ads]);

  if (!data) return null;

  const toggleAdSet = (adSetId) => {
    setExpandedAdSets((prev) => {
      const next = new Set(prev);
      if (next.has(adSetId)) next.delete(adSetId);
      else next.add(adSetId);
      return next;
    });
  };

  const adSetRows = [
    { label: 'ID', key: 'id' },
    { label: 'Status', key: 'status' },
    { label: 'Conversion', key: 'conversion_location' },
    { label: 'Goal', key: 'performance_goal' },
    { label: 'Start Date', key: 'start_date' },
    { label: 'End Date', key: 'end_date', fallback: 'Ongoing' },
    { label: 'Ad Schedule', key: 'ad_schedule' },
    { label: 'Age', key: 'age_targeting' },
    { label: 'Gender', key: 'gender_targeting' },
    { label: 'Locations', key: 'geo_targeting', fallback: 'Default', scrollable: true },
    { label: 'Interests', key: 'interest_targeting', fallback: 'None / Broad' },
    { label: 'Placements', key: 'targeted_placements' },
  ];

  const renderAdCard = (ad) => (
    <div key={ad.id} className="ad-card">
      <h5 className="ad-card-title">{formatText(ad.name, 'Untitled ad')}</h5>

      <div className="ad-content">
        {ad.video_url ? (
          <video
            className="ad-preview ad-preview-video"
            controls
            preload="metadata"
            src={ad.video_url}
            poster={ad.video_thumbnail_url || ad.image_url || undefined}
          />
        ) : ad.image_url ? (
          <img src={ad.image_url} alt="Ad creative" className="ad-preview" />
        ) : ad.video_thumbnail_url ? (
          <div className="ad-preview ad-preview-fallback">
            <span>Video creative</span>
          </div>
        ) : null}
        <div className="ad-details-grid">
          <div><strong>ID:</strong> {formatText(ad.id)}</div>
          <div><strong>Ad Set ID:</strong> {formatText(ad.ad_set_id)}</div>
          <div>
            <strong>Identity:</strong> Page: {formatText(ad.page_name)}, IG: {formatText(ad.instagram_handle)}
          </div>
          <div><strong>Pixel ID:</strong> {formatText(ad.pixel_id)}</div>
          <div><strong>Enhancements:</strong> {formatText(ad.enhancements)}</div>
          <div><strong>Browser Add-ons:</strong> {formatAddons(ad)}</div>
          {ad.browser_addons_details?.call && (
            <div>
              <strong>Call Add-on:</strong>{' '}
              {formatText(ad.browser_addons_details.call.destination_type, 'Unknown')}
              {ad.browser_addons_details.call.phone_number
                ? ` (${ad.browser_addons_details.call.phone_number})`
                : ''}
            </div>
          )}
          <div className="divider" />
          <div><strong>Headline:</strong> {formatText(ad.headline)}</div>
          <div><strong>Primary Text:</strong> {formatText(ad.primary_text)}</div>
          <div><strong>Description:</strong> {formatText(ad.description)}</div>
          <div><strong>CTA:</strong> {formatText(ad.call_to_action)}</div>
          <div>
            <strong>Link:</strong>{' '}
            {ad.website_url ? (
              <a href={ad.website_url} target="_blank" rel="noreferrer">
                {ad.website_url}
              </a>
            ) : (
              'N/A'
            )}
          </div>
          <div>
            <strong>Video:</strong>{' '}
            {ad.video_url || ad.video_permalink_url ? (
              <span className="video-links">
                {ad.video_url ? (
                  <a href={ad.video_url} target="_blank" rel="noreferrer">Play video</a>
                ) : null}
                {ad.video_url && ad.video_permalink_url ? ' | ' : null}
                {ad.video_permalink_url ? (
                  <a href={ad.video_permalink_url} target="_blank" rel="noreferrer">Open on Meta</a>
                ) : null}
              </span>
            ) : (
              'Preview unavailable (source not provided by API)'
            )}
          </div>
        </div>
      </div>
    </div>
  );

  const renderAdSetPanel = (adSet, includeAds) => {
    const isExpanded = expandedAdSets.has(adSet.id);
    const adSetAds = adsByAdSetId[adSet.id] || [];

    const adSetStatus = normalizeStatus(adSet.status);
    const derivedAdSetStatus =
      adSetStatus.tone === 'active' && isFutureDate(adSet.start_time_raw)
        ? { label: 'SCHEDULED', tone: 'scheduled' }
        : adSetStatus;

    return (
      <article key={adSet.id} className="panel ad-set-panel">
        <div className="accordion-head">
          <div>
            <h4 className="ad-set-name">{formatText(adSet.name)}</h4>
            <p className={`status-line status-${derivedAdSetStatus.tone}`}>
              {derivedAdSetStatus.label} ad set
            </p>
          </div>
          {includeAds && (
            <button
              type="button"
              className="accordion-toggle"
              onClick={() => toggleAdSet(adSet.id)}
              aria-expanded={isExpanded}
            >
              {isExpanded ? 'Hide ads' : `Show ads (${adSetAds.length})`}
            </button>
          )}
        </div>

        <div className="ad-set-details-grid">
          {adSetRows.map(({ label, key, fallback, scrollable }) => (
            <div key={`${adSet.id}-${key}`} className="detail-block">
              <div className="detail-label">{label}</div>
              <pre className={`detail-value ${scrollable ? 'detail-value-scroll' : ''}`}>
                {formatText(adSet[key], fallback)}
              </pre>
            </div>
          ))}
        </div>

        {includeAds && isExpanded && (
          <div className="nested-ads-wrap">
            {adSetAds.length === 0 ? (
              <div className="empty-state">No ads linked to this ad set.</div>
            ) : (
              adSetAds.map((ad) => renderAdCard(ad))
            )}
          </div>
        )}
      </article>
    );
  };

  return (
    <div className="report-container">
      <section className="section">
        <div className="view-tabs" role="tablist" aria-label="Report views">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'combined'}
            className={`tab-button ${activeTab === 'combined' ? 'tab-active' : ''}`}
            onClick={() => setActiveTab('combined')}
          >
            Combined view
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'adsets'}
            className={`tab-button ${activeTab === 'adsets' ? 'tab-active' : ''}`}
            onClick={() => setActiveTab('adsets')}
          >
            Ad set view
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'ads'}
            className={`tab-button ${activeTab === 'ads' ? 'tab-active' : ''}`}
            onClick={() => setActiveTab('ads')}
          >
            Ad view
          </button>
        </div>
      </section>

      {activeTab === 'combined' && (
        <>
          {(() => {
            const campaignStatus = normalizeStatus(campaign?.status);
            const candidateStarts = [
              campaign?.start_time_raw,
              ...ad_sets.map((adSet) => adSet.start_time_raw),
            ].filter(Boolean);
            const earliestStartMs = candidateStarts
              .map((value) => Date.parse(value))
              .filter((value) => !Number.isNaN(value))
              .sort((a, b) => a - b)[0];
            const isScheduled =
              campaignStatus.tone === 'active' &&
              typeof earliestStartMs === 'number' &&
              earliestStartMs > RENDER_REFERENCE_MS;
            const displayCampaignStatus = isScheduled
              ? { label: 'SCHEDULED', tone: 'scheduled' }
              : campaignStatus;

            return (
              <section className="section">
                <div className="panel panel-campaign">
                  <div>
                    <h3 className="panel-title">{formatText(campaign?.name, 'Campaign')}</h3>
                    <p className={`status-line status-${displayCampaignStatus.tone}`}>
                      {displayCampaignStatus.label} campaign
                    </p>

                    <div className="summary-grid">
                      <div className="summary-item">
                        <div className="summary-label">Buying Type</div>
                        <div className="summary-value">{formatText(campaign?.buying_type)}</div>
                      </div>
                      <div className="summary-item">
                        <div className="summary-label">Objective</div>
                        <div className="summary-value">{formatText(campaign?.objective)}</div>
                      </div>
                      <div className="summary-item">
                        <div className="summary-label">Budget</div>
                        <div className="summary-value">
                          {formatText(campaign?.budget_type)} ({formatText(campaign?.budget_amount)})
                        </div>
                      </div>
                      <div className="summary-item">
                        <div className="summary-label">Bid Strategy</div>
                        <div className="summary-value">{formatText(campaign?.bid_strategy)}</div>
                      </div>
                    </div>
                  </div>
                </div>
              </section>
            );
          })()}

          <section className="section">
            <h3 className="section-title">Ad sets ({ad_sets.length})</h3>
            {ad_sets.map((adSet) => renderAdSetPanel(adSet, true))}
            {adsByAdSetId.__unassigned__?.length ? (
              <article className="panel ad-set-panel">
                <h4 className="ad-set-name">Unassigned ads ({adsByAdSetId.__unassigned__.length})</h4>
                <p className="status-line status-neutral">UNKNOWN ads</p>
              </article>
            ) : null}
          </section>
        </>
      )}

      {activeTab === 'adsets' && (
        <section className="section">
          <h3 className="section-title">Ad sets ({ad_sets.length})</h3>
          {ad_sets.length === 0 ? (
            <div className="panel empty-state">No ad sets returned for this campaign.</div>
          ) : (
            ad_sets.map((adSet) => renderAdSetPanel(adSet, false))
          )}
        </section>
      )}

      {activeTab === 'ads' && (
        <section className="section">
          <h3 className="section-title">Ads ({Array.isArray(ads) ? ads.length : 0})</h3>
          {!Array.isArray(ads) || ads.length === 0 ? (
            <div className="panel empty-state">No ads returned for this campaign.</div>
          ) : (
            ads.map((ad) => renderAdCard(ad))
          )}
        </section>
      )}
    </div>
  );
};

export default CampaignReport;
