"""Prepare/apply Sharma cancellation-rebooking prompt changes.

Default is a read-only dry run. Live application requires --apply-live and
VAPI_PRIVATE_API_KEY. The transformation is idempotent.
"""

from __future__ import annotations

import argparse
import copy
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
MARKER = "## Mandatory cancellation rebooking question — December 28, 2026"
SECTION = f"""{MARKER}
This section applies only when the caller asks to cancel an existing appointment. Keep speaking in the caller's language consistently; translate the quoted question naturally without switching languages.

After capturing the existing appointment date/time (if known) and before the anything-else closing, you MUST ask: "Would you like the front desk to help you rebook for another date or time, or would you like to cancel only?" Wait for the answer.

- If the caller wants rebooking help, capture their preferred rebooking date/time. Then ask once whether there is an alternative date/time that would also work, unless they already offered one. Retain and confirm both the preferred and alternative preferences back to the caller. Respect clinic hours, holiday closures, and early-close days for rebooking preferences; do not accept or record a rebooking preference on a closed date or after an early close, and ask for another date/time on or after reopening/within hours.
- If the caller says cancel only, do not ask for rebooking preferences.
- Clearly say the cancellation and any rebooking request are tentative pending front-desk review. Never confirm that the appointment has been cancelled or rebooked, and never promise availability.
- This remains a cancellation request even when rebooking help is wanted. The existing appointment stays separate from the preferred and alternative rebooking preferences.
- After this cancellation/rebooking flow is complete, continue to the mandatory anything-else closing unless an exception in that section applies.
"""


@dataclass(frozen=True)
class AssistantSpec:
    key: str
    assistant_id: str


ASSISTANTS = (
    AssistantSpec("english", "2832086a-fdf6-4c8a-b898-eecc81cc28ed"),
    AssistantSpec("hindi", "63dc69b3-f509-4df2-90b0-c8328f86ffdc"),
    AssistantSpec("punjabi", "d868aa55-011f-4101-b248-38cbe9041461"),
)


def transform_prompt(prompt: str) -> str:
    if MARKER in prompt:
        return prompt
    closing_marker = "## Mandatory closing and consent-decline override — December 22, 2026"
    if closing_marker not in prompt:
        raise ValueError("missing mandatory closing section")
    transformed = prompt.replace(closing_marker, SECTION + "\n\n" + closing_marker, 1)
    # The older workflow says not to ask for a secondary preference. The new
    # mandatory section is the specific exception for cancellation rebooking;
    # make that explicit where the older sentence appears.
    transformed = transformed.replace(
        "Do not ask for a secondary preference if the caller does not offer one.",
        "Do not ask for a secondary preference if the caller does not offer one, except for the one alternative asked in the mandatory cancellation rebooking section.",
    )
    return transformed


def _system_prompt(assistant: dict[str, Any]) -> str:
    for message in assistant.get("model", {}).get("messages", []):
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
    spec: AssistantSpec, original: dict[str, Any], transformed_prompt: str
) -> list[str]:
    original_prompt = _system_prompt(original)
    checks = {
        "cancellation rebooking section": MARKER in transformed_prompt,
        "rebooking question": "Would you like the front desk to help you rebook for another date or time, or would you like to cancel only?" in transformed_prompt,
        "alternative asked once": "ask once whether there is an alternative" in transformed_prompt,
        "tentative cancellation/rebooking": "cancellation and any rebooking request are tentative pending front-desk review" in transformed_prompt,
        "never confirm cancellation/rebooking": "Never confirm that the appointment has been cancelled or rebooked" in transformed_prompt,
        "holiday override preserved": (
            "## Mandatory holiday-hours override — December 26, 2026" in transformed_prompt
            and transformed_prompt.count("Mandatory holiday-hours override")
            == original_prompt.count("Mandatory holiday-hours override")
        ),
        "consent preserved": "Is it okay to continue?" in transformed_prompt,
        "callback readback preserved": "{{customer.number}}" in transformed_prompt,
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


def _fetch(client: httpx.Client, spec: AssistantSpec) -> dict[str, Any]:
    response = client.get(f"/assistant/{spec.assistant_id}")
    response.raise_for_status()
    return response.json()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply-live", action="store_true")
    args = parser.parse_args()
    with httpx.Client(
        base_url=VAPI_API_BASE_URL,
        headers=_headers(),
        timeout=VAPI_HTTP_TIMEOUT_SECONDS,
    ) as client:
        prepared = []
        for spec in ASSISTANTS:
            assistant = _fetch(client, spec)
            transformed = transform_prompt(_system_prompt(assistant))
            checks = validate_transformation(spec, assistant, transformed)
            prepared.append((spec, assistant, transformed))
            print(
                f"{spec.key}: prompt {len(_system_prompt(assistant))} -> "
                f"{len(transformed)} chars; {len(checks)} checks passed"
            )
        if not args.apply_live:
            print("Dry run only. No Vapi assistants were changed.")
            return
        for spec, assistant, transformed in prepared:
            response = client.patch(
                f"/assistant/{spec.assistant_id}",
                json=_with_system_prompt(assistant, transformed),
            )
            response.raise_for_status()
            read_back = _fetch(client, spec)
            if _system_prompt(read_back) != transformed:
                raise SystemExit(f"{spec.key}: live read-back mismatch")
            validate_transformation(spec, read_back, transformed)
            print(f"{spec.key}: live prompt updated and read back successfully")


if __name__ == "__main__":
    main()
