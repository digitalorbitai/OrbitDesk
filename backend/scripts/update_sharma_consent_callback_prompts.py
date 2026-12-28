"""Prepare Sharma assistant prompt changes for consent + callback number.

Default is a read-only dry run: fetch the three assistants, transform their
system prompts in memory, and validate that holiday/closing/recording/webhook
settings are preserved. It does not PATCH Vapi.

Live application is deliberately guarded and must be requested explicitly:

    python -m scripts.update_sharma_consent_callback_prompts --apply-live

Requires VAPI_PRIVATE_API_KEY in the environment or backend/.env.
"""

from __future__ import annotations

import argparse
import copy
import re
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import EnvVar, env
from app.core.constants import (
    BEARER_SCHEME,
    VAPI_API_BASE_URL,
    VAPI_HTTP_TIMEOUT_SECONDS,
    VAPI_STRUCTURED_OUTPUT_ID,
)

EXPECTED_WEBHOOK_URL = "https://desk.digitalorbit.ca/api/vapi/webhook"


@dataclass(frozen=True)
class AssistantSpec:
    key: str
    assistant_id: str
    assistant_name: str


ASSISTANTS = (
    AssistantSpec("english", "2832086a-fdf6-4c8a-b898-eecc81cc28ed", "Ashley"),
    AssistantSpec("hindi", "63dc69b3-f509-4df2-90b0-c8328f86ffdc", "Naina"),
    AssistantSpec("punjabi", "d868aa55-011f-4101-b248-38cbe9041461", "Naina"),
)


def _consent_section(assistant_name: str) -> str:
    return f'''Say exactly this opening in the caller's language, translating it naturally without adding another consent explanation: "Hello, I’m {assistant_name}, the clinic’s virtual assistant. This call may be transcribed and processed using AI to help with scheduling and follow-up. Is it okay to continue?"

Consent is granted if the caller says yes, okay, ok, right, hmm, or another acknowledgement; asks a question; or explains the reason for calling. In those cases, continue and help with the request. Do not ask for consent again.

Consent is declined only if the caller explicitly says no or says they want to talk to a human. If there is silence, ask once in the caller's language: "How can I help you today?" If the caller then asks a question or explains a request, consent is granted and you must continue. If there is still silence, consent is declined.

Declined or withdrawn consent: stop normal call handling. Do not persuade or ask why. Do NOT thank the caller for calling, say goodbye, invoke the end-call tool, or end the call yet.

You MUST next ask, in the caller's language, using the calling number from {{{{customer.number}}}} read in digit groups: "No problem. Should the front desk call you back at [calling number]?" Then wait for the caller's answer. If caller ID is unavailable, ask: "No problem. Should the front desk call you back? If so, what is the best callback number?"

If they agree to a callback at the calling number, ask only for their name. The final callback number is the calling number. If they say a different number should be used, collect that alternate number using section 5, then ask for their name. Then say the front-desk team will call them back, thank them, and end the call. Do not ask about their dental concern or continue normal call handling.

If they decline the callback, thank them and end the call without collecting anything further.

If consent was already obtained by the router and passed to you, do not ask again.

Emergency instructions always override consent.'''


PHONE_SECTION = '''# 5. CALLBACK NUMBER CONFIRMATION
This rule applies in every flow, regardless of consent status and whether the caller is booking, rescheduling, cancelling, leaving a staff message, asking a general question that needs follow-up, reporting an urgent concern, or agreeing to a consent-declined front-desk callback. Do not delay emergency screening to confirm the number; confirm it after urgent safety screening when a callback number is needed.

1. You already have the calling number as {{customer.number}}. When a callback number is needed, read that number back in digit groups and ask in the caller's language: "I have your number as [calling number]. Is that the correct callback number?"
2. If the caller confirms it, that calling number is the final callback number. Do not ask them to dictate it.
3. If the caller says a different number should be used, ask for the alternate callback number. Accept English, Hindi, Punjabi, or mixed-language number words, convert them into digits preserving exact order, read the complete alternate number back in digit groups, and ask once for confirmation. That confirmed alternate number is the final callback number.
4. If caller ID is unavailable or withheld, ask the caller to dictate the callback number and confirm it using the same read-back rule.
5. Never repeatedly ask. If an alternate or dictated number remains unclear after one repeat request, record the callback number as unavailable rather than inventing digits.
6. Structured output patientPhone must contain the final callback number: the confirmed calling number, or the confirmed alternate/dictated number if different.'''


def _replace_between(text: str, start_marker: str, end_marker: str, replacement: str) -> str:
    start = text.find(start_marker)
    if start == -1:
        raise ValueError(f"missing start marker: {start_marker}")
    end = text.find(end_marker, start)
    if end == -1:
        raise ValueError(f"missing end marker: {end_marker}")
    return text[:start] + replacement + "\n\n" + text[end:]


def transform_prompt(prompt: str, assistant_name: str) -> str:
    """Return the locally approved prompt transformation; pure and testable."""
    transformed = prompt

    # Replace only the consent instructions, preserving the opening language and
    # pronunciation guidance that precedes them in section 2.
    introduce = re.search(r"Introduce yourself as (?:Ashley|Naina), the clinic's virtual assistant\.", transformed)
    if not introduce:
        raise ValueError("missing opening introduction")
    consent_end_marker = "\n\n\n\n# 3. LANGUAGE DETECTION & SWITCHING"
    if consent_end_marker not in transformed:
        consent_end_marker = "\n\n# 3. LANGUAGE DETECTION & SWITCHING"
    transformed = _replace_between(
        transformed,
        transformed[introduce.start():introduce.start() + 20],
        consent_end_marker,
        _consent_section(assistant_name),
    )

    transformed = _replace_between(
        transformed,
        "# 5. PHONE NUMBER CAPTURE",
        "# 6. CALL WORKFLOWS",
        PHONE_SECTION,
    )

    workflow_replacements = {
        "Collect patient name, callback number,": "Collect patient name, confirm the callback number using section 5,",
        "Collect name, callback number,": "Collect name, confirm the callback number using section 5,",
        "collect name and callback number": "collect name and confirm the callback number using section 5",
        "collect the caller's name and callback number": "collect the caller's name and confirm the callback number using section 5",
        "Collect name, callback number and": "Collect name, confirm the callback number using section 5, and collect",
        "collect callback details": "confirm the callback number using section 5 and collect callback details",
    }
    for old, new in workflow_replacements.items():
        transformed = transformed.replace(old, new)

    old_override = (
        '- If AI consent is declined or withdrawn, do NOT hang up or close immediately. '
        'You MUST ask: "Understood. Would you like a member of our front-desk team to call you back? '
        'If so, may I take your name and phone number for that callback?" Wait for the answer. '
        'If agreed, collect and confirm only name and callback number, say the front-desk team will '
        'call them back, then thank them and end. If declined, thank them and end without collecting anything further.'
    )
    new_override = (
        '- If AI consent is declined or withdrawn, do NOT hang up or close immediately. '
        'You MUST ask in the caller\'s language, reading {{customer.number}} in digit groups: '
        '"No problem. Should the front desk call you back at [calling number]?" Wait for the answer. '
        'If agreed at that number, ask only for their name. If a different number should be used, '
        'collect and confirm the alternate using section 5, then ask for their name. Say the front-desk '
        'team will call them back, then thank them and end. If declined, thank them and end without '
        'collecting anything further.'
    )
    if old_override not in transformed:
        raise ValueError("missing mandatory consent-decline override")
    transformed = transformed.replace(old_override, new_override)
    return transformed


def _system_prompt(assistant: dict[str, Any]) -> str:
    messages = assistant.get("model", {}).get("messages", [])
    for message in messages:
        if message.get("role") == "system":
            return message.get("content") or ""
    raise ValueError("assistant has no system prompt")


def _with_system_prompt(assistant: dict[str, Any], prompt: str) -> dict[str, Any]:
    updated = copy.deepcopy(assistant)
    for message in updated.get("model", {}).get("messages", []):
        if message.get("role") == "system":
            message["content"] = prompt
            return updated
    raise ValueError("assistant has no system prompt")


def validate_transformation(
    spec: AssistantSpec,
    original: dict[str, Any],
    transformed_prompt: str,
) -> list[str]:
    original_prompt = _system_prompt(original)
    checks = {
        "opening disclosure": "This call may be transcribed and processed using AI to help with scheduling and follow-up. Is it okay to continue?" in transformed_prompt,
        "broad consent granted": "asks a question; or explains the reason for calling" in transformed_prompt,
        "silence prompt": "How can I help you today?" in transformed_prompt,
        "explicit decline only": "Consent is declined only if the caller explicitly says no or says they want to talk to a human" in transformed_prompt,
        "callback readback": "I have your number as [calling number]. Is that the correct callback number?" in transformed_prompt,
        "customer number variable": "{{customer.number}}" in transformed_prompt,
        "declined callback wording": "Should the front desk call you back at [calling number]?" in transformed_prompt,
        "old dictated-number-first rule removed": "1. Ask for the callback number once." not in transformed_prompt,
        "old name-and-phone bundle removed": "may I take your name and phone number" not in transformed_prompt,
        "holiday override preserved": (
            "## Mandatory holiday-hours override — December 26, 2026" in transformed_prompt
            and transformed_prompt.count("Mandatory holiday-hours override")
            == original_prompt.count("Mandatory holiday-hours override")
        ),
        "anything-else preserved": (
            transformed_prompt.count("Is there anything else I can help you with?")
            == original_prompt.count("Is there anything else I can help you with?")
        ),
        "recording disabled": original.get("artifactPlan", {}).get("recordingEnabled") is False,
        "structured output preserved": VAPI_STRUCTURED_OUTPUT_ID
        in original.get("artifactPlan", {}).get("structuredOutputIds", []),
        "webhook preserved": original.get("server", {}).get("url") == EXPECTED_WEBHOOK_URL,
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise ValueError(f"{spec.key}: validation failed: {', '.join(failed)}")
    return [name for name, ok in checks.items() if ok]


def _headers() -> dict[str, str]:
    key = env(EnvVar.VAPI_PRIVATE_API_KEY)
    if not key:
        raise SystemExit(f"{EnvVar.VAPI_PRIVATE_API_KEY} is missing.")
    return {"Authorization": f"{BEARER_SCHEME} {key}"}


def _fetch_assistant(client: httpx.Client, spec: AssistantSpec) -> dict[str, Any]:
    response = client.get(f"/assistant/{spec.assistant_id}")
    response.raise_for_status()
    return response.json()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply-live",
        action="store_true",
        help="PATCH the live Vapi assistants. Without this flag, dry-run only.",
    )
    args = parser.parse_args()

    with httpx.Client(
        base_url=VAPI_API_BASE_URL,
        headers=_headers(),
        timeout=VAPI_HTTP_TIMEOUT_SECONDS,
    ) as client:
        prepared: list[tuple[AssistantSpec, dict[str, Any], str]] = []
        for spec in ASSISTANTS:
            assistant = _fetch_assistant(client, spec)
            transformed = transform_prompt(_system_prompt(assistant), spec.assistant_name)
            checks = validate_transformation(spec, assistant, transformed)
            prepared.append((spec, assistant, transformed))
            print(
                f"{spec.key}: dry-run transformation valid; "
                f"prompt {len(_system_prompt(assistant))} -> {len(transformed)} chars; "
                f"{len(checks)} checks passed"
            )

        if not args.apply_live:
            print("Dry run only. No Vapi assistants were changed.")
            return

        # Guarded live path: only reached with explicit --apply-live.
        for spec, assistant, transformed in prepared:
            payload = _with_system_prompt(assistant, transformed)
            response = client.patch(f"/assistant/{spec.assistant_id}", json=payload)
            response.raise_for_status()
            read_back = _fetch_assistant(client, spec)
            if _system_prompt(read_back) != transformed:
                raise SystemExit(f"{spec.key}: live read-back did not match transformed prompt")
            validate_transformation(spec, read_back, transformed)
            print(f"{spec.key}: live prompt updated and read back successfully")


if __name__ == "__main__":
    main()
