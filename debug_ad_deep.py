import os
import sys
from backend.meta_client import MetaClient
from dotenv import load_dotenv
import json

load_dotenv('backend/.env')

def deep_probe():
    print("--- Deep Probing Enhancement Fields ---")
    try:
        # Initialize Client to set up API session
        client = MetaClient()
        
        # User's Ad ID
        ad_id = '120239971110540306'
        
        from facebook_business.adobjects.ad import Ad
        from facebook_business.adobjects.adcreative import AdCreative
        
        # 1. Get Creative ID
        print(f"Fetching Ad {ad_id}...")
        ad = Ad(ad_id).api_get(fields=['creative'])
        creative_id = ad.get('creative', {}).get('id')
        print(f"Creative ID: {creative_id}")
        
        if not creative_id:
            print("No creative found.")
            return

        # 2. Check which Spec Type is Primary
        print("\n--- Identifying Ad Type ---")
        creative = AdCreative(creative_id).api_get(fields=['object_story_spec', 'asset_feed_spec'])
        
        oss = creative.get('object_story_spec')
        afs = creative.get('asset_feed_spec')
        
        if oss:
             print("Type: STANDARD AD (Uses object_story_spec)")
             print("Page ID:", oss.get('page_id'))
        
        if afs:
             print("Type: ADVANTAGE+ / DYNAMIC (Uses asset_feed_spec)")
             print("Root Keys:", afs.keys())
             ad_formats = afs.get('ad_formats')
             print("Ad Formats:", ad_formats)

        # 3. Check DoF Spec again in this context
        print("\n--- Spec Data Dump ---")
        creative_full = AdCreative(creative_id).api_get(fields=['degrees_of_freedom_spec'])
        dof = creative_full.get('degrees_of_freedom_spec')
        
        if dof:
             print("Degrees of Freedom Spec FOUND:")
             print(json.dumps(dof.export_all_data(), indent=2))
        else:
             print("Degrees of Freedom Spec: MISSING / NULL")
             if afs and 'AUTOMATIC_FORMAT' in afs.get('ad_formats', []):
                  print(">>> ANALYSIS: This is expected behavior for AUTOMATIC_FORMAT. The spec is implicit.")
             elif oss:
                  print(">>> ANALYSIS: Unexpected. Standard ads usually have this spec if enhancements are on.")

    except Exception as e:
        import traceback
        print(f"Error: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    deep_probe()
