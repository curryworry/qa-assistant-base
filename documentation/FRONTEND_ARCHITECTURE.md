
# Frontend Architecture Documentation

This document outlines the architecture, component structure, and implementation details of the React frontend for the Meta Ads QA Assistant.

## Key Files

### `src/App.jsx` (Main Container)
-   **Role**: Application root and state manager.
-   **Functionality**:
    -   **State**: Manages `campaignId` (input), `reportData` (API response), `loading` (spinner state), and `error` (failure messages).
    -   **API Integration**: Fetches data from the Flask backend (`/api/report/<id>`) using native `fetch`.
    -   **User Feedback**: Displays loading text ("Analyzing...") and error messages directly in the UI.
-   **Reasoning**: Keep logic simple. No Redux or complex state management needed for a single-view application.

### `src/components/CampaignReport.jsx` (Display Component)
-   **Role**: Renders the fetched campaign data in a structured, readable format.
-   **Structure**:
    -   **Campaign Section**: Top-level summary (Buying Type, Objective, Budget).
    -   **Ad Sets Section**: List of Ad Sets.
        -   **Targeting Detail**: We specifically break out targeting into "Demographics", "Locations", "Interests", and "Placements" grids for quick scanning. This matches the QA workflow where auditors verify specific granular settings.
    -   **Ads Section**: List of Ads.
        -   **Visual Preview**: Renders `image_url` if available to confirm creative.
        -   **Identity Verification**: Explicitly shows Page Name and Instagram Handle to catch identity mix-ups.
        -   **Pixel & Enhancements**: Highlights technical setup details often missed in Ads Manager's default view.
-   **Design Decision**: A clean, single-page scrollable report allows auditors to verify everything in one pass without clicking through multiple tabs (unlike Ads Manager).

### Styling (`App.css`, `index.css`)
-   **Approach**: Pure CSS.
-   **Key Styles**:
    -   **Responsiveness**: Uses flexbox/grid layouts (`.grid`, `.card`) to adapt to screen sizes.
    -   **Clarity**: High contrast text, clear section headers (`h2`, `h3`), and card-based layout to separate distinct entities (Ad Sets, Ads).
    -   **Modularity**: Scoped classes where possible.

## Data Flow
1.  **User Input**: User types Campaign ID -> `App.jsx`.
2.  **Fetch**: `App.jsx` calls Python Backend.
3.  **Render**: Backend returns normalized JSON -> `App.jsx` updates state -> `CampaignReport.jsx` receives `data` prop and renders.

## Error Handling
-   **API Errors**: If the backend returns a 400/500 (e.g., invalid ID, token error), the frontend displays the error message returned by the JSON response, ensuring the user knows *why* it failed (not just "Something went wrong").
-   **Empty Data**: Components check for existence (`if (!data) return null`) to prevent crashes during loading or failed requests.
