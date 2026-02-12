import os
import sys
from backend.meta_client import MetaClient
from dotenv import load_dotenv

# Load env vars
load_dotenv('backend/.env')

def test_resolve():
    print("--- Debugging Enhancements ---")
    try:
        client = MetaClient()
        ad_id = '120240009114990306' 
        
        from facebook_business.adobjects.ad import Ad
        from facebook_business.adobjects.adcreative import AdCreative
        
        # 1. Get Creative ID
        ad = Ad(ad_id).api_get(fields=['creative'])
        creative_id = ad.get('creative', {}).get('id')
        print(f"Ad: {ad_id} -> Creative: {creative_id}")
        
        if creative_id:
            # 2. Dump Specs
            fields = ['degrees_of_freedom_spec', 'asset_feed_spec']
            creative = AdCreative(creative_id).api_get(fields=fields)
            
            dof_spec = creative.get('degrees_of_freedom_spec')
            asset_spec = creative.get('asset_feed_spec')
            
            import json
            if dof_spec:
                 print("\n--- Degrees of Freedom Spec ---")
                 print(json.dumps(dof_spec.export_all_data(), indent=2))
            else:
                 print("\nNo degrees_of_freedom_spec found.")
                 
            if asset_spec:
                 print("\n--- Asset Feed Spec ---")
                 # Asset feed can be huge, just print top keys or specific enhancement flags if known?
                 # Printing root keys for now
                 data = asset_spec.export_all_data()
                 print("Asset Feed Keys:", data.keys())
                 
                 if 'optimization_type' in data:
                     print("Optimization Type:", data['optimization_type'])
                 if 'ad_formats' in data:
                     print("Ad Formats:", data['ad_formats'])
                 if 'additional_data' in data:
                     print("Additional Data:", json.dumps(data['additional_data'], indent=2))
                 if 'asset_customization_rules' in data:
                      print("Rules (First 2):", json.dumps(data['asset_customization_rules'][:2], indent=2))
            else:
                 print("\nNo asset_feed_spec found.")

    except Exception as e:
        print(f"General Error: {e}")

if __name__ == "__main__":
    test_resolve()
