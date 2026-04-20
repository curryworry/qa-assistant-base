from facebook_business.api import FacebookAdsApi, FacebookAdsApiBatch
from facebook_business.adobjects.campaign import Campaign
from facebook_business.adobjects.adset import AdSet
from facebook_business.adobjects.ad import Ad
from facebook_business.adobjects.adcreative import AdCreative
from facebook_business.adobjects.advideo import AdVideo
from facebook_business.adobjects.page import Page
import os
import requests
from urllib.parse import parse_qs, unquote, urlparse

class MetaClient:
    def __init__(self, access_token=None, app_id=None, app_secret=None):
        self.access_token = access_token or os.getenv('ACCESS_TOKEN')
        self.app_id = app_id or os.getenv('META_APP_ID')
        self.app_secret = app_secret or os.getenv('META_APP_SECRET')
        self.identity_cache = {} # Cache for names/handles
        self.page_instagram_cache = {} # Cache page id -> connected instagram node
        self.instagram_media_username_cache = {} # Cache instagram media id -> username
        
        if not self.access_token:
            raise ValueError("Access Token is required")
            
        FacebookAdsApi.init(self.app_id, self.app_secret, self.access_token)

    def _error_payload(self, e, context):
        message = str(e)
        lowered = message.lower()
        code = "unknown_error"

        if "user request limit reached" in lowered or '"code": 17' in lowered:
            code = "rate_limited"
        elif "permissions error" in lowered or "requires" in lowered:
            code = "permission_error"

        return {
            "error": f"{context}: {message}",
            "code": code,
        }

    def get_campaign_details(self, campaign_id):
        fields = [
            Campaign.Field.id,
            Campaign.Field.name,
            Campaign.Field.objective,
            Campaign.Field.buying_type,
            Campaign.Field.daily_budget,
            Campaign.Field.lifetime_budget,
            Campaign.Field.bid_strategy,
            Campaign.Field.account_id,
            'status',
            'effective_status',
            'start_time',
            'stop_time',
        ]
        
        try:
            campaign = Campaign(campaign_id).api_get(fields=fields)
            
            budget_type = "Daily" if 'daily_budget' in campaign else "Lifetime" if 'lifetime_budget' in campaign else "Unknown"
            raw_budget = campaign.get('daily_budget') or campaign.get('lifetime_budget')
            budget_amount = f"{float(raw_budget) / 100:.2f}" if raw_budget else "N/A"
            
            return {
                "id": campaign.get('id'),
                "name": campaign.get('name'),
                "objective": campaign.get('objective'),
                "buying_type": campaign.get('buying_type'),
                "budget_type": budget_type,
                "budget_amount": budget_amount,
                "bid_strategy": campaign.get('bid_strategy'),
                "account_id": campaign.get('account_id'),
                "status": campaign.get('effective_status') or campaign.get('status'),
                "start_date": self._format_date(campaign.get('start_time')),
                "end_date": self._format_date(campaign.get('stop_time')),
                "start_time_raw": campaign.get('start_time'),
                "end_time_raw": campaign.get('stop_time'),
            }
        except Exception as e:
            print(f"Error fetching campaign {campaign_id}: {e}")
            return {"error": str(e)}

    def get_accessible_ad_accounts(self):
        try:
            base_url = "https://graph.facebook.com/v24.0/me/adaccounts"
            params = {
                "fields": "id,name,account_status,currency,timezone_name",
                "limit": 200,
                "access_token": self.access_token,
            }
            accounts = []
            url = base_url
            while url:
                response = requests.get(url, params=params if url == base_url else None, timeout=20)
                if not response.ok:
                    return self._error_payload(
                        Exception(f"{response.status_code} {response.text}"),
                        "Failed to fetch accessible ad accounts",
                    )
                payload = response.json()
                accounts.extend(payload.get("data", []))
                paging = payload.get("paging", {})
                url = paging.get("next")
                params = None
            return {
                "accounts": [
                    {
                        "id": account.get("id"),
                        "name": account.get("name") or account.get("id"),
                        "account_status": account.get("account_status"),
                        "currency": account.get("currency"),
                        "timezone_name": account.get("timezone_name"),
                    }
                    for account in accounts
                    if account.get("id")
                ]
            }
        except Exception as e:
            return self._error_payload(e, "Failed to fetch accessible ad accounts")

    def get_active_campaigns_for_account(self, account_id, max_campaigns=25):
        try:
            normalized_account_id = str(account_id or "").strip()
            if normalized_account_id.lower().startswith("act_"):
                normalized_account_id = normalized_account_id[4:]
            if not normalized_account_id:
                return {"campaigns": [], "account_id": ""}

            endpoint = f"https://graph.facebook.com/v24.0/act_{normalized_account_id}/campaigns"
            params = {
                "fields": "id,name,status,effective_status,start_time,stop_time",
                "limit": 100,
                "access_token": self.access_token,
            }
            campaigns = []
            url = endpoint
            while url and len(campaigns) < max(max_campaigns, 1):
                response = requests.get(url, params=params if url == endpoint else None, timeout=20)
                if not response.ok:
                    return self._error_payload(
                        Exception(f"{response.status_code} {response.text}"),
                        "Failed to fetch campaigns for account",
                    )
                payload = response.json()
                for row in payload.get("data", []):
                    effective = str(row.get("effective_status") or row.get("status") or "").upper()
                    if "ACTIVE" not in effective:
                        continue
                    campaigns.append(
                        {
                            "id": row.get("id"),
                            "name": row.get("name") or row.get("id"),
                            "status": effective,
                        }
                    )
                    if len(campaigns) >= max(max_campaigns, 1):
                        break
                paging = payload.get("paging", {})
                url = paging.get("next")
                params = None
            return {
                "account_id": normalized_account_id,
                "campaigns": campaigns,
            }
        except Exception as e:
            return self._error_payload(e, "Failed to fetch campaigns for account")

    def _format_date(self, date_str):
        if not date_str:
            return None
        from datetime import datetime
        try:
            # Handle standard ISO format from Meta
            dt = datetime.fromisoformat(date_str)
            return dt.strftime('%b %d %Y, %I:%M %p (GMT %z)')
        except ValueError:
            return date_str

    def _normalize_image_url(self, image_url):
        if not image_url or not isinstance(image_url, str):
            return image_url
        try:
            parsed = urlparse(image_url)
            query = parse_qs(parsed.query)
            # Some carousel previews come back as wrapped 64x64 external URLs.
            # If a direct inner URL is present, prefer it for better fidelity.
            wrapped = query.get('url')
            if wrapped and wrapped[0]:
                return unquote(wrapped[0])
        except Exception:
            pass
        return image_url

    def _format_location(self, geo_targeting):
        if not geo_targeting:
            return "Default (All)"
        
        locations = []
        
        # Handle Cities
        if 'cities' in geo_targeting:
            for city in geo_targeting['cities']:
                name = city.get('name')
                country = city.get('country')
                radius = city.get('radius')
                unit = city.get('distance_unit', 'mile')
                
                label = f"{name}, {country}" if country else name
                
                if radius:
                   locations.append(f"{label} + {radius}{unit}")
                else:
                   locations.append(label)

        # Handle Regions
        if 'regions' in geo_targeting:
            for region in geo_targeting['regions']:
                name = region.get('name')
                country = region.get('country')
                label = f"{name}, {country}" if country else name
                locations.append(label)

        # Handle Places (specific business locations/areas)
        if 'places' in geo_targeting:
            for place in geo_targeting['places']:
                name = place.get('name')
                country = place.get('country')
                radius = place.get('radius')
                unit = place.get('distance_unit', 'mile')
                
                label = f"{name}, {country}" if country else name
                
                if radius:
                   locations.append(f"{label} + {radius}{unit}")
                else:
                   locations.append(label)

        # Handle Custom Locations / Pin drops
        if 'custom_locations' in geo_targeting:
            for loc in geo_targeting['custom_locations']:
                name = loc.get('name') or loc.get('address_string')
                country = loc.get('country')
                radius = loc.get('radius')
                unit = loc.get('distance_unit', 'mile')
                
                if not name:
                    name = f"Lat: {loc.get('latitude')}, Long: {loc.get('longitude')}"
                
                # Custom locations might not always have specific country codes attached effectively in name, 
                # but often do have a country field.
                label = f"{name}, {country}" if country else name
                
                if radius:
                    locations.append(f"{label} + {radius}{unit}")
                else:
                    locations.append(label)
        
        # Handle Countries
        if 'countries' in geo_targeting:
             locations.extend(geo_targeting['countries'])
        
        return locations if locations else ["Global / Default"]

    def _format_placements(self, targeting):
        if not targeting:
            return "Automatic / Advantage+"
            
        platforms = targeting.get('publisher_platforms')
        
        # Mapping from API values to User Friendly names
        PLACEMENT_MAP = {
            # Facebook
            'facebook_feed': "Facebook Feed",
            'facebook_profile_feed': "Facebook profile feed",
            'facebook_marketplace': "Facebook Marketplace",
            'facebook_right_hand_column': "Facebook right column",
            'facebook_business_explore': "Facebook Business Explore",
            'facebook_story': "Facebook Stories",
            'facebook_facebook_reels': "Facebook Reels",
            'facebook_facebook_reels_overlay': "Ads on Facebook Reels",
            'facebook_stream': "Facebook in-stream reels", # Validating exact API key often 'stream'
            'facebook_search': "Facebook search results",
            
            # Instagram
            'instagram_stream': "Instagram feed", # 'stream' is used for feed in placement API
            'instagram_profile_feed': "Instagram profile feed",
            'instagram_explore': "Instagram Explore",
            'instagram_explore_home': "Instagram Explore home",
            'instagram_story': "Instagram Stories",
            'instagram_reels': "Instagram Reels",
            'instagram_intent': "Instagram search results", # 'intent' key often maps to search/intent based placements? 
            # Note: Explicit 'search' key might exist, but 'stream' is feed.
             
            # Messenger
            'messenger_messenger_home': "Messenger inbox",
            'messenger_story': "Messenger Stories",
            
            # Audience Network
            'audience_network_classic': "Audience Network native, banner and interstitial",
            'audience_network_rewarded_video': "Audience Network rewarded videos",
        }
        
        placements = []
        
        # Helper to safely map platform + position
        def get_label(platform, position):
             key = f"{platform}_{position}"
             # Fallback to a readable title format if not in map
             return PLACEMENT_MAP.get(key, f"{platform.title()} {position.replace('_', ' ').title()}")

        # Facebook
        if targeting.get('facebook_positions'):
            placements.extend([get_label('facebook', pos) for pos in targeting.get('facebook_positions')])
            
        # Instagram
        if targeting.get('instagram_positions'):
            placements.extend([get_label('instagram', pos) for pos in targeting.get('instagram_positions')])
            
        # Audience Network
        if targeting.get('audience_network_positions'):
            placements.extend([get_label('audience_network', pos) for pos in targeting.get('audience_network_positions')])
            
        # Messenger
        if targeting.get('messenger_positions'):
            placements.extend([get_label('messenger', pos) for pos in targeting.get('messenger_positions')])
            
        # Fallback if publisher_platforms exists but no specific positions (e.g. "All Facebook")
        if not placements and platforms:
             return [f"All {p.title()} Placements" for p in platforms]
             
        if not placements and not platforms:
            return "Automatic / Advantage+"
            
        return placements

    def get_ad_sets(self, campaign_id):
        fields = [
            AdSet.Field.id,
            AdSet.Field.name,
            AdSet.Field.destination_type,
            AdSet.Field.start_time,
            AdSet.Field.end_time,
            AdSet.Field.targeting,
            AdSet.Field.promoted_object,
            AdSet.Field.optimization_goal,
            AdSet.Field.adset_schedule,
            'status',
            'effective_status',
        ]

        try:
            campaign = Campaign(campaign_id)
            ad_sets = campaign.get_ad_sets(fields=fields)
            results = []

            for ad_set in ad_sets:
                # Ensure targeting is a dict if it exists, processing via export_all_data if it's an object
                targeting_obj = ad_set.get('targeting')
                targeting = targeting_obj.export_all_data() if hasattr(targeting_obj, 'export_all_data') else (targeting_obj or {})

                results.append({
                    "id": ad_set.get('id'),
                    "name": ad_set.get('name'),
                    "status": ad_set.get('effective_status') or ad_set.get('status'),
                    "conversion_location": ad_set.get('destination_type'),
                    "performance_goal": ad_set.get('optimization_goal'),
                    "start_date": self._format_date(ad_set.get('start_time')),
                    "end_date": self._format_date(ad_set.get('end_time')),
                    "start_time_raw": ad_set.get('start_time'),
                    "end_time_raw": ad_set.get('end_time'),
                    "ad_schedule": ad_set.get('adset_schedule'),
                    # Use the exported dict for targeting fields
                    "geo_targeting": self._format_location(targeting.get('geo_locations')),
                    "interest_targeting": targeting.get('interests'),
                    "age_targeting": f"{targeting.get('age_min')} - {targeting.get('age_max')}",
                    "gender_targeting": targeting.get('genders') or "All",
                    "targeted_placements": self._format_placements(targeting),
                })
            return results
        except Exception as e:
            print(f"Error fetching ad sets for campaign {campaign_id}: {e}")
            return self._error_payload(e, "Failed to fetch ad sets")

    def get_ads(self, campaign_id):
        # Use strings for fields that might not be in the SDK constants
        fields = [
            Ad.Field.id,
            Ad.Field.name,
            Ad.Field.creative,
            Ad.Field.adset_id,
            'tracking_specs', # Use string to avoid AttributeError if SDK is old
        ]

        creative_fields = [
            AdCreative.Field.title,
            AdCreative.Field.body,
            AdCreative.Field.object_story_spec,
            'asset_feed_spec',
            AdCreative.Field.call_to_action_type,
            AdCreative.Field.image_url,
            AdCreative.Field.thumbnail_url,
            AdCreative.Field.video_id,
            'effective_instagram_media_id',
            'degrees_of_freedom_spec',
        ]

        try:
            campaign = Campaign(campaign_id)
            ads = list(campaign.get_ads(fields=fields))

            # --- Batch fetch all creatives (chunked to respect Meta's 50-request batch limit) ---
            BATCH_SIZE = 50
            creative_ids = [ad.get('creative', {}).get('id') for ad in ads if ad.get('creative', {}).get('id')]
            creative_raw = {}  # creative_id -> raw dict

            if creative_ids:
                api = FacebookAdsApi.get_default_api()

                def make_creative_cb(cid):
                    def cb(response):
                        creative_raw[cid] = response.json()
                    return cb

                def make_creative_err_cb(cid):
                    def cb(response):
                        print(f"Batch creative fetch error for {cid}: {response.json()}")
                        creative_raw[cid] = {}
                    return cb

                for i in range(0, len(creative_ids), BATCH_SIZE):
                    chunk = creative_ids[i:i + BATCH_SIZE]
                    batch = api.new_batch()
                    for cid in chunk:
                        AdCreative(cid).api_get(
                            fields=creative_fields,
                            batch=batch,
                            success=make_creative_cb(cid),
                            failure=make_creative_err_cb(cid),
                        )
                    batch.execute()

            # --- Batch fetch all videos (chunked to respect Meta's 50-request batch limit) ---
            video_ids = list({
                raw.get('video_id')
                for raw in creative_raw.values()
                if raw.get('video_id')
            })
            video_raw = {}  # video_id -> (source, permalink, thumbnail)

            if video_ids:
                api = FacebookAdsApi.get_default_api()

                def make_video_cb(vid):
                    def cb(response):
                        data = response.json()
                        permalink = data.get('permalink_url')
                        if permalink and isinstance(permalink, str) and permalink.startswith('/'):
                            permalink = f"https://www.facebook.com{permalink}"
                        thumbnail_url = None
                        thumbnails = data.get('thumbnails', {}).get('data', [])
                        if thumbnails:
                            preferred = next((t for t in thumbnails if t.get('is_preferred')), None)
                            thumbnail_url = (preferred or thumbnails[0]).get('uri')
                        video_raw[vid] = (data.get('source'), permalink, thumbnail_url)
                    return cb

                def make_video_err_cb(vid):
                    def cb(response):
                        print(f"Batch video fetch error for {vid}: {response.json()}")
                        video_raw[vid] = (None, None, None)
                    return cb

                for i in range(0, len(video_ids), BATCH_SIZE):
                    chunk = video_ids[i:i + BATCH_SIZE]
                    batch = api.new_batch()
                    for vid in chunk:
                        AdVideo(vid).api_get(
                            fields=['source', 'permalink_url', 'thumbnails'],
                            batch=batch,
                            success=make_video_cb(vid),
                            failure=make_video_err_cb(vid),
                        )
                    batch.execute()

            # --- Process each ad using the pre-fetched data ---
            results = []
            for ad in ads:
                creative_id = ad.get('creative', {}).get('id')
                raw = creative_raw.get(creative_id, {}) if creative_id else {}
                creative_details = self._parse_creative(raw, video_raw) if raw else {}

                # Extract Pixel ID from tracking_specs
                pixel_id = "N/A"
                if ad.get('tracking_specs'):
                    for spec in ad.get('tracking_specs'):
                        if spec.get('action.type') == ['offsite_conversion']:
                            pixel_id = spec.get('application')
                            break
                        if 'application' in spec and 'offsite_conversion' in str(spec.get('action.type')):
                            pixel_id = spec.get('application')

                results.append({
                    "id": ad.get('id'),
                    "name": ad.get('name'),
                    "ad_set_id": ad.get('adset_id'),
                    "pixel_id": pixel_id,
                    **creative_details
                })
            return results
        except Exception as e:
            print(f"Error fetching ads for campaign {campaign_id}: {e}")
            return self._error_payload(e, "Failed to fetch ads")

    def _resolve_identity_name(self, object_id, type_hint='page'):
        if not object_id:
            return None

        cache_key = f"{type_hint}:{object_id}"
        if cache_key in self.identity_cache:
            return self.identity_cache[cache_key]
            
        try:
            if type_hint == 'instagram':
                endpoint = f"https://graph.facebook.com/v24.0/{object_id}"
                response = requests.get(
                    endpoint,
                    params={"fields": "username,name", "access_token": self.access_token},
                    timeout=20,
                )
                if response.ok:
                    payload = response.json()
                    name = payload.get('username') or payload.get('name')
                    if name:
                        self.identity_cache[cache_key] = name
                        return name

            # Generic node fetch to be flexible
            # For Pages: name. For IG Users: username.
            node = Page(object_id).api_get(fields=['name', 'username'])
            name = node.get('name') or node.get('username') or object_id
            self.identity_cache[cache_key] = name
            return name
        except Exception:
            # Fallback if permission issues or not found
            return object_id

    @staticmethod
    def _looks_like_id(value):
        if value is None:
            return False
        return str(value).strip().isdigit()

    @staticmethod
    def _preferred_ig_label(node):
        if not isinstance(node, dict):
            return None
        return node.get("username") or node.get("name")

    def _get_page_connected_instagram(self, page_id):
        if not page_id:
            return None
        page_id = str(page_id)
        if page_id in self.page_instagram_cache:
            return self.page_instagram_cache[page_id]
        try:
            page_endpoint = f"https://graph.facebook.com/v24.0/{page_id}"
            page_response = requests.get(
                page_endpoint,
                params={
                    "fields": (
                        "connected_instagram_account{id,username,name},"
                        "instagram_business_account{id,username,name}"
                    ),
                    "access_token": self.access_token,
                },
                timeout=20,
            )
            best = None
            if page_response.ok:
                payload = page_response.json() or {}
                candidates = [
                    payload.get("instagram_business_account"),
                    payload.get("connected_instagram_account"),
                ]
                for candidate in candidates:
                    if not isinstance(candidate, dict):
                        continue
                    label = self._preferred_ig_label(candidate)
                    if label and not self._looks_like_id(label):
                        best = candidate
                        break
                    if candidate.get("id") and best is None:
                        best = candidate

            self.page_instagram_cache[page_id] = best if isinstance(best, dict) else None
            return self.page_instagram_cache[page_id]
        except Exception:
            self.page_instagram_cache[page_id] = None
            return None

    def _get_instagram_username_from_media(self, media_id):
        media_id = str(media_id or "").strip()
        if not media_id:
            return None
        if media_id in self.instagram_media_username_cache:
            return self.instagram_media_username_cache[media_id]
        endpoint = f"https://graph.facebook.com/v24.0/{media_id}"
        username = None
        try:
            response = requests.get(
                endpoint,
                params={"fields": "username", "access_token": self.access_token},
                timeout=20,
            )
            if response.ok:
                username = (response.json() or {}).get("username")
                if username and self._looks_like_id(username):
                    username = None
        except Exception:
            username = None
        self.instagram_media_username_cache[media_id] = username
        return username

    def _resolve_instagram_name(self, instagram_id=None, page_id=None, media_id=None):
        instagram_id = str(instagram_id) if instagram_id else None
        page_id = str(page_id) if page_id else None

        if instagram_id:
            direct_name = self._resolve_identity_name(instagram_id, 'instagram')
            if direct_name and direct_name != instagram_id and not self._looks_like_id(direct_name):
                return direct_name

        connected = self._get_page_connected_instagram(page_id) if page_id else None
        if isinstance(connected, dict):
            connected_name = self._preferred_ig_label(connected) or connected.get("id")
            connected_id = connected.get("id")
            if connected_name and not self._looks_like_id(connected_name):
                if connected_id:
                    self.identity_cache[f"instagram:{connected_id}"] = connected_name
                if instagram_id:
                    self.identity_cache[f"instagram:{instagram_id}"] = connected_name
                return connected_name

        media_username = self._get_instagram_username_from_media(media_id)
        if media_username:
            if instagram_id:
                self.identity_cache[f"instagram:{instagram_id}"] = media_username
            return media_username

        return instagram_id or "N/A"

    def _parse_creative(self, creative, video_raw=None):
        """Process a raw creative dict (from batch or SDK) into the standard output shape.
        video_raw: optional dict of video_id -> (source_url, permalink_url, thumbnail_url)
        """
        if video_raw is None:
            video_raw = {}

        story_spec = creative.get('object_story_spec') or {}
        link_data = story_spec.get('link_data') or {}
        video_data = story_spec.get('video_data') or {}
        photo_data = story_spec.get('photo_data') or {}
        asset_feed = creative.get('asset_feed_spec') or {}

        # --- Identity ---
        page_id = story_spec.get('page_id')
        page_name = self._resolve_identity_name(page_id, 'page') if page_id else "N/A"

        instagram_id = (
            creative.get('instagram_actor_id') or
            story_spec.get('instagram_actor_id') or
            story_spec.get('instagram_user_id') or
            link_data.get('instagram_actor_id') or
            photo_data.get('instagram_actor_id') or
            video_data.get('instagram_actor_id')
        )
        effective_instagram_media_id = creative.get('effective_instagram_media_id')
        instagram_handle = self._resolve_instagram_name(
            instagram_id=instagram_id,
            page_id=page_id,
            media_id=effective_instagram_media_id,
        )

        # --- Content Extraction ---
        headline = None
        primary_text = None
        description = None
        website_url = None
        display_link = None
        call_to_action = None
        image_url = None
        video_id = None
        video_url = None
        video_permalink_url = None
        video_thumbnail_url = None

        if link_data or video_data or photo_data:
            headline = creative.get('title') or link_data.get('name') or video_data.get('title')
            primary_text = creative.get('body') or link_data.get('message') or video_data.get('message')
            description = link_data.get('description') or link_data.get('caption')
            website_url = link_data.get('link') or video_data.get('call_to_action', {}).get('value', {}).get('link')
            display_link = link_data.get('display_url')
            call_to_action = creative.get('call_to_action_type') or link_data.get('call_to_action', {}).get('type')
            image_url = creative.get('image_url') or link_data.get('picture') or creative.get('thumbnail_url')
            video_id = creative.get('video_id') or video_data.get('video_id')

        if not headline and asset_feed:
            titles = asset_feed.get('titles', [])
            if titles: headline = titles[0].get('text')
            bodies = asset_feed.get('bodies', [])
            if bodies: primary_text = bodies[0].get('text')
            descriptions = asset_feed.get('descriptions', [])
            if descriptions: description = descriptions[0].get('text')
            images = asset_feed.get('images', [])
            if images: image_url = images[0].get('url')
            link_urls = asset_feed.get('link_urls', [])
            if link_urls: website_url = link_urls[0].get('website_url')
            ctas = asset_feed.get('call_to_action_types', [])
            if ctas: call_to_action = ctas[0]
            videos = asset_feed.get('videos', [])
            if not video_id and videos:
                video_id = videos[0].get('video_id')

        if video_id:
            if video_id in video_raw:
                video_url, video_permalink_url, video_thumbnail_url = video_raw[video_id]
            else:
                video_url, video_permalink_url, video_thumbnail_url = self._get_video_links(video_id)

        image_url = self._normalize_image_url(image_url) or video_thumbnail_url

        # --- Browser Add-ons ---
        browser_addons = []
        browser_addons_details = {}

        def add_browser_addon(name, details=None):
            if name and name not in browser_addons:
                browser_addons.append(name)
            if details:
                browser_addons_details[name.lower().replace(" ", "_")] = details

        call_ads_configuration = asset_feed.get('call_ads_configuration') if hasattr(asset_feed, 'get') else None
        if call_ads_configuration:
            add_browser_addon("Call", {
                "destination_type": call_ads_configuration.get('call_destination_type'),
                "phone_number": call_ads_configuration.get('phone_number'),
            })

        cta_value = link_data.get('call_to_action', {}).get('value', {}) if hasattr(link_data, 'get') else {}
        cta_type = (
            link_data.get('call_to_action', {}).get('type')
            or creative.get('call_to_action_type')
        ) if hasattr(link_data, 'get') else creative.get('call_to_action_type')

        lead_gen_form_id = cta_value.get('lead_gen_form_id') if hasattr(cta_value, 'get') else None
        if lead_gen_form_id:
            add_browser_addon("Instant Form", {"lead_gen_form_id": lead_gen_form_id})

        if isinstance(cta_type, str) and 'WHATSAPP' in cta_type.upper():
            add_browser_addon("WhatsApp")

        if hasattr(asset_feed, 'keys'):
            lower_keys = [key.lower() for key in asset_feed.keys()]
            if any('whatsapp' in key for key in lower_keys):
                add_browser_addon("WhatsApp")
            if any(('instant' in key and 'form' in key) or 'lead' in key for key in lower_keys):
                add_browser_addon("Instant Form")

        # --- Enhancements / Features ---
        explicit_opt_in_enhancements = []
        explicit_opt_out_count = 0
        implicit_enhancement_signals = []

        def add_explicit_opt_in(label):
            if label and label not in explicit_opt_in_enhancements:
                explicit_opt_in_enhancements.append(label)

        def add_implicit_signal(label):
            if label and label not in implicit_enhancement_signals:
                implicit_enhancement_signals.append(label)

        FEATURE_MAPPING = {
            'adapt_to_placement': 'Adapt To Placement',
            'add_text_overlay': 'Add Dynamic Overlays',
            'advantage_plus_creative': 'Advantage+ Creative',
            'creative_stickers': 'Creative Stickers',
            'description_automation': 'Description Automation',
            'enhance_cta': 'Enhance CTA',
            'image_animation': 'Image Animation',
            'image_touchups': 'Visual Touch Ups',
            'image_template': 'Image Templates (Overlays)',
            'image_templates': 'Image Templates (Overlays)',
            'image_background_gen': 'Gen AI Backgrounds',
            'image_brightness_and_contrast': 'Brightness & Contrast',
            'image_uncrop': 'Expand Image',
            'inline_comment': 'Relevant Comments',
            'media_type_automation': 'Dynamic Media',
            'music': 'Music',
            'music_generation': 'Music',
            'pac_relaxation': 'Flex Media',
            'product_extensions': 'Product Extensions',
            'replace_media_text': 'Replace Media Text',
            'reveal_details_over_time': 'Reveal Details Over Time',
            'standard_enhancements': 'Standard Enhancements',
            'text_optimizations': 'Text Optimizations',
            'text_translation': 'Text Translation',
            'video_auto_crop': 'Video Auto-Crop',
        }

        dof_spec = creative.get('degrees_of_freedom_spec') or {}
        features_spec = dof_spec.get('creative_features_spec')

        if features_spec:
            for feature, details in features_spec.items():
                enroll_status = details.get('enroll_status') if hasattr(details, 'get') else None
                if enroll_status == 'OPT_IN':
                    add_explicit_opt_in(FEATURE_MAPPING.get(feature, feature.replace('_', ' ').title()))
                elif enroll_status == 'OPT_OUT':
                    explicit_opt_out_count += 1

        media_automation = (
            photo_data.get('media_type_automation') or
            video_data.get('media_type_automation')
        )
        if isinstance(media_automation, str) and media_automation.upper() == 'OPT_IN':
            add_implicit_signal("Dynamic Media")

        audios = asset_feed.get('audios') if hasattr(asset_feed, 'get') else None
        if audios:
            add_implicit_signal("Music")

        if asset_feed:
            ad_formats = asset_feed.get('ad_formats', [])
            opt_type = asset_feed.get('optimization_type')
            if 'AUTOMATIC_FORMAT' in ad_formats:
                add_implicit_signal("Advantage+ Creative")
            if opt_type == 'PLACEMENT':
                add_implicit_signal("Flex Media")

        if explicit_opt_in_enhancements:
            enhancements_str = f"On: {', '.join(explicit_opt_in_enhancements)}"
        elif features_spec and explicit_opt_out_count > 0:
            enhancements_str = "Off (Explicitly OPT_OUT)"
        elif implicit_enhancement_signals:
            enhancements_str = f"Possibly On (Implicit): {', '.join(implicit_enhancement_signals)}"
        else:
            enhancements_str = "Unknown"

        return {
            "headline": headline,
            "primary_text": primary_text,
            "description": description,
            "website_url": website_url,
            "display_link": display_link,
            "call_to_action": call_to_action,
            "image_url": image_url,
            "video_id": video_id,
            "video_url": video_url,
            "video_permalink_url": video_permalink_url,
            "video_thumbnail_url": video_thumbnail_url,
            "page_name": page_name,
            "instagram_handle": instagram_handle,
            "enhancements": enhancements_str,
            "browser_addons_enabled": bool(browser_addons),
            "browser_addons": browser_addons,
            "browser_addons_details": browser_addons_details,
        }

    def _get_creative_details(self, creative_id):
        # Use strings for newer/specific fields to ensure safety
        fields = [
            AdCreative.Field.title,
            AdCreative.Field.body,
            AdCreative.Field.object_story_spec,
            'asset_feed_spec', # For dynamic/Advantage+
            AdCreative.Field.call_to_action_type,
            AdCreative.Field.image_url,
            AdCreative.Field.thumbnail_url,
            AdCreative.Field.video_id,
            'effective_instagram_media_id',
            # 'instagram_actor_id', # Removed to avoid warning/error - check story_spec instead
            'degrees_of_freedom_spec', # Enhancements info
            # 'creative_features_spec', # Caused 400 Error - Access via dof_spec if present
        ]
        
        try:
            creative = AdCreative(creative_id).api_get(fields=fields)
            
            # Helper to extract data from various structures
            story_spec = creative.get('object_story_spec', {})
            link_data = story_spec.get('link_data', {})
            video_data = story_spec.get('video_data', {})
            photo_data = story_spec.get('photo_data', {})
            asset_feed = creative.get('asset_feed_spec', {})
            
            # --- Identity ---
            # Page ID usually in story_spec
            page_id = story_spec.get('page_id')
            page_name = self._resolve_identity_name(page_id, 'page') if page_id else "N/A"
            
            # IG ID Search Strategy:
            # 1. Root level (instagram_actor_id)
            # 2. story_spec level (instagram_actor_id OR instagram_user_id)
            # 3. link_data / photo_data / video_data level
            instagram_id = (
                creative.get('instagram_actor_id') or 
                story_spec.get('instagram_actor_id') or 
                story_spec.get('instagram_user_id') or 
                link_data.get('instagram_actor_id') or 
                photo_data.get('instagram_actor_id') or 
                video_data.get('instagram_actor_id')
            )
            effective_instagram_media_id = creative.get('effective_instagram_media_id')
            instagram_handle = self._resolve_instagram_name(
                instagram_id=instagram_id,
                page_id=page_id,
                media_id=effective_instagram_media_id,
            )
            
            # --- Content Extraction ---
            headline = None
            primary_text = None
            description = None
            website_url = None
            display_link = None
            call_to_action = None
            image_url = None
            video_id = None
            video_url = None
            video_permalink_url = None
            video_thumbnail_url = None
            
            # Try Standard (Object Story Spec) first
            if link_data or video_data or photo_data:
                headline = creative.get('title') or link_data.get('name') or video_data.get('title')
                primary_text = creative.get('body') or link_data.get('message') or video_data.get('message')
                description = link_data.get('description') or link_data.get('caption')
                website_url = link_data.get('link') or video_data.get('call_to_action', {}).get('value', {}).get('link')
                display_link = link_data.get('display_url')
                call_to_action = creative.get('call_to_action_type') or link_data.get('call_to_action', {}).get('type')
                image_url = creative.get('image_url') or link_data.get('picture') or creative.get('thumbnail_url')
                video_id = creative.get('video_id') or video_data.get('video_id')

            # Try Asset Feed (Dynamic / Advantage+) if standard failed or to supplement
            if not headline and asset_feed:
                # asset_feed_spec has lists like 'titles', 'bodies', 'images', 'descriptions'
                # We'll take the first one of each as a representative sample
                
                titles = asset_feed.get('titles', [])
                if titles: headline = titles[0].get('text')
                
                bodies = asset_feed.get('bodies', [])
                if bodies: primary_text = bodies[0].get('text')
                
                descriptions = asset_feed.get('descriptions', [])
                if descriptions: description = descriptions[0].get('text')
                
                # Images / Videos
                images = asset_feed.get('images', [])
                if images: image_url = images[0].get('url')
                
                # Links
                link_urls = asset_feed.get('link_urls', [])
                if link_urls: website_url = link_urls[0].get('website_url')
                
                # CTA
                ctas = asset_feed.get('call_to_action_types', [])
                if ctas: call_to_action = ctas[0]

                # Asset feeds may include video ids on the "videos" list.
                videos = asset_feed.get('videos', [])
                if not video_id and videos:
                    video_id = videos[0].get('video_id')

            if video_id:
                video_url, video_permalink_url, video_thumbnail_url = self._get_video_links(video_id)

            image_url = self._normalize_image_url(image_url) or video_thumbnail_url
                
            # --- Browser Add-ons ---
            browser_addons = []
            browser_addons_details = {}

            def add_browser_addon(name, details=None):
                if name and name not in browser_addons:
                    browser_addons.append(name)
                if details:
                    browser_addons_details[name.lower().replace(" ", "_")] = details

            # Call browser add-on is exposed via asset_feed_spec.call_ads_configuration.
            call_ads_configuration = asset_feed.get('call_ads_configuration') if hasattr(asset_feed, 'get') else None
            if call_ads_configuration:
                phone_number = call_ads_configuration.get('phone_number')
                destination_type = call_ads_configuration.get('call_destination_type')
                add_browser_addon("Call", {
                    "destination_type": destination_type,
                    "phone_number": phone_number,
                })

            # Some browser add-ons are encoded in CTA value fields on object_story_spec.link_data.
            cta_value = link_data.get('call_to_action', {}).get('value', {}) if hasattr(link_data, 'get') else {}
            cta_type = (
                link_data.get('call_to_action', {}).get('type')
                or creative.get('call_to_action_type')
            ) if hasattr(link_data, 'get') else creative.get('call_to_action_type')

            lead_gen_form_id = cta_value.get('lead_gen_form_id') if hasattr(cta_value, 'get') else None
            if lead_gen_form_id:
                add_browser_addon("Instant Form", {
                    "lead_gen_form_id": lead_gen_form_id,
                })

            if isinstance(cta_type, str) and 'WHATSAPP' in cta_type.upper():
                add_browser_addon("WhatsApp")

            # Heuristic fallbacks for other add-ons where naming may vary by objective/ad type.
            if hasattr(asset_feed, 'keys'):
                lower_keys = [key.lower() for key in asset_feed.keys()]
                if any('whatsapp' in key for key in lower_keys):
                    add_browser_addon("WhatsApp")
                if any(('instant' in key and 'form' in key) or 'lead' in key for key in lower_keys):
                    add_browser_addon("Instant Form")

            # --- Enhancements / Features ---
            explicit_opt_in_enhancements = []
            explicit_opt_out_count = 0
            implicit_enhancement_signals = []

            def add_explicit_opt_in(label):
                if label and label not in explicit_opt_in_enhancements:
                    explicit_opt_in_enhancements.append(label)

            def add_implicit_signal(label):
                if label and label not in implicit_enhancement_signals:
                    implicit_enhancement_signals.append(label)
            
            # Mapping based on Meta Docs
            FEATURE_MAPPING = {
                'adapt_to_placement': 'Adapt To Placement',
                'add_text_overlay': 'Add Dynamic Overlays',
                'advantage_plus_creative': 'Advantage+ Creative',
                'creative_stickers': 'Creative Stickers',
                'description_automation': 'Description Automation',
                'enhance_cta': 'Enhance CTA',
                'image_animation': 'Image Animation',
                'image_touchups': 'Visual Touch Ups',
                'image_template': 'Image Templates (Overlays)',
                'image_templates': 'Image Templates (Overlays)',
                'image_background_gen': 'Gen AI Backgrounds',
                'image_brightness_and_contrast': 'Brightness & Contrast',
                'image_uncrop': 'Expand Image',
                'inline_comment': 'Relevant Comments',
                'media_type_automation': 'Dynamic Media',
                'music': 'Music',
                'music_generation': 'Music',
                'pac_relaxation': 'Flex Media',
                'product_extensions': 'Product Extensions',
                'replace_media_text': 'Replace Media Text',
                'reveal_details_over_time': 'Reveal Details Over Time',
                'standard_enhancements': 'Standard Enhancements',
                'text_optimizations': 'Text Optimizations',
                'text_translation': 'Text Translation',
                'video_auto_crop': 'Video Auto-Crop',
            }
            
            # 1. Check creative_features_spec (Inside degrees_of_freedom_spec)
            # Root fetch failed for user, so rely on nested spec
            dof_spec = creative.get('degrees_of_freedom_spec') or {}
            features_spec = dof_spec.get('creative_features_spec')
            
            if features_spec:
                for feature, details in features_spec.items():
                    enroll_status = details.get('enroll_status') if hasattr(details, 'get') else None
                    if enroll_status == 'OPT_IN':
                        label = FEATURE_MAPPING.get(feature, feature.replace('_', ' ').title())
                        add_explicit_opt_in(label)
                    elif enroll_status == 'OPT_OUT':
                        explicit_opt_out_count += 1
            
            # 2. Check Dynamic Media (media_type_automation) in story data
            # Check in photo_data or video_data. The API can return either OPT_IN or opt_in.
            media_automation = (
                photo_data.get('media_type_automation') or 
                video_data.get('media_type_automation')
            )
            if isinstance(media_automation, str) and media_automation.upper() == 'OPT_IN':
                 add_implicit_signal("Dynamic Media")

            # 3. Music can be enabled via asset_feed_spec.audios
            audios = asset_feed.get('audios') if hasattr(asset_feed, 'get') else None
            if audios:
                add_implicit_signal("Music")
            
            # 4. Check Asset Feed Spec (Advantage+ Creative)
            if asset_feed:
                ad_formats = asset_feed.get('ad_formats', [])
                opt_type = asset_feed.get('optimization_type')
                
                # If AUTOMATIC_FORMAT is present, it means "All Optimizations Active"
                # But user wants specific flags. We can infer them based on typical Advantage+ behavior
                # or check if specific assets are provided that trigger them.
                
                if 'AUTOMATIC_FORMAT' in ad_formats:
                    add_implicit_signal("Advantage+ Creative")
                
                # Check Optimization Type specifically (can coexist with Automatic Format)
                if opt_type == 'PLACEMENT':
                    add_implicit_signal("Flex Media")

            # Classification rules for QA:
            # - On: any explicit OPT_IN feature.
            # - Off: feature spec exists and all returned features are explicitly OPT_OUT.
            # - Possibly On (Implicit): no explicit feature spec, but dynamic/placement signals exist.
            # - Unknown: no explicit or implicit signal.
            if explicit_opt_in_enhancements:
                enhancements_str = f"On: {', '.join(explicit_opt_in_enhancements)}"
            elif features_spec and explicit_opt_out_count > 0:
                enhancements_str = "Off (Explicitly OPT_OUT)"
            elif implicit_enhancement_signals:
                enhancements_str = f"Possibly On (Implicit): {', '.join(implicit_enhancement_signals)}"
            else:
                enhancements_str = "Unknown"

            return {
                "headline": headline,
                "primary_text": primary_text,
                "description": description,
                "website_url": website_url,
                "display_link": display_link,
                "call_to_action": call_to_action,
                "image_url": image_url,
                "video_id": video_id,
                "video_url": video_url,
                "video_permalink_url": video_permalink_url,
                "video_thumbnail_url": video_thumbnail_url,
                "page_name": page_name,
                "instagram_handle": instagram_handle,
                "enhancements": enhancements_str,
                "browser_addons_enabled": bool(browser_addons),
                "browser_addons": browser_addons,
                "browser_addons_details": browser_addons_details,
            }
        except Exception as e:
            print(f"Error fetching looking up creative {creative_id}: {e}")
            return {}

    def _get_video_links(self, video_id):
        try:
            video = AdVideo(video_id).api_get(fields=['source', 'permalink_url', 'thumbnails'])
            permalink = video.get('permalink_url')
            if permalink and isinstance(permalink, str) and permalink.startswith('/'):
                permalink = f"https://www.facebook.com{permalink}"

            thumbnail_url = None
            thumbnails = video.get('thumbnails', {}).get('data', [])
            if thumbnails:
                preferred = next((thumb for thumb in thumbnails if thumb.get('is_preferred')), None)
                thumbnail_url = (preferred or thumbnails[0]).get('uri')

            return video.get('source'), permalink, thumbnail_url
        except Exception as e:
            print(f"Error fetching video links for {video_id}: {e}")
            return None, None, None
