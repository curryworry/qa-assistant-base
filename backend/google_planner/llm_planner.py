import json
import os
import re
from typing import Any

from google import genai
from openai import OpenAI

from .prompt_loader import load_prompt_template, render_prompt
from .website_ingest import fetch_website_context


class PlanValidationError(Exception):
    pass


CAMPAIGN_PLAN_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "strategic_scratchpad",
        "assumptions",
        "campaigns",
        "campaign_level_negatives",
        "strategy_notes",
        "sources",
    ],
    "properties": {
        "strategic_scratchpad": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "website_audit_summary",
                "intent_mapping",
                "landing_page_synergy_plan",
            ],
            "properties": {
                "website_audit_summary": {"type": "string"},
                "intent_mapping": {"type": "string"},
                "landing_page_synergy_plan": {"type": "string"},
            },
        },
        "assumptions": {"type": "array", "items": {"type": "string"}},
        "campaigns": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["campaign_name", "campaign_type", "rationale", "ad_groups"],
                "properties": {
                    "campaign_name": {"type": "string"},
                    "campaign_type": {"type": "string"},
                    "rationale": {"type": "string"},
                    "ad_groups": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": [
                                "ad_group_name",
                                "theme",
                                "final_url_suggestion",
                                "rationale",
                                "keywords",
                                "rsa",
                                "negatives",
                            ],
                            "properties": {
                                "ad_group_name": {"type": "string"},
                                "theme": {"type": "string"},
                                "final_url_suggestion": {"type": "string"},
                                "rationale": {"type": "string"},
                                "keywords": {
                                    "type": "array",
                                    "minItems": 20,
                                    "items": {
                                        "type": "object",
                                        "additionalProperties": False,
                                        "required": ["text", "match_type", "intent_note"],
                                        "properties": {
                                            "text": {"type": "string"},
                                            "match_type": {"type": "string"},
                                            "intent_note": {"type": "string"},
                                            "broad_rationale": {"type": "string"},
                                        },
                                    },
                                },
                                "rsa": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "required": ["path_1", "path_2", "headlines", "descriptions"],
                                    "properties": {
                                        "path_1": {"type": "string"},
                                        "path_2": {"type": "string"},
                                        "headlines": {
                                            "type": "array",
                                            "minItems": 15,
                                            "maxItems": 15,
                                            "items": {"type": "string", "maxLength": 30},
                                        },
                                        "descriptions": {
                                            "type": "array",
                                            "minItems": 4,
                                            "maxItems": 4,
                                            "items": {"type": "string", "maxLength": 90},
                                        },
                                    },
                                },
                                "negatives": {"type": "array", "items": {"type": "string"}},
                            },
                        },
                    },
                },
            },
        },
        "campaign_level_negatives": {"type": "array", "items": {"type": "string"}},
        "strategy_notes": {"type": "array", "items": {"type": "string"}},
        "sources": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["type", "detail"],
                "properties": {
                    "type": {"type": "string"},
                    "detail": {"type": "string"},
                },
            },
        },
    },
}

AUTOFILL_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["advertiser_description", "services_or_products", "competitors"],
    "properties": {
        "advertiser_description": {"type": "string"},
        "services_or_products": {
            "type": "array",
            "minItems": 0,
            "maxItems": 15,
            "items": {"type": "string"},
        },
        "competitors": {
            "type": "array",
            "minItems": 0,
            "maxItems": 10,
            "items": {"type": "string"},
        },
    },
}


def _to_gemini_schema(schema: Any) -> Any:
    if isinstance(schema, dict):
        converted: dict[str, Any] = {}
        for key, value in schema.items():
            if key == "additionalProperties":
                continue
            converted[key] = _to_gemini_schema(value)
        return converted
    if isinstance(schema, list):
        return [_to_gemini_schema(item) for item in schema]
    return schema


def _is_truthy_env(var_name: str) -> bool:
    return os.getenv(var_name, "").strip().lower() in {"1", "true", "yes", "on"}


def _debug_print_website_context(context: list[dict[str, str]], source_label: str) -> None:
    if not _is_truthy_env("DEBUG_WEBSITE_CONTEXT"):
        return
    print(f"\n[DEBUG_WEBSITE_CONTEXT] source={source_label} pages={len(context)}")
    for index, page in enumerate(context, start=1):
        url = page.get("url", "")
        text = (page.get("text", "") or "").replace("\n", " ")
        snippet = text[:500]
        print(
            f"[DEBUG_WEBSITE_CONTEXT] page={index} url={url} chars={len(page.get('text', ''))}\n"
            f"[DEBUG_WEBSITE_CONTEXT] snippet={snippet}\n"
        )


def _extract_json(text: str) -> dict[str, Any]:
    candidate = text.strip()
    if candidate.startswith("```"):
        first_newline = candidate.find("\n")
        last_fence = candidate.rfind("```")
        if first_newline != -1 and last_fence != -1:
            candidate = candidate[first_newline:last_fence].strip()
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    first_brace = candidate.find("{")
    last_brace = candidate.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        candidate = candidate[first_brace : last_brace + 1]

    candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
    candidate = re.sub(r"\\(?![\"\\/bfnrtu])", r"\\\\", candidate)
    return json.loads(candidate)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PlanValidationError(message)


def _clean_text_list(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    cleaned: list[str] = []
    seen = set()
    for value in values:
        text = str(value).strip()
        if text and text not in seen:
            cleaned.append(text)
            seen.add(text)
    return cleaned


def _expand_to_length(values: list[str], target_length: int, fallback_prefix: str) -> list[str]:
    expanded = values[:target_length]
    if not expanded:
        expanded = [f"{fallback_prefix} 1"]
    while len(expanded) < target_length:
        expanded.append(f"{fallback_prefix} {len(expanded) + 1}")
    return expanded[:target_length]


def _normalize_plan_shape(plan: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    warnings: list[str] = []
    if not isinstance(plan, dict):
        return plan, warnings
    campaigns = plan.get("campaigns")
    if not isinstance(campaigns, list):
        return plan, warnings

    for campaign in campaigns:
        if not isinstance(campaign, dict):
            continue
        ad_groups = campaign.get("ad_groups", [])
        if not isinstance(ad_groups, list):
            continue
        for ad_group in ad_groups:
            if not isinstance(ad_group, dict):
                continue
            rsa = ad_group.get("rsa", {})
            if not isinstance(rsa, dict):
                rsa = {}
                ad_group["rsa"] = rsa

            theme = str(ad_group.get("theme", "")).strip() or str(ad_group.get("ad_group_name", "")).strip() or "Ad group"
            headlines = _clean_text_list(rsa.get("headlines", []))
            descriptions = _clean_text_list(rsa.get("descriptions", []))

            rsa["headlines"] = _expand_to_length(headlines, 15, f"{theme} headline")
            rsa["descriptions"] = _expand_to_length(descriptions, 4, f"{theme} description")
            trimmed_headlines = []
            for headline in rsa["headlines"]:
                text = str(headline)
                if len(text) > 30:
                    warnings.append("Trimmed headline text to 30 chars.")
                trimmed_headlines.append(text[:30])
            trimmed_descriptions = []
            for description in rsa["descriptions"]:
                text = str(description)
                if len(text) > 90:
                    warnings.append("Trimmed description text to 90 chars.")
                trimmed_descriptions.append(text[:90])
            rsa["headlines"] = trimmed_headlines
            rsa["descriptions"] = trimmed_descriptions

    return plan, list(dict.fromkeys(warnings))


def _repair_plan_output_with_gemini(
    model: str,
    invalid_output: str,
    validation_error: str,
) -> str:
    repair_system_prompt = (
        "You repair JSON for Google Ads planning output.\n"
        "Return only valid JSON that conforms to the provided schema.\n"
        "Do not add explanations."
    )
    repair_user_prompt = (
        "The previous model output failed validation.\n"
        f"Validation error: {validation_error}\n\n"
        "Fix and return valid JSON only.\n\n"
        "Invalid output:\n"
        f"{invalid_output}"
    )
    return _generate_with_gemini(
        system_prompt=repair_system_prompt,
        user_prompt=repair_user_prompt,
        model=model,
        use_search_tools=False,
        response_schema=CAMPAIGN_PLAN_RESPONSE_SCHEMA,
    )


def _parse_and_validate_plan(output_text: str) -> tuple[dict[str, Any], list[str]]:
    parsed = _extract_json(output_text)
    sanitized = _sanitize_plan_keys(parsed)
    normalized, warnings = _normalize_plan_shape(sanitized)
    _validate_plan_shape(normalized)
    return normalized, warnings


def _sanitize_plan_keys(plan: dict[str, Any]) -> dict[str, Any]:
    allowed_top_level = {
        "strategic_scratchpad",
        "assumptions",
        "campaigns",
        "campaign_level_negatives",
        "strategy_notes",
        "sources",
    }
    allowed_campaign = {"campaign_name", "campaign_type", "rationale", "ad_groups"}
    allowed_ad_group = {
        "ad_group_name",
        "theme",
        "final_url_suggestion",
        "rationale",
        "keywords",
        "rsa",
        "negatives",
    }
    allowed_keyword = {"text", "match_type", "intent_note", "broad_rationale"}
    allowed_rsa = {"path_1", "path_2", "headlines", "descriptions"}
    allowed_source = {"type", "detail"}
    allowed_scratchpad = {"website_audit_summary", "intent_mapping", "landing_page_synergy_plan"}

    sanitized = {key: value for key, value in plan.items() if key in allowed_top_level}

    scratchpad = sanitized.get("strategic_scratchpad")
    if isinstance(scratchpad, dict):
        sanitized["strategic_scratchpad"] = {k: v for k, v in scratchpad.items() if k in allowed_scratchpad}

    campaigns = sanitized.get("campaigns")
    if isinstance(campaigns, list):
        cleaned_campaigns = []
        for campaign in campaigns:
            if not isinstance(campaign, dict):
                continue
            clean_campaign = {k: v for k, v in campaign.items() if k in allowed_campaign}
            ad_groups = clean_campaign.get("ad_groups")
            if isinstance(ad_groups, list):
                cleaned_ad_groups = []
                for ad_group in ad_groups:
                    if not isinstance(ad_group, dict):
                        continue
                    clean_ad_group = {k: v for k, v in ad_group.items() if k in allowed_ad_group}
                    keywords = clean_ad_group.get("keywords")
                    if isinstance(keywords, list):
                        clean_keywords = []
                        for keyword in keywords:
                            if not isinstance(keyword, dict):
                                continue
                            clean_keywords.append({k: v for k, v in keyword.items() if k in allowed_keyword})
                        clean_ad_group["keywords"] = clean_keywords
                    rsa = clean_ad_group.get("rsa")
                    if isinstance(rsa, dict):
                        clean_ad_group["rsa"] = {k: v for k, v in rsa.items() if k in allowed_rsa}
                    cleaned_ad_groups.append(clean_ad_group)
                clean_campaign["ad_groups"] = cleaned_ad_groups
            cleaned_campaigns.append(clean_campaign)
        sanitized["campaigns"] = cleaned_campaigns

    sources = sanitized.get("sources")
    if isinstance(sources, list):
        cleaned_sources = []
        for source in sources:
            if not isinstance(source, dict):
                continue
            cleaned_sources.append({k: v for k, v in source.items() if k in allowed_source})
        sanitized["sources"] = cleaned_sources

    return sanitized


def _validate_plan_shape(plan: dict[str, Any]) -> None:
    required_top_level = [
        "strategic_scratchpad",
        "assumptions",
        "campaigns",
        "campaign_level_negatives",
        "strategy_notes",
        "sources",
    ]
    for key in required_top_level:
        _require(key in plan, f"Missing top-level field: {key}")

    campaigns = plan.get("campaigns", [])
    _require(isinstance(campaigns, list), "campaigns must be a list")
    strategic_scratchpad = plan.get("strategic_scratchpad", {})
    _require(isinstance(strategic_scratchpad, dict), "strategic_scratchpad must be an object")
    for key in ("website_audit_summary", "intent_mapping", "landing_page_synergy_plan"):
        _require(key in strategic_scratchpad, f"strategic_scratchpad.{key} is required")
        _require(isinstance(strategic_scratchpad.get(key), str), f"strategic_scratchpad.{key} must be a string")

    total_ad_groups = 0
    for campaign in campaigns:
        _require(isinstance(campaign, dict), "Each campaign must be an object")
        _require("campaign_name" in campaign, "campaign_name is required")
        _require("campaign_type" in campaign, "campaign_type is required")
        _require("ad_groups" in campaign, "ad_groups is required")

        ad_groups = campaign.get("ad_groups", [])
        _require(isinstance(ad_groups, list), "ad_groups must be a list")
        total_ad_groups += len(ad_groups)

        for ad_group in ad_groups:
            _require(isinstance(ad_group, dict), "Each ad_group must be an object")
            _require("ad_group_name" in ad_group, "ad_group_name is required")
            _require("keywords" in ad_group, "keywords are required")
            _require("rsa" in ad_group, "rsa is required")

            keywords = ad_group.get("keywords", [])
            _require(isinstance(keywords, list), "keywords must be a list")
            _require(len(keywords) >= 20, "Each ad group must contain at least 20 keywords")
            for keyword in keywords:
                _require(isinstance(keyword, dict), "Each keyword must be an object")
                _require("text" in keyword, "keyword.text is required")
                _require("match_type" in keyword, "keyword.match_type is required")
                _require("intent_note" in keyword, "keyword.intent_note is required")

            rsa = ad_group.get("rsa", {})
            _require(isinstance(rsa, dict), "rsa must be an object")
            _require(isinstance(rsa.get("path_1"), str), "rsa.path_1 must be a string")
            _require(isinstance(rsa.get("path_2"), str), "rsa.path_2 must be a string")
            headlines = rsa.get("headlines", [])
            descriptions = rsa.get("descriptions", [])
            _require(isinstance(headlines, list), "rsa.headlines must be a list")
            _require(isinstance(descriptions, list), "rsa.descriptions must be a list")
            _require(len(headlines) == 15, "Each RSA must contain exactly 15 headlines")
            _require(len(descriptions) == 4, "Each RSA must contain exactly 4 descriptions")
            _require(all(isinstance(item, str) and len(item) <= 30 for item in headlines), "Each headline must be <= 30 characters")
            _require(all(isinstance(item, str) and len(item) <= 90 for item in descriptions), "Each description must be <= 90 characters")

    _require(total_ad_groups <= 10, "Total ad groups cannot exceed 10")


def _build_user_prompt(request: dict[str, Any], website_context: list[dict[str, str]]) -> str:
    user_template = load_prompt_template("campaign_plan_user.txt")
    replacements = {
        "ADVERTISER_NAME": request.get("advertiser_name", ""),
        "WEBSITE_URL": request.get("website_url", ""),
        "ADVERTISER_DESCRIPTION": request.get("advertiser_description", ""),
        "CONVERSION_GOAL": request.get("conversion_goal", ""),
        "BUDGET_RANGE": request.get("budget_range", ""),
        "GEO": request.get("geo", "New Zealand"),
        "LANGUAGE": request.get("language", "English"),
        "CURRENCY": request.get("currency", "NZD"),
        "SERVICES_OR_PRODUCTS": json.dumps(request.get("services_or_products", []), ensure_ascii=True),
        "COMPETITORS": json.dumps(request.get("competitors", []), ensure_ascii=True),
        "WEBSITE_CONTEXT_JSON": json.dumps(website_context, ensure_ascii=True, indent=2),
    }
    return render_prompt(user_template, replacements)


def _generate_with_openai(
    system_prompt: str,
    user_prompt: str,
    model: str,
    use_search_tools: bool,
) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise PlanValidationError("OPENAI_API_KEY is missing in environment.")

    client = OpenAI(api_key=api_key)
    tools = [{"type": "web_search"}] if use_search_tools else []
    response = client.responses.create(
        model=model,
        tools=tools,
        input=[
            {
                "role": "system",
                "content": [{"type": "input_text", "text": system_prompt}],
            },
            {
                "role": "user",
                "content": [{"type": "input_text", "text": user_prompt}],
            },
        ],
    )
    return (response.output_text or "").strip()


def _generate_with_gemini(
    system_prompt: str,
    user_prompt: str,
    model: str,
    use_search_tools: bool,
    response_schema: dict[str, Any] | None = None,
) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise PlanValidationError("GEMINI_API_KEY is missing in environment.")

    client = genai.Client(api_key=api_key)
    tools: list[dict[str, dict[str, str]]] = []
    if use_search_tools:
        tools = [
            {"url_context": {}},
            {"google_search": {}},
        ]

    response = client.models.generate_content(
        model=model,
        contents=user_prompt,
        config={
            "system_instruction": system_prompt,
            "tools": tools,
            "temperature": 1,
            "thinking_config": {"thinking_level": "high"},
            "response_mime_type": "application/json",
            **(
                {"response_schema": _to_gemini_schema(response_schema)}
                if response_schema
                else {}
            ),
        },
    )
    output_text = (response.text or "").strip() if hasattr(response, "text") else ""
    if output_text:
        return output_text

    raise PlanValidationError("Gemini returned an empty response.")


def _generate_output_text(
    provider: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    use_search_tools: bool,
    response_schema: dict[str, Any] | None = None,
) -> str:
    normalized_provider = (provider or "").strip().lower()
    if normalized_provider == "openai":
        return _generate_with_openai(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            use_search_tools=use_search_tools,
        )
    if normalized_provider == "gemini":
        return _generate_with_gemini(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=model,
            use_search_tools=use_search_tools,
            response_schema=response_schema,
        )
    raise PlanValidationError(f"Unsupported provider: {provider}")


def autofill_fields_from_url(
    provider: str,
    model: str,
    website_url: str,
    advertiser_description: str,
    services_or_products: list[str],
    competitors: list[str],
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    if not (website_url or "").strip():
        raise PlanValidationError("Website URL is required for autofill.")

    website_context = fetch_website_context(website_url)
    _debug_print_website_context(website_context, source_label="autofill")
    system_prompt = load_prompt_template("autofill_fields_system.txt")
    user_template = load_prompt_template("autofill_fields_user.txt")
    user_prompt = render_prompt(
        user_template,
        {
            "WEBSITE_URL": website_url,
            "WEBSITE_CONTEXT_JSON": json.dumps(website_context, ensure_ascii=True, indent=2),
            "ADVERTISER_DESCRIPTION": advertiser_description or "",
            "SERVICES_OR_PRODUCTS": json.dumps(services_or_products or [], ensure_ascii=True),
            "COMPETITORS": json.dumps(competitors or [], ensure_ascii=True),
        },
    )
    output_text = _generate_output_text(
        provider=provider,
        model=model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        use_search_tools=True,
        response_schema=AUTOFILL_RESPONSE_SCHEMA if (provider or "").strip().lower() == "gemini" else None,
    )
    try:
        data = _extract_json(output_text)
    except json.JSONDecodeError as error:
        raise PlanValidationError(f"Autofill output is not valid JSON: {error}") from error

    if not isinstance(data, dict):
        raise PlanValidationError("Autofill output must be a JSON object.")
    for key in ("advertiser_description", "services_or_products", "competitors"):
        if key not in data:
            raise PlanValidationError(f"Autofill output missing field: {key}")
    if not isinstance(data["advertiser_description"], str):
        raise PlanValidationError("advertiser_description must be a string.")
    if not isinstance(data["services_or_products"], list):
        raise PlanValidationError("services_or_products must be a list.")
    if not isinstance(data["competitors"], list):
        raise PlanValidationError("competitors must be a list.")

    data["services_or_products"] = [str(item).strip() for item in data["services_or_products"] if str(item).strip()]
    data["competitors"] = [str(item).strip() for item in data["competitors"] if str(item).strip()]
    data["advertiser_description"] = data["advertiser_description"].strip()
    return data, website_context


def generate_campaign_plan(
    request: dict[str, Any],
    provider: str,
    model: str,
    use_web_search: bool,
) -> tuple[dict[str, Any], list[dict[str, str]], list[str]]:
    website_context = fetch_website_context(request.get("website_url", ""))
    _debug_print_website_context(website_context, source_label="campaign_plan")
    system_prompt = load_prompt_template("campaign_plan_system.txt")
    user_prompt = _build_user_prompt(request=request, website_context=website_context)

    output_text = _generate_output_text(
        provider=provider,
        model=model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        use_search_tools=use_web_search,
        response_schema=CAMPAIGN_PLAN_RESPONSE_SCHEMA if (provider or "").strip().lower() == "gemini" else None,
    )

    _require(bool(output_text), "Model returned an empty response.")

    normalized_provider = (provider or "").strip().lower()
    try:
        plan, warnings = _parse_and_validate_plan(output_text)
        return plan, website_context, warnings
    except (json.JSONDecodeError, PlanValidationError) as error:
        if normalized_provider != "gemini":
            if isinstance(error, json.JSONDecodeError):
                raise PlanValidationError(f"Model output is not valid JSON: {error}") from error
            raise

        repaired_output = _repair_plan_output_with_gemini(
            model=model,
            invalid_output=output_text,
            validation_error=str(error),
        )
        try:
            plan, warnings = _parse_and_validate_plan(repaired_output)
            warnings = ["Gemini output was auto-repaired after validation failed."] + warnings
            return plan, website_context, warnings
        except (json.JSONDecodeError, PlanValidationError) as repair_error:
            if isinstance(repair_error, json.JSONDecodeError):
                raise PlanValidationError(f"Model output is not valid JSON: {repair_error}") from repair_error
            raise
