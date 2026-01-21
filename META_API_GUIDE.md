# Getting Started with Meta Marketing API

To retrieve campaign details, you need a Meta App, a System User (or your own user), and an Access Token.

## Step 1: Create a Meta App
1. Go to [Meta Developers](https://developers.facebook.com/).
2. Click **My Apps** -> **Create App**.
3. Select **Other** > **Next**.
4. Select **Business** (Manage your own business integrations or other business integration) > **Next**.
5. Enter an **App Name** (e.g., "QA Assistant").
6. Verify your contact email and select a Business Portfolio if available.
7. Click **Create app**.

## Step 2: Add Marketing API Product
1. In the App Dashboard, find **Marketing API** and click **Set up**.
2. It should appear in the left sidebar now.

## Step 3: Get an Access Token (For Development)
1. In the left sidebar, under **Marketing API**, click **Tools**.
2. You will see the **Graph API Explorer** or "Get Token" tool.
3. Select **Get Token** -> **Get User Access Token**.
4. Select the permissions:
    - `ads_read` (Essential for reading campaign data)
    - `read_insights` (If you need performance data)
5. Click **Get Access Token**.
6. Copy the generic Access Token provided.

*Note: For a production app used by others ("buyers"), you typically need a System User Access Token or implement Facebook Login, but a temporary User Token works for testing.*

## Step 4: Find App ID and App Secret
1. In your App Dashboard, look at the left sidebar.
2. Click **Settings** -> **Basic**.
3. **App ID**: Shown clearly at the top of the main pane.
4. **App Secret**: Shown below the App ID. Click the **Show** button (you may need to enter your Facebook password).

## Step 5: Get Ad Account ID
1. Go to your [Ads Manager](https://adsmanager.facebook.com/).
2. The Ad Account ID is usually in the URL (`act=12345...`) or in the account dropdown.
3. You will need this along with the Campaign ID.

## Summary of Credentials Needed
- **App ID** (Found in Settings > Basic)
- **App Secret** (Found in Settings > Basic)
- **Access Token** (From Step 3)
