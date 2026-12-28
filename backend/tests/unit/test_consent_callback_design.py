from app.domain.call_rules import normalize_phone_number, resolve_patient_phone
from scripts.manage_vapi_structured_output import SCHEMA_PROPERTIES
from scripts.update_sharma_consent_callback_prompts import transform_prompt


def test_phone_normalization_and_safety_net():
    assert normalize_phone_number("+1 (416) 555-0199") == "+14165550199"
    assert normalize_phone_number("4165550199") == "+14165550199"
    assert normalize_phone_number("123") is None
    assert resolve_patient_phone("+14165550199", "+10000000001") == "+14165550199"
    assert resolve_patient_phone("", "+10000000001") == "+10000000001"
    assert resolve_patient_phone("invalid", "+10000000001") == "+10000000001"


def test_structured_output_descriptions_match_approved_logic():
    consent = SCHEMA_PROPERTIES["consentStatus"]["description"]
    callback = SCHEMA_PROPERTIES["callbackConsent"]["description"]
    phone = SCHEMA_PROPERTIES["patientPhone"]["description"]

    assert "yes, okay, ok, right, hmm" in consent
    assert "asks a question" in consent
    assert "explicitly says no, asks for a human" in consent
    assert "silence continues" in consent
    assert "confirmed calling number or at an alternate number" in callback
    assert "final callback number" in phone
    assert "output that calling number exactly" in phone
    assert "output that alternate number" in phone
    assert "staffMessageDetail" in SCHEMA_PROPERTIES
    assert "expectedArrivalTime" in SCHEMA_PROPERTIES


def test_prompt_transformation_preserves_overrides_and_removes_old_rules():
    prompt = """# 2. OPENING & CONSENT
Immediately after handoff, speak first in {{preferredLanguage}}.

Introduce yourself as Ashley, the clinic's virtual assistant. Explain that the conversation may be transcribed and processed using AI to assist with scheduling and follow-up. Ask whether the caller is comfortable continuing.
Clear agreement: acknowledge and ask how you can help.

Unclear or silence: repeat the consent question once. If still unclear, treat as declined.

Declined or withdrawn consent: stop normal call handling. Do not persuade or ask why. Do NOT thank the caller for calling, say goodbye, invoke the end-call tool, or end the call yet.

You MUST next ask, in the caller's language: "Understood. Would you like a member of our front-desk team to call you back? If so, may I take your name and phone number for that callback?" Then wait for the caller's answer.

If they agree, collect and confirm only their name and callback phone number using the capture rules. Then say the front-desk team will call them back, thank them, and end the call. Do not ask about their dental concern or continue normal call handling.

If they decline the callback, thank them and end the call without collecting anything further.

If consent was already obtained by the router and passed to you, do not ask again.

Emergency instructions always override consent.



# 3. LANGUAGE DETECTION & SWITCHING
Respond in the caller's language.

# 5. PHONE NUMBER CAPTURE
1. Ask for the callback number once.
2. Accept English, Hindi or mixed-language number words.

# 6. CALL WORKFLOWS
**New appointment:** Collect patient name, callback number, reason and preferred date/time.
**General questions:** If any part cannot be answered, collect the caller's name and callback number. Ask "Is there anything else I can help you with?"

## Mandatory closing and consent-decline override — December 22, 2026
- After answering a general question, ask "Is there anything else I can help you with?"
- If AI consent is declined or withdrawn, do NOT hang up or close immediately. You MUST ask: "Understood. Would you like a member of our front-desk team to call you back? If so, may I take your name and phone number for that callback?" Wait for the answer. If agreed, collect and confirm only name and callback number, say the front-desk team will call them back, then thank them and end. If declined, thank them and end without collecting anything further.

## Mandatory holiday-hours override — December 26, 2026
- Holiday closures override regular hours.
"""

    transformed = transform_prompt(prompt, "Ashley")

    assert "Hello, I’m Ashley, the clinic’s virtual assistant." in transformed
    assert "Is it okay to continue?" in transformed
    assert "yes, okay, ok, right, hmm" in transformed
    assert "How can I help you today?" in transformed
    assert "Should the front desk call you back at [calling number]?" in transformed
    assert "I have your number as [calling number]. Is that the correct callback number?" in transformed
    assert "{{customer.number}}" in transformed
    assert "confirm the callback number using section 5" in transformed
    assert "Ask for the callback number once" not in transformed
    assert "may I take your name and phone number" not in transformed
    assert "Mandatory holiday-hours override" in transformed
    assert transformed.count("Is there anything else I can help you with?") == 2
