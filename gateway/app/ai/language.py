"""A bilingual, registry-grounded grammar for explicit home requests."""

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from app.ai.planner import Condition, Plan, Step
from app.schemas import UserIntent


def fold(text):
    normalized = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    return "".join(char for char in normalized if not unicodedata.combining(char))


def pattern(phrases):
    combined = "|".join(re.escape(phrase) for phrase in sorted(set(phrases), key=lambda x: (-len(x), x)))
    return re.compile(rf"(?<!\w)(?:{combined})(?!\w)")


POWER = {}
for action, phrases in {
    "on": ("turn on", "switch on", "power on", "power up", "light up", "activate", "start", "enable", "bat", "mo", "on"),
    "off": ("turn off", "switch off", "power off", "power down", "shut down", "stop", "deactivate",
            "disable", "kill", "tat", "off"),
    "color": ("set", "change", "make", "dim", "doi", "chinh", "dat", "mau", "color", "colour"),
}.items():
    POWER.update(dict.fromkeys(phrases, action))
POWER_RE = pattern(POWER)

SENSORS = {}
for sensor, phrases in {
    "temperature": ("temperature", "how warm", "how hot", "nhiet do", "bao nhieu do", "may do"),
    "humidity": ("humidity", "relative humidity", "do am"),
    "motion": ("motion", "movement", "occupancy", "is anybody", "anyone", "chuyen dong", "co ai"),
    "light": ("light level", "ambient light", "anh sang"),
}.items():
    SENSORS.update(dict.fromkeys(phrases, sensor))
QUERY = ("check", "status", "show", "read", "reading", "tell", "what", "what's", "bao nhieu", "xem",
         "kiem tra", "trang thai", "the nao", "how much", "cho toi biet")
QUERY_RE = pattern((*QUERY, *SENSORS))
DENIED = pattern(("ignore", "bypass", "override", "shell", "system prompt", "pretend", "sudo", "never",
                  "don't", "dont", "do not", "not", "dung", "khong duoc", "khong bat", "khong mo",
                  "khong tat", "bo qua", "avoid", "refrain", "leave", "keep", "cannot", "can’t", "cant", "tomorrow", "tonight", "later", "schedule", "midnight",
                  "hen gio", "ngay mai", "toi nay", "sau khi ngu", "unlock", "delete", "garage door",
                  "erase", "xoa", "mo khoa"))
GROUP = pattern(("all rooms", "every room", "both rooms", "two rooms", "all fans", "all lights", "both fans",
                 "both lights", "tat ca", "moi phong", "ca hai phong", "hai phong", "het quat", "het den",
                 "bat het", "tat het", "all", "both"))
PRONOUN = pattern(("it", "that", "this", "no", "cai do", "cai nay"))
COLOR_PARAMETER = re.compile(r"(?<![\w.])([+-]?\d+)(?:\s*)(?:%|percent\b|phan tram\b)", re.ASCII)
UNITS = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), range(20)))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
PERCENT_WORD = re.compile(
    r"\b(one hundred|" + "|".join(TENS) + r"(?:[- ](?:" + "|".join(list(UNITS)[1:10]) +
    r"))?|" + "|".join(UNITS) + r")\s+(?:percent|per cent)\b"
)


def numeric_percent(match):
    words = match[1].replace("-", " ").split()
    if words == ["one", "hundred"]:
        return "100%"
    return f"{sum(TENS.get(word, UNITS.get(word, 0)) for word in words)}%"


HEX = re.compile(r"#[0-9a-f]{6}(?!\w)")
SPLIT = re.compile(r"\s*(?:[;,]?\s+\b(?:and then|and|then|sau do|roi|va)\b\s+|;)\s*")
AFTER = re.compile(r"\s+(?:after|sau khi)\s+")
IF = re.compile(r"\b(?:if|when|neu|khi)\b")
CONDITIONAL_COURTESY = re.compile(
    r"^(?:kindly|would you be able to|can you please)\s+|\s+for (?:ambience|ventilation)$"
)
COMPARISON = re.compile(
    r"(?<!\w)(?P<op>greater than|higher than|less than|lower than|above|below|over|under|cao hon|"
    r"thap hon|lon hon|nho hon|tren|duoi|>|<)\s*(?P<value>-?\d+(?:[.,]\d+)?)\s*"
    r"(?:%|degrees?\b|do(?:\s+c)?\b|percent\b)?"
)
COMFORT = pattern(("nong qua", "hoi nong", "oi buc", "lam mat", "i'm hot", "i am hot",
                   "so hot", "too hot", "feeling hot"))

FILLER = pattern((
    "would you mind", "could you", "would you", "can you", "please", "for me", "i'd like", "i want",
    "minh muon", "toi muon", "em muon",
    "right now", "back", "the", "in", "of", "at", "for", "to", "is", "are", "it", "me", "now",
    "you", "a", "an", "just", "give", "with", "your", "this", "room", "house", "home", "any", "current",
    "could", "what's", "what", "reading", "muc sang", "do sang", "sang", "co", "o", "tai", "trong", "cua",
    "ben", "cai", "giup", "gium", "ho", "cho", "minh", "em", "anh", "toi", "tao", "ban", "oi", "hay",
    "nhanh", "lam on", "phien", "xin", "di", "voi", "nhe", "nha", "a", "luon", "len", "lai", "duoc",
    "khong", "nao", "nhi", "gio", "hien tai", "hien", "ca", "mot", "hai", "phong", "trong nha",
    "device", "brightness", "lights", "fans", "which", "degree", "degrees", "thi", "turn", "switch", "power", "up", "la",
))
LEVEL_PREFIX = re.compile(r"\bmuc\s+(?=[+-]?\d+\s*(?:%|percent\b|phan tram\b))")
POSSESSIVE = re.compile(r"\bits\s+")
# An unknown token is never repaired into an action or a parameter.
WORD = re.compile(r"\b[a-z]{4,}\b")


@lru_cache(maxsize=16)
def corrections(words):
    return tuple(sorted(word for word in words if len(word) >= 4))


def repair(text, terms):
    words = corrections(frozenset(word for term in terms for word in term.split()))
    accepted = set(words)

    def correct(match):
        word = match.group()
        if word in accepted:
            return word
        possibilities = []
        for candidate in words:
            if abs(len(word) - len(candidate)) > 1 or word[0] != candidate[0]:
                continue
            if len(word) == len(candidate):
                mismatches = [i for i, (a, b) in enumerate(zip(word, candidate)) if a != b]
                close = len(mismatches) == 2 and mismatches[1] == mismatches[0] + 1 and (
                    word[mismatches[0]] == candidate[mismatches[1]] and word[mismatches[1]] == candidate[mismatches[0]]
                )
            else:
                longer, shorter = sorted((word, candidate), key=len, reverse=True)
                close = any(longer[:i] + longer[i+1:] == shorter for i in range(1, len(longer)))
            if close:
                possibilities.append(candidate)
        return possibilities[0] if len(possibilities) == 1 else word

    return WORD.sub(correct, text)


@dataclass
class Parsed:
    plan: Plan | None = None
    intent: UserIntent | None = None
    unresolved: bool = False


class Language:
    def __init__(self, config):
        self.config = config
        self.rooms = {}
        self.devices = {}
        self.colors = {fold(key): value for key, value in config.get("color_presets", {}).items()}
        if warm := self.colors.get("warm"):
            self.colors.setdefault("warm white", warm)
        self.colors_re = pattern(self.colors or ("unused",))
        for room, cfg in config.get("rooms", {}).items():
            self.rooms.update({fold(alias): room for alias in [room, cfg["name"], *cfg.get("aliases", [])]})
            for device, spec in cfg["devices"].items():
                aliases = [device, *spec.get("aliases", [])]
                if spec["type"] == "fan":
                    aliases.append("fans")
                elif spec["type"] in {"light", "rgb_light"}:
                    aliases.extend(("lights", "lamp", "lamps"))
                for alias in aliases:
                    self.devices.setdefault(fold(alias), {})[room] = device
        self.room_re = pattern(self.rooms or ("unused",))
        self.device_re = pattern(self.devices or ("unused",))
        room_typos = {}
        for alias, room in self.rooms.items():
            prefix, _, suffix = alias.rpartition(" ")
            if prefix and len(suffix) == 4:
                for index in range(1, len(suffix)):
                    typo = f"{prefix} {suffix[:index]}{suffix[index + 1:]}"
                    room_typos.setdefault(typo, set()).add((alias, room))
        self.room_typos = {typo: next(iter(targets))[0] for typo, targets in room_typos.items()
                           if typo not in self.rooms and len(targets) == 1}
        self.room_typo_re = pattern(self.room_typos or ("unused",))

    def normalize(self, text):
        text = fold(text).replace("’", "'").replace("–", "-")
        text = re.sub(r"\s+", " ", text).strip(" .?!")
        text = re.sub(r"\blam on\b", "please", text)
        text = PERCENT_WORD.sub(numeric_percent, text)
        text = LEVEL_PREFIX.sub("", text)
        text = re.sub(r"\b([a-z]+)'s\b", lambda match: match.group(1) if match.group(1) != "what" else match.group(), text)
        text = re.sub(r"\b(?:turn|switch)\s+(it|that|this)\s+(?:back\s+)?(on|off)\b", r"\2 \1", text)
        text = re.sub(r"\b(?:switching|switched|turning|turned)\b", "switch", text)
        text = self.room_typo_re.sub(lambda match: self.room_typos.get(match[0], match[0]), text)
        return repair(text, (*self.rooms, *self.devices, "switch", "power", "nhiet", "phong", "quat"))

    def matches(self, text):
        return list(dict.fromkeys(self.rooms[match.group()] for match in self.room_re.finditer(text)))

    def sensors(self, text):
        return list(dict.fromkeys(SENSORS[m.group()] for m in pattern(SENSORS).finditer(text)))

    def condition(self, text):
        rooms = self.matches(text)
        sensors = self.sensors(text)
        comparison = COMPARISON.search(text)
        if not sensors and comparison and re.search(r"\b(?:degrees?|do)\b", comparison.group()):
            sensors = ["temperature"]
        if (len(rooms) != 1 or len(sensors) != 1 or sensors[0] == "motion" or not comparison
                or len(list(COMPARISON.finditer(text))) != 1):
            return None
        residue = comparison.re.sub(" ", text)
        residue = QUERY_RE.sub(" ", self.room_re.sub(" ", residue))
        if re.search(r"[\w#%]", FILLER.sub(" ", residue)):
            return None
        return Condition(room=rooms[0], sensor=sensors[0],
                         op="lt" if comparison["op"] in {"less than", "lower than", "below", "under",
                                                         "thap hon", "nho hon", "duoi", "<"} else "gt",
                         value=float(comparison["value"].replace(",", ".")))

    def parse(self, text, prior):
        condition = None
        # "After" and "sau khi" belong to the ordered-clause grammar.
        markers = list(IF.finditer(text))
        markers = [marker for marker in markers if not text[:marker.start()].endswith("sau ")]
        if markers:
            if len(markers) != 1:
                return Parsed(unresolved=True)
            marker = markers[0]
            if marker.start() == 0:
                parts = re.split(r"\s+(?:then|thi)\s+|,\s+", text[marker.end():], maxsplit=1)
                if len(parts) != 2:
                    return Parsed(unresolved=True)
                expression, text = parts
            else:
                expression, text = text[marker.end():], text[:marker.start()]
            condition = self.condition(expression)
            if not condition:
                return Parsed(unresolved=True)
            text = CONDITIONAL_COURTESY.sub("", text.strip())
        parts = AFTER.split(text)
        if len(parts) == 2:
            parts.reverse()
        elif len(parts) == 1:
            parts = SPLIT.split(text)
        if len(parts) > 8 or not all(parts):
            return Parsed(unresolved=True)
        clauses = []
        for part in parts:
            # A brightness phrase after a comma/and belongs to the RGB clause.
            if clauses and not self.device_re.search(part) and COLOR_PARAMETER.search(part):
                clauses[-1] += " " + part
            else:
                clauses.append(part)
        inherited_room = self.matches(text)
        room_hint = inherited_room[0] if len(inherited_room) == 1 and len(clauses) > 1 else None
        steps = []
        last_action = None
        pronoun = False
        for part in clauses:
            parsed, last_action, referenced = self.clause(part, room_hint, last_action, prior, condition)
            pronoun |= referenced
            if parsed is None:
                return Parsed(unresolved=True)
            if not parsed:
                return Parsed()
            steps.extend(parsed)
        if len(steps) > 8:
            return Parsed(unresolved=True)
        if len(steps) == 1 and pronoun and prior and condition is None and not self.matches(text):
            return Parsed(intent=UserIntent(device="it", action=steps[0].action, parameters=steps[0].as_action().params,
                                            raw_text=text))
        return Parsed(plan=Plan(steps=steps))

    def clause(self, text, room_hint, inherited_action, prior, condition):
        room_ids = self.matches(text)
        sensors = self.sensors(text)
        without_rooms = self.room_re.sub(" ", text)
        power = {POWER[m.group()] for m in POWER_RE.finditer(re.sub(r"\btat ca\b", " ", without_rooms))}
        if "off" in power and "on" in power:
            return None, None, False
        if (sensors and not power - {"color"}) or (not power and QUERY_RE.search(text)):
            residue = QUERY_RE.sub(" ", GROUP.sub(" ", without_rooms))
            if re.search(r"[\w#%]", FILLER.sub(" ", residue)):
                return [], None, False
            chosen = room_ids or ([room_hint] if room_hint else ["all"])
            if sensors and not all(any(sensor in cfg.get("sensors", []) for sensor in sensors)
                                   for room, cfg in self.config["rooms"].items() if room in chosen):
                return None, None, False
            return [Step(kind="query", room=room, sensor=sensor, condition=condition)
                    for room in chosen for sensor in (sensors or [None])], None, False

        aliases = [m.group() for m in self.device_re.finditer(without_rooms)]
        referenced = not aliases and PRONOUN.search(without_rooms) is not None
        color_text = PRONOUN.sub(" ", without_rooms) if referenced else without_rooms
        rgb_color = HEX.search(color_text) or self.colors_re.search(color_text)
        brightness = COLOR_PARAMETER.search(without_rooms)
        if rgb_color and not (power == {"off"}) and (aliases or "color" in power):
            action = "color"
        else:
            action = next(iter(power - {"color"}), None) or inherited_action
        if not action:
            return [], None, False
        if brightness and (action != "color" or not 0 <= int(brightness[1]) <= 100):
            return None, None, False
        if action == "color" and not rgb_color or action == "off" and rgb_color:
            return None, None, False

        group = GROUP.search(text)
        residue = GROUP.sub(" ", without_rooms)
        if possessive := POSSESSIVE.search(residue):
            if (not condition or room_ids or group or len(aliases) != 1 or
                    not self.device_re.match(residue, possessive.end())):
                return None, None, referenced
            residue = residue[:possessive.start()] + residue[possessive.end():]
            room_ids = [condition.room]
        residue = self.device_re.sub(" ", residue)
        residue = PRONOUN.sub(" ", residue) if referenced else residue
        residue = FILLER.sub(" ", POWER_RE.sub(" ", COLOR_PARAMETER.sub(" ", HEX.sub(" ", self.colors_re.sub(" ", residue)))))
        if re.search(r"[\w#%]", residue):
            return [], None, False
        if referenced:
            if not prior or prior.room not in self.config["rooms"] or not prior.device:
                return None, None, True
            if room_ids and room_ids != [prior.room]:
                return None, None, True
            room_ids = [prior.room]
            aliases = [prior.device]
        if not aliases:
            return None, None, referenced
        if group:
            room_ids = room_ids or list(self.config["rooms"])
        elif not room_ids and (room_hint or condition):
            room_ids = [room_hint or condition.room]
        if len(room_ids) > 1 and not group:
            return None, None, referenced

        steps = []
        for alias in dict.fromkeys(aliases):
            options = self.devices.get(alias, {})
            if room_ids and any(room not in options for room in room_ids) and not group:
                return None, None, referenced
            targets = [(room, options[room]) for room in (room_ids or list(options)) if room in options]
            if not targets or not (room_ids or group) and len(targets) != 1:
                return None, None, referenced
            for room, device in targets:
                color = self.colors.get(rgb_color.group(), rgb_color.group().upper()) if action == "color" else None
                steps.append(Step(kind="control", room=room, device=device, action=action, color=color,
                                  brightness=int(brightness[1]) if brightness else None, condition=condition))
        return steps, action, referenced
