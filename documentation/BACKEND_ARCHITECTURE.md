
# Backend Architecture Documentation

This document explains the architecture, reasoning, and implementation details of the Python backend for the Meta Ads QA Assistant.

## Key Files

### `app.py` (Flask Server)
-   **Role**: Entry point for the backend API.
-   **Functionality**:
    -   Initializes the `MetaClient`.
    -   Exposes a single endpoint `GET /api/report/<campaign_id>` to fetch all necessary data.
    -   Handles CORS to allow requests from the frontend (running on a different port during dev).
-   **Reasoning**: Flask was chosen for its simplicity and Python's robust `facebook-business` SDK. A single endpoint simplifies frontend data fetching logic (one call vs. multiple chained calls).

### `meta_client.py` (Core Logic)
This file contains the `MetaClient` class, which handles all interactions with the Meta Marketing API. It is the sophisticated "brain" of the backend.

#### `get_campaign_details(campaign_id)`
-   **Purpose**: Fetches top-level campaign settings.
-   **Key Considerations**:
    -   **Budget Normalization**: Meta returns budgets in basic currency units (cents). We divide by 100 to display dollars (`budget_amount = raw_budget / 100`) for QA readability.
    -   **Buying Type & Objective**: Direct fetch.

#### `get_ad_sets(campaign_id)`
-   **Purpose**: Fetches Ad Sets and transforms their settings into readable formats.
-   **Reasoning for Granularity**: We fetch specific fields like `targeting`, `promoted_object`, `start_time` instead of `fields='*'` to optimize payload size and handle specific nested structures.
-   **Key Transformations**:
    -   **Date Formatting (`_format_date`)**: Meta returns ISO 8601 strings. We convert them to `MMM DD YYYY, HH:MM AM/PM` to match human expectations.
    -   **Location Targeting (`_format_location`)**: Meta's `geo_locations` is a nested JSON object (cities, regions, custom_locations). Our helper function flattens this into a list of readable strings (e.g., "New York, NY + 25mi").
    -   **Placements (`_format_placements`)**: Meta API returns internal keys like `facebook_feed` or `instagram_stream`. We map these to user-friendly names ("Facebook Feed", "Instagram Feed") using a `PLACEMENT_MAP` dictionary. This is vital for QA as clients use the UI names, not API keys.
    -   **Targeting**: Extracts age, gender, and detailed interest targeting into readable summaries.

#### `get_ads(campaign_id)`
-   **Purpose**: Fetches Ads and, crucially, their Creative details.
-   **Reasoning**: Ad QA is critical. We need to verify the *actual* creative being served.
-   **Key Complexity - Adv+ / Dynamic Creatives**:
    -   **Identity Resolution**: We fetch Page names and Instagram handles. For Instagram, we fallback to Actor IDs if handles aren't directly available, or resolve them via the `Page` node API if needed.
    -   **Enhancements Detection (`_get_creative_details`)**: This is the most complex part.
        -   **Reasoning**: "Advantage+ Creative" applies automatic enhancements (music, brightness, cropping). Ads Manager shows these as "Standard Enhancements: On". The API exposes this deeply nested in `degrees_of_freedom_spec` -> `creative_features_spec`.
        -   **Logic**: we iterate through `creative_features_spec`, identifying `enroll_status: OPT_IN` features. We map cryptic keys (e.g., `standard_enhancements`, `image_touchups`) to UI names.
    -   **Asset Feed vs. Object Story Spec**:
        -   **Standard Ads**: Use `object_story_spec`.
        -   **Dynamic / Advantage+**: Use `asset_feed_spec`. The code checks both to ensure robust extraction regardless of ad format.
    -   **Pixel ID**: Extracted from `tracking_specs` -> `application` field in `offsite_conversion` actions.

## Data Normalization Philosophy
The backend acts as a **Facade**. The raw Meta API is complex, deeply nested, and uses internal identifiers. The backend's job is to:
1.  **Flatten**: Reduce nesting depth.
2.  **Translate**: API Keys -> Human Readable Text.
3.  **Sanitize**: Handle missing keys safely (`.get()` with defaults) to prevent crashes on "draft" or incomplete ads.

This ensures the Frontend remains "dumb" - it just displays the clean strings it receives.
