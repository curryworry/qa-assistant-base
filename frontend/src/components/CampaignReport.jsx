import React from 'react';

const CampaignReport = ({ data }) => {
  if (!data) return null;

  const { campaign, ad_sets, ads } = data;

  return (
    <div className="report-container">
      <h1>Campaign QA Report</h1>

      <section className="section">
        <h2>Campaign Level</h2>
        <div className="grid">
          <div className="field"><strong>Buying Type:</strong> {campaign.buying_type}</div>
          <div className="field"><strong>Objective:</strong> {campaign.objective}</div>
          <div className="field"><strong>Budget:</strong> {campaign.budget_type} ({campaign.budget_amount})</div>
          <div className="field"><strong>Bid Strategy:</strong> {campaign.bid_strategy}</div>
        </div>
      </section>

      <section className="section">
        <h2>Ad Sets ({ad_sets.length})</h2>
        {ad_sets.map(adSet => (
          <div key={adSet.id} className="card">
            <h3>{adSet.name}</h3>
            <div className="grid">
              <div><strong>ID:</strong> {adSet.id}</div>
              <div><strong>Conversion:</strong> {adSet.conversion_location}</div>
              <div><strong>Goal:</strong> {adSet.performance_goal}</div>
              <div><strong>Start Date:</strong> {adSet.start_date}</div>
              <div><strong>End Date:</strong> {adSet.end_date || 'Ongoing'}</div>
            </div>

            <div style={{ marginTop: '15px' }}>
              <h4>Targeting Details</h4>
              <div className="grid">
                <div>
                  <strong>Demographics</strong>
                  <pre>Age: {adSet.age_targeting}</pre>
                  <pre>Gender: {JSON.stringify(adSet.gender_targeting)}</pre>
                </div>
                <div>
                  <strong>Locations</strong>
                  <pre>{adSet.geo_targeting ? JSON.stringify(adSet.geo_targeting, null, 2) : 'Default'}</pre>
                </div>
                <div>
                  <strong>Interests</strong>
                  <pre>{adSet.interest_targeting ? JSON.stringify(adSet.interest_targeting, null, 2) : 'None / Broad'}</pre>
                </div>
                <div>
                  <strong>Placements</strong>
                  <pre>{JSON.stringify(adSet.targeted_placements, null, 2)}</pre>
                </div>
              </div>
            </div>
          </div>
        ))}
      </section>

      <section className="section">
        <h2>Ads ({ads.length})</h2>
        {ads.map(ad => (
          <div key={ad.id} className="card ad-card">
            <h3>{ad.name}</h3>
            <div className="ad-content">
              {ad.image_url && <img src={ad.image_url} alt="Ad Creative" className="ad-preview" />}
              <div className="ad-details">
                <div><strong>ID:</strong> {ad.id}</div>
                <div><strong>Identity:</strong> Page: {ad.page_name || 'N/A'}, IG: {ad.instagram_handle || 'N/A'}</div>
                <div><strong>Pixel ID:</strong> {ad.pixel_id}</div>
                <div><strong>Enhancements:</strong> {ad.enhancements}</div>
                <div>
                  <strong>Browser Add-ons:</strong>{' '}
                  {ad.browser_addons_enabled
                    ? (ad.browser_addons && ad.browser_addons.length ? ad.browser_addons.join(', ') : 'Enabled')
                    : 'None'}
                </div>
                {ad.browser_addons_details?.call && (
                  <div>
                    <strong>Call Add-on:</strong>{' '}
                    {ad.browser_addons_details.call.destination_type || 'Unknown'}
                    {ad.browser_addons_details.call.phone_number ? ` (${ad.browser_addons_details.call.phone_number})` : ''}
                  </div>
                )}
                <hr style={{ margin: '10px 0', border: '0', borderTop: '1px solid #eee' }} />
                <div><strong>Headline:</strong> {ad.headline}</div>
                <div><strong>Primary Text:</strong> {ad.primary_text}</div>
                <div><strong>Description:</strong> {ad.description}</div>
                <div><strong>CTA:</strong> {ad.call_to_action}</div>
                <div><strong>Link:</strong> <a href={ad.website_url} target="_blank" rel="noreferrer">{ad.website_url}</a></div>
              </div>
            </div>
          </div>
        ))}
      </section>
    </div>
  );
};

export default CampaignReport;
