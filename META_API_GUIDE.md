# Meta Marketing API Guide

This guide details the structure and key objects of the Meta Marketing API, specifically focusing on **Ad**, **Ad Creative**, and the associated specifications for **Advantage+ / Dynamic Creatives**. It is based on v24.0 API documentation.

## Object Hierarchy
The core hierarchy for fetching ad data is:
`Ad Claim` -> `Ad` -> `Ad Creative` -> `Specs` (Object Story or Asset Feed)

---

## 1. Ad Object (`/adgroup` or `/ads`)
The **Ad** (also referred to as AdGroup in some contexts) represents the actual advertisement delivery unit. It ties a Creative to a Campaign/Ad Set.

**Key Fields:**
- `id`: Unique numeric ID of the Ad.
- `name`: Name of the Ad.
- `status`: Configured status (ACTIVE, PAUSED, ARCHIVED, DELETED).
- `effective_status`: Real-world status (e.g., `WITH_ISSUES` if rejected, or `CAMPAIGN_PAUSED` if parent is off).
- `creative`: The attached Creative object. **Crucial for visual content**.
  - Returns `{"id": "..."}` by default. Request `creative{id,name,object_story_spec,...}` to get details nested.
- `preview_shareable_link`: A link to preview the ad.

---

## 2. Ad Creative Object (`/adcreative`)
The **Ad Creative** contains all the visual and text elements of the ad.

**Key Fields:**
- `id`: Unique numeric ID.
- `name`: Creative name.
- `title`, `body`: (Legacy) Basic text fields. often overridden by specs.
- `thumbnail_url`: URL of the thumbnail.
- `image_url`: URL of the main image (if applicable).
- `instagram_actor_id`: The ID of the Instagram identity backing this ad (sometimes null).
- `object_story_spec`: **(Standard Ads)** Defines the content for standard posts (Image/Video/Link).
- `asset_feed_spec`: **(Advantage+ / Dynamic Ads)** Defines a feed of assets for algorithmic assembly.
- `degrees_of_freedom_spec`: **(Enhancements)** Defines which transformations/enhancements are active.

---

## 3. Specifications (The "Meat" of the Creative)

Depending on the ad type, data lives in one of these two specs.

### A. Object Story Spec (`object_story_spec`)
Used for **Standard Ads** (Single Image, Video, Carousel). It mimics a generic Page Post.

**Structure:**
- `page_id`: ID of the Facebook Page backing the ad.
- `instagram_user_id`: ID of the Instagram account backing the ad (aka `instagram_actor_id` in other contexts).
- `link_data`: For Link/Click-through ads.
  - `message`: Primary text.
  - `link`: Destination URL.
  - `name`: Headline.
  - `description`: Link description.
  - `picture`: Image URL.
  - `call_to_action`: `{ "type": "LEARN_MORE", "value": { "link": "..." } }`
- `video_data`: For Video ads.
    - `image_url`: Thumbnail.
    - `video_id`: ID of the video asset.
    - `call_to_action`: same as above.
- `photo_data`: For Photo ads.

### B. Asset Feed Spec (`asset_feed_spec`)
Used for **Advantage+ Creative** and **Dynamic Creative**. Instead of one fixed format, it provides lists of assets.

**Structure:**
- `ad_formats`: List of allowed formats.
  - `["AUTOMATIC_FORMAT"]`: **Strong indicator of Advantage+ Creative**.
- `optimization_type`: e.g., `PLACEMENT`.
- `titles`: List of `{text: "..."}` options.
- `bodies`: List of `{text: "..."}` options (Primary Text).
- `descriptions`: List of `{text: "..."}` options.
- `images` / `videos`: List of visual assets.
- `link_urls`: List of destination URLs.
- `call_to_action_types`: List of allowed CTAs (e.g., `["LEARN_MORE", "SHOP_NOW"]`).

**Note:** If `asset_feed_spec` is present, the ad is likely Dynamic/Advantage+.

---

## 4. Advantage+ & Enhancements (`creative_features_spec`)

Enhancements (Advantage+ Creative features) are defined in the `degrees_of_freedom_spec` or `creative_features_spec`.

**Location:** `creative` -> `degrees_of_freedom_spec` -> `creative_features_spec`

**Feature Flags (`enroll_status` = `OPT_IN` / `OPT_OUT`):**

| API Key | Display Name (Ads Manager) | Description |
| :--- | :--- | :--- |
| `standard_enhancements` | **Standard Enhancements** | Legacy bundle tag. |
| `pac_relaxation` | **Flex Media** | Allows media to appear in different aspect ratios (e.g. 4:5 in Feed). |
| `enhance_cta` | **Enhance CTA** | Adds labels or highlights to the CTA button. |
| `image_touchups` | **Image Touch-ups** | Auto-cropping, sharpening, brightness. |
| `media_type_automation` | **Dynamic Media** | Can swap Image <-> Video based on user preference. |
| `image_templates` | **Image Templates (Overlays)** | Adds text overlays/banners to images. |
| `music_generation` | **Music** | Auto-generates music for silent video/slideshows. |
| `text_optimizations` | **Text Optimizations** | Swaps Headline/Body text placement. |
| `text_translation` | **Text Translation** | Auto-translates text. |
| `image_background_gen` | **Gen AI Backgrounds** | Generates backgrounds for product images. |
| `video_auto_crop` | **Video Auto-Crop** | Crops video to fit placement. |

**Important Note for Developers:**
For some **Advantage+** ads (especially those using `asset_feed_spec` with `AUTOMATIC_FORMAT`), the API may return an **empty** `degrees_of_freedom_spec`. In this case, the `AUTOMATIC_FORMAT` flag itself confirms that Advantage+ features are active (Auto-applied).

---

## 5. Metadata & Identity

-   **Instagram Identity**:
    -   Found in `object_story_spec.instagram_user_id`.
    -   Also sometimes at root `instagram_actor_id`.
    -   **Limitation**: Often returns a generic "Page-backed" IG ID (e.g. `178...`) which cannot be resolved to a username via API if the ad is not linked to a specific Instagram User node.
-   **Page Identity**:
    -   Found in `object_story_spec.page_id`.
