
# Meta Ads QA Assistant - Documentation

This directory contains comprehensive documentation for the Meta Ads QA Assistant project. It is designed to help AI agents and developers understand the codebase, reasoning, and architectural decisions.

## Documentation Index

- **[Backend Architecture](BACKEND_ARCHITECTURE.md)**: Detailed explanation of the Flask server, `MetaClient` logic, API endpoints, data normalization, and error handling.
- **[Frontend Architecture](FRONTEND_ARCHITECTURE.md)**: Overview of the React application, component structure, state management, and UI design choices.
- **[Meta API Guide](../META_API_GUIDE.md)**: Reference for the Meta Marketing API specificities encountered during development (fields, edge cases).
- **[QA Requirements](../QA_REQUIREMENTS.md)**: The original requirements document outlining the necessary data points for QA.

## Project Overview

The Meta Ads QA Assistant is a tool designed to streamline the Quality Assurance (QA) process for Meta advertising campaigns. It allows users to input a Campaign ID and receive a structured report detailing key settings at the Campaign, Ad Set, and Ad levels.

### Core Goals
1.  **Retrieve Accurate Data**: Fetch data directly from the Meta Marketing API.
2.  **Normalize & Format**: Convert raw API data (often cryptic or nested) into user-friendly formats (e.g., readable dates, location names, placements).
3.  **Highlight QA Critical Info**: Specifically surface "Enhancements" (Advantage+ Creative features), Pixel IDs, Identity (Page/IG), and URL parameters which are crucial for QA but often buried in Ads Manager.

### Technology Stack

-   **Backend**: Python (Flask)
    -   Uses `facebook-business` SDK for API interaction.
    -   Handles complex data transformation logic to keep the frontend simple.
-   **Frontend**: React (Vite)
    -   Provides a clean, responsive UI.
    -   Fetches ready-to-display JSON from the backend.
-   **Communication**: REST API (JSON)

## Quick Start

1.  **Backend**:
    ```bash
    cd backend
    pip install -r requirements.txt
    python app.py
    ```
    (Requires `.env` with `ACCESS_TOKEN`, `META_APP_ID`, `META_APP_SECRET`)

2.  **Frontend**:
    ```bash
    cd frontend
    npm install
    npm run dev
    ```
