import os
import sys
from backend.meta_client import MetaClient
from dotenv import load_dotenv
import json

load_dotenv('backend/.env')

def check_standard():
    print("--- Checking Standard Enhancements ---")
    try:
        # Initialize Client
        client = MetaClient()
        
        # Creative ID from previous debug
        creative_id = '1408599184256032' 
        
        from facebook_business.adobjects.adcreative import AdCreative
        
        # Try finding it in various locations
        fields = [
            'name',
            'degrees_of_freedom_spec',
            # 'creative_features_spec', # Caused 400 Error
        ]
        
        print(f"Fetching Creative {creative_id}...")
        creative = AdCreative(creative_id).api_get(fields=fields)
        
        # 1. Check Root
        cfs = creative.get('creative_features_spec')
        if cfs:
            print("Found Root 'creative_features_spec':")
            print(json.dumps(cfs, indent=2))
        else:
            print("Root 'creative_features_spec': None")
            
        # 2. Check Nested in DoF
        dof = creative.get('degrees_of_freedom_spec')
        if dof:
            nested_cfs = dof.get('creative_features_spec')
            if nested_cfs:
                 print("Found Nested 'creative_features_spec':")
                 print(json.dumps(nested_cfs, indent=2))
                 
                 # Check specific key
                 se = nested_cfs.get('standard_enhancements')
                 print(f"standard_enhancements value: {se}")
            else:
                 print("Nested 'creative_features_spec': None")
        else:
            print("degrees_of_freedom_spec: None")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_standard()
