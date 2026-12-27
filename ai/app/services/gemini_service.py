"""
Gemini Service Module
Provides actual LLM-powered root-cause reasoning and code patch generation using Google GenAI SDK.
Includes robust JSON parsing, prompt grounding, model fallback, and graceful offline fallback.
"""

import os
import re
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("debugpilot.gemini")

# Lazy-loaded genai client
_genai_client = None


def get_gemini_api_key() -> str:
    """Returns GEMINI_API_KEY from environment or empty string."""
    return os.environ.get("GEMINI_API_KEY", "").strip()


def is_gemini_configured() -> bool:
    """Checks whether a valid non-empty Gemini API key is configured."""
    key = get_gemini_api_key()
    return bool(key and len(key) > 5)


_last_health_check_time = 0
_cached_gemini_health = None


def check_gemini_availability() -> Dict[str, Any]:
    """
    Validates whether the Gemini API is actively reachable with valid quota.
    Caches result for 60 seconds to avoid burning request quota.
    """
    global _last_health_check_time, _cached_gemini_health
    import time
    now = time.time()
    if _cached_gemini_health is not None and (now - _last_health_check_time) < 60:
        return _cached_gemini_health

    if not is_gemini_configured():
        _cached_gemini_health = {
            "available": False,
            "provider": "Deterministic Demo / Fallback Mode",
            "model": None,
            "reason": "GEMINI_API_KEY is not configured"
        }
        _last_health_check_time = now
        return _cached_gemini_health

    model_name = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    client = _get_client()
    if not client:
        _cached_gemini_health = {
            "available": False,
            "provider": "Deterministic Demo / Fallback Mode",
            "model": model_name,
            "reason": "Failed to initialize Google GenAI client"
        }
        _last_health_check_time = now
        return _cached_gemini_health

    try:
        # Perform quick lightweight probe
        resp = client.models.generate_content(
            model=model_name,
            contents="ping"
        )
        if resp and resp.text:
            _cached_gemini_health = {
                "available": True,
                "provider": f"Live Gemini ({model_name})",
                "model": model_name,
                "reason": "Active & Verified"
            }
        else:
            _cached_gemini_health = {
                "available": False,
                "provider": "Deterministic Demo / Fallback Mode",
                "model": model_name,
                "reason": "Empty probe response"
            }
    except Exception as exc:
        err_msg = str(exc)
        if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
            reason = "Quota Exhausted (429)"
        elif "404" in err_msg:
            reason = f"Model {model_name} not found (404)"
        else:
            reason = f"API Error: {err_msg[:50]}"
        _cached_gemini_health = {
            "available": False,
            "provider": "Deterministic Demo / Fallback Mode",
            "model": model_name,
            "reason": reason
        }

    _last_health_check_time = now
    return _cached_gemini_health


def get_ai_provider_name() -> str:
    """Returns human-readable AI provider label reflecting real availability."""
    avail = check_gemini_availability()
    return avail["provider"]


def _get_client():
    """Initializes or returns singleton Google GenAI client."""
    global _genai_client
    if _genai_client is None:
        key = get_gemini_api_key()
        if not key:
            return None
        try:
            from google import genai
            from google.genai import types
            _genai_client = genai.Client(
                api_key=key,
                http_options=types.HttpOptions(timeout=15000)
            )
        except Exception as exc:
            logger.error(f"Failed to initialize Google GenAI client: {exc}")
            return None
    return _genai_client


def extract_json_from_response(raw_text: str) -> Dict[str, Any]:
    """
    Safely extracts a JSON dictionary from LLM response text,
    handling markdown code fences and whitespace gracefully.
    """
    clean_text = raw_text.strip()

    # 1. Direct JSON parse
    try:
        return json.loads(clean_text)
    except Exception:
        pass

    # 2. Extract from markdown code fences ```json ... ```
    match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", clean_text)
    if match:
        try:
            return json.loads(match.group(1))
        except Exception:
            pass

    # 3. Find outermost curly braces
    start_idx = clean_text.find("{")
    end_idx = clean_text.rfind("}")
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        try:
            return json.loads(clean_text[start_idx:end_idx + 1])
        except Exception:
            pass

    raise ValueError(f"Could not parse valid JSON from LLM response: {raw_text[:200]}...")


def generate_root_cause_hypothesis(
    error_message: str,
    stack_trace: str,
    source_file: str,
    source_code: str,
    context_snippet: str,
    failing_test_output: str,
    affected_function: Optional[str] = None
) -> Dict[str, Any]:
    """
    Asks Gemini to analyze the failing program evidence and formulate
    an evidence-based root-cause hypothesis.
    """
    client = _get_client()
    if not client:
        return {"success": False, "error": "Gemini API key is not configured."}

    from google.genai import types

    preferred = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    raw_candidates = [
        preferred,
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3-flash-preview",
        "gemini-flash-latest",
    ]
    seen = set()
    model_candidates = [m for m in raw_candidates if m and not (m in seen or seen.add(m))]

    prompt = f"""You are DebugPilot, an expert autonomous software debugging agent.
Analyze the following failing program evidence, localize the defect, and generate a root-cause hypothesis grounded in runtime values and source code.

=== ERROR DETAILS ===
Exception: {error_message}

=== STACK TRACE ===
{stack_trace}

=== BASELINE TEST FAILURE OUTPUT ===
{failing_test_output}

=== SOURCE FILE: {source_file} ===
{source_code}

=== CODE CONTEXT AROUND CULPABLE LINE ===
{context_snippet}

=== TARGET FUNCTION ===
{affected_function or 'Unknown'}

Return ONLY a valid JSON object with the following schema:
{{
  "title": "Short descriptive title of the root cause hypothesis (max 10 words)",
  "description": "Comprehensive explanation of why the failure occurred, how variables reached an invalid state, and where the defect lies.",
  "confidence": 0.95,
  "affected_file": "{source_file}",
  "affected_function": "{affected_function or ''}",
  "evidence": [
    "Evidence point 1 citing specific line and runtime condition",
    "Evidence point 2 citing stack trace or test failure",
    "Evidence point 3 citing why the function crashed"
  ]
}}
"""

    last_error = None
    for model_name in model_candidates:
        try:
            config = types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
            )
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=config,
            )
            raw_text = response.text or ""
            data = extract_json_from_response(raw_text)

            # Format evidence list into clean string if needed
            evidence = data.get("evidence", [])
            if isinstance(evidence, list):
                evidence_text = "\n".join(f"• {item}" for item in evidence)
            else:
                evidence_text = str(evidence)

            return {
                "success": True,
                "model_used": model_name,
                "title": data.get("title", f"Defect in {affected_function or source_file}"),
                "description": data.get("description", "Identified runtime exception caused by unhandled input condition."),
                "confidence": float(data.get("confidence", 0.90)),
                "affected_file": data.get("affected_file", source_file),
                "affected_function": data.get("affected_function", affected_function or ""),
                "evidence": evidence_text,
            }
        except Exception as exc:
            last_error = exc
            logger.warning(f"Gemini model {model_name} failed: {exc}. Trying next candidate...")
            err_str = str(exc)
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                logger.info("API quota exhausted, halting candidate retries.")
                break
            continue

    return {"success": False, "error": f"Gemini hypothesis generation failed: {last_error}"}


def generate_code_patch(
    source_file: str,
    original_code: str,
    hypothesis: Dict[str, Any],
    error_message: str,
    failing_test_output: str,
    affected_function: Optional[str] = None,
    previous_attempt_error: Optional[str] = None
) -> Dict[str, Any]:
    """
    Asks Gemini to synthesize a complete, valid Python code patch to fix the defect.
    """
    client = _get_client()
    if not client:
        return {"success": False, "error": "Gemini API key is not configured."}

    from google.genai import types

    preferred = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    raw_candidates = [
        preferred,
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3-flash-preview",
        "gemini-flash-latest",
    ]
    seen = set()
    model_candidates = [m for m in raw_candidates if m and not (m in seen or seen.add(m))]

    repair_hint = ""
    if previous_attempt_error:
        repair_hint = f"""
IMPORTANT: A previous patch attempt failed verification with error:
{previous_attempt_error}
Please adjust your fix so all tests pass cleanly and no syntax or runtime errors occur.
"""

    prompt = f"""You are DebugPilot, an expert autonomous software debugging agent.
Generate a clean, minimal, production-grade Python code patch to fix the verified defect described below.

=== DEFECT TO FIX ===
Error: {error_message}
Target File: {source_file}
Target Function: {affected_function or 'Unknown'}
Root Cause Hypothesis: {hypothesis.get('title', '')}
Hypothesis Detail: {hypothesis.get('description', '')}

=== BASELINE TEST FAILURE ===
{failing_test_output}
{repair_hint}

=== ORIGINAL SOURCE CODE ===
{original_code}

RULES:
1. Return the ENTIRE updated Python file in the 'after_code' field.
2. Preserve all existing function signatures, imports, docstrings, and style.
3. Fix the specific defect cleanly (e.g. check for None, guard zero division, validate inputs).
4. Do NOT introduce syntax errors or delete existing helper functions.
5. Do NOT include markdown fences inside the JSON string for after_code.

Return ONLY a valid JSON object with the following schema:
{{
  "after_code": "FULL_PYTHON_CODE_OF_THE_FIXED_FILE",
  "explanation": "Brief explanation of the applied fix",
  "fix_strategy": "Description of fix strategy (e.g. Added null check guard before attribute subscripting)"
}}
"""

    last_error = None
    for model_name in model_candidates:
        try:
            config = types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
            )
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=config,
            )
            raw_text = response.text or ""
            data = extract_json_from_response(raw_text)

            after_code = data.get("after_code", "")
            # Clean up if enclosed in markdown fences
            if after_code.startswith("```"):
                after_code = re.sub(r"^```(?:python)?\n", "", after_code)
                after_code = re.sub(r"\n```$", "", after_code)

            return {
                "success": True,
                "model_used": model_name,
                "after_code": after_code,
                "explanation": data.get("explanation", "Applied fix for verified defect."),
                "fix_strategy": data.get("fix_strategy", "Defensive check added"),
            }
        except Exception as exc:
            last_error = exc
            logger.warning(f"Gemini model {model_name} failed: {exc}. Trying next candidate...")
            err_str = str(exc)
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                logger.info("API quota exhausted, halting candidate retries.")
                break
            continue

    return {"success": False, "error": f"Gemini patch generation failed: {last_error}"}


def generate_self_correction_patch(
    source_file: str,
    original_code: str,
    attempt_number: int,
    previous_hypothesis: Dict[str, Any],
    failed_patch_code: str,
    failed_diff: str,
    failure_type: str,
    failure_output: str,
    error_message: str,
    affected_function: Optional[str] = None
) -> Dict[str, Any]:
    """
    Asks Gemini to analyze why the previous patch attempt failed (verification or AST validation),
    diagnose the failure, update the hypothesis, and synthesize a revised patch against the clean baseline.
    """
    client = _get_client()
    if not client:
        return {"success": False, "error": "Gemini API key is not configured."}

    from google.genai import types

    preferred = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    raw_candidates = [
        preferred,
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3-flash-preview",
        "gemini-flash-latest",
    ]
    seen = set()
    model_candidates = [m for m in raw_candidates if m and not (m in seen or seen.add(m))]

    prompt = f"""You are DebugPilot, an expert autonomous software debugging and repair agent.
A previous code patch attempt (Attempt #{attempt_number - 1}) FAILED during verification.
Your task is to analyze why the previous patch failed, formulate a revised root-cause hypothesis, and synthesize a corrected code patch based strictly on the original clean source code.

=== ORIGINAL CLEAN SOURCE CODE: {source_file} ===
{original_code}

=== TARGET FUNCTION ===
{affected_function or 'Unknown'}

=== INITIAL DEFECT REPORT ===
Error: {error_message}

=== PREVIOUS ATTEMPT (#{attempt_number - 1}) DETAILS ===
Previous Hypothesis: {previous_hypothesis.get('title', '')}
Previous Description: {previous_hypothesis.get('description', '')}

=== PREVIOUS FAILED PATCH DIFF ===
{failed_diff or 'N/A (Validation failed before diff)'}

=== VERIFICATION / VALIDATION FAILURE DETAILS ({failure_type}) ===
{failure_output}

=== INSTRUCTIONS ===
1. Accurately diagnose WHY Attempt #{attempt_number - 1} failed (e.g. introduced a regression, missed an edge case, failed syntax validation, or removed an expected function).
2. Synthesize a clean, minimal, production-grade fix applied directly to the ORIGINAL CLEAN SOURCE CODE.
3. Do NOT stack changes on top of the failed patch; patch the clean original code.
4. Strictly preserve all existing function signatures, imports, docstrings, and module structure.
5. Return ONLY a valid JSON object matching the schema below.

Return schema:
{{
  "diagnosis_of_previous_failure": "Detailed explanation of why Attempt #{attempt_number - 1} failed and what was wrong with the previous approach",
  "revised_hypothesis_title": "Revised title of root-cause hypothesis",
  "revised_hypothesis_description": "Updated explanation of the underlying bug and correct repair mechanism",
  "confidence": 0.95,
  "after_code": "FULL_PYTHON_CODE_OF_THE_REVISED_FIXED_FILE",
  "explanation": "Summary of changes made in this revised patch",
  "fix_strategy": "Description of fix strategy"
}}
"""

    last_error = None
    for model_name in model_candidates:
        try:
            config = types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
            )
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=config,
            )
            raw_text = response.text or ""
            data = extract_json_from_response(raw_text)

            after_code = data.get("after_code", "")
            if after_code.startswith("```"):
                after_code = re.sub(r"^```(?:python)?\n", "", after_code)
                after_code = re.sub(r"\n```$", "", after_code)

            return {
                "success": True,
                "model_used": model_name,
                "diagnosis_of_previous_failure": data.get(
                    "diagnosis_of_previous_failure",
                    f"Previous patch failed during {failure_type}. Adjusting repair strategy."
                ),
                "revised_hypothesis_title": data.get(
                    "revised_hypothesis_title",
                    previous_hypothesis.get("title", "Revised Hypothesis")
                ),
                "revised_hypothesis_description": data.get(
                    "revised_hypothesis_description",
                    previous_hypothesis.get("description", "Revised repair mechanism.")
                ),
                "confidence": float(data.get("confidence", 0.92)),
                "after_code": after_code,
                "explanation": data.get("explanation", "Synthesized revised patch addressing verification failure."),
                "fix_strategy": data.get("fix_strategy", "Adaptive self-correction guard"),
            }
        except Exception as exc:
            last_error = exc
            logger.warning(f"Gemini self-correction model {model_name} failed: {exc}. Trying next candidate...")
            err_str = str(exc)
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                logger.info("API quota exhausted, halting candidate retries.")
                break
            continue

    return {"success": False, "error": f"Gemini self-correction failed: {last_error}"}
