# QA Assistant Comprehensive Documentation

## 1. What This App Does

QA Assistant is a multi-tenant Meta Ads QA and Google Ads planning application.

It provides:
- Meta campaign QA report generation (campaign, ad set, ad/creative)
- Workspace-aware rule engine with violations, suppressions, overrides, and nightly batch evaluation
- Account selection controls for scoping rule evaluation
- Google Ads planner workflows (autofill + full campaign plan) via Gemini or OpenAI
- Supabase OTP-based authentication and workspace authorization

Architecture:
- `backend/`: Flask API, Meta integration, rule engine, planner orchestration
- `frontend/`: React + Vite SPA, Supabase auth UX, workspace and QA UI
- `documentation/`: architecture, schema, and this comprehensive reference

---

## 2. App Portions and Responsibilities

### 2.1 Backend Portion

Primary responsibilities:
- Expose REST endpoints for report generation, rules, violations, accounts, and planner workflows
- Validate Supabase bearer tokens and workspace membership/role
- Normalize Meta Marketing API payloads into UI-ready data
- Evaluate rules on report ingest and on demand/nightly

Subsystems:
- HTTP and auth: `backend/app.py`
- Meta adapter: `backend/meta_client.py`
- Rule engine core (JSON store): `backend/rule_engine.py`
- Rule engine Supabase store adapter: `backend/rule_engine_supabase.py`
- Google planner: `backend/google_planner/*`

### 2.2 Frontend Portion

Primary responsibilities:
- OTP/magic-link sign-in via Supabase
- Workspace bootstrap/select flow
- Report generation flow and rendering by view
- Rule CRUD and logic-builder UI
- Violations dashboard and violation actions
- Account selection for nightly/forced evaluations
- Google planner forms and plan visualization

Subsystems:
- Shell + orchestration: `frontend/src/App.jsx`
- Meta report display: `frontend/src/components/CampaignReport.jsx`
- Rule management: `frontend/src/components/RulesManager.jsx`
- Violations dashboard: `frontend/src/components/ViolationsDashboard.jsx`
- Account selection: `frontend/src/components/AccountManagement.jsx`
- Planner UI: `frontend/src/components/GooglePlanner.jsx`

### 2.3 Data/Auth Portion

- Identity/session: Supabase auth (frontend token)
- Backend verification: `GET {SUPABASE_URL}/auth/v1/user`
- Tenant guard: `workspace_members` lookup by `workspace_id + user_id`
- Role gates:
  - Report/planner run: `owner`, `admin`, `analyst`
  - Rule view: `owner`, `admin`, `analyst`, `viewer`
  - Rule/account edit: `owner`, `admin`

---

## 3. Complete File Catalog (What Each File Does)

### 3.1 Root-level files

- `README.md`: primary setup/API docs for local/dev/deploy and endpoint summary.
- `DEPLOYMENT.md`: Render/Vercel/Supabase deployment guide.
- `QA_REQUIREMENTS.md`: original QA checklist by campaign/ad set/ad level.
- `META_API_GUIDE.md`: Meta API behavior notes.
- `META_API_PAGES.txt`: captured Meta API references.
- `BLOG_POST_DRAFT.md`: non-runtime content draft.
- `devlog.md`: project progress notes.
- `debug_ad.py`: one-off creative enhancement probing script.
- `debug_ad_deep.py`: deeper creative/ad type probing script.
- `debug_standard.py`: standard enhancement spec probing script.

### 3.2 Backend files

- `backend/app.py`: Flask app, CORS, auth, workspace authorization, all API routes.
- `backend/meta_client.py`: Meta SDK/Graph adapter and normalization.
- `backend/rule_engine.py`: rule domain model + JSON persistence + evaluator.
- `backend/rule_engine_supabase.py`: Supabase-backed `RuleEngineStore` adapter.
- `backend/requirements.txt`: Python dependencies.
- `backend/Procfile`: gunicorn process declaration for deployment.

#### Backend scripts
- `backend/scripts/migrate_rule_engine_state_to_supabase.py`: migrate JSON state into Supabase `rule_engine_workspaces`.
- `backend/scripts/run_nightly_rule_engine.py`: CLI entry to execute nightly evaluation runner.

#### Google planner package
- `backend/google_planner/__init__.py`: package marker.
- `backend/google_planner/prompt_loader.py`: prompt file load/render helpers.
- `backend/google_planner/website_ingest.py`: crawl/sitemap context extraction.
- `backend/google_planner/llm_planner.py`: provider calls, schema handling, validation/repair.
- `backend/google_planner/prompts/autofill_fields_system.txt`: autofill system prompt.
- `backend/google_planner/prompts/autofill_fields_user.txt`: autofill user prompt template.
- `backend/google_planner/prompts/campaign_plan_system.txt`: planning system prompt.
- `backend/google_planner/prompts/campaign_plan_user.txt`: planning user prompt template.

### 3.3 Frontend files

- `frontend/package.json`: npm scripts and dependencies.
- `frontend/package-lock.json`: exact npm dependency lock.
- `frontend/vite.config.js`: Vite config + `@` alias.
- `frontend/eslint.config.js`: lint rules and ignored paths.
- `frontend/tailwind.config.cjs`: Tailwind tokens/extensions.
- `frontend/postcss.config.cjs`: Tailwind + autoprefixer wiring.
- `frontend/jsconfig.json`: JS path aliases for IDE/build consistency.
- `frontend/components.json`: shadcn/ui config metadata.
- `frontend/index.html`: SPA entry HTML.
- `frontend/README.md`: frontend-specific setup notes.

#### Frontend source
- `frontend/src/main.jsx`: React bootstrap.
- `frontend/src/App.jsx`: app shell, auth/workspace/report orchestration.
- `frontend/src/index.css`: Tailwind base tokens/theme.
- `frontend/src/App.css`: legacy CSS styles (currently not imported by app).
- `frontend/src/lib/supabase.js`: Supabase client bootstrap.
- `frontend/src/lib/utils.js`: class merge helper (`cn`).
- `frontend/src/lib/metaDisplay.js`: Meta enum/field display formatters.
- `frontend/src/components/CampaignReport.jsx`: report renderer.
- `frontend/src/components/GooglePlanner.jsx`: planner UI and API interactions.
- `frontend/src/components/RulesManager.jsx`: rule builder and CRUD UI.
- `frontend/src/components/ViolationsDashboard.jsx`: violations UI/actions.
- `frontend/src/components/AccountManagement.jsx`: account selection UI.
- `frontend/src/components/ui/*.jsx`: UI primitives (`button`, `input`, `card`, `badge`, `accordion`, `separator`).
- `frontend/src/assets/react.svg`, `frontend/public/vite.svg`: static assets.

### 3.4 Documentation files

- `documentation/README.md`: docs index.
- `documentation/BACKEND_ARCHITECTURE.md`: backend architecture reference.
- `documentation/FRONTEND_ARCHITECTURE.md`: frontend architecture reference.
- `documentation/SUPABASE_RULE_ENGINE_SCHEMA.sql`: SQL for rule engine workspace store.
- `documentation/MASTER_DOCUMENTATION.md`: this full reference.

---

## 4. Function-by-Function Reference (Inputs/Outputs)

## 4.1 Backend: `app.py`

- `_build_rule_store()`
  - Input: none
  - Output: `RuleEngineStore | SupabaseRuleEngineStore`
  - Purpose: choose Supabase or JSON rule store with fallback.

- `_is_valid_uuid(value)`
  - Input: any value
  - Output: `bool`
  - Purpose: workspace id format validation.

- `_get_bearer_token()`
  - Input: current request headers
  - Output: `str` token or `""`
  - Purpose: extract Authorization Bearer token.

- `_default_google_provider()`
  - Input: env `LLM_PROVIDER`
  - Output: `'gemini' | 'openai'`
  - Purpose: planner provider default.

- `_default_google_model(provider)`
  - Input: provider string
  - Output: model string
  - Purpose: model default by provider.

- `_normalize_string_list(value)`
  - Input: list/string/other
  - Output: `list[str]`
  - Purpose: normalize request list fields.

- `_is_authenticated()`
  - Input: bearer token + app auth env
  - Output: `bool`
  - Purpose: validate local signed app token when enabled.

- `_verify_supabase_token()`
  - Input: bearer token
  - Output: `(payload|None, error|None)`
  - Purpose: verify Supabase access token via Supabase auth API.

- `_check_workspace_membership(workspace_id, user_id)`
  - Input: workspace UUID, user UUID
  - Output: `(membership|None, error|None)`
  - Purpose: verify tenant membership and role.

- `_supabase_rest_request(method, table, params=None, json_payload=None)`
  - Input: REST method/table/query/json
  - Output: `(requests.Response|None, error|None)`
  - Purpose: backend PostgREST wrapper.

- `_authorize_workspace_request(required_roles=None)`
  - Input: request headers + optional allowed role set
  - Output: `(workspace_id, user_id, membership, error_response_or_none)`
  - Purpose: common endpoint guard.

- `_authorize_cron_request()`
  - Input: cron secret header or bearer
  - Output: `None | Flask error response`
  - Purpose: protect nightly endpoint.

- `_get_user_workspaces(user_id)`
  - Input: Supabase user id
  - Output: `(list[workspace dict]|None, error|None)`
  - Purpose: load memberships and workspace metadata.

- `require_auth()` (`@app.before_request`)
  - Input: every incoming request
  - Output: `None | unauthorized response`
  - Purpose: pre-route auth gate for non-Supabase paths.

- `health_check()` (`GET /api/health`)
  - Output: `{status,message}` health JSON.

- `root_health()` (`GET /`)
  - Output: root service health JSON.

- `auth_status()` (`GET /api/auth/status`)
  - Output: `{enabled: bool}`.

- `auth_login()` (`POST /api/auth/login`)
  - Input: `{username,password}`
  - Output: token payload or error.

- `get_my_workspaces()` (`GET /api/me/workspaces`)
  - Input: Supabase bearer
  - Output: workspace list + default workspace id.

- `create_my_workspace()` (`POST /api/me/workspaces`)
  - Input: optional `{name}`
  - Output: created/existing workspace payload.

- `get_campaign_report(campaign_id)` (`GET /api/report/<campaign_id>`)
  - Input: campaign id, auth + workspace headers
  - Output: normalized report + rule evaluation fields.

- `_build_meta_report(campaign_id)`
  - Input: campaign id
  - Output: `(report dict|None, error_response|None)`
  - Purpose: merge campaign/ad set/ad sections + warnings.

- `get_meta_rule_fields()` (`GET /api/meta/rules/fields`)
  - Output: available rule fields/operators.

- `list_meta_rules()` (`GET /api/meta/rules`)
  - Output: current workspace rules.

- `create_meta_rule()` (`POST /api/meta/rules`)
  - Input: rule payload
  - Output: created rule.

- `update_meta_rule(rule_id)` (`POST /api/meta/rules/<rule_id>`)
  - Input: patch payload
  - Output: updated rule or 404.

- `delete_meta_rule(rule_id)` (`DELETE /api/meta/rules/<rule_id>`)
  - Output: delete status.

- `toggle_meta_rule(rule_id)` (`POST /api/meta/rules/<rule_id>/toggle`)
  - Input: `{enabled: bool}`
  - Output: updated rule.

- `evaluate_meta_rules_now()` (`POST /api/meta/rules/evaluate`)
  - Input: `{campaign_id}`
  - Output: evaluation result for that campaign.

- `evaluate_meta_rules_nightly()` (`POST /api/meta/rules/evaluate/nightly`)
  - Input: cron secret header
  - Output: run summary.

- `_run_nightly_rule_evaluation()`
  - Input: none
  - Output: `(summary|None, error|None)`
  - Purpose: iterate workspaces/accounts/campaigns and evaluate rules.

- `get_meta_violations()` (`GET /api/meta/violations`)
  - Output: violation snapshot.

- `get_meta_accounts()` (`GET /api/meta/accounts`)
  - Output: accessible Meta accounts + selected account ids.

- `set_meta_account_selection()` (`POST /api/meta/accounts/selection`)
  - Input: `{account_ids: [...]}`
  - Output: normalized selected ids.

- `apply_meta_violation_action()` (`POST /api/meta/violations/action`)
  - Input: action payload (`dismiss|snooze|reset|override`)
  - Output: applied result.

- `google_autofill()` (`POST /api/google/autofill`)
  - Input: provider/model + site/profile fields
  - Output: `{provider,model,autofill,website_context}`.

- `google_plan()` (`POST /api/google/plan`)
  - Input: planner request payload
  - Output: `{provider,model,warnings,plan,website_context}`.

## 4.2 Backend: `meta_client.py` (`class MetaClient`)

- `__init__(access_token=None, app_id=None, app_secret=None)`
  - Input: optional credentials (else env)
  - Output: initialized client/session
  - Purpose: initialize Meta SDK; cache identity names.

- `_error_payload(e, context)` -> `dict`
- `get_campaign_details(campaign_id)` -> normalized campaign dict or error dict
- `get_accessible_ad_accounts()` -> `{accounts:[...]}` or error dict
- `get_active_campaigns_for_account(account_id, max_campaigns=25)` -> campaigns payload
- `_format_date(date_str)` -> formatted date or passthrough
- `_normalize_image_url(image_url)` -> unwrapped url when wrapped
- `_format_location(geo_targeting)` -> list/string of human-readable geo labels
- `_format_placements(targeting)` -> placement labels list/string
- `get_ad_sets(campaign_id)` -> list of normalized ad sets or error
- `get_ads(campaign_id)` -> list of normalized ads/creative details or error
- `_resolve_identity_name(object_id, type_hint='page')` -> page/IG label
- `_parse_creative(creative, video_raw=None)` -> normalized creative detail dict
- `_get_creative_details(creative_id)` -> fallback single-creative fetch + normalize
- `_get_video_links(video_id)` -> `(source_url, permalink_url, thumbnail_url)`

## 4.3 Backend: `rule_engine.py`

### Top-level helpers
- `_utc_now_iso()` -> UTC ISO timestamp string
- `_normalize_account_id(value)` -> account id without `act_`
- `_to_float(value)` -> `float|None`
- `_normalize_list(value)` -> `list[str]`
- `_extract_countries(geo_value)` -> deduped country codes list
- `_value_for_field(entity, field)` -> mapped entity value by rule field
- `_eval_condition(condition, entity)` -> `bool`
- `_eval_logic(logic, entity)` -> `bool` recursive logical evaluation
- `_next_daily_run_iso(now_utc=None)` -> next 1AM America/New_York in UTC ISO

### Dataclass
- `WorkspaceState`: typed in-memory state container.

### `class RuleEngineStore`
- `__init__(path=None)` -> initialize storage path/lock/data
- `_load()` -> load persisted JSON structure
- `_persist()` -> atomic JSON save
- `_workspace_state(workspace_id)` -> mutable `WorkspaceState`
- `get_selected_accounts(workspace_id)` -> `list[str]`
- `list_workspace_ids()` -> sorted workspace ids
- `set_selected_accounts(workspace_id, account_ids)` -> normalized selected ids
- `get_rule_fields()` -> `{fields,operators}`
- `list_rules(workspace_id)` -> rule list
- `create_rule(workspace_id, rule, actor_id)` -> created normalized rule
- `update_rule(workspace_id, rule_id, patch, actor_id)` -> `(rule|None,error|None)`
- `delete_rule(workspace_id, rule_id, actor_id)` -> `(bool,error|None)`
- `upsert_override(workspace_id, payload, actor_id)` -> override record
- `apply_violation_action(workspace_id, payload, actor_id)` -> `(result|None,error|None)`
- `_rule_matches_scope(rule, account_id)` -> bool
- `_entities_by_level(report)` -> dict of campaign/ad_set/ad entity lists
- `_find_override(state, rule_id, level, entity_id)` -> override or None
- `_is_suppressed(state, rule_id, level, entity_id)` -> bool
- `evaluate_report(workspace_id, report, actor_id, source='ingest_sync')` -> evaluation payload
- `get_violation_snapshot(workspace_id)` -> grouped violation snapshot

## 4.4 Backend: `rule_engine_supabase.py`

- `_default_workspace_state()` -> default state dict

### `class SupabaseRuleEngineStore(RuleEngineStore)`
- `__init__(supabase_url, supabase_service_key, table_name='rule_engine_workspaces')`
- `is_ready()` -> bool table availability
- `_headers(prefer=None)` -> request headers
- `_normalize_state(raw_state)` -> normalized state dict
- `_fetch_workspace_state(workspace_id)` -> workspace state from Supabase
- `_save_workspace_state(workspace_id, state)` -> upsert state row
- `_prepare_workspace(workspace_id)` -> load state into parent store cache
- `_persist()` -> persist active workspace
- Overridden wrappers: `list_rules`, `create_rule`, `update_rule`, `delete_rule`, `upsert_override`, `apply_violation_action`, `evaluate_report`, `get_violation_snapshot`, `get_selected_accounts`, `set_selected_accounts`
- `list_workspace_ids()` -> workspace ids from Supabase table

## 4.5 Backend: Google planner functions

### `prompt_loader.py`
- `load_prompt_template(filename)` -> prompt text
- `render_prompt(template, replacements)` -> token-replaced text

### `website_ingest.py`
- `_normalize_url(url)` -> normalized URL string
- `_canonicalize_url(url)` -> canonical URL
- `_same_domain(url, root_domain)` -> bool
- `_extract_page_text(html)` -> condensed extracted text
- `_score_link(url, anchor_text)` -> ranking score int
- `_discover_candidate_links(base_url, html, root_domain)` -> ranked links
- `_fallback_links(root_url)` -> default path URLs
- `_parse_xml_locs(xml_text)` -> `(sitemap_urls, page_urls)`
- `_fetch_sitemap_urls(session, root_url)` -> discovered URLs from sitemap graph
- `fetch_website_context(website_url, max_pages=6, max_depth=2)` -> list of `{url,text}`

### `llm_planner.py`
- `PlanValidationError(Exception)`
- `_to_gemini_schema(schema)` -> Gemini-compatible schema
- `_is_truthy_env(var_name)` -> bool
- `_debug_print_website_context(context, source_label)` -> conditional debug print
- `_extract_json(text)` -> parsed dict from possibly fenced/noisy JSON
- `_require(condition, message)` -> raises `PlanValidationError`
- `_clean_text_list(values)` -> deduped text list
- `_expand_to_length(values, target_length, fallback_prefix)` -> padded list
- `_normalize_plan_shape(plan)` -> `(normalized_plan, warnings)`
- `_repair_plan_output_with_gemini(model, invalid_output, validation_error)` -> repaired JSON text
- `_parse_and_validate_plan(output_text)` -> `(plan, warnings)`
- `_sanitize_plan_keys(plan)` -> plan with only allowed keys
- `_validate_plan_shape(plan)` -> raises on schema/rule violations
- `_build_user_prompt(request, website_context)` -> rendered planning prompt
- `_generate_with_openai(system_prompt, user_prompt, model, use_search_tools)` -> output text
- `_generate_with_gemini(system_prompt, user_prompt, model, use_search_tools, response_schema=None)` -> output text
- `_generate_output_text(provider, model, system_prompt, user_prompt, use_search_tools, response_schema=None)` -> output text
- `autofill_fields_from_url(provider, model, website_url, advertiser_description, services_or_products, competitors)` -> `(autofill_dict, website_context)`
- `generate_campaign_plan(request, provider, model, use_web_search)` -> `(plan, website_context, warnings)`

## 4.6 Backend scripts

- `backend/scripts/migrate_rule_engine_state_to_supabase.py`
  - `_headers(service_key)` -> REST header dict
  - `main()` -> migrate all JSON workspaces to Supabase table

- `backend/scripts/run_nightly_rule_engine.py`
  - `main()` -> run `_run_nightly_rule_evaluation()` and print JSON summary

## 4.7 Frontend functions/components

### `src/main.jsx`
- `createRoot(...).render(...)`: app bootstrap.

### `src/App.jsx`
- `App()` component
  - Inputs: none (env + Supabase session + user actions)
  - Output: rendered shell + routed views
  - Internal async handlers:
    - `initializeAuth()` -> sets session/loading
    - `loadOrCreateWorkspace()` -> workspace fetch/create orchestration
    - `sendOtp()` -> trigger Supabase email sign-in
    - `verifyOtp()` -> verify OTP token
    - `logout()` -> clear session/state
    - `fetchReport()` -> call `/api/report/:id` and set report data

### `src/components/GooglePlanner.jsx`
- `parseLines(value)` -> `list[str]`
- `linesFromArray(value)` -> newline-separated string
- `toKeywordTexts(keywords)` -> `list[str]`
- `countAdGroups(campaigns)` -> number
- `GooglePlanner(props)` component
  - Props: `apiUrl, accessToken, workspaceId, canRunReports, onSessionExpired`
  - Internal:
    - `callApi(path, body)` -> parsed JSON or throws
    - `handleAutofill()` -> populate fields via `/api/google/autofill`
    - `handleGeneratePlan()` -> generate plan via `/api/google/plan`

### `src/components/RulesManager.jsx`
- `normalizeAccountId(value)` -> normalized account id
- `newCondition()` -> default condition object
- `newGroup()` -> default group object
- `emptyBuilder()` -> default builder state
- `logicForGroup(group)` -> normalized logic node
- `composeLogic(groups, betweenGroups)` -> nested logic tree
- `canRepresentWithBuilder(logic)` -> bool
- `flattenLogicToBuilder(logic)` -> builder-compatible groups
- `RulesManager(props)` component
  - Props: `apiUrl, accessToken, workspaceId, canEdit, onSessionExpired`
  - Internal handlers: `load`, `resetBuilder`, `openRuleDetails`, `updateGroup`, `updateCondition`, `addCondition`, `removeCondition`, `addGroup`, `removeGroup`, `updateBetweenGroup`, `submitRule`, `deleteRule`, `toggleRule`

### `src/components/CampaignReport.jsx`
- `formatText(value, fallback='N/A')` -> display string
- `formatAddons(ad)` -> display string
- `normalizeStatus(status)` -> `{label,tone}|null`
- `isFutureDate(dateValue, referenceMs)` -> bool
- `badgeVariant(tone)` -> badge variant key
- `SummaryCell({label,value})` -> summary cell component
- `AdCard({ad})` -> ad detail component
- `AdSetCard({adSet, adSetAds, showAds})` -> ad set detail component
- `CampaignReport({data, view='combined'})` -> report view component

### `src/components/AccountManagement.jsx`
- `normalizeAccountId(value)` -> normalized id
- `AccountManagement(props)` component
  - Props: `apiUrl, accessToken, workspaceId, canEdit, onSessionExpired`
  - Internal: `load`, `toggle`, `save`

### `src/components/ViolationsDashboard.jsx`
- `ViolationsDashboard(props)` component
  - Props: `apiUrl, accessToken, workspaceId, canEdit, campaignId, onSessionExpired`
  - Internal: `load`, `forceEvaluate`, `violationAction`, `createOverride`

### `src/lib/metaDisplay.js`
- `formatObjective(value)`
- `formatBuyingType(value)`
- `formatBidStrategy(value)`
- `formatStatusLabel(value)`
- `formatDestinationType(value)`
- `formatOptimizationGoal(value)`
- `formatCallToAction(value)`
- `formatAgeTargeting(value)`
- `formatGenderTargeting(value)`
- `formatInterests(value)`

### `src/lib/supabase.js`
- `isSupabaseConfigured` (bool constant)
- `supabase` (configured client or `null`)

### `src/lib/utils.js`
- `cn(...inputs)` -> merged className string.

### `src/components/ui/*`
- `button.jsx`: `buttonVariants`, `Button`
- `input.jsx`: `Input`
- `card.jsx`: `Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`
- `badge.jsx`: `badgeVariants`, `Badge`
- `accordion.jsx`: `Accordion`, `AccordionItem`, `AccordionTrigger`, `AccordionContent`
- `separator.jsx`: `Separator`

---

## 5. Active Configuration (What the Code Is Currently Using)

## 5.1 Backend runtime/config

Default behavior from code:
- Host/port (dev): Flask `app.run(debug=True, port=5001)`
- CORS: `/api/*`, `origins=*`, headers include `Authorization`, `X-Workspace-Id`
- Rule store backend default: `RULE_STORE_BACKEND=supabase`, fallback to JSON if unavailable
- Rule engine limits defaults:
  - `RULE_ENGINE_MAX_CAMPAIGNS_PER_ACCOUNT=25`
  - `RULE_ENGINE_MAX_WORKSPACES_PER_RUN=1000`
- Nightly next-run target: 1:00 AM America/New_York
- Google planner defaults:
  - Provider: `gemini`
  - Gemini model: `gemini-3-flash-preview`
  - OpenAI model: `gpt-5`
- Token auth (optional) enabled if either `ACCESS_USER` or `ACCESS_PASS` is set
- Token max age default: 7 days (`ACCESS_TOKEN_MAX_AGE_SECONDS`)

Python dependencies (`backend/requirements.txt`):
- `flask`, `facebook_business`, `python-dotenv`, `flask-cors`, `gunicorn`, `requests`, `openai`, `google-genai`, `beautifulsoup4`

Deployment process (`backend/Procfile`):
- `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 120`

## 5.2 Frontend runtime/config

Vite scripts (`frontend/package.json`):
- `dev`, `build`, `lint`, `preview`

Framework/runtime:
- React `19.2.0`
- Vite `7.2.4`
- TailwindCSS `3.4.17`
- Supabase JS client `2.57.4`

Frontend defaults from code:
- API base URL fallback: `http://127.0.0.1:5001` when `VITE_API_URL` unset
- Report-run UI roles allowed: `owner`, `admin`, `analyst`

Build tooling config:
- Alias `@ -> ./src` (`vite.config.js`, `jsconfig.json`)
- ESLint flat config with React hooks + react-refresh
- Tailwind with CSS variable color tokens and accordion animations
- PostCSS plugins: `tailwindcss`, `autoprefixer`

## 5.3 Environment variables reference

### Backend env vars
- Meta/API: `ACCESS_TOKEN`, `META_APP_ID`, `META_APP_SECRET`
- App auth: `ACCESS_USER`, `ACCESS_PASS`, `ACCESS_TOKEN_SECRET`, `ACCESS_TOKEN_MAX_AGE_SECONDS`
- Supabase: `SUPABASE_URL`, `SUPABASE_SECRET_KEY` or `SUPABASE_SERVICE_ROLE_KEY`
- Rule engine: `RULE_STORE_BACKEND`, `RULE_ENGINE_CRON_SECRET`, `RULE_ENGINE_MAX_CAMPAIGNS_PER_ACCOUNT`, `RULE_ENGINE_MAX_WORKSPACES_PER_RUN`
- Planner: `LLM_PROVIDER`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `DEBUG_WEBSITE_CONTEXT`

### Frontend env vars
- `VITE_API_URL`
- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_PUBLISHABLE_KEY`

---

## 6. API Surface Summary

### Health/Auth
- `GET /`
- `GET /api/health`
- `GET /api/auth/status`
- `POST /api/auth/login`

### Workspace
- `GET /api/me/workspaces`
- `POST /api/me/workspaces`

### Report + Meta QA
- `GET /api/report/<campaign_id>`

### Rules/Violations/Accounts
- `GET /api/meta/rules/fields`
- `GET /api/meta/rules`
- `POST /api/meta/rules`
- `POST /api/meta/rules/<rule_id>`
- `DELETE /api/meta/rules/<rule_id>`
- `POST /api/meta/rules/<rule_id>/toggle`
- `POST /api/meta/rules/evaluate`
- `POST /api/meta/rules/evaluate/nightly`
- `GET /api/meta/violations`
- `POST /api/meta/violations/action`
- `GET /api/meta/accounts`
- `POST /api/meta/accounts/selection`

### Google planner
- `POST /api/google/autofill`
- `POST /api/google/plan`

---

## 7. Operational Notes

- Rule engine suppresses violations when no accounts selected or campaign/account is out-of-scope.
- Nightly run currently filters by ACTIVE campaign status; spend filter is noted as not yet implemented.
- `frontend/src/App.css` appears legacy/unreferenced in current app bootstrap (`main.jsx` imports `index.css` only).
- Supabase-backed store requires `rule_engine_workspaces` table (see SQL in `documentation/SUPABASE_RULE_ENGINE_SCHEMA.sql`).

