const OBJECTIVE_LABELS = {
  APP_INSTALLS: 'App Installs',
  BRAND_AWARENESS: 'Brand Awareness',
  CONVERSIONS: 'Conversions',
  EVENT_RESPONSES: 'Event Responses',
  LEAD_GENERATION: 'Lead Generation',
  LINK_CLICKS: 'Link Clicks',
  LOCAL_AWARENESS: 'Local Awareness',
  MESSAGES: 'Messages',
  OFFER_CLAIMS: 'Offer Claims',
  OUTCOME_APP_PROMOTION: 'App Promotion',
  OUTCOME_AWARENESS: 'Awareness',
  OUTCOME_ENGAGEMENT: 'Engagement',
  OUTCOME_LEADS: 'Leads',
  OUTCOME_SALES: 'Sales',
  OUTCOME_TRAFFIC: 'Traffic',
  PAGE_LIKES: 'Page Likes',
  POST_ENGAGEMENT: 'Post Engagement',
  PRODUCT_CATALOG_SALES: 'Catalog Sales',
  REACH: 'Reach',
  STORE_VISITS: 'Store Visits',
  VIDEO_VIEWS: 'Video Views',
}

const BUYING_TYPE_LABELS = {
  AUCTION: 'Auction',
  RESERVED: 'Reserved',
}

const BID_STRATEGY_LABELS = {
  COST_CAP: 'Cost Cap',
  LOWEST_COST_WITHOUT_CAP: 'Lowest Cost (No Bid Cap)',
  LOWEST_COST_WITH_BID_CAP: 'Lowest Cost (Bid Cap)',
  LOWEST_COST_WITH_MIN_ROAS: 'Lowest Cost (Min ROAS)',
}

const STATUS_LABELS = {
  ACTIVE: 'Active',
  PAUSED: 'Paused',
  ARCHIVED: 'Archived',
  DELETED: 'Deleted',
  IN_PROCESS: 'In Review',
  WITH_ISSUES: 'With Issues',
  CAMPAIGN_PAUSED: 'Campaign Paused',
  ADSET_PAUSED: 'Ad Set Paused',
  PENDING_REVIEW: 'Pending Review',
}

const DESTINATION_TYPE_LABELS = {
  APP: 'App',
  APPLINKS_AUTOMATIC: 'App Links (Automatic)',
  FACEBOOK: 'Facebook',
  FACEBOOK_LIVE: 'Facebook Live',
  FACEBOOK_PAGE: 'Facebook Page',
  IMAGINE: 'Imagine',
  INSTAGRAM_DIRECT: 'Instagram Direct',
  INSTAGRAM_LIVE: 'Instagram Live',
  INSTAGRAM_PROFILE: 'Instagram Profile',
  INSTAGRAM_PROFILE_AND_FACEBOOK_PAGE: 'Instagram Profile + Facebook Page',
  MESSAGING_INSTAGRAM_DIRECT_MESSENGER: 'Messaging: Instagram Direct + Messenger',
  MESSAGING_INSTAGRAM_DIRECT_MESSENGER_WHATSAPP: 'Messaging: Instagram Direct + Messenger + WhatsApp',
  MESSAGING_INSTAGRAM_DIRECT_WHATSAPP: 'Messaging: Instagram Direct + WhatsApp',
  MESSAGING_MESSENGER_WHATSAPP: 'Messaging: Messenger + WhatsApp',
  MESSENGER: 'Messenger',
  ON_AD: 'On Ad',
  ON_EVENT: 'On Event',
  ON_PAGE: 'On Page',
  ON_POST: 'On Post',
  ON_VIDEO: 'On Video',
  SHOP_AUTOMATIC: 'Shop (Automatic)',
  WEBSITE: 'Website',
  WHATSAPP: 'WhatsApp',
}

const OPTIMIZATION_GOAL_LABELS = {
  ADVERTISER_SILOED_VALUE: 'Advertiser Siloed Value',
  AD_RECALL_LIFT: 'Ad Recall Lift',
  APP_INSTALLS: 'App Installs',
  APP_INSTALLS_AND_OFFSITE_CONVERSIONS: 'App Installs + Offsite Conversions',
  AUTOMATIC_OBJECTIVE: 'Automatic Objective',
  CONVERSATIONS: 'Conversations',
  DERIVED_EVENTS: 'Derived Events',
  ENGAGED_USERS: 'Engaged Users',
  EVENT_RESPONSES: 'Event Responses',
  IMPRESSIONS: 'Impressions',
  IN_APP_VALUE: 'In-App Value',
  LANDING_PAGE_VIEWS: 'Landing Page Views',
  LEAD_GENERATION: 'Lead Generation',
  LINK_CLICKS: 'Link Clicks',
  MEANINGFUL_CALL_ATTEMPT: 'Meaningful Call Attempt',
  MESSAGING_APPOINTMENT_CONVERSION: 'Messaging Appointment Conversion',
  MESSAGING_PURCHASE_CONVERSION: 'Messaging Purchase Conversion',
  NONE: 'None',
  OFFSITE_CONVERSIONS: 'Offsite Conversions',
  PAGE_LIKES: 'Page Likes',
  POST_ENGAGEMENT: 'Post Engagement',
  PROFILE_AND_PAGE_ENGAGEMENT: 'Profile + Page Engagement',
  PROFILE_VISIT: 'Profile Visit',
  QUALITY_CALL: 'Quality Call',
  QUALITY_LEAD: 'Quality Lead',
  REACH: 'Reach',
  REMINDERS_SET: 'Reminders Set',
  SUBSCRIBERS: 'Subscribers',
  THRUPLAY: 'ThruPlay',
  VALUE: 'Value',
  VISIT_INSTAGRAM_PROFILE: 'Visit Instagram Profile',
}

const CTA_LABELS = {
  LEARN_MORE: 'Learn More',
  SHOP_NOW: 'Shop Now',
  SIGN_UP: 'Sign Up',
  BOOK_NOW: 'Book Now',
  CONTACT_US: 'Contact Us',
  NO_BUTTON: 'No Button',
  WHATSAPP_MESSAGE: 'WhatsApp Message',
}

const TOKEN_LABELS = {
  AI: 'AI',
  APP: 'App',
  CTA: 'CTA',
  IG: 'IG',
  ROAS: 'ROAS',
  URL: 'URL',
}

const toTitleFromEnum = (value) => {
  const text = String(value || '').trim()
  if (!text) return ''
  return text
    .split('_')
    .filter(Boolean)
    .map((token) => {
      const upper = token.toUpperCase()
      if (TOKEN_LABELS[upper]) return TOKEN_LABELS[upper]
      return token.charAt(0).toUpperCase() + token.slice(1).toLowerCase()
    })
    .join(' ')
}

const formatEnum = (value, labels = {}) => {
  if (value === null || value === undefined || value === '') return value
  const normalized = String(value).trim().toUpperCase()
  return labels[normalized] || toTitleFromEnum(normalized)
}

export const formatObjective = (value) => formatEnum(value, OBJECTIVE_LABELS)
export const formatBuyingType = (value) => formatEnum(value, BUYING_TYPE_LABELS)
export const formatBidStrategy = (value) => formatEnum(value, BID_STRATEGY_LABELS)
export const formatStatusLabel = (value) => formatEnum(value, STATUS_LABELS)
export const formatDestinationType = (value) => formatEnum(value, DESTINATION_TYPE_LABELS)
export const formatOptimizationGoal = (value) => formatEnum(value, OPTIMIZATION_GOAL_LABELS)
export const formatCallToAction = (value) => formatEnum(value, CTA_LABELS)

export const formatAgeTargeting = (value) => {
  const text = String(value || '').trim()
  if (!text || text === 'None - None') return 'Not restricted'

  const [minRaw, maxRaw] = text.split('-').map((part) => (part || '').trim())
  const min = !minRaw || minRaw.toLowerCase() === 'none' ? null : minRaw
  const max = !maxRaw || maxRaw.toLowerCase() === 'none' ? null : maxRaw

  if (min && max) return `${min}-${max}`
  if (min && !max) return `${min}+`
  if (!min && max) return `Up to ${max}`
  return 'Not restricted'
}

export const formatGenderTargeting = (value) => {
  if (value === null || value === undefined || value === '' || value === 'All') return 'All'

  const list = Array.isArray(value)
    ? value.map((item) => Number(item)).filter((item) => Number.isInteger(item))
    : [Number(value)].filter((item) => Number.isInteger(item))

  if (!list.length) return String(value)

  const hasMen = list.includes(1)
  const hasWomen = list.includes(2)

  if (hasMen && hasWomen) return 'All'
  if (hasMen) return 'Men'
  if (hasWomen) return 'Women'
  return String(value)
}

export const formatInterests = (value) => {
  if (!Array.isArray(value) || !value.length) return value
  const names = value
    .map((item) => {
      if (typeof item === 'string') return item
      if (item && typeof item === 'object') return item.name || item.id
      return null
    })
    .filter(Boolean)

  if (!names.length) return value
  if (names.length <= 3) return names.join(', ')
  return `${names.slice(0, 3).join(', ')} +${names.length - 3} more`
}
