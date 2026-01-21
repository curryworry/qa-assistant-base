from facebook_business.api import FacebookAdsApi
from facebook_business.adobjects.campaign import Campaign
from facebook_business.adobjects.adset import AdSet
from facebook_business.adobjects.ad import Ad
import os

class MetaClient:
    def __init__(self, access_token=None, app_id=None, app_secret=None):
        self.access_token = access_token or os.getenv('ACCESS_TOKEN')
        self.app_id = app_id or os.getenv('META_APP_ID')
        self.app_secret = app_secret or os.getenv('META_APP_SECRET')
        
        if not self.access_token:
            raise ValueError("Access Token is required")
            
        FacebookAdsApi.init(self.app_id, self.app_secret, self.access_token)

    def get_campaign_details(self, campaign_id):
        fields = [
            Campaign.Field.id,
            Campaign.Field.name,
            Campaign.Field.objective,
            Campaign.Field.buying_type,
            Campaign.Field.daily_budget,
            Campaign.Field.lifetime_budget,
            Campaign.Field.bid_strategy,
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
            }
        except Exception as e:
            print(f"Error fetching campaign {campaign_id}: {e}")
            return {"error": str(e)}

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
                    "conversion_location": ad_set.get('destination_type'), 
                    "performance_goal": ad_set.get('optimization_goal'),
                    "start_date": self._format_date(ad_set.get('start_time')),
                    "end_date": self._format_date(ad_set.get('end_time')),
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
            return []

    def get_ads(self, campaign_id):
        fields = [
            Ad.Field.id,
            Ad.Field.name,
            Ad.Field.creative,
            Ad.Field.adset_id, # Link to Ad Set
        ]
        
        try:
            campaign = Campaign(campaign_id)
            ads = campaign.get_ads(fields=fields)
            
            results = []
            for ad in ads:
                creative_id = ad.get('creative', {}).get('id')
                creative_details = self._get_creative_details(creative_id) if creative_id else {}
                
                results.append({
                    "id": ad.get('id'),
                    "name": ad.get('name'),
                    "ad_set_id": ad.get('adset_id'),
                    **creative_details
                })
            return results
        except Exception as e:
            print(f"Error fetching ads for campaign {campaign_id}: {e}")
            return []

    def _get_creative_details(self, creative_id):
        from facebook_business.adobjects.adcreative import AdCreative
        
        fields = [
            AdCreative.Field.title,
            AdCreative.Field.body,
            AdCreative.Field.object_story_spec,
            AdCreative.Field.asset_feed_spec, # For dynamic implementations
            AdCreative.Field.call_to_action_type,
            AdCreative.Field.image_url,
            AdCreative.Field.thumbnail_url,
            AdCreative.Field.video_id, # If video
        ]
        
        try:
            creative = AdCreative(creative_id).api_get(fields=fields)
            
            # Helper to extract data from various structures
            story_spec = creative.get('object_story_spec', {})
            link_data = story_spec.get('link_data', {})
            video_data = story_spec.get('video_data', {})
            photo_data = story_spec.get('photo_data', {})
            
            # Standard Creative extraction
            headline = creative.get('title') or link_data.get('name') or video_data.get('title')
            primary_text = creative.get('body') or link_data.get('message') or video_data.get('message')
            description = link_data.get('description') or link_data.get('caption')
            website_url = link_data.get('link') or video_data.get('call_to_action', {}).get('value', {}).get('link')
            display_link = link_data.get('display_url')
            call_to_action = creative.get('call_to_action_type') or link_data.get('call_to_action', {}).get('type')
            
            image_url = creative.get('image_url') or link_data.get('picture') or creative.get('thumbnail_url')
            
            # Return flat dictionary
            return {
                "headline": headline,
                "primary_text": primary_text,
                "description": description,
                "website_url": website_url,
                "display_link": display_link,
                "call_to_action": call_to_action,
                "image_url": image_url,
                # "asset_feed_spec": creative.get('asset_feed_spec') # Raw dump for complex dynamic ads if needed
            }
        except Exception as e:
            print(f"Error fetching creative {creative_id}: {e}")
            return {}
