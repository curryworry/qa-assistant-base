from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
import os

load_dotenv()

app = Flask(__name__)
CORS(app)

from meta_client import MetaClient

# Placeholder for client - will be initialized per request or globally if token is static
# Ideally pass token from frontend or headers, but for MVP we use env var
client = None
try:
    client = MetaClient()
except Exception as e:
    print(f"Warning: MetaClient not initialized (missing env vars?): {e}")

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "healthy", "message": "Backend is running"})

@app.route('/api/report/<campaign_id>', methods=['GET'])
def get_campaign_report(campaign_id):
    if not client:
        return jsonify({"error": "Meta Client not initialized. Check server logs/env vars."}), 500
        
    print(f"Fetching report for {campaign_id}...")
    
    # Fetch all data in parallel could be better, but sequential is fine for MVP
    campaign_data = client.get_campaign_details(campaign_id)
    if "error" in campaign_data:
        return jsonify(campaign_data), 400
        
    ad_sets = client.get_ad_sets(campaign_id)
    ads = client.get_ads(campaign_id)
    warnings = {}

    if isinstance(ad_sets, dict) and ad_sets.get("error"):
        warnings["ad_sets"] = ad_sets
        ad_sets = []

    if isinstance(ads, dict) and ads.get("error"):
        warnings["ads"] = ads
        ads = []
    
    # Structure the response
    report = {
        "campaign": campaign_data,
        "ad_sets": ad_sets,
        "ads": ads,
        "warnings": warnings,
    }
    
    return jsonify(report)

if __name__ == '__main__':
    app.run(debug=True, port=5001)
