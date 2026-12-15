"""3-tier TinyRAG memory layer: Buffer Window, Session FAISS, and Knowledge Base FAISS."""

from __future__ import annotations

import hashlib
import json
import re
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from collections import OrderedDict

from app.api_policy import conversation
from typing import Any

import faiss
import numpy as np

CONCEPT_MAP: dict[str, str] = {
    "quạt": "concept_fan",
    "quat": "concept_fan",
    "fan": "concept_fan",
    "nóng": "concept_hot",
    "hot": "concept_hot",
    "oi": "concept_hot",
    "mát": "concept_cool",
    "cool": "concept_cool",
    "đèn": "concept_light",
    "den": "concept_light",
    "light": "concept_light",
    "led": "concept_light",
    "lamp": "concept_light",
    "rgb": "concept_rgb",
    "neopixel": "concept_rgb",
    "màu": "concept_rgb",
    "color": "concept_rgb",
    "phòng khách": "concept_living_room",
    "phong khach": "concept_living_room",
    "living room": "concept_living_room",
    "living_room": "concept_living_room",
    "phòng ngủ": "concept_bedroom",
    "phong ngu": "concept_bedroom",
    "bedroom": "concept_bedroom",
    "bật": "concept_on",
    "mở": "concept_on",
    "on": "concept_on",
    "tắt": "concept_off",
    "đóng": "concept_off",
    "off": "concept_off",
    "nhiệt độ": "concept_temp",
    "temperature": "concept_temp",
    "độ ẩm": "concept_humidity",
    "humidity": "concept_humidity",
    "chuyển động": "concept_motion",
    "motion": "concept_motion",
    "pir": "concept_motion",
    "sleep": "concept_sleep",
    "ngủ": "concept_sleep",
    "bed": "concept_sleep",
    "night": "concept_sleep",
    "movie": "concept_movie",
    "phim": "concept_movie",
    "cinema": "concept_movie",
    "thư giãn": "concept_movie",
    "study": "concept_study",
    "học": "concept_study",
    "read": "concept_study",
    "đọc": "concept_study",
    "work": "concept_study",
    "party": "concept_party",
    "tiệc": "concept_party",
}


class LocalBilingualEmbedder:
    """Fast, deterministic bilingual (VI/EN) feature-hashed embedder for FAISS."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def _add_token(self, vec: np.ndarray, token: str, weight: float) -> None:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % self.dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    def embed_one(self, text: str) -> np.ndarray:
        """Embed a single text string into a normalized float32 vector."""
        vec = np.zeros(self.dim, dtype="float32")
        lowered = text.lower().strip()
        if not lowered:
            return vec

        # Concept expansion for bilingual Vietnamese/English matching
        for phrase, concept in CONCEPT_MAP.items():
            if phrase in lowered:
                self._add_token(vec, concept, 2.5)

        words = re.findall(r"[\w]+", lowered, flags=re.UNICODE)
        for i, word in enumerate(words):
            self._add_token(vec, f"w:{word}", 1.5)
            if i + 1 < len(words):
                self._add_token(vec, f"bi:{word}_{words[i + 1]}", 1.2)
            padded = f"<{word}>"
            for n in (3, 4):
                for j in range(max(0, len(padded) - n + 1)):
                    self._add_token(vec, f"c{n}:{padded[j : j + n]}", 0.5)

        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return vec

    def embed_batch(self, texts: list[str]) -> np.ndarray:
        """Embed a list of strings into an L2-normalized (N, dim) float32 matrix."""
        if not texts:
            return np.zeros((0, self.dim), dtype="float32")
        mat = np.vstack([self.embed_one(t) for t in texts]).astype("float32")
        faiss.normalize_L2(mat)
        return mat


@dataclass
class TurnRecord:
    """Single conversational turn stored in Buffer Window Memory."""

    raw_text: str
    intent_type: str
    room: str | None = None
    device: str | None = None
    action: str | None = None
    params: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class BufferWindowMemory:
    """Retains the most recent k conversational turns for pronoun & room continuity."""

    def __init__(self, k: int = 5) -> None:
        self.k = k
        self._turns: deque[TurnRecord] = deque(maxlen=k)

    def add_turn(self, turn: TurnRecord) -> None:
        """Append a turn to the sliding buffer window."""
        self._turns.append(turn)

    def last_actionable_turn(self) -> TurnRecord | None:
        """Return the most recent turn that targeted a specific room/device."""
        for turn in reversed(self._turns):
            if turn.device and turn.room and turn.room != "all":
                return turn
        return None

    def last_control_turn(self) -> TurnRecord | None:
        return next((turn for turn in reversed(self._turns) if turn.intent_type == "control"), None)

    def last_mentioned_room(self) -> str | None:
        """Return the most recently referenced single room."""
        for turn in reversed(self._turns):
            if turn.room and turn.room != "all":
                return turn.room
        return None

    def clear(self) -> None:
        """Clear all buffered turns."""
        self._turns.clear()

    def __len__(self) -> int:
        return len(self._turns)


class SessionFaissStore:
    """In-session FAISS vector store tracking conversational history and device states."""

    def __init__(self, embedder: LocalBilingualEmbedder) -> None:
        self.embedder = embedder
        self.index = faiss.IndexFlatIP(embedder.dim)
        self.records: list[dict[str, Any]] = []

    def add_turn(self, text: str, metadata: dict[str, Any]) -> None:
        """Index a conversational turn and its executed metadata."""
        vec = self.embedder.embed_batch([text])
        self.index.add(vec)
        self.records.append({"text": text, **metadata})

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        """Semantic search over earlier turns in the active session."""
        if self.index.ntotal == 0:
            return []
        k = min(top_k, self.index.ntotal)
        q_vec = self.embedder.embed_batch([query])
        scores, indices = self.index.search(q_vec, k)
        results: list[dict[str, Any]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            results.append({"score": round(float(score), 3), **self.records[idx]})
        return results

    def check_contradiction_or_redundancy(
        self,
        room: str,
        device: str,
        action: str,
        current_state: Any,
    ) -> str | None:
        """Detect redundant commands or rapid state reversals against live/session state."""
        if isinstance(current_state, bool):
            if action == "on" and current_state is True:
                return f"Session check: {room}.{device} is already ON (idempotent re-confirmation)."
            if action == "off" and current_state is False:
                return f"Session check: {room}.{device} is already OFF (idempotent re-confirmation)."
        elif isinstance(current_state, dict):
            is_on = bool(current_state.get("on", False))
            if action == "off" and not is_on:
                return f"Session check: {room}.{device} is already OFF."

        for rec in reversed(self.records):
            if rec.get("room") == room and rec.get("device") == device:
                prev_action = rec.get("action")
                if prev_action and prev_action != action and {prev_action, action} <= {"on", "off"}:
                    return (
                        f"Session FAISS: reversing recent '{prev_action}' -> '{action}' "
                        f"on {room}.{device}."
                    )
                break
        return None

    def clear(self) -> None:
        """Reset the in-session FAISS index."""
        self.index = faiss.IndexFlatIP(self.embedder.dim)
        self.records.clear()

    def __len__(self) -> int:
        return len(self.records)


class KnowledgeBaseFaissStore:
    """Persistent FAISS index encoding YAML device capabilities, rules, and semantic scenes."""

    def __init__(self, embedder: LocalBilingualEmbedder, index_dir: Path) -> None:
        self.embedder = embedder
        self.index_dir = index_dir
        self.index_path = index_dir / "kb.faiss"
        self.meta_path = index_dir / "kb_meta.json"
        self.custom_scenes_path = index_dir / "custom_scenes.json"
        self.index = faiss.IndexFlatIP(embedder.dim)
        self.docs: list[dict[str, Any]] = []

    def _load_custom_scenes(self) -> dict[str, dict[str, Any]]:
        if not self.custom_scenes_path.exists():
            return {}
        try:
            data = json.loads(self.custom_scenes_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def build_from_registry(self, registry: dict[str, Any]) -> int:
        """Build persistent FAISS index from devices.yaml, custom scenes, and smart-home rules."""
        docs: list[dict[str, Any]] = [
            {
                "kind": "rule",
                "room": None,
                "device": "fan",
                "text": (
                    "Comfort cooling rule: When user says 'Tao nóng quá' or 'I am hot' without a room, "
                    "check PIR motion occupancy and compare DHT20 temperature across rooms to turn on the fan."
                ),
            },
            {
                "kind": "rule",
                "room": None,
                "device": None,
                "text": (
                    "Pronoun follow-up rule: When user says 'turn it off', 'tắt nó đi', or 'switch it on', "
                    "resolve 'it'/'nó' from Buffer Window Memory's most recent actionable room and device."
                ),
            },
            {
                "kind": "rule",
                "room": "all",
                "device": None,
                "text": (
                    "Multi-device group rule: When user says 'all lights', 'all fans', 'tất cả', or 'bật hết', "
                    "execute the action across all matching rooms."
                ),
            },
        ]

        for room_id, cfg in registry.get("rooms", {}).items():
            room_name = cfg.get("name", room_id)
            aliases = ", ".join(str(a) for a in cfg.get("aliases", []))
            sensors = ", ".join(str(s) for s in cfg.get("sensors", []))
            docs.append(
                {
                    "kind": "room",
                    "room": room_id,
                    "device": None,
                    "text": (
                        f"Room {room_name} (id={room_id}, aliases: {aliases}) "
                        f"has sensors: {sensors}."
                    ),
                }
            )
            for dev_id, dev_cfg in cfg.get("devices", {}).items():
                dev_aliases = ", ".join(str(a) for a in dev_cfg.get("aliases", []))
                actions = ", ".join(str(a) for a in dev_cfg.get("actions", []))
                rpc = dev_cfg.get("rpc_method", "setDevice")
                docs.append(
                    {
                        "kind": "device",
                        "room": room_id,
                        "device": dev_id,
                        "rpc_method": rpc,
                        "text": (
                            f"Device {dev_id} in {room_name} ({room_id}): "
                            f"aliases [{dev_aliases}], actions [{actions}], RPC {rpc}."
                        ),
                    }
                )

        merged_scenes: dict[str, dict[str, Any]] = {}
        for scene_id, sc in registry.get("scenes", {}).items():
            merged_scenes[scene_id] = {**sc, "custom": False}
        for scene_id, sc in self._load_custom_scenes().items():
            merged_scenes[scene_id] = {**sc, "custom": True}

        for scene_id, sc in merged_scenes.items():
            name = sc.get("name", scene_id)
            triggers = sc.get("triggers", name)
            docs.append(
                {
                    "kind": "scene",
                    "scene_id": scene_id,
                    "name": name,
                    "triggers": triggers,
                    "actions": sc.get("actions", []),
                    "custom": bool(sc.get("custom", False)),
                    "text": f"Scene {name} ({scene_id}): {triggers}",
                }
            )

        self.docs = docs
        self.index = faiss.IndexFlatIP(self.embedder.dim)
        if docs:
            vectors = self.embedder.embed_batch([d["text"] for d in docs])
            self.index.add(vectors)

        self.index_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self.index_path))
        self.meta_path.write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8")
        return len(docs)

    def list_scenes(self) -> list[dict[str, Any]]:
        """Return all YAML + custom scenes currently indexed in KB FAISS."""
        return [
            {
                "id": d["scene_id"],
                "name": d["name"],
                "triggers": d["triggers"],
                "actions": d.get("actions", []),
                "custom": bool(d.get("custom", False)),
            }
            for d in self.docs
            if d.get("kind") == "scene"
        ]

    def add_custom_scene(self, scene: dict[str, Any], registry: dict[str, Any]) -> int:
        """Persist a user-taught custom scene and rebuild the FAISS KB index."""
        custom = self._load_custom_scenes()
        custom[scene["id"]] = {
            "name": scene["name"],
            "triggers": scene["triggers"],
            "actions": scene["actions"],
        }
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.custom_scenes_path.write_text(
            json.dumps(custom, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return self.build_from_registry(registry)

    def search_scenes(self, query: str, min_score: float = 0.42) -> dict[str, Any] | None:
        """Find the best matching semantic scene in KB FAISS above min_score."""
        hits = self.search(query, top_k=len(self.docs) or 5)
        for hit in hits:
            if hit.get("kind") == "scene" and float(hit.get("score", 0.0)) >= min_score:
                return hit
        return None

    def load_or_build(self, registry: dict[str, Any]) -> int:
        """Load persisted KB FAISS index if present, otherwise build from registry."""
        if self.index_path.exists() and self.meta_path.exists():
            try:
                self.index = faiss.read_index(str(self.index_path))
                self.docs = json.loads(self.meta_path.read_text(encoding="utf-8"))
                if self.index.ntotal == len(self.docs) and len(self.docs) > 0:
                    return len(self.docs)
            except Exception:
                pass
        return self.build_from_registry(registry)

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        """Retrieve top-k matching IoT rules or device capabilities."""
        if self.index.ntotal == 0:
            return []
        k = min(top_k, self.index.ntotal)
        q_vec = self.embedder.embed_batch([query])
        scores, indices = self.index.search(q_vec, k)
        results: list[dict[str, Any]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self.docs):
                continue
            results.append({"score": round(float(score), 3), **self.docs[idx]})
        return results

    def __len__(self) -> int:
        return len(self.docs)


class TinyRagMemory:
    """Unified facade for Buffer Window, Session FAISS, and Knowledge Base FAISS."""

    def __init__(self, registry: dict[str, Any], index_dir: Path, buffer_k: int = 5) -> None:
        self.embedder = LocalBilingualEmbedder()
        self.buffer_k = buffer_k
        self.sessions = OrderedDict()
        self.kb_faiss = KnowledgeBaseFaissStore(self.embedder, index_dir)
        self.kb_faiss.build_from_registry(registry)

    def _session(self):
        key = conversation.get()
        if key not in self.sessions:
            self.sessions[key] = (BufferWindowMemory(k=self.buffer_k), SessionFaissStore(self.embedder))
        self.sessions.move_to_end(key)
        while len(self.sessions) > 128:
            self.sessions.popitem(last=False)
        return self.sessions[key]

    @property
    def buffer(self):
        return self._session()[0]

    @property
    def session_faiss(self):
        return self._session()[1]
