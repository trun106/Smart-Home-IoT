"""Conservative grounding for indirect requests and model-assisted parsing."""

import re

from app.ai.language import COMFORT, pattern
from app.ai.planner import Plan, Step

HOTTEST = re.compile(
    r"^(?:phong nao (?:dang )?nong (?:nhat|hon)|"
    r"(?:which|what) room (?:is )?(?:the )?(?:hottest|warmest|hotter|warmer))$"
)
PRIOR_OFF = re.compile(
    r"^(?:(?:please |kindly )?(?:turn|switch|power) off (?:the )?(?:device|appliance|one) "
    r"(?:that )?(?:i|you) (?:just )?(?:turned|switched|switch) on"
    r"|tat (?:cai )?(?:thiet bi|den|quat) vua bat(?: hoi nay)?)$"
)
SUGGESTION = pattern(("toi qua", "too dark", "sang hon", "brighter", "mat hon", "cooler",
                      "chuan bi di ngu", "prepare for bed", "getting ready for bed"))
COURTESY = re.compile(r"(?:^|(?<=, ))(?:kindly|would you be able to|can you please)\s+|\s+(?:for ambience|for ventilation)$")


def contextual_plan(text, prior, registry):
    if HOTTEST.fullmatch(text):
        return Plan(steps=[Step(kind="query", room="all", sensor="temperature", aggregate="max")])
    if PRIOR_OFF.fullmatch(text) and prior and prior.action in {"on", "color"}:
        device = registry["rooms"].get(prior.room, {}).get("devices", {}).get(prior.device, {})
        named = re.search(r"\b(den|quat)\b", text)
        expected_type = "fan" if named and named[1] == "quat" else "light" if named else None
        if "off" in device.get("actions", ()) and (not expected_type or
                device.get("type") == expected_type or expected_type == "light" and device.get("type") == "rgb_light"):
            return Plan(steps=[Step(kind="control", room=prior.room, device=prior.device, action="off")])
    return None


def suggestion(text):
    if PRIOR_OFF.fullmatch(text):
        return "Which device should I turn off? There is no confirmed last-on target in this conversation."
    if SUGGESTION.search(text) or COMFORT.search(text):
        if re.search(r"chuan bi di ngu|prepare for bed|getting ready for bed", text):
            return "Run Sleep Mode? Please confirm by naming the scene."
        if re.search(r"sang hon|brighter|toi qua|too dark", text):
            return "Which light should I adjust? Name the room and, for RGB, the desired brightness."
        return "Would you like me to turn on a fan? Specify the room."
    return None


def ground_for_model(grammar, normalized, prior):
    """Normalize bounded expressions while preserving clause order and all slots."""
    text = COURTESY.sub("", normalized)
    parsed = grammar.parse(text, prior)
    if parsed.plan:
        return parsed.plan
    if parsed.intent and prior:
        return Plan(steps=[Step(kind="control", room=prior.room, device=prior.device,
                                action=parsed.intent.action, **parsed.intent.parameters)])
    return None
