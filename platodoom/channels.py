"""
platodoom/channels.py — Channel Pack Domain Store, Sticky Render Profile Registry,
Audio Validation, Locked `knightcore` Visual Bible, and Google Drive Episode Store.

Pure Python standard-library runtime composing `platodoom.films.FilmsDriveClient`
without mutating Spec 877's 4-folder `ensure_reference_folders()` invariant.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import copy
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import struct
import subprocess
import tempfile
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union
import urllib.parse

from platodoom.config import load_user_config, resolve_user_config_path, save_user_config
from platodoom.films import (
    FilmsDriveClient,
    FilmsDriveError,
    FilmsError,
    FilmsValidationError,
    MULTIPART_THRESHOLD_BYTES,
    _escape_drive_query_literal,
    inspect_image_payload,
    sanitize_refs_root_name,
)
from platodoom.visual_styles import (
    DEFAULT_BASE_STEPS,
    FORBIDDEN_AUDIO_ONLY_RETENTION_MARKERS,
    MAX_BASE_STEPS,
    MIN_BASE_STEPS,
    REF_IMAGE_MAX_EDGE_PX,
    VALID_BASE_UI_STEPS,
    VALID_VISUAL_RETENTION_MARKERS,
    VALID_VISUAL_RETENTION_MODES,
    VISUAL_RETENTION_SHORT_LABELS,
    VISUAL_STYLE_PRESETS,
    build_default_retention_explanation,
    build_default_style_opening,
    compute_capped_ref_dimensions,
    condition_aesthetics_markdown_for_style,
    list_visual_style_presets,
    normalize_reference_provenance,
    normalize_visual_retention_mode,
    normalize_visual_style_input,
    resolve_effective_clip_provenance,
    resolve_effective_visual_retention,
    resolve_ref_image_size,
    resolve_visual_style,
    style_label_matches_visual_style,
    translate_camera_style_for_style,
    validate_ref_image_max_edge_px,
)

# ---------------------------------------------------------------------------
# Public Constants
# ---------------------------------------------------------------------------
KNIGHTCORE_CHANNEL_ID: str = "knightcore"
CHARACTER_SWAP_CHANNEL_ID: str = "character-swap"
CHANNEL_KIND_REF2VA: str = "ref2va"
CHANNEL_KIND_CHARACTER_SWAP: str = "character_swap"
VALID_CHANNEL_KINDS: Tuple[str, ...] = (CHANNEL_KIND_REF2VA, CHANNEL_KIND_CHARACTER_SWAP)
CHANNEL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")
SUPPORTED_CHANNEL_IDS: Tuple[str, ...] = (KNIGHTCORE_CHANNEL_ID, CHARACTER_SWAP_CHANNEL_ID)
DEFAULT_STUDIO_ROOT_NAME: str = "PLATODOOM_FILMS"

MAX_AUDIO_UPLOAD_BYTES: int = 50 * 1024 * 1024  # 50 MiB
MAX_AUDIO_UPLOAD_BODY_BYTES: int = MAX_AUDIO_UPLOAD_BYTES + (2 * 1024 * 1024)
MAX_VOICE_UPLOAD_BYTES: int = 25 * 1024 * 1024  # 25 MiB
MAX_VOICE_UPLOAD_BODY_BYTES: int = MAX_VOICE_UPLOAD_BYTES + (2 * 1024 * 1024)
MIN_VOICE_DURATION_SEC: float = 2.0
MAX_VOICE_DURATION_SEC: float = 15.0
MAX_TOTAL_VOICE_DURATION_SEC: float = 15.0
VOICE_DURATION_TOLERANCE_SEC: float = 0.25

MIN_EPISODE_CLIPS: int = 1
DEFAULT_EPISODE_CLIPS: int = 6
SEED_BANK_MONTAGE_MIN_CLIPS: int = 3
SEED_BANK_MONTAGE_MAX_CLIPS: int = 8

DEFAULT_ASPECT_RATIO: str = "9:16"
VALID_ASPECT_RATIOS: Tuple[str, ...] = ("9:16", "16:9")
ASPECT_RATIO_PRESETS: Dict[str, Dict[str, Tuple[int, int]]] = {
    "9:16": {"production": (768, 1344), "turbo_draft": (544, 960)},
    "16:9": {"production": (1344, 768), "turbo_draft": (960, 544)},
}

CLIP_DURATION_SEC: float = 5.0
CLIP_NUM_FRAMES: int = 124
CANONICAL_CLIP_NUM_FRAMES: Tuple[int, ...] = (124, 243, 362)
LEGACY_MONTAGE_CLIP_NUM_FRAMES: Tuple[int, ...] = (56, 73, 90, 107, 124)
VALID_CLIP_NUM_FRAMES: Tuple[int, ...] = (56, 73, 90, 107, 124, 243, 362)
FAST_MONTAGE_NUM_FRAMES: Tuple[int, ...] = (107, 124)
MAX_CLIP_NUM_FRAMES: int = 362
CONTINUATION_OVERLAP_FRAMES: int = 39
LEGACY_CONTINUATION_OVERLAP_FRAMES: int = 22
CONTINUATION_OVERLAP_VIDEO_TOKENS: int = 12
CONTINUATION_OVERLAP_AUDIO_TOKENS: int = 65
CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES: int = 5
CONTINUATION_EXTENSION_STRIDE_FRAMES: int = 51
VALID_CHAIN_EXTENSION_FRAMES: Tuple[int, ...] = (102, 153, 204, 255, 306)
CHAIN_CONTINUATION_PRESETS: Dict[int, Dict[str, int]] = {
    124: {
        "overlap_frames": 39,
        "extension_frames": 102,
        "window_frames": 141,
        "overlap_video_tokens": 12,
        "overlap_audio_tokens": 65,
        "seam_video_holdback_frames": 5,
    },
    243: {
        "overlap_frames": 39,
        "extension_frames": 204,
        "window_frames": 243,
        "overlap_video_tokens": 12,
        "overlap_audio_tokens": 65,
        "seam_video_holdback_frames": 5,
    },
    362: {
        "overlap_frames": 39,
        "extension_frames": 306,
        "window_frames": 345,
        "overlap_video_tokens": 12,
        "overlap_audio_tokens": 65,
        "seam_video_holdback_frames": 5,
    },
}
VALID_FRAME_ROLES: Tuple[str, ...] = ("reference", "start_frame", "middle_frame", "end_frame")
PINNED_KEYFRAME_ROLES: Tuple[str, ...] = ("start_frame", "middle_frame", "end_frame")
KEYFRAME_EDGE_MARGIN_SEC: float = 0.5
SHOT_END_MIN_REMAINING_SEC: float = 0.5
CLIP_FPS: int = 24
CLIP_WIDTH: int = 768
CLIP_HEIGHT: int = 1344
MAX_REFS_PER_CLIP: int = 9
MAX_VOICE_REFS_PER_CLIP: int = 3
MAX_MIXED_REFS_PER_CLIP: int = 12
MAX_SPOKEN_WORDS_PER_CLIP: int = 0
SUPPORTED_VOICE_LANGUAGES: Tuple[str, ...] = (
    "English",
    "Chinese",
    "Spanish",
    "French",
    "German",
    "Japanese",
    "Korean",
    "Italian",
    "Portuguese",
    "Russian",
    "Arabic",
)

# FS-043 Part 2: Per-Clip Multi-Character Dialogue Timeline & Audio-Guided Contracts (§4.1–§4.2)
DIALOGUE_TRACK_SCHEMA_VERSION: str = "1.0"
VALID_DIALOGUE_TRACK_MODES: Tuple[str, ...] = ("none", "voice_studio_locked")
VALID_DIALOGUE_AUDIO_POLICIES: Tuple[str, ...] = ("studio_dialogue_only",)
VALID_DIALOGUE_SPEAKER_TYPES: Tuple[str, ...] = ("character", "off_screen_narrator")
AUDIO_LATENT_HZ: int = 40
DIALOGUE_GUIDE_SAMPLE_RATE: int = 32000
DIALOGUE_MASTER_SAMPLE_RATE: int = 48000
DIALOGUE_GUIDE_SAMPLES_PER_TOKEN: int = 800
DIALOGUE_MASTER_SAMPLES_PER_TOKEN: int = 1200
DIALOGUE_TAIL_SAFETY_MARGIN_SEC: float = 0.15
DIALOGUE_MAX_LINES_PER_CLIP: int = 16
DIALOGUE_MIN_GAIN_DB: float = -6.0
DIALOGUE_MAX_GAIN_DB: float = 6.0
DIALOGUE_DURATION_PROBE_TOLERANCE_SEC: float = 0.050
DIALOGUE_DEFAULT_LINE1_OFFSET_SEC: float = 0.25
DIALOGUE_DEFAULT_TURN_GAP_SEC: float = 0.30
DIALOGUE_OPENING_SILENCE_CUE_THRESHOLD_SEC: float = 0.50
DIALOGUE_GAP_LIP_CLOSURE_THRESHOLD_SEC: float = 0.40

STANDALONE_AUDIO_TOKENS_BY_FRAMES: Dict[int, int] = {
    124: 207,
    243: 405,
    362: 603,
}
CHAINED_AUDIO_TOKENS_BY_FRAMES: Dict[int, int] = {
    102: 170,
    153: 255,
    204: 340,
    255: 425,
    306: 510,
}

MIN_TARGET_KNIGHT_COUNT: int = 1
MAX_TARGET_KNIGHT_COUNT: int = MAX_REFS_PER_CLIP
DEFAULT_TARGET_KNIGHT_COUNT: int = 2
KNIGHTCORE_STYLE_BIBLE_VERSION: str = "5.0.0-aesthetic-profile"

VALID_DIALOGUE_MODES: Tuple[str, ...] = ("non_verbal_only", "dialogue_allowed")
VALID_CLIP_VOICE_MODES: Tuple[str, ...] = ("voice_swap", "precision_override", "legacy_timbre", "native")
VALID_ROOM_ACOUSTICS_PRESETS: Tuple[str, ...] = ("auto", "subtle_room", "hallway", "outdoor", "dry")
ROOM_ACOUSTICS_PRESET_SPECS: Dict[str, Dict[str, Any]] = {
    "subtle_room": {
        "resolved_preset": "subtle_room",
        "display_label": "Subtle Room (Default)",
        "wet_mix": 0.10,
        "highpass_hz": 100,
        "hf_rolloff_hz": 8500,
        "decay_sec": 0.35,
    },
    "hallway": {
        "resolved_preset": "hallway",
        "display_label": "Hallway / Large Indoor",
        "wet_mix": 0.15,
        "highpass_hz": 110,
        "hf_rolloff_hz": 7500,
        "decay_sec": 0.85,
    },
    "outdoor": {
        "resolved_preset": "outdoor",
        "display_label": "Outdoor / Open Air",
        "wet_mix": 0.05,
        "highpass_hz": 90,
        "hf_rolloff_hz": 9500,
        "decay_sec": 0.18,
    },
    "dry": {
        "resolved_preset": "dry",
        "display_label": "Dry (Direct Voice)",
        "wet_mix": 0.0,
        "highpass_hz": 80,
        "hf_rolloff_hz": None,
        "decay_sec": 0.0,
    },
}
_HALLWAY_SCENE_ACOUSTICS_RE = re.compile(
    r"\b(?:hallway|corridor|gym|gymnasium|warehouse|tunnel|stairwell|lobby|cathedral)\b",
    flags=re.IGNORECASE,
)
_OUTDOOR_SCENE_ACOUSTICS_RE = re.compile(
    r"\b(?:street|alley|park|beach|forest|outdoor|outdoors|outside|rooftop|courtyard|plaza|"
    r"field|meadow|flowers?|garden|yard|lawn|hill|mountain|valley|desert|trail|open\s+air|sky)\b",
    flags=re.IGNORECASE,
)
PROHIBITED_FABRICATED_ANATOMY_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("skin rendering", re.compile(r"\bskin\s+rendering\b", flags=re.IGNORECASE)),
    ("index finger", re.compile(r"\bindex\s+fingers?\b", flags=re.IGNORECASE)),
    ("the person", re.compile(r"\bthe\s+person\b", flags=re.IGNORECASE)),
    ("hairstyle", re.compile(r"\bhairstyles?\b", flags=re.IGNORECASE)),
    ("eyebrows", re.compile(r"\beyebrows?\b", flags=re.IGNORECASE)),
    ("clothing", re.compile(r"\bclothing\b", flags=re.IGNORECASE)),
    ("wardrobe", re.compile(r"\bwardrobes?\b", flags=re.IGNORECASE)),
    ("sneakers", re.compile(r"\bsneakers?\b", flags=re.IGNORECASE)),
    ("fingers", re.compile(r"\bfingers\b", flags=re.IGNORECASE)),
    ("outfit", re.compile(r"\boutfits?\b", flags=re.IGNORECASE)),
    ("woman", re.compile(r"\bwoman\b", flags=re.IGNORECASE)),
    ("hands", re.compile(r"\bhands\b", flags=re.IGNORECASE)),
    ("brows", re.compile(r"\bbrows\b", flags=re.IGNORECASE)),
    ("hair", re.compile(r"\bhair\b", flags=re.IGNORECASE)),
    ("skin", re.compile(r"\bskin\b", flags=re.IGNORECASE)),
    ("arms", re.compile(r"\barms\b", flags=re.IGNORECASE)),
    ("man", re.compile(r"\bman\b", flags=re.IGNORECASE)),
)
PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("fluorescent panels", re.compile(r"\bfluorescent\s+panels?\b", flags=re.IGNORECASE)),
    ("fluorescent lighting", re.compile(r"\bfluorescent\s+light(?:ing|s)?\b", flags=re.IGNORECASE)),
    ("fluorescent ceiling", re.compile(r"\bfluorescent\s+ceilings?\b", flags=re.IGNORECASE)),
    ("fluorescent hum", re.compile(r"\bfluorescent\s+(?:hum|buzz|humming|buzzing)\b", flags=re.IGNORECASE)),
    ("dropped ceiling", re.compile(r"\bdrop(?:ped)?\s+ceilings?\b", flags=re.IGNORECASE)),
    ("ceiling tiles", re.compile(r"\bceiling\s+tiles?\b", flags=re.IGNORECASE)),
    ("office ceiling", re.compile(r"\boffice\s+ceilings?\b", flags=re.IGNORECASE)),
    ("sterile corridor", re.compile(r"\bsterile\s+corridors?\b", flags=re.IGNORECASE)),
    ("sterile hallway", re.compile(r"\bsterile\s+hallways?\b", flags=re.IGNORECASE)),
    ("sterile walls", re.compile(r"\bsterile\s+walls?\b", flags=re.IGNORECASE)),
    ("sterile room", re.compile(r"\bsterile\s+(?:room|interior)\b", flags=re.IGNORECASE)),
    ("windowless walls", re.compile(r"\bwindowless\s+walls?\b", flags=re.IGNORECASE)),
    ("backrooms", re.compile(r"\bbackrooms?\b", flags=re.IGNORECASE)),
    ("fluorescent", re.compile(r"\bfluorescent\b", flags=re.IGNORECASE)),
    ("corridor", re.compile(r"\bcorridors?\b", flags=re.IGNORECASE)),
    ("hallway", re.compile(r"\bhallways?\b", flags=re.IGNORECASE)),
    ("stairwell", re.compile(r"\bstairwells?\b", flags=re.IGNORECASE)),
    ("linoleum", re.compile(r"\blinoleum\b", flags=re.IGNORECASE)),
    ("drywall", re.compile(r"\bdrywall\b", flags=re.IGNORECASE)),
    ("ceiling", re.compile(r"\bceilings?\b", flags=re.IGNORECASE)),
)
_DOUBLE_QUOTED_SPEECH_RE = re.compile(
    r'(?:"([^"\n]*?\w[^"\n]*?)"|“([^”\n]*?\w[^”\n]*?)”|«([^»\n]*?\w[^»\n]*?)»|「([^」\n]*?\w[^」\n]*?)」|『([^』\n]*?\w[^』\n]*?)』)'
)
_SINGLE_QUOTED_SPEECH_RE = re.compile(
    r"(?<!\w)['‘](?!\s|\d{2}s\b)([^'’\n]*?\w[^'’\n]*?)(?<!\s)['’](?!\w)"
)
_DIALOGUE_COLON_DIRECTIVE_RE = re.compile(
    r"\b(?:say|says|saying|said|yell|yells|yelling|yelled|shout|shouts|shouting|shouted|"
    r"whisper|whispers|whispering|whispered|ask|asks|asking|asked|reply|replies|replying|replied|"
    r"exclaim|exclaims|exclaimed|mutter|mutters|muttered|scream|screams|screamed|"
    r"announce|announces|announced|declare|declares|declared|sing|sings|rap|raps|chant|chants|"
    r"tell|tells|told|speak|speaks|spoken|dialogue|line|voiceover|vo)\b[^.\n]{0,48}:\s*(?=\S*\w)",
    flags=re.IGNORECASE,
)
_DIALOGUE_COMMA_VERB_RE = re.compile(
    r"\b(?:says|say|said|yells|yell|yelled|shouts|shout|shouted|whispers|whisper|whispered|"
    r"asks|ask|asked|replies|reply|replied|exclaims|exclaim|exclaimed|mutters|mutter|muttered|"
    r"screams|scream|screamed|announces|announce|announced|declares|declare|declared|sings|sing)\b"
    r"\s*,\s*(?!(?:and|but|then|while|as|before|after)\b)\S*\w",
    flags=re.IGNORECASE,
)
_DIALOGUE_DIRECT_VERB_RE = re.compile(
    r"\b(?:says|say|said|yells|yell|yelled|shouts|shout|shouted|whispers|whisper|whispered|"
    r"mutters|mutter|muttered|exclaims|exclaim|exclaimed|replies|reply|replied|asks|ask|asked|"
    r"screams|scream|screamed|chants|chant)\b\s+(?P<tail>[^.;\n]+)",
    flags=re.IGNORECASE,
)
_NON_SPEECH_VERB_TAIL_STARTERS: frozenset[str] = frozenset(
    {
        "to",
        "at",
        "in",
        "into",
        "with",
        "toward",
        "towards",
        "from",
        "for",
        "about",
        "by",
        "on",
        "off",
        "out",
        "up",
        "down",
        "over",
        "back",
        "away",
        "across",
        "through",
        "under",
        "softly",
        "quietly",
        "loudly",
        "angrily",
        "calmly",
        "nervously",
        "excitedly",
        "enthusiastically",
        "silently",
        "wildly",
        "frantically",
        "furiously",
        "gently",
        "barely",
        "nothing",
        "something",
        "anything",
        "everything",
        "and",
        "but",
        "or",
        "while",
        "as",
        "before",
        "after",
        "then",
    }
)
VALID_MUSIC_MODES: Tuple[str, ...] = ("external_bed_only", "native_music_allowed")
VALID_EPISODE_MODES: Tuple[str, ...] = (
    "custom_clip_builder",
    "multi_scenario_montage",
    "continuous_narrative",
)

VALID_ASSET_SUBFOLDERS: Tuple[str, ...] = ("props", "weapons", "vehicles")
ASSET_SUBFOLDER_TO_KIND: Dict[str, str] = {
    "props": "prop",
    "weapons": "weapon",
    "vehicles": "vehicle",
}
KIND_TO_ASSET_SUBFOLDER: Dict[str, str] = {
    "prop": "props",
    "weapon": "weapons",
    "vehicle": "vehicles",
}

REF2VA_SECTION_HEADERS: Tuple[str, ...] = (
    "subject_definitions:",
    "summary:",
    "retention_analysis:",
    "detailed_description:",
    "overall_soundscape:",
    "non_diegetic_music:",
)
CANNED_SOUNDSCAPE_SPEECH_SUFFIX: str = (
    "Purely physical environmental and impact sounds, with no human speech or voices."
)

DEFAULT_RENDER_PROFILE_ID: str = "turbo_8step"
DEFAULT_COMPILER_BACKEND: str = "agy-local"
VALID_COMPILER_BACKENDS: Tuple[str, ...] = ("agy-local", "qwen3.8-27b", "gemini")
VALID_OFFICIAL_VISUAL_RETENTION_MARKERS: Tuple[str, ...] = VALID_VISUAL_RETENTION_MARKERS

PIKA_FLEX_SIGMAS: str = "1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0"

RENDER_PROFILE_REGISTRY: Dict[str, Dict[str, Any]] = {
    "realism_30step": {
        "profile_id": "realism_30step",
        "display_label": "30-Step Realism LoRA @ 0.75 (Production)",
        "short_label": "30-Step Realism LoRA",
        "workflow_mode": "final_30step_realism",
        "backing_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
        "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
        "lora_repo": "fal/MiniMax-H3-Realism-People-LoRA",
        "lora_filename": "h3-realism-people-t2v-i2v-r2v.safetensors",
        "use_realism_lora": True,
        "realism_lora_strength": 0.75,
        "realism_trigger_token": "r34l1sm",
        "steps": 30,
        "supported_steps": [30],
        "sampler": "res_multistep",
        "scheduler": "beta",
        "shift_video": 12.0,
        "shift_audio": 3.0,
        "custom_sigmas": None,
        "eta_a100_bf16": "~8-9 min/clip",
        "is_default": False,
    },
    "base_30step": {
        "profile_id": "base_30step",
        "display_label": "30-Step Base Model (Zero Realism LoRA · Stylized)",
        "short_label": "30-Step Base (Zero LoRA)",
        "workflow_mode": "final_base_zero_lora",
        "backing_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
        "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
        "lora_repo": "",
        "lora_filename": "",
        "use_realism_lora": False,
        "realism_lora_strength": 0.0,
        "realism_trigger_token": "",
        "steps": 30,
        "supported_steps": [20, 30],
        "sampler": "res_multistep",
        "scheduler": "beta",
        "shift_video": 12.0,
        "shift_audio": 3.0,
        "custom_sigmas": None,
        "eta_a100_bf16": "~8-9 min/clip",
        "is_default": False,
    },
    "base_20step": {
        "profile_id": "base_20step",
        "display_label": "20-Step Base (Max Detail)",
        "short_label": "20-Step Base",
        "workflow_mode": "final_base_zero_lora",
        "backing_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
        "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
        "quantization": "int8_convrot",
        "lora_repo": "",
        "lora_filename": "",
        "use_realism_lora": False,
        "realism_lora_strength": 0.0,
        "realism_trigger_token": "",
        "steps": 20,
        "supported_steps": [20, 30],
        "sampler": "res_multistep",
        "scheduler": "simple",
        "shift_video": 12.0,
        "shift_audio": 3.0,
        "custom_sigmas": None,
        "eta_a100_bf16": "~5.5-6 min/clip",
        "is_default": False,
    },
    "turbo_8step": {
        "profile_id": "turbo_8step",
        "display_label": "8-Step Turbo (Default)",
        "short_label": "8-Step Turbo",
        "workflow_mode": "draft_turbo_8step",
        "backing_notebook": "notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "notebook_name": "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "lora_repo": "lightx2v/Minimax-h3-Turbo",
        "lora_filename": "minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors",
        "use_realism_lora": False,
        "realism_lora_strength": 0.0,
        "realism_trigger_token": "",
        "steps": 8,
        "supported_steps": [8],
        "sampler": "euler",
        "scheduler": "simple",
        "shift_video": 6.0,
        "shift_audio": 3.0,
        "custom_sigmas": None,
        "eta_a100_bf16": "~45s/clip",
        "is_default": True,
    },
}

_RENDER_PROFILE_ALIASES: Dict[str, str] = {
    "realism_30step": "realism_30step",
    "final_30step_realism": "realism_30step",
    "final_30step": "realism_30step",
    "realism": "realism_30step",
    "final_20step_realism": "realism_30step",
    "final_20step": "realism_30step",
    "hero": "realism_30step",
    "pika_flex_6step_realism": "realism_30step",
    "draft_pika_flex_realism": "realism_30step",
    "draft_pika_flex": "realism_30step",
    "pika_flex": "realism_30step",
    "base_30step": "base_30step",
    "base_20step": "base_20step",
    "base_stylized": "base_30step",
    "stylized_base": "base_30step",
    "base_zero_lora": "base_30step",
    "zero_lora": "base_30step",
    "base": "base_30step",
    "final_base_zero_lora": "base_30step",
    "turbo_8step": "turbo_8step",
    "draft_turbo_8step": "turbo_8step",
    "turbo8": "turbo_8step",
    "8step_turbo": "turbo_8step",
    "turbo_4step": "turbo_8step",
    "draft_turbo_4step": "turbo_8step",
    "turbo": "turbo_8step",
}

_WORKFLOW_MODE_TO_PROFILE_ID: Dict[str, str] = {
    "final_30step_realism": "realism_30step",
    "final_30step": "realism_30step",
    "final_20step": "realism_30step",
    "final_base_zero_lora": "base_30step",
    "draft_pika_flex": "realism_30step",
    "draft_turbo_8step": "turbo_8step",
    "draft_turbo_4step": "turbo_8step",
}

# ---------------------------------------------------------------------------
# Locked `knightcore` Visual Bible (Grounded in `craft-lookup` Ontology)
# ---------------------------------------------------------------------------
KNIGHTCORE_MUSIC_MIX_DEFAULTS: Dict[str, Any] = {
    "target_sample_rate": 48000,
    "target_sample_rate_hz": 48000,
    "target_channels": 2,
    "cut_audio_crossfade_sec": 0.15,
    "cut_crossfade_sec": 0.15,
    "music_gain_db": -13.0,
    "music_bed_gain_db": -13.0,
    "ducking_enabled": True,
    "ducking_ratio": 4.0,
    "fade_out_sec": 1.2,
    "music_tail_fade_sec": 1.2,
    "loop_short_music_bed": True,
}

KNIGHTCORE_DEFAULT_AESTHETIC_VIBE: str = (
    "# Knightcore Aesthetics\n\n"
    "- **Look & Lighting:** Live-action everyday realism with natural location lighting, raw exposure, subtle digital grain, and authentic surface texture.\n"
    "- **Motion & Physics:** Rapid, snappy actor movements and ragdoll physics during forceful contact.\n"
    "- **Sound:** Raw environmental ambience and punchy diegetic physical sound."
)

# ---------------------------------------------------------------------------
# Per-Channel Camera Style Bank (1 Random Distinct Style Drawn Per Clip)
# ---------------------------------------------------------------------------
KNIGHTCORE_DEFAULT_CAMERA_STYLES: List[Dict[str, Any]] = [
    {
        "id": "kc-cam-angled-34",
        "label": "Handheld 3/4 Angled View",
        "enabled": True,
        "text": "Handheld 3/4 angled view with natural depth across the scene",
    },
    {
        "id": "kc-cam-high-corner",
        "label": "High-Angle Corner Perspective",
        "enabled": True,
        "text": "Fixed high-angle corner perspective overlooking the scene",
    },
    {
        "id": "kc-cam-low-wide",
        "label": "Low-Angle Wide Handheld",
        "enabled": True,
        "text": "Low-angle wide handheld view from near ground level",
    },
    {
        "id": "kc-cam-behind-side",
        "label": "Behind-and-Side Handheld",
        "enabled": True,
        "text": "Handheld view positioned behind and to one side of the action",
    },
    {
        "id": "kc-cam-tracking-pan",
        "label": "Handheld Tracking Pan",
        "enabled": True,
        "text": "Handheld tracking view panning with the movement",
    },
]


def load_channel_aesthetics_markdown(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Union[str, Path]] = None,
) -> str:
    """
    Loads any channel's `aesthetics.md` markdown document:
      1. Explicit `aesthetics_markdown` in `channel_manifest` if populated.
      2. Repo-local `channels/<channel_id>/aesthetics.md` file if present.
      3. `channel_manifest["aesthetic_vibe"]` / `style_bible["aesthetic_vibe"]`.
      4. Default channel aesthetics markdown.
    """
    cid = validate_channel_id(channel_id)
    if isinstance(channel_manifest, Mapping):
        md_val = str(channel_manifest.get("aesthetics_markdown") or "").strip()
        if md_val and "at double speed with heavy motion blur" not in md_val.lower():
            return md_val
    base_dir = Path(repo_dir) if repo_dir is not None else Path(__file__).resolve().parent.parent
    local_md = base_dir / "channels" / cid / "aesthetics.md"
    if local_md.is_file():
        try:
            text = local_md.read_text(encoding="utf-8").strip()
            if text:
                return text
        except OSError:
            pass
    if isinstance(channel_manifest, Mapping):
        sb = channel_manifest.get("style_bible") if isinstance(channel_manifest.get("style_bible"), Mapping) else {}
        vibe = str(channel_manifest.get("aesthetic_vibe") or sb.get("aesthetic_vibe") or "").strip()
        if vibe:
            return vibe
    if cid == KNIGHTCORE_CHANNEL_ID:
        return KNIGHTCORE_DEFAULT_AESTHETIC_VIBE
    return (
        f"# {cid} Aesthetics\n\n"
        "- **Look & Lighting:** Live-action realism with natural location lighting and authentic surface texture.\n"
        "- **Motion & Physics:** Continuous physical movement with natural momentum and clear action readability.\n"
        "- **Sound:** Diegetic environmental ambience and physical impact sound matched to visible action."
    )


KNIGHTCORE_DEFAULT_STYLE_BIBLE: Dict[str, Any] = {
    "version": KNIGHTCORE_STYLE_BIBLE_VERSION,
    "aesthetic_vibe": KNIGHTCORE_DEFAULT_AESTHETIC_VIBE,
    "disambiguation_rule": (
        "Preserve <Picture 1..K> identity faithfully as <Subject 1..K> inside the target scene without "
        "carrying over the reference image background."
    ),
    "aspect_ratio": DEFAULT_ASPECT_RATIO,
    "resolution": f"{CLIP_WIDTH}x{CLIP_HEIGHT}",
    "dialogue_mode": "non_verbal_only",
    "music_mode": "external_bed_only",
    "episode_mode": "multi_scenario_montage",
}

KNIGHTCORE_VISUAL_BIBLE: Dict[str, Any] = copy.deepcopy(KNIGHTCORE_DEFAULT_STYLE_BIBLE)

# ---------------------------------------------------------------------------
# Ultra-Simple `knightcore` v5 Seed Bank (18 Direct Comedic Premises)
# ---------------------------------------------------------------------------
KNIGHTCORE_DEFAULT_SEED_BANK: List[Dict[str, Any]] = [
    {
        "id": "kc-seed-01-poker-rpg",
        "title": "Poker Table Rocket Launcher",
        "tag": "flagship",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Two friends playing poker in a basement -> Subject 1 pulls an RPG from under the table "
            "and shoots a rocket missile across the table at Subject 2."
        ),
    },
    {
        "id": "kc-seed-02-bar-fist-break",
        "title": "Dive Bar Table Toss",
        "tag": "flagship",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Dive bar confrontation -> a patron swings a punch at Subject 1, who grabs him and throws "
            "him sliding across a bar table."
        ),
    },
    {
        "id": "kc-seed-03-pool-flamethrower-grill",
        "title": "Backyard Flamethrower BBQ",
        "tag": "escalation",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Backyard cookout -> Subject 1 lights a small charcoal grill by firing a stream of fire "
            "from a flamethrower straight into it."
        ),
    },
    {
        "id": "kc-seed-04-backyard-trebuchet-keg",
        "title": "Backyard Keg Catapult",
        "tag": "escalation",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Suburban backyard -> Subject 1 and Subject 2 release a wooden catapult that launches a "
            "beer keg flying through a backyard shed wall."
        ),
    },
    {
        "id": "kc-seed-05-waffle-house-booth-flip",
        "title": "2am Diner Table Flip",
        "tag": "escalation",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "2am diner booth -> Subject 1 grabs the edge of the diner table with both hands and flips "
            "the whole table upside down."
        ),
    },
    {
        "id": "kc-seed-06-bowling-battering-ram",
        "title": "Bowling Lane Slide",
        "tag": "escalation",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Bowling alley -> Subject 1 swings a bowling ball whose thumb-hole sticks, pulling "
            "Subject 1 sliding down the lane into the pins."
        ),
    },
    {
        "id": "kc-seed-07-parking-lot-bat-splinter",
        "title": "Parking Lot Bat Snap",
        "tag": "armor",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Night parking lot -> a stranger swings a wooden baseball bat against Subject 1's raised "
            "arm, and the bat snaps in half on impact."
        ),
    },
    {
        "id": "kc-seed-08-strip-mall-taser-ragdoll",
        "title": "Parking Lot Tackle Bounce",
        "tag": "armor",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Strip-mall parking lot -> a sprinting security guard tries to shoulder-tackle Subject 1 "
            "and bounces backward onto the pavement."
        ),
    },
    {
        "id": "kc-seed-09-corner-store-bottle-smash",
        "title": "Convenience Store Slushie Crash",
        "tag": "armor",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "2am convenience store -> Subject 1 shoves a lunging troublemaker sideways into a counter "
            "slushie machine, knocking it over."
        ),
    },
    {
        "id": "kc-seed-10-linebacker-houseparty-bounce",
        "title": "House Party Table Collapse",
        "tag": "armor",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "House party living room -> a charging party guest bounces off Subject 1 and falls "
            "backward onto a folding table, breaking it in half."
        ),
    },
    {
        "id": "kc-seed-11-culdesac-dirtbike-joust",
        "title": "Cul-de-Sac Shopping Cart Hedge Launch",
        "tag": "stunt",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Suburban cul-de-sac -> Subject 1 sprints pushing Subject 2 inside a shopping cart off "
            "the curb straight into a tall hedge."
        ),
    },
    {
        "id": "kc-seed-12-garage-roof-table-drop",
        "title": "Garage Roof Table Drop",
        "tag": "stunt",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Suburban driveway -> Subject 1 jumps off a low garage roof straight onto a folding table "
            "below, smashing it flat."
        ),
    },
    {
        "id": "kc-seed-13-parking-lot-cart-joust",
        "title": "Supermarket Soda-Tower Cart Ram",
        "tag": "stunt",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Supermarket parking lot -> Subject 1 pushes Subject 2 in a shopping cart at full sprint "
            "straight through a stack of soda cases."
        ),
    },
    {
        "id": "kc-seed-14-golf-cart-pool-ramp",
        "title": "Golf Cart Pool Ramp Jump",
        "tag": "stunt",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Suburban backyard -> Subject 1 drives a golf cart up a wooden ramp and launches it "
            "airborne straight into an above-ground swimming pool."
        ),
    },
    {
        "id": "kc-seed-15-drive-thru-coupon-mace",
        "title": "2am Drive-Thru Window Cannon",
        "tag": "brawl",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Fast-food drive-thru lane -> leaning out the car window, Subject 1 fires a pressurized "
            "air cannon straight through the drive-thru window."
        ),
    },
    {
        "id": "kc-seed-16-nightclub-wand-bouncer-brawl",
        "title": "Nightclub Velvet-Rope Tumble",
        "tag": "brawl",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Nightclub entrance -> a lunging bouncer gets shoved sideways by Subject 1 into a row of "
            "velvet-rope stanchions, knocking them down."
        ),
    },
    {
        "id": "kc-seed-17-slushie-broadsword-brawl",
        "title": "Convenience Store Chip-Rack Topple",
        "tag": "brawl",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Convenience store aisle -> Subject 1 and Subject 2 yank opposite ends of a snack bag and "
            "pull a metal chip rack down between them."
        ),
    },
    {
        "id": "kc-seed-18-parking-spot-flail-showdown",
        "title": "Parking Spot Shopping-Cart Launch",
        "tag": "brawl",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Strip-mall parking lot -> guarding an open parking space, Subject 1 heaves a shopping "
            "cart into a line of traffic cones."
        ),
    },
]

# Automatic regex/keyword asset binding is disabled by design: physical props, weapons,
# and vehicles are strictly opt-in (explicit UI selection, seed pin, or @mention in prompt).
SEED_AUTO_ASSET_BINDING_MAP: Dict[str, Dict[str, Any]] = {}

_LEGACY_V2_DEFAULT_SEED_IDS: frozenset[str] = frozenset(
    {
        "kc-seed-01-poker-rpg",
        "kc-seed-02-bar-fist-break",
        "kc-seed-03-waffle-house-2am",
        "kc-seed-04-pool-sink",
        "kc-seed-05-compact-car-drive-thru",
        "kc-seed-06-mopped-convenience-store",
        "kc-seed-07-taser-parking-lot",
        "kc-seed-08-bowling-lane",
        "kc-seed-09-skatepark-drop-in",
        "kc-seed-10-gas-pump-static",
        "kc-seed-11-metal-detector-club",
        "kc-seed-12-ikea-folding-table",
        "kc-seed-13-laundromat-spin",
        "kc-seed-14-grocery-checkout-brawl",
        "kc-seed-15-microwave-foil",
        "kc-seed-16-bus-stop-rain",
    }
)
_V5_DEFAULT_SEED_IDS: frozenset[str] = frozenset(s["id"] for s in KNIGHTCORE_DEFAULT_SEED_BANK)
_V3_DEFAULT_SEED_IDS: frozenset[str] = _V5_DEFAULT_SEED_IDS
_V5_DEFAULT_TEXT_BY_ID: Dict[str, str] = {s["id"]: s["text"] for s in KNIGHTCORE_DEFAULT_SEED_BANK}
_LEGACY_V2_ONLY_SEED_IDS: frozenset[str] = _LEGACY_V2_DEFAULT_SEED_IDS - _V5_DEFAULT_SEED_IDS
_LEGACY_SEED_TEXT_MARKERS: Tuple[str, ...] = (
    "knight",
    "one knight",
    "another knight",
    "fellow knight",
    "camera gets knocked",
    "camcorder to the concrete floor",
    "scattering cards and chips",
    "solid steel",
    "steel plate",
    "steel gauntlet",
    "visored helm",
    "cast-iron gong",
    "vx1000",
    "worldstar",
    "cctv",
    "bodycam",
    "action-cam pov",
    "broadsword",
    "flail",
    "spiked steel mace",
    "trebuchet",
    "taser",
    "breaks his own fist",
    "incinerates the patio umbrellas",
    "splattering the camera",
    "splashes the lens",
    "pumping gas",
    "bus stop rain",
    "laundromat",
    "old gas pump",
    "poker rpg.",
    "cast member",
    "bystander smartphone",
    "bystander phone",
    "handheld camcorder",
    "direct-flash",
    "sodium streetlamps",
    "passenger-seat shot",
)


def snap_clip_num_frames(raw_value: Any, *, default: int = CLIP_NUM_FRAMES) -> int:
    """
    Snaps any raw frame count onto MiniMax-H3's native `17k + 5` ladder `(56, 73, 90, 107, 124)`.
    Rejects `bool` / `None` / non-numeric inputs cleanly by returning the validated `default`.
    """
    fallback = (
        int(default)
        if (isinstance(default, int) and not isinstance(default, bool) and default in VALID_CLIP_NUM_FRAMES)
        else CLIP_NUM_FRAMES
    )
    if raw_value is None or isinstance(raw_value, bool):
        return fallback
    try:
        numeric = float(raw_value)
    except (TypeError, ValueError):
        return fallback
    if numeric != numeric or numeric in (float("inf"), float("-inf")):
        return fallback
    target = int(round(numeric))
    if target in VALID_CLIP_NUM_FRAMES:
        return target
    return min(VALID_CLIP_NUM_FRAMES, key=lambda candidate: (abs(candidate - target), candidate))


def clip_duration_for_frames(num_frames: int) -> float:
    """Canonical duration in seconds at 24 fps (`5.0` for `124`; `round(n / 24.0, 2)` otherwise)."""
    frames_int = int(num_frames)
    return CLIP_DURATION_SEC if frames_int == CLIP_NUM_FRAMES else round(frames_int / float(CLIP_FPS), 2)


def validate_clip_num_frames(
    raw_value: Any,
    *,
    allowed_frames: Sequence[int] = CANONICAL_CLIP_NUM_FRAMES,
    default: int = CLIP_NUM_FRAMES,
    allow_default_if_none: bool = True,
) -> int:
    """
    Strict fail-fast frame count validator (zero silent snapping or clamping).
      - Missing / empty string -> returns `default` when `allow_default_if_none=True`.
      - `bool` / non-integer / NaN / inf -> HTTP 400 `INVALID_NUM_FRAMES`.
      - `n > MAX_CLIP_NUM_FRAMES` (`> 362`) -> HTTP 400 `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`.
      - `n not in allowed_frames` -> HTTP 400 `INVALID_NUM_FRAMES`.
    """
    allowed_tuple = tuple(int(x) for x in allowed_frames)
    if raw_value is None or (isinstance(raw_value, str) and not raw_value.strip()):
        if allow_default_if_none:
            return int(default)
        raise FilmsValidationError(
            "INVALID_NUM_FRAMES",
            f"num_frames is required. Allowed values: {list(allowed_tuple)}.",
            status_code=400,
            details={"num_frames": raw_value, "allowed_frames": list(allowed_tuple)},
        )
    if isinstance(raw_value, bool):
        raise FilmsValidationError(
            "INVALID_NUM_FRAMES",
            f"Invalid num_frames {raw_value!r}. Expected an integer in {list(allowed_tuple)}.",
            status_code=400,
            details={"num_frames": raw_value, "allowed_frames": list(allowed_tuple)},
        )
    if isinstance(raw_value, int):
        n = raw_value
    elif isinstance(raw_value, float):
        if raw_value != raw_value or raw_value in (float("inf"), float("-inf")) or not raw_value.is_integer():
            raise FilmsValidationError(
                "INVALID_NUM_FRAMES",
                f"Invalid num_frames {raw_value!r}. Expected an integer in {list(allowed_tuple)}.",
                status_code=400,
                details={"num_frames": raw_value, "allowed_frames": list(allowed_tuple)},
            )
        n = int(raw_value)
    elif isinstance(raw_value, str):
        s = raw_value.strip()
        if not re.fullmatch(r"[+-]?\d+", s):
            raise FilmsValidationError(
                "INVALID_NUM_FRAMES",
                f"Invalid num_frames {raw_value!r}. Expected an integer in {list(allowed_tuple)}.",
                status_code=400,
                details={"num_frames": raw_value, "allowed_frames": list(allowed_tuple)},
            )
        n = int(s)
    else:
        raise FilmsValidationError(
            "INVALID_NUM_FRAMES",
            f"Invalid num_frames {raw_value!r}. Expected an integer in {list(allowed_tuple)}.",
            status_code=400,
            details={"num_frames": repr(raw_value), "allowed_frames": list(allowed_tuple)},
        )

    if n > MAX_CLIP_NUM_FRAMES:
        raise FilmsValidationError(
            "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT",
            (
                f"num_frames={n} exceeds MiniMax-H3's maximum trained single-pass ceiling of "
                f"{MAX_CLIP_NUM_FRAMES} frames (15.08s). Supported presets: {list(CANONICAL_CLIP_NUM_FRAMES)}."
            ),
            status_code=400,
            details={
                "num_frames": n,
                "max_clip_num_frames": MAX_CLIP_NUM_FRAMES,
                "allowed_frames": list(allowed_tuple),
            },
        )
    if n not in allowed_tuple:
        raise FilmsValidationError(
            "INVALID_NUM_FRAMES",
            f"Unsupported num_frames={n}. Allowed values: {list(allowed_tuple)}.",
            status_code=400,
            details={"num_frames": n, "allowed_frames": list(allowed_tuple)},
        )
    return n


def resolve_clip_continuation(
    num_frames: int,
    *,
    chain_from_previous: bool,
    raw_continuation: Optional[Mapping[str, Any]] = None,
) -> Optional[Dict[str, int]]:
    """
    Deterministically resolves the official Choice A MiniMax-H3 latent-space relay continuation
    window (`overlap_frames=39`, `extension_frames` in `{102, 153, 204, 255, 306}`,
    `window_frames = 39 + extension_frames <= 345 <= 362`, `overlap_video_tokens=12`,
    `overlap_audio_tokens=65`, `seam_video_holdback_frames=5`).

    Fail-fast precedence on explicit `raw_continuation`:
      1. `(overlap + extension) > 362` or `window_frames > 362` -> `CLIP_DURATION_EXCEEDS_TRAINED_LIMIT` (`400`)
      2. `overlap_frames == 22` -> `LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` (`400`)
      3. Non-`39f` overlap, non-`51m` extension, mismatched `window_frames`, or mismatched token/holdback fields ->
         `INVALID_RELAY_CONTINUATION_GRID` (`400`).
    """
    if not chain_from_previous:
        return None
    n = validate_clip_num_frames(num_frames, allowed_frames=CANONICAL_CLIP_NUM_FRAMES, allow_default_if_none=False)
    preset = CHAIN_CONTINUATION_PRESETS.get(n)
    if preset is None:
        raise FilmsValidationError(
            "INVALID_NUM_FRAMES",
            f"Chained continuation is only supported for canonical presets {list(CANONICAL_CLIP_NUM_FRAMES)}; got {n}.",
            status_code=400,
            details={"num_frames": n, "allowed_frames": list(CANONICAL_CLIP_NUM_FRAMES)},
        )
    if raw_continuation is None:
        return dict(preset)
    if not isinstance(raw_continuation, Mapping):
        raise FilmsValidationError(
            "INVALID_RELAY_CONTINUATION_GRID",
            "Clip continuation descriptor must be a JSON object when provided.",
            status_code=400,
            details={
                "expected_overlap_frames": CONTINUATION_OVERLAP_FRAMES,
                "valid_extension_frames": list(VALID_CHAIN_EXTENSION_FRAMES),
                "actual": repr(raw_continuation),
            },
        )

    def _parse_strict_int(raw_val: Any, field_name: str) -> int:
        if isinstance(raw_val, bool):
            raise FilmsValidationError(
                "INVALID_RELAY_CONTINUATION_GRID",
                f"Continuation field '{field_name}' must be an integer; got boolean {raw_val!r}.",
                status_code=400,
                details={
                    "field": field_name,
                    "expected_overlap_frames": CONTINUATION_OVERLAP_FRAMES,
                    "valid_extension_frames": list(VALID_CHAIN_EXTENSION_FRAMES),
                    "actual": dict(raw_continuation),
                },
            )
        if isinstance(raw_val, int):
            return raw_val
        if isinstance(raw_val, float):
            if raw_val != raw_val or raw_val in (float("inf"), float("-inf")) or not raw_val.is_integer():
                raise FilmsValidationError(
                    "INVALID_RELAY_CONTINUATION_GRID",
                    f"Continuation field '{field_name}' must be an integer; got {raw_val!r}.",
                    status_code=400,
                    details={
                        "field": field_name,
                        "expected_overlap_frames": CONTINUATION_OVERLAP_FRAMES,
                        "valid_extension_frames": list(VALID_CHAIN_EXTENSION_FRAMES),
                        "actual": dict(raw_continuation),
                    },
                )
            return int(raw_val)
        if isinstance(raw_val, str):
            s = raw_val.strip()
            if re.fullmatch(r"[+-]?\d+", s):
                return int(s)
        raise FilmsValidationError(
            "INVALID_RELAY_CONTINUATION_GRID",
            f"Continuation field '{field_name}' must be an integer; got {raw_val!r}.",
            status_code=400,
            details={
                "field": field_name,
                "expected_overlap_frames": CONTINUATION_OVERLAP_FRAMES,
                "valid_extension_frames": list(VALID_CHAIN_EXTENSION_FRAMES),
                "actual": dict(raw_continuation),
            },
        )

    raw_ov = (
        _parse_strict_int(raw_continuation["overlap_frames"], "overlap_frames")
        if ("overlap_frames" in raw_continuation and raw_continuation["overlap_frames"] is not None)
        else CONTINUATION_OVERLAP_FRAMES
    )
    raw_ext = (
        _parse_strict_int(raw_continuation["extension_frames"], "extension_frames")
        if ("extension_frames" in raw_continuation and raw_continuation["extension_frames"] is not None)
        else int(preset["extension_frames"])
    )
    raw_win = (
        _parse_strict_int(raw_continuation["window_frames"], "window_frames")
        if ("window_frames" in raw_continuation and raw_continuation["window_frames"] is not None)
        else (raw_ov + raw_ext)
    )
    raw_v_tok = (
        _parse_strict_int(raw_continuation["overlap_video_tokens"], "overlap_video_tokens")
        if ("overlap_video_tokens" in raw_continuation and raw_continuation["overlap_video_tokens"] is not None)
        else None
    )
    raw_a_tok = (
        _parse_strict_int(raw_continuation["overlap_audio_tokens"], "overlap_audio_tokens")
        if ("overlap_audio_tokens" in raw_continuation and raw_continuation["overlap_audio_tokens"] is not None)
        else None
    )
    raw_holdback = (
        _parse_strict_int(raw_continuation["seam_video_holdback_frames"], "seam_video_holdback_frames")
        if ("seam_video_holdback_frames" in raw_continuation and raw_continuation["seam_video_holdback_frames"] is not None)
        else None
    )

    # Precedence #1: Trained MiniMax-H3 single-pass ceiling (<= 362f)
    if (raw_ov + raw_ext) > MAX_CLIP_NUM_FRAMES or raw_win > MAX_CLIP_NUM_FRAMES:
        raise FilmsValidationError(
            "CLIP_DURATION_EXCEEDS_TRAINED_LIMIT",
            (
                f"Chained continuation window ({raw_ov} + {raw_ext} = {raw_ov + raw_ext}f, "
                f"window_frames={raw_win}f) exceeds MiniMax-H3's maximum trained pass ceiling of "
                f"{MAX_CLIP_NUM_FRAMES} frames."
            ),
            status_code=400,
            details={
                "overlap_frames": raw_ov,
                "extension_frames": raw_ext,
                "window_frames": raw_win,
                "max_clip_num_frames": MAX_CLIP_NUM_FRAMES,
            },
        )

    # Precedence #2: Fail-fast guard against legacy pre-FS-042 22-frame overlap manifests
    if raw_ov == LEGACY_CONTINUATION_OVERLAP_FRAMES:
        raise FilmsValidationError(
            "LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED",
            (
                "Legacy pre-FS-042 continuation manifest uses overlap_frames=22; cannot silently shift to "
                "overlap_frames=39 over existing [Shot N] cut timecodes. Recompile the chained clip(s) on the "
                "FS-042 39f/51m relay grid or reuse an already-checkpointed chain_<SS>_to_<EE>.mp4."
            ),
            status_code=400,
            details={
                "overlap_frames": raw_ov,
                "required_overlap_frames": CONTINUATION_OVERLAP_FRAMES,
                "extension_frames": raw_ext,
                "window_frames": raw_win,
                "actual": dict(raw_continuation),
            },
        )

    # Precedence #3: Exact Choice A 39f / 51m relay grid & exact token/holdback parity
    if (
        raw_ov != CONTINUATION_OVERLAP_FRAMES
        or raw_ext not in VALID_CHAIN_EXTENSION_FRAMES
        or raw_win != (raw_ov + raw_ext)
        or (raw_v_tok is not None and raw_v_tok != CONTINUATION_OVERLAP_VIDEO_TOKENS)
        or (raw_a_tok is not None and raw_a_tok != CONTINUATION_OVERLAP_AUDIO_TOKENS)
        or (raw_holdback is not None and raw_holdback != CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES)
    ):
        raise FilmsValidationError(
            "INVALID_RELAY_CONTINUATION_GRID",
            (
                f"Chained continuation must align to FS-042 Choice A relay grid: overlap_frames="
                f"{CONTINUATION_OVERLAP_FRAMES}, extension_frames in {list(VALID_CHAIN_EXTENSION_FRAMES)}, "
                f"window_frames=39+extension_frames, overlap_video_tokens={CONTINUATION_OVERLAP_VIDEO_TOKENS}, "
                f"overlap_audio_tokens={CONTINUATION_OVERLAP_AUDIO_TOKENS}, "
                f"seam_video_holdback_frames={CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES}; "
                f"got {dict(raw_continuation)!r}."
            ),
            status_code=400,
            details={
                "expected_overlap_frames": CONTINUATION_OVERLAP_FRAMES,
                "valid_extension_frames": list(VALID_CHAIN_EXTENSION_FRAMES),
                "expected_overlap_video_tokens": CONTINUATION_OVERLAP_VIDEO_TOKENS,
                "expected_overlap_audio_tokens": CONTINUATION_OVERLAP_AUDIO_TOKENS,
                "expected_seam_video_holdback_frames": CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES,
                "actual": dict(raw_continuation),
            },
        )

    return {
        "overlap_frames": CONTINUATION_OVERLAP_FRAMES,
        "extension_frames": raw_ext,
        "window_frames": CONTINUATION_OVERLAP_FRAMES + raw_ext,
        "overlap_video_tokens": CONTINUATION_OVERLAP_VIDEO_TOKENS,
        "overlap_audio_tokens": CONTINUATION_OVERLAP_AUDIO_TOKENS,
        "seam_video_holdback_frames": CONTINUATION_SEAM_VIDEO_HOLDBACK_FRAMES,
    }


def effective_clip_visible_frames(
    num_frames: int,
    *,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
) -> int:
    """Returns net visible output frames contributed by a clip (`extension_frames` when chained, else `num_frames`)."""
    if chain_from_previous:
        cont = (
            dict(continuation)
            if isinstance(continuation, Mapping) and continuation.get("extension_frames") is not None
            else resolve_clip_continuation(int(num_frames), chain_from_previous=True)
        )
        assert cont is not None
        return int(cont["extension_frames"])
    return int(num_frames)


def effective_clip_visible_duration_sec(
    num_frames: int,
    *,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
) -> float:
    """Returns net visible duration in seconds (`5.0`/`10.12`/`15.08` unchained; `4.25`/`6.38`/`8.50`/`10.62`/`12.75` chained)."""
    return clip_duration_for_frames(
        effective_clip_visible_frames(
            num_frames,
            chain_from_previous=chain_from_previous,
            continuation=continuation,
        )
    )


def effective_clip_window_duration_sec(
    num_frames: int,
    *,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
) -> float:
    """
    Returns total sampled window duration in seconds on MiniMax-H3's temporal axis:
      - Unchained: `clip_duration_for_frames(num_frames)` (`5.0` / `10.12` / `15.08`).
      - Chained: `clip_duration_for_frames(window_frames)` (`5.88` / `8.00` / `10.12` / `12.25` / `14.38`),
        spanning `overlap_frames` (`0..1.625s`, `39f`) + `extension_frames` (`51m`).
    """
    if chain_from_previous:
        cont = (
            dict(continuation)
            if isinstance(continuation, Mapping) and continuation.get("window_frames") is not None
            else resolve_clip_continuation(int(num_frames), chain_from_previous=True)
        )
        assert cont is not None
        return clip_duration_for_frames(int(cont["window_frames"]))
    return clip_duration_for_frames(int(num_frames))


def default_middle_keyframe_sec(
    num_frames: int,
    *,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
) -> float:
    """Deterministic 0.5s-grid midpoint for a pinned `middle_frame` (`2.0/3.0/4.0/5.5/6.5s` chained)."""
    n = int(num_frames)
    if not chain_from_previous:
        if n == 124:
            return 2.5
        if n == 243:
            return 5.0
        if n == 362:
            return 7.5
    vis_dur = effective_clip_visible_duration_sec(
        n,
        chain_from_previous=chain_from_previous,
        continuation=continuation,
    )
    lo = KEYFRAME_EDGE_MARGIN_SEC
    hi = max(lo, vis_dur - KEYFRAME_EDGE_MARGIN_SEC)
    mid = round((vis_dur / 2.0) * 2.0) / 2.0
    return round(max(lo, min(hi, mid)), 2)


def keyframe_time_to_frame_index(
    keyframe_time_sec: float,
    *,
    chain_from_previous: bool = False,
    overlap_frames: int = CONTINUATION_OVERLAP_FRAMES,
) -> int:
    """
    Converts a validated `middle_frame` `keyframe_time_sec` into MiniMax-H3's exact 0-based
    `MiniMaxH3AddGuide` `frame_idx`. On chained clips (`overlap_frames=39`, `t >= 0.5s`),
    returns `39 + round(t * 24) >= 51`, strictly outside the `[0, 39)` hidden overlap tail.
    """
    offset = int(overlap_frames) if chain_from_previous else 0
    return offset + int(round(float(keyframe_time_sec) * float(CLIP_FPS)))


def normalize_frame_role(raw_role: Any, *, field_label: str = "frame_role") -> str:
    """Normalizes optional `frame_role` (`None`/`""` -> `"reference"`), raising HTTP 400 `INVALID_FRAME_ROLE` otherwise."""
    if raw_role is None:
        return "reference"
    if isinstance(raw_role, bool) or not isinstance(raw_role, str):
        raise FilmsValidationError(
            "INVALID_FRAME_ROLE",
            f"{field_label}: invalid frame_role {raw_role!r}. Valid values: {', '.join(VALID_FRAME_ROLES)}.",
            status_code=400,
            details={"field": field_label, "frame_role": repr(raw_role), "valid_roles": list(VALID_FRAME_ROLES)},
        )
    norm = raw_role.strip().lower()
    if not norm:
        return "reference"
    if norm not in VALID_FRAME_ROLES:
        raise FilmsValidationError(
            "INVALID_FRAME_ROLE",
            f"{field_label}: unsupported frame_role {raw_role!r}. Valid values: {', '.join(VALID_FRAME_ROLES)}.",
            status_code=400,
            details={"field": field_label, "frame_role": raw_role, "valid_roles": list(VALID_FRAME_ROLES)},
        )
    return norm


def validate_clip_frame_roles(
    visual_refs: Sequence[Mapping[str, Any]],
    *,
    visible_duration_sec: float,
    num_frames: int = CLIP_NUM_FRAMES,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
    clip_index: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Normalizes and strictly validates per-image bridging roles (`frame_role`, `keyframe_time_sec`):
      - `kind == "style"` locked strictly to `"reference"` (`INVALID_STYLE_FRAME_ROLE`).
      - At most 1 each of `start_frame`, `middle_frame`, `end_frame` (`DUPLICATE_KEYFRAME_ROLE`).
      - `chain_from_previous == True` forbids `start_frame` (`CHAIN_START_FRAME_CONFLICT`).
      - `middle_frame`: auto-defaults `keyframe_time_sec` to midpoint if omitted; validates
        `[0.5, visible_duration_sec - 0.5]` (`INVALID_KEYFRAME_TIMESTAMP`).
      - Non-`middle_frame`: rejects non-null/non-empty `keyframe_time_sec` (`INVALID_KEYFRAME_TIMESTAMP`).
    """
    clip_prefix = f"Clip {clip_index}: " if clip_index is not None else ""
    vis_dur = float(visible_duration_sec)
    min_t = KEYFRAME_EDGE_MARGIN_SEC
    max_t = vis_dur - KEYFRAME_EDGE_MARGIN_SEC
    seen_roles: Dict[str, int] = {}
    out: List[Dict[str, Any]] = []

    for idx, raw_ref in enumerate(visual_refs or [], start=1):
        if not isinstance(raw_ref, Mapping):
            continue
        entry = dict(raw_ref)
        slot = int(entry.get("picture_slot") or idx)
        role = normalize_frame_role(
            entry.get("frame_role"),
            field_label=f"{clip_prefix}Visual reference #{slot} frame_role",
        )
        kind = _norm_ref_kind(entry)
        if kind == "style" and role != "reference":
            raise FilmsValidationError(
                "INVALID_STYLE_FRAME_ROLE",
                (
                    f"{clip_prefix}Style reference at slot {slot} cannot use frame_role='{role}'. "
                    f"Style references are locked to 'reference'."
                ),
                status_code=400,
                details={"clip_index": clip_index, "slot": slot, "frame_role": role, "kind": kind},
            )
        if role in PINNED_KEYFRAME_ROLES:
            if role in seen_roles:
                raise FilmsValidationError(
                    "DUPLICATE_KEYFRAME_ROLE",
                    (
                        f"{clip_prefix}Multiple visual references assigned frame_role='{role}' "
                        f"(slots {seen_roles[role]} and {slot}). At most 1 '{role}' is permitted per clip."
                    ),
                    status_code=400,
                    details={"clip_index": clip_index, "frame_role": role, "slots": [seen_roles[role], slot]},
                )
            seen_roles[role] = slot

        if chain_from_previous and role == "start_frame":
            raise FilmsValidationError(
                "CHAIN_START_FRAME_CONFLICT",
                (
                    f"{clip_prefix}Cannot combine chain_from_previous=true with frame_role='start_frame' "
                    f"(slot {slot}), because the previous clip's 39-frame latent tail occupies the clip opening."
                ),
                status_code=400,
                details={"clip_index": clip_index, "slot": slot, "frame_role": role},
            )

        raw_t = entry.get("keyframe_time_sec")
        if role == "middle_frame":
            if raw_t is None or (isinstance(raw_t, str) and not raw_t.strip()):
                kf_t = default_middle_keyframe_sec(
                    num_frames,
                    chain_from_previous=chain_from_previous,
                    continuation=continuation,
                )
            else:
                if isinstance(raw_t, bool):
                    raise FilmsValidationError(
                        "INVALID_KEYFRAME_TIMESTAMP",
                        f"{clip_prefix}Middle frame timestamp at slot {slot} must be numeric; got {raw_t!r}.",
                        status_code=400,
                        details={"clip_index": clip_index, "slot": slot, "keyframe_time_sec": raw_t},
                    )
                try:
                    kf_t = float(raw_t)
                except (TypeError, ValueError) as exc:
                    raise FilmsValidationError(
                        "INVALID_KEYFRAME_TIMESTAMP",
                        f"{clip_prefix}Middle frame timestamp at slot {slot} must be numeric; got {raw_t!r}.",
                        status_code=400,
                        details={"clip_index": clip_index, "slot": slot, "keyframe_time_sec": raw_t},
                    ) from exc
                if kf_t != kf_t or kf_t in (float("inf"), float("-inf")):
                    raise FilmsValidationError(
                        "INVALID_KEYFRAME_TIMESTAMP",
                        f"{clip_prefix}Middle frame timestamp at slot {slot} must be finite; got {raw_t!r}.",
                        status_code=400,
                        details={"clip_index": clip_index, "slot": slot, "keyframe_time_sec": raw_t},
                    )
            if kf_t < (min_t - 1e-6) or kf_t > (max_t + 1e-6):
                raise FilmsValidationError(
                    "INVALID_KEYFRAME_TIMESTAMP",
                    (
                        f"{clip_prefix}Middle frame timestamp {kf_t:.2f}s at slot {slot} must lie within "
                        f"[{min_t:.2f}s, {max_t:.2f}s] for visible duration {vis_dur:.2f}s."
                    ),
                    status_code=400,
                    details={
                        "clip_index": clip_index,
                        "slot": slot,
                        "keyframe_time_sec": kf_t,
                        "min_sec": round(min_t, 2),
                        "max_sec": round(max_t, 2),
                        "visible_duration_sec": round(vis_dur, 2),
                    },
                )
            entry["keyframe_time_sec"] = round(kf_t, 2)
        else:
            if raw_t is not None and not (isinstance(raw_t, str) and not raw_t.strip()):
                raise FilmsValidationError(
                    "INVALID_KEYFRAME_TIMESTAMP",
                    (
                        f"{clip_prefix}keyframe_time_sec is only allowed when frame_role='middle_frame'; "
                        f"slot {slot} has frame_role='{role}' with keyframe_time_sec={raw_t!r}."
                    ),
                    status_code=400,
                    details={"clip_index": clip_index, "slot": slot, "frame_role": role, "keyframe_time_sec": raw_t},
                )
            entry["keyframe_time_sec"] = None

        entry["frame_role"] = role
        out.append(entry)
    return out


def compute_visual_slot_layout(references: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """
    Single source of truth for MiniMax-H3's independent `<Picture 1..K>` vs `<Subject 1..S>`
    numbering:
      - Every attached image gets 1-based `picture_slot = 1..K` in exact attachment order.
      - Normal references (`frame_role == "reference"`) receive independent sequential
        `subject_slot = 1..S`.
      - Pinned keyframes (`start_frame`, `middle_frame`, `end_frame`) receive `subject_slot = None`
        and stand alone as `<Picture k>`.
    """
    entries: List[Dict[str, Any]] = []
    pic_to_subject: Dict[int, int] = {}
    subject_to_pic: Dict[int, int] = {}
    keyframe_pic_slots: List[int] = []
    style_subject_slots: List[int] = []
    style_pic_slots: List[int] = []

    subject_ord = 0
    for raw_ref in (references or []):
        if not isinstance(raw_ref, Mapping):
            continue
        pic_slot = len(entries) + 1
        role = normalize_frame_role(raw_ref.get("frame_role"))
        kind = _norm_ref_kind(raw_ref)
        if role == "reference":
            subject_ord += 1
            subj_slot: Optional[int] = subject_ord
            pic_to_subject[pic_slot] = subject_ord
            subject_to_pic[subject_ord] = pic_slot
            if kind == "style":
                style_subject_slots.append(subject_ord)
                style_pic_slots.append(pic_slot)
        else:
            subj_slot = None
            keyframe_pic_slots.append(pic_slot)
        entries.append(
            {
                "picture_slot": pic_slot,
                "subject_slot": subj_slot,
                "frame_role": role,
                "keyframe_time_sec": raw_ref.get("keyframe_time_sec"),
                "kind": kind,
                "ref": raw_ref,
            }
        )

    return {
        "entries": entries,
        "pic_count": len(entries),
        "subject_count": subject_ord,
        "pic_to_subject": pic_to_subject,
        "subject_to_pic": subject_to_pic,
        "keyframe_pic_slots": keyframe_pic_slots,
        "keyframe_slots_set": set(keyframe_pic_slots),
        "style_subject_slots": style_subject_slots,
        "style_pic_slots": style_pic_slots,
    }


def build_expected_summary_task_tags(
    *,
    chain_from_previous: bool,
    has_normal_references: bool,
    has_keyframes: bool,
    has_voices: bool,
) -> List[str]:
    """Deterministically constructs the canonical ordered `summary:` task-type bracket tag list."""
    tags: List[str] = []
    if chain_from_previous:
        tags.append("video continuation")
    if has_normal_references or (not chain_from_previous and not has_keyframes):
        tags.append("reference generation")
    if has_keyframes:
        tags.append("keyframe completion")
    if has_voices:
        tags.append("audio reference")
    return tags


_SHOT_AT_TIMECODE_RE = re.compile(r"^\s+At\s+(\d{2}):(\d{2})\.(\d{3})(?=$|[\s,.;:!?])", flags=re.IGNORECASE)
_SHOT_ANY_AT_RE = re.compile(r"^\s+At\s+\d", flags=re.IGNORECASE)


def validate_detailed_description_shot_timecodes(
    detailed_description: str,
    *,
    visible_duration_sec: Optional[float] = None,
    clip_index: Optional[int] = None,
    chain_from_previous: bool = False,
    overlap_frames: int = CONTINUATION_OVERLAP_FRAMES,
    window_duration_sec: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Validates `[Shot N]` ordering and `At MM:SS.mmm` timecode bounds in `detailed_description:`:
      - First shot must be `[Shot 1]` and MUST NOT carry an `At ...` timestamp.
      - Every subsequent `[Shot N]` (`N >= 2`) must be strictly sequential (`N = prev + 1`)
        with exact `At MM:SS.mmm` (`SS` in `00..59`), strictly monotonically increasing (`t_N > t_{N-1}`).
      - Lower cut bound (`min_cut_sec`):
          * Unchained (`chain_from_previous == False`): `0.50s` (`SHOT_END_MIN_REMAINING_SEC`).
          * Chained (`chain_from_previous == True`): `round(overlap_frames / CLIP_FPS + 0.50, 3)` (`2.125s`
            exact for `overlap_frames=39`) so cuts never collide with Clip `i-1`'s `00:00.000–00:01.625`
            discarded latent tail.
      - Upper cut bound (`max_cut_sec = round(axis_dur - 0.50, 2)`):
          * Unchained: `axis_dur = visible_duration_sec` (`[0.50s, 4.50s|9.62s|14.58s]`).
          * Chained: `axis_dur = window_duration_sec` (`[2.125s, 5.38s|7.50s|9.62s|11.75s|13.88s]`).
    Raises `FilmsValidationError("INVALID_SHOT_TIMECODE", status_code=400)` on any violation.
    """
    text = str(detailed_description or "")
    clip_prefix = f"Clip {clip_index}: " if clip_index is not None else ""
    matches = list(_SHOT_MARKER_RE.finditer(text))
    if not matches:
        return []

    is_chained = bool(chain_from_previous)
    eff_overlap_frames = int(overlap_frames) if overlap_frames is not None else CONTINUATION_OVERLAP_FRAMES
    overlap_sec = float(eff_overlap_frames) / float(CLIP_FPS)
    min_cut_sec = (
        round(overlap_sec + SHOT_END_MIN_REMAINING_SEC, 3)
        if is_chained
        else SHOT_END_MIN_REMAINING_SEC
    )

    eff_axis_dur: Optional[float] = None
    if is_chained:
        if window_duration_sec is not None:
            eff_axis_dur = float(window_duration_sec)
        elif visible_duration_sec is not None:
            vis_val = float(visible_duration_sec)
            canonical_vis_to_win = (
                (4.25, 5.88),
                (6.38, 8.00),
                (8.50, 10.12),
                (10.62, 12.25),
                (12.75, 14.38),
            )
            matched_win = next((w for v, w in canonical_vis_to_win if abs(vis_val - v) <= 0.02), None)
            eff_axis_dur = matched_win if matched_win is not None else round(vis_val + overlap_sec, 2)
    elif visible_duration_sec is not None:
        eff_axis_dur = float(visible_duration_sec)

    parsed: List[Dict[str, Any]] = []
    prev_shot = 0
    prev_time: Optional[float] = None

    for pos, m in enumerate(matches):
        shot_num = int(m.group(1))
        tail = text[m.end():]
        if pos == 0:
            if shot_num != 1:
                raise FilmsValidationError(
                    "INVALID_SHOT_TIMECODE",
                    f"{clip_prefix}First shot marker in detailed_description: must be [Shot 1], got [Shot {shot_num}].",
                    status_code=400,
                    details={"clip_index": clip_index, "shot_index": shot_num},
                )
            if _SHOT_ANY_AT_RE.match(tail):
                raise FilmsValidationError(
                    "INVALID_SHOT_TIMECODE",
                    f"{clip_prefix}[Shot 1] must not carry an 'At MM:SS.mmm' timestamp.",
                    status_code=400,
                    details={"clip_index": clip_index, "shot_index": 1},
                )
            parsed.append({"shot_index": 1, "time_sec": 0.0, "raw_timecode": None})
            prev_shot = 1
            continue

        expected_shot = prev_shot + 1
        if shot_num != expected_shot:
            raise FilmsValidationError(
                "INVALID_SHOT_TIMECODE",
                f"{clip_prefix}Shot markers in detailed_description: must be strictly sequential; expected [Shot {expected_shot}], got [Shot {shot_num}].",
                status_code=400,
                details={"clip_index": clip_index, "expected_shot": expected_shot, "actual_shot": shot_num},
            )
        tm = _SHOT_AT_TIMECODE_RE.match(tail)
        if tm is None:
            raise FilmsValidationError(
                "INVALID_SHOT_TIMECODE",
                f"{clip_prefix}[Shot {shot_num}] must immediately follow with exact 'At MM:SS.mmm' timestamp syntax.",
                status_code=400,
                details={"clip_index": clip_index, "shot_index": shot_num},
            )
        mm = int(tm.group(1))
        ss = int(tm.group(2))
        mmm = int(tm.group(3))
        raw_tc = f"{tm.group(1)}:{tm.group(2)}.{tm.group(3)}"
        if ss >= 60:
            raise FilmsValidationError(
                "INVALID_SHOT_TIMECODE",
                f"{clip_prefix}[Shot {shot_num}] has invalid seconds '{ss}' in timestamp 'At {raw_tc}' (must be 00..59).",
                status_code=400,
                details={"clip_index": clip_index, "shot_index": shot_num, "raw_timecode": raw_tc},
            )
        t_sec = round(mm * 60.0 + ss + (mmm / 1000.0), 3)
        if t_sec <= 0.0:
            raise FilmsValidationError(
                "INVALID_SHOT_TIMECODE",
                f"{clip_prefix}[Shot {shot_num}] timestamp 'At {raw_tc}' must be strictly greater than 00:00.000.",
                status_code=400,
                details={"clip_index": clip_index, "shot_index": shot_num, "time_sec": t_sec},
            )
        if t_sec < (min_cut_sec - 1e-6):
            min_cut_label = f"{min_cut_sec:.3f}s" if is_chained else f"{min_cut_sec:.2f}s"
            overlap_note = (
                f" (chained clip overlap occupies 00:00.000–00:{overlap_sec:06.3f}; "
                f"first cut must be >= {min_cut_label})"
                if is_chained
                else f" (minimum opening shot length is {min_cut_label})"
            )
            raise FilmsValidationError(
                "INVALID_SHOT_TIMECODE",
                (
                    f"{clip_prefix}[Shot {shot_num}] timestamp 'At {raw_tc}' ({t_sec:.3f}s) is earlier than "
                    f"minimum valid cut time {min_cut_label}{overlap_note}."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "shot_index": shot_num,
                    "time_sec": t_sec,
                    "min_cut_sec": min_cut_sec,
                    "overlap_frames": eff_overlap_frames if is_chained else 0,
                    "chain_from_previous": is_chained,
                },
            )
        if prev_time is not None and t_sec <= prev_time:
            raise FilmsValidationError(
                "INVALID_SHOT_TIMECODE",
                (
                    f"{clip_prefix}[Shot {shot_num}] timestamp 'At {raw_tc}' ({t_sec:.3f}s) must be strictly "
                    f"greater than previous shot timestamp ({prev_time:.3f}s)."
                ),
                status_code=400,
                details={"clip_index": clip_index, "shot_index": shot_num, "time_sec": t_sec, "prev_time_sec": prev_time},
            )
        if eff_axis_dur is not None:
            max_cut_sec = round(eff_axis_dur - SHOT_END_MIN_REMAINING_SEC, 2)
            if t_sec >= eff_axis_dur or t_sec > (max_cut_sec + 1e-6):
                axis_label = "window_duration_sec" if is_chained else "visible_duration_sec"
                raise FilmsValidationError(
                    "INVALID_SHOT_TIMECODE",
                    (
                        f"{clip_prefix}[Shot {shot_num}] timestamp 'At {raw_tc}' ({t_sec:.3f}s) exceeds "
                        f"valid cut ceiling {max_cut_sec:.2f}s "
                        f"({axis_label}={eff_axis_dur:.2f}s requires >= {SHOT_END_MIN_REMAINING_SEC:.2f}s remaining)."
                    ),
                    status_code=400,
                    details={
                        "clip_index": clip_index,
                        "shot_index": shot_num,
                        "time_sec": t_sec,
                        "max_cut_sec": max_cut_sec,
                        "axis_duration_sec": round(eff_axis_dur, 2),
                        "visible_duration_sec": round(float(visible_duration_sec), 2) if visible_duration_sec is not None else None,
                        "window_duration_sec": round(eff_axis_dur, 2) if is_chained else None,
                        "min_remaining_sec": SHOT_END_MIN_REMAINING_SEC,
                        "chain_from_previous": is_chained,
                    },
                )
        parsed.append({"shot_index": shot_num, "time_sec": t_sec, "raw_timecode": raw_tc})
        prev_shot = shot_num
        prev_time = t_sec
    return parsed


_SINGLE_CLIP_CKPT_RE = re.compile(r"^(draft_)?clip_(\d{2,})\.mp4$")
_CHAIN_SEG_CKPT_RE = re.compile(r"^(draft_)?chain_(\d{2,})_to_(\d{2,})\.mp4$")


def format_clip_index_token(clip_index: int) -> str:
    """
    Formats a 1-based positive integer `clip_index` as 2-digit zero-padded for `1..99`
    (`"01".."99"`) and natural width for `>= 100` (`"100"`, `"105"`, `"1000"`).
    """
    if isinstance(clip_index, bool) or not isinstance(clip_index, int) or clip_index < 1:
        raise FilmsValidationError(
            "INVALID_CLIP_INDEX",
            f"clip_index must be a positive integer >= 1; got {clip_index!r}.",
            status_code=400,
            details={"clip_index": repr(clip_index)},
        )
    return f"{clip_index:02d}"


def clip_checkpoint_filename(clip_index: int, *, draft: bool = False) -> str:
    """Returns canonical single-clip checkpoint filename (`clip_01.mp4`, `clip_100.mp4`, or `draft_` prefix)."""
    tok = format_clip_index_token(clip_index)
    return f"{'draft_' if draft else ''}clip_{tok}.mp4"


def chain_checkpoint_filename(start_clip_index: int, end_clip_index: int, *, draft: bool = False) -> str:
    """Returns canonical chain-segment checkpoint filename (`chain_02_to_06.mp4`, `chain_98_to_105.mp4`, or `draft_` prefix)."""
    s_tok = format_clip_index_token(start_clip_index)
    e_tok = format_clip_index_token(end_clip_index)
    if end_clip_index <= start_clip_index:
        raise FilmsValidationError(
            "INVALID_CLIP_INDEX",
            f"Chain checkpoint requires end_clip_index > start_clip_index >= 1; got {start_clip_index}..{end_clip_index}.",
            status_code=400,
            details={"start_clip_index": start_clip_index, "end_clip_index": end_clip_index},
        )
    return f"{'draft_' if draft else ''}chain_{s_tok}_to_{e_tok}.mp4"


def relay_checkpoint_paths(
    clip_index: int,
    *,
    is_terminal: bool = False,
    draft: bool = False,
) -> Dict[str, Optional[str]]:
    """
    Returns canonical FS-042 §4.2 relative GCS paths under `relay/` (or `draft_relay/` when `draft=True`)
    for a Choice A relay-race clip checkpoint and its tail `.latent` baton.
    """
    tok = format_clip_index_token(clip_index)
    pfx = "draft_relay" if draft else "relay"
    return {
        "video": f"{pfx}/relay_{tok}_video.mp4",
        "audio": f"{pfx}/relay_{tok}_audio.flac",
        "tail_video": None if is_terminal else f"{pfx}/relay_{tok}_tail_video.latent",
        "tail_audio": None if is_terminal else f"{pfx}/relay_{tok}_tail_audio.latent",
    }


def parse_checkpoint_segment_sort_key(filename: str) -> Optional[Tuple[int, int, int, str]]:
    """
    Parses a rendered single-clip (`clip_<tok>.mp4`) or chain-segment (`chain_<s_tok>_to_<e_tok>.mp4`)
    checkpoint filename (including `draft_` variants) into an integer sort key
    `(start_clip_index, end_clip_index, draft_ord, filename)`, or `None` if unrecognized/invalid.
    """
    fname = str(filename or "")
    m_single = _SINGLE_CLIP_CKPT_RE.match(fname)
    if m_single is not None:
        idx = int(m_single.group(2))
        if idx < 1:
            return None
        return (idx, idx, 1 if m_single.group(1) else 0, fname)
    m_chain = _CHAIN_SEG_CKPT_RE.match(fname)
    if m_chain is not None:
        s_idx = int(m_chain.group(2))
        e_idx = int(m_chain.group(3))
        if s_idx < 1 or e_idx <= s_idx:
            return None
        return (s_idx, e_idx, 1 if m_chain.group(1) else 0, fname)
    return None


def sort_rendered_checkpoint_filenames(filenames: Iterable[str]) -> List[str]:
    """
    Filters valid rendered checkpoint filenames (`clip_*` and `chain_*`, `1..99` and `>= 100`) and
    sorts strictly by integer `(start_clip_index, end_clip_index, draft_ord, filename)` so
    `clip_100.mp4` always sorts after `clip_99.mp4` and never before `clip_20.mp4` (EC-10).
    """
    keyed: List[Tuple[Tuple[int, int, int, str], str]] = []
    for name in filenames or ():
        s = str(name or "")
        k = parse_checkpoint_segment_sort_key(s)
        if k is not None:
            keyed.append((k, s))
    keyed.sort(key=lambda item: item[0])
    return [item[1] for item in keyed]


def count_covered_clips_from_checkpoints(filenames: Iterable[str]) -> int:
    """Computes exact count of distinct 1-based clip indices covered by rendered checkpoint files."""
    covered: set[int] = set()
    for name in filenames or ():
        k = parse_checkpoint_segment_sort_key(str(name or ""))
        if k is None:
            continue
        start_idx, end_idx = k[0], k[1]
        covered.update(range(start_idx, end_idx + 1))
    return len(covered)


def partition_episode_render_segments(clips: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """
    Deterministically partitions ordered episode clips `1..N` (unlimited `N >= 1`) into `single`
    (`clip_<tok>.mp4`) and maximal `chain` (`chain_<start_tok>_to_<end_tok>.mp4`) render segments
    with zero cumulative chain-frame ceiling under FS-042 Choice A relay execution, while strictly
    enforcing:
      - Clip #1 never sets `chain_from_previous=True` (`INVALID_CHAIN_ON_FIRST_CLIP`)
      - Every single pass (`num_frames` unchained or `window_frames` chained) `<= 362`
        (`CLIP_DURATION_EXCEEDS_TRAINED_LIMIT`)
      - Every chained clip aligns strictly to the `39f`/`51m` Choice A relay grid
        (`LEGACY_CHAIN_OVERLAP_RECOMPILE_REQUIRED` / `INVALID_RELAY_CONTINUATION_GRID`).
    """
    ordered = [dict(c) for c in (clips or []) if isinstance(c, Mapping)]
    if not ordered:
        return []

    segments: List[Dict[str, Any]] = []
    cur_clips: List[Dict[str, Any]] = []
    cur_indices: List[int] = []
    cur_visible_frames = 0

    def _flush() -> None:
        nonlocal cur_clips, cur_indices, cur_visible_frames
        if not cur_clips:
            return
        start_idx = cur_indices[0]
        end_idx = cur_indices[-1]
        is_chain = len(cur_clips) > 1
        ckpt = (
            chain_checkpoint_filename(start_idx, end_idx, draft=False)
            if is_chain
            else clip_checkpoint_filename(start_idx, draft=False)
        )
        draft_ckpt = (
            chain_checkpoint_filename(start_idx, end_idx, draft=True)
            if is_chain
            else clip_checkpoint_filename(start_idx, draft=True)
        )
        segments.append(
            {
                "kind": "chain" if is_chain else "single",
                "start_clip_index": start_idx,
                "end_clip_index": end_idx,
                "clip_indices": list(cur_indices),
                "clips": list(cur_clips),
                "total_visible_frames": int(cur_visible_frames),
                "checkpoint_filename": ckpt,
                "draft_checkpoint_filename": draft_ckpt,
            }
        )
        cur_clips = []
        cur_indices = []
        cur_visible_frames = 0

    for pos, clip in enumerate(ordered, start=1):
        c_idx = int(clip.get("clip_index") or pos)
        chained = bool(clip.get("chain_from_previous", False))
        c_frames = validate_clip_num_frames(
            clip.get("num_frames", CLIP_NUM_FRAMES),
            allowed_frames=VALID_CLIP_NUM_FRAMES,
            default=CLIP_NUM_FRAMES,
            allow_default_if_none=True,
        )
        if pos == 1 and chained:
            raise FilmsValidationError(
                "INVALID_CHAIN_ON_FIRST_CLIP",
                "Clip 1 cannot set chain_from_previous=true.",
                status_code=400,
                details={"clip_index": c_idx},
            )
        if chained:
            cont = resolve_clip_continuation(
                c_frames,
                chain_from_previous=True,
                raw_continuation=clip.get("continuation"),
            )
            assert cont is not None
            vis_add = int(cont["extension_frames"])
            cur_clips.append(clip)
            cur_indices.append(c_idx)
            cur_visible_frames += vis_add
        else:
            _flush()
            cur_clips = [clip]
            cur_indices = [c_idx]
            cur_visible_frames = int(c_frames)

    _flush()
    return segments


def resolve_aspect_ratio_dimensions(
    aspect_ratio: Any = DEFAULT_ASPECT_RATIO,
    *,
    render_profile: Any = None,
    strict: bool = True,
) -> Dict[str, Any]:
    """
    Validates `"9:16"` (vertical default) or `"16:9"` (landscape) and returns strictly
    32-pixel-aligned Ref2VA production (`768x1344` / `1344x768`) and 8-Step Turbo draft
    (`544x960` / `960x544`) dimensions.
    """
    raw_str = str(aspect_ratio or "").strip().lower()
    if not raw_str:
        ar = DEFAULT_ASPECT_RATIO
    elif raw_str in VALID_ASPECT_RATIOS:
        ar = raw_str
    elif not strict and raw_str in ("9x16", "vertical", "portrait"):
        ar = "9:16"
    elif not strict and raw_str in ("16x9", "landscape", "horizontal", "wide"):
        ar = "16:9"
    elif strict:
        raise FilmsValidationError(
            "INVALID_ASPECT_RATIO",
            f"Unsupported aspect_ratio {aspect_ratio!r}. Supported values: {', '.join(VALID_ASPECT_RATIOS)}.",
            status_code=400,
            details={"aspect_ratio": aspect_ratio, "valid_aspect_ratios": list(VALID_ASPECT_RATIOS)},
        )
    else:
        ar = DEFAULT_ASPECT_RATIO

    preset = ASPECT_RATIO_PRESETS[ar]
    prod_w, prod_h = preset["production"]
    draft_w, draft_h = preset["turbo_draft"]

    for label, w, h in (("production", prod_w, prod_h), ("turbo_draft", draft_w, draft_h)):
        if w <= 0 or h <= 0 or (w % 32) != 0 or (h % 32) != 0:
            raise FilmsValidationError(
                "INVALID_VIDEO_SPEC",
                f"Aspect ratio {ar} {label} dimensions ({w}x{h}) are not 32-pixel aligned.",
                status_code=400,
            )

    rp_id = ""
    if isinstance(render_profile, Mapping):
        rp_id = str(render_profile.get("profile_id") or render_profile.get("workflow_mode") or "").strip().lower()
    elif render_profile is not None:
        rp_id = str(render_profile).strip().lower()
    is_turbo = rp_id in ("turbo_8step", "draft_turbo_8step", "turbo8", "8step_turbo")
    eff_w, eff_h = (draft_w, draft_h) if is_turbo else (prod_w, prod_h)

    return {
        "aspect_ratio": ar,
        "width": eff_w,
        "height": eff_h,
        "production_width": prod_w,
        "production_height": prod_h,
        "draft_width": draft_w,
        "draft_height": draft_h,
        "resolution": f"{prod_w}x{prod_h}",
        "draft_resolution": f"{draft_w}x{draft_h}",
    }


_STRUCTURED_VOICE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
_STRUCTURED_VOICE_MASTER_RE = re.compile(r"^refs/voices/([^/]+)/master_ref\.wav$", flags=re.IGNORECASE)
_GENERIC_VOICE_SLOT_ID_RE = re.compile(r"^(?:voice|audio)[_\-\s]*\d+$", flags=re.IGNORECASE)


def _humanize_voice_slug(slug: str) -> str:
    cleaned = re.sub(r"[_\-]+", " ", str(slug or ""))
    return re.sub(r"\s+", " ", cleaned).strip()


def _extract_canonical_ref_coords(
    raw_ref: Mapping[str, Any],
    *,
    default_gcs_prefix: str,
    default_drive_rel_prefix: str,
    gcs_bucket: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Normalizes any Ref2VA reference dict (person, asset, set, voice, music) into canonical
    GCS coordinates (`id`, `name`, `object_path`, `gcs_uri`, `generation`) while retaining
    backward-compatible `drive_file_id` / `drive_name` / `drive_rel_path` keys.
    """
    gcs_uri = str(raw_ref.get("gcs_uri") or "").strip()
    object_path = str(raw_ref.get("object_path") or "").strip()
    generation = str(raw_ref.get("generation") or "").strip() or None
    legacy_fid = str(raw_ref.get("drive_file_id") or "").strip()
    raw_id = str(raw_ref.get("id") or "").strip()
    raw_name = str(raw_ref.get("name") or raw_ref.get("drive_name") or "").strip()

    uri_bucket: Optional[str] = None
    if gcs_uri.startswith("gs://"):
        rest = gcs_uri[5:]
        if "/" in rest:
            b_part, o_part = rest.split("/", 1)
            uri_bucket = b_part.strip() or None
            if not object_path:
                object_path = o_part.strip()

    if not object_path and raw_id:
        decoded = urllib.parse.unquote(raw_id).strip()
        if decoded.startswith("gs://"):
            rest = decoded[5:]
            if "/" in rest:
                b_part, o_part = rest.split("/", 1)
                uri_bucket = uri_bucket or (b_part.strip() or None)
                object_path = o_part.strip()
        elif decoded.startswith(
            ("refs/", "channels/", "studio_assets/", "feeds/", "queue/", "submissions/", "voice_studio/")
        ):
            object_path = decoded

    if object_path:
        cleaned = object_path.lstrip("/")
        if "\x00" in cleaned or "\\" in cleaned or ".." in cleaned.split("/"):
            raise FilmsValidationError(
                "INVALID_GCS_OBJECT_PATH",
                f"Invalid GCS object_path '{object_path}'.",
                status_code=400,
            )
        object_path = cleaned

    name = raw_name or (Path(object_path).name if object_path else "")
    if not object_path and default_gcs_prefix.rstrip("/") == "refs/voices":
        raw_voice_id = str(raw_ref.get("voice_id") or "").strip()
        if raw_voice_id and _STRUCTURED_VOICE_ID_RE.fullmatch(raw_voice_id) and (
            raw_ref.get("structured") is True
            or name.lower() == "master_ref.wav"
            or (not name and not _GENERIC_VOICE_SLOT_ID_RE.fullmatch(raw_voice_id))
        ):
            name = name or "master_ref.wav"
            object_path = f"refs/voices/{raw_voice_id}/master_ref.wav"
    if not object_path and name:
        object_path = f"{default_gcs_prefix.rstrip('/')}/{name}"

    eff_bucket = (uri_bucket or (str(gcs_bucket).strip() if gcs_bucket else "") or "").strip()
    if object_path and not gcs_uri and eff_bucket:
        gcs_uri = f"gs://{eff_bucket}/{object_path}"

    canonical_id = object_path or raw_id or legacy_fid
    drive_rel = str(raw_ref.get("drive_rel_path") or object_path or f"{default_drive_rel_prefix.rstrip('/')}/{name}")
    return {
        "id": canonical_id,
        "name": name,
        "object_path": object_path or None,
        "gcs_uri": gcs_uri or None,
        "generation": generation,
        "drive_file_id": legacy_fid or canonical_id,
        "drive_name": name,
        "drive_rel_path": drive_rel,
    }


def validate_visual_retention_mode(
    raw: Any,
    *,
    field_label: str = "retention_mode",
    allow_auto: bool = True,
) -> str:
    """
    Validates a visual reference's `retention_mode` and raises HTTP 400
    `FilmsValidationError("INVALID_RETENTION_MODE")` on invalid or audio-only values.
    """
    try:
        return normalize_visual_retention_mode(raw, allow_auto=allow_auto)
    except ValueError as exc:
        valid_values = list(VALID_VISUAL_RETENTION_MODES if allow_auto else VALID_VISUAL_RETENTION_MARKERS)
        raise FilmsValidationError(
            "INVALID_RETENTION_MODE",
            f"{field_label}: {exc}",
            status_code=400,
            details={
                "field": field_label,
                "invalid_value": raw,
                "valid_values": valid_values,
            },
        ) from exc


def validate_voice_no_retention_override(
    voice_ref: Mapping[str, Any],
    *,
    slot_label: str = "Voice reference",
) -> None:
    """
    Rejects any non-empty `retention_mode` / `retention_marker` supplied on an `<Audio N>`
    voice reference with HTTP 400 `INVALID_RETENTION_MODE` (image-chips-only invariant).
    """
    if not isinstance(voice_ref, Mapping):
        return
    for key in ("retention_mode", "retention_marker"):
        if key not in voice_ref:
            continue
        val = voice_ref.get(key)
        if val is None:
            continue
        if isinstance(val, str) and not val.strip():
            continue
        raise FilmsValidationError(
            "INVALID_RETENTION_MODE",
            (
                f"{slot_label} cannot specify '{key}={val!r}'. Visual retention controls apply "
                f"exclusively to image chips; <Audio N> voice references remain strictly locked to 'reference'."
            ),
            status_code=400,
            details={
                "field": key,
                "invalid_value": val,
                "slot_label": slot_label,
            },
        )


def validate_clip_reference_caps(
    visual_refs: Sequence[Mapping[str, Any]],
    voice_refs: Sequence[Mapping[str, Any]] = (),
) -> Dict[str, Any]:
    """
    Enforces hard MiniMax-H3 per-clip reference caps:
      - Visual references (`people` + `assets` + `sets`): `1 <= len <= 9`
      - Voice references (`voices`): `0 <= len <= 3`, combined duration `<= 15.0s` (`+0.25s` tolerance)
      - Combined visual + voice references: `<= 12`
    Raises `FilmsValidationError` (`HTTP 400`) on any breach.
    """
    vis_list = [v for v in (visual_refs or []) if isinstance(v, Mapping)]
    voice_list = [v for v in (voice_refs or []) if isinstance(v, Mapping)]

    if len(vis_list) < 1:
        raise FilmsValidationError(
            "MISSING_VISUAL_REFS",
            f"Clip requires at least 1 visual reference (1..{MAX_REFS_PER_CLIP}).",
            status_code=400,
            details={"visual_count": 0, "min_visual": 1, "max_visual": MAX_REFS_PER_CLIP},
        )
    if len(vis_list) > MAX_REFS_PER_CLIP:
        raise FilmsValidationError(
            "REF_CONTEXT_OVERFLOW",
            f"Clip has {len(vis_list)} visual references, exceeding MiniMax-H3's ceiling of {MAX_REFS_PER_CLIP}.",
            status_code=400,
            details={"visual_count": len(vis_list), "max_visual": MAX_REFS_PER_CLIP},
        )
    if len(voice_list) > MAX_VOICE_REFS_PER_CLIP:
        raise FilmsValidationError(
            "REF_CONTEXT_OVERFLOW",
            f"Clip has {len(voice_list)} voice references, exceeding MiniMax-H3's ceiling of {MAX_VOICE_REFS_PER_CLIP}.",
            status_code=400,
            details={"voice_count": len(voice_list), "max_voice": MAX_VOICE_REFS_PER_CLIP},
        )
    total_count = len(vis_list) + len(voice_list)
    if total_count > MAX_MIXED_REFS_PER_CLIP:
        raise FilmsValidationError(
            "REF_CONTEXT_OVERFLOW",
            (
                f"Clip has {len(vis_list)} visual + {len(voice_list)} voice references ({total_count} total), "
                f"exceeding MiniMax-H3's mixed ceiling of {MAX_MIXED_REFS_PER_CLIP}."
            ),
            status_code=400,
            details={
                "visual_count": len(vis_list),
                "voice_count": len(voice_list),
                "total_count": total_count,
                "max_total": MAX_MIXED_REFS_PER_CLIP,
            },
        )

    total_voice_dur = 0.0
    for v in voice_list:
        raw_dur = v.get("duration_sec")
        if raw_dur is None or str(raw_dur).strip() == "":
            continue
        try:
            dur_f = float(raw_dur)
        except (TypeError, ValueError):
            continue
        if dur_f <= 0:
            continue
        if dur_f < (MIN_VOICE_DURATION_SEC - VOICE_DURATION_TOLERANCE_SEC) or dur_f > (
            MAX_VOICE_DURATION_SEC + VOICE_DURATION_TOLERANCE_SEC
        ):
            vname = str(v.get("name") or v.get("drive_name") or v.get("object_path") or "voice")
            raise FilmsValidationError(
                "VOICE_DURATION_EXCEEDED",
                (
                    f"Voice reference '{vname}' is {dur_f:.2f}s. "
                    f"MiniMax-H3 requires each voice sample to be {MIN_VOICE_DURATION_SEC:.0f}–{MAX_VOICE_DURATION_SEC:.0f}s."
                ),
                status_code=400,
                details={
                    "duration_sec": round(dur_f, 2),
                    "min_sec": MIN_VOICE_DURATION_SEC,
                    "max_sec": MAX_VOICE_DURATION_SEC,
                },
            )
        total_voice_dur += dur_f

    if total_voice_dur > (MAX_TOTAL_VOICE_DURATION_SEC + VOICE_DURATION_TOLERANCE_SEC):
        raise FilmsValidationError(
            "VOICE_DURATION_EXCEEDED",
            (
                f"Combined voice reference duration ({total_voice_dur:.2f}s across {len(voice_list)} clip(s)) exceeds "
                f"MiniMax-H3's {MAX_TOTAL_VOICE_DURATION_SEC:.0f}s total reference audio ceiling."
            ),
            status_code=400,
            details={
                "total_duration_sec": round(total_voice_dur, 2),
                "max_total_sec": MAX_TOTAL_VOICE_DURATION_SEC,
            },
        )

    for idx, v in enumerate(vis_list, start=1):
        validate_visual_retention_mode(
            v.get("retention_mode"),
            field_label=f"Visual reference #{idx} retention_mode",
        )
    for idx, v in enumerate(voice_list, start=1):
        validate_voice_no_retention_override(
            v,
            slot_label=f"Voice reference #{idx}",
        )

    return {
        "ok": True,
        "visual_count": len(vis_list),
        "voice_count": len(voice_list),
        "total_count": total_count,
        "total_voice_duration_sec": round(total_voice_dur, 2),
    }


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_channel_id(channel_id: str) -> str:
    norm = str(channel_id or "").strip().lower()
    if not norm or not CHANNEL_ID_RE.fullmatch(norm):
        raise FilmsValidationError(
            "INVALID_CHANNEL_ID",
            f"Invalid channel_id '{channel_id}'. Channel slug must match {CHANNEL_ID_RE.pattern}.",
            status_code=400,
            details={"channel_id": norm, "pattern": CHANNEL_ID_RE.pattern},
        )
    return norm


def get_knightcore_style_bible() -> Dict[str, Any]:
    """Returns a deep copy of the `knightcore` 5.0.0-aesthetic-profile guide."""
    return copy.deepcopy(KNIGHTCORE_DEFAULT_STYLE_BIBLE)


def get_knightcore_music_mix_defaults() -> Dict[str, Any]:
    """Returns a deep copy of the `knightcore` continuous music-bed mixing defaults."""
    return copy.deepcopy(KNIGHTCORE_MUSIC_MIX_DEFAULTS)


def get_default_knightcore_seed_bank() -> List[Dict[str, Any]]:
    """Returns a deep copy of the 18 ultra-simple v5 `knightcore` starter seeds."""
    return copy.deepcopy(KNIGHTCORE_DEFAULT_SEED_BANK)


def _normalize_pinned_assets(raw_pinned: Any) -> List[str]:
    if not isinstance(raw_pinned, (list, tuple)):
        return []
    out: List[str] = []
    for x in raw_pinned:
        val = str(x or "").strip()
        if val and val not in out:
            out.append(val)
    return out


def normalize_seed_bank(
    raw_seeds: Any,
    *,
    allow_empty: bool = True,
) -> List[Dict[str, Any]]:
    """
    Validates and normalizes a list of freeform seeds (`{id, title, tag, text, enabled, pinned_assets}`).
    Preserves plain freeform `text` strings (never splitting into rigid setup/escalation/payoff acts).
    """
    if not isinstance(raw_seeds, (list, tuple)):
        raise FilmsValidationError(
            "INVALID_SEED",
            "seed_bank must be a list of seed objects.",
            status_code=400,
        )
    out: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(raw_seeds):
        if not isinstance(item, Mapping):
            raise FilmsValidationError(
                "INVALID_SEED",
                f"Seed entry #{idx + 1} must be a JSON object.",
                status_code=400,
            )
        text = str(item.get("text") or "").strip()
        if not text:
            raise FilmsValidationError(
                "INVALID_SEED",
                f"Seed entry #{idx + 1} requires non-empty freeform `text`.",
                status_code=400,
            )
        raw_id = str(item.get("id") or "").strip()
        sid = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_id).strip("-") if raw_id else ""
        if not sid or sid in seen_ids:
            sid = f"seed_{secrets.token_hex(4)}"
            while sid in seen_ids:
                sid = f"seed_{secrets.token_hex(4)}"
        seen_ids.add(sid)

        title = str(item.get("title") or "").strip()
        if not title:
            title = text[:48].rstrip(" -.,;:") + ("..." if len(text) > 48 else "")
        tag = str(item.get("tag") or "custom").strip().lower() or "custom"
        enabled = bool(item.get("enabled", True))
        pinned_assets = _normalize_pinned_assets(item.get("pinned_assets"))
        out.append(
            {
                "id": sid,
                "title": title,
                "tag": tag,
                "text": text,
                "enabled": enabled,
                "pinned_assets": pinned_assets,
            }
        )

    if not allow_empty and len(out) == 0:
        raise FilmsValidationError(
            "EMPTY_SEED_BANK",
            "Seed Bank cannot be empty.",
            status_code=400,
        )
    return out


def _has_legacy_seed_marker(text: str) -> bool:
    low = str(text or "").strip().lower()
    if not low:
        return True
    return any(marker in low for marker in _LEGACY_SEED_TEXT_MARKERS)


def upgrade_legacy_seed_bank(
    raw_seeds: Any,
    *,
    from_version: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], bool]:
    """
    Upgrades persisted v1/v2/v3/v4 `knightcore` Seed Banks cleanly to v5 (`5.0.0-aesthetic-profile`):
      - Preserves intentionally emptied `[]` verbatim (`([], False)`).
      - Detects legacy v2 default IDs (`_LEGACY_V2_ONLY_SEED_IDS`) and any legacy v2/v3/v4 default
        seed texts (including `"one knight"` / `"another knight"` in `kc-seed-13-parking-lot-cart-joust`
        and v4 camera-drop/debris-list phrasing) even when `from_version` is omitted.
      - Upgrades all legacy default seeds to the 18 ultra-simple v5 default entries while preserving:
        1. User-customized text/title on a default ID if it contains zero legacy v2/v3/v4 markers.
        2. Surviving `enabled` boolean flags and `pinned_assets` lists on matching default IDs.
        3. All user-authored custom seeds (`id` outside legacy/v5 default ID sets).
    """
    if raw_seeds is None or not isinstance(raw_seeds, (list, tuple)):
        return get_default_knightcore_seed_bank(), True
    if len(raw_seeds) == 0:
        return [], False
    try:
        normalized = normalize_seed_bank(raw_seeds, allow_empty=True)
    except FilmsValidationError:
        return get_default_knightcore_seed_bank(), True

    has_v2_only = any(s["id"] in _LEGACY_V2_ONLY_SEED_IDS for s in normalized)
    has_legacy_default_text = any(
        s["id"] in _V5_DEFAULT_SEED_IDS
        and s["text"] != _V5_DEFAULT_TEXT_BY_ID[s["id"]]
        and _has_legacy_seed_marker(s["text"])
        for s in normalized
    )
    has_any_default_id = any(
        s["id"] in _LEGACY_V2_DEFAULT_SEED_IDS or s["id"] in _V5_DEFAULT_SEED_IDS
        for s in normalized
    )

    if from_version == KNIGHTCORE_STYLE_BIBLE_VERSION:
        if not has_v2_only and not has_legacy_default_text:
            return normalized, False
    elif from_version is None:
        if not has_v2_only and not has_legacy_default_text:
            return normalized, False
    else:
        if not has_any_default_id:
            return normalized, False
        # Even if tagged with an older version, skip if all 18 defaults already match v5 exactly
        if not has_v2_only and not has_legacy_default_text:
            present_v5_ids = {s["id"] for s in normalized if s["id"] in _V5_DEFAULT_SEED_IDS}
            if present_v5_ids == _V5_DEFAULT_SEED_IDS:
                return normalized, False

    existing_by_id: Dict[str, Dict[str, Any]] = {s["id"]: s for s in normalized}
    custom_seeds: List[Dict[str, Any]] = [
        copy.deepcopy(s)
        for s in normalized
        if s["id"] not in _LEGACY_V2_DEFAULT_SEED_IDS and s["id"] not in _V5_DEFAULT_SEED_IDS
    ]
    v5_defaults = get_default_knightcore_seed_bank()
    for item in v5_defaults:
        prev = existing_by_id.get(item["id"])
        if prev is not None:
            item["enabled"] = bool(prev.get("enabled", True))
            item["pinned_assets"] = _normalize_pinned_assets(prev.get("pinned_assets"))
            prev_text = str(prev.get("text") or "").strip()
            if (
                prev_text
                and prev_text != item["text"]
                and not _has_legacy_seed_marker(prev_text)
                and len(prev_text) >= 25
            ):
                item["text"] = prev_text
                if str(prev.get("title") or "").strip():
                    item["title"] = str(prev["title"]).strip()
    result = [*v5_defaults, *custom_seeds]
    changed = result != normalized
    return result, changed


def apply_seed_bank_action(
    seed_bank: Sequence[Mapping[str, Any]],
    action: str,
    payload: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Pure local CRUD over the freeform Seed Bank (`< 1 ms`, 0 LLM/network calls).
    Actions: `add`, `update`, `toggle`, `delete`, `reset_defaults`, `replace`, `pin_asset`, `unpin_asset`.
    """
    act = str(action or "").strip().lower()
    data = payload if isinstance(payload, Mapping) else {}
    current = normalize_seed_bank(list(seed_bank or []), allow_empty=True)

    if act == "reset_defaults":
        return get_default_knightcore_seed_bank()

    if act == "replace":
        raw_list = data.get("seed_bank") if "seed_bank" in data else data.get("seeds")
        return normalize_seed_bank(raw_list, allow_empty=True)

    if act == "add":
        text = str(data.get("text") or "").strip()
        if not text:
            raise FilmsValidationError(
                "INVALID_SEED",
                "Adding a seed requires non-empty freeform `text`.",
                status_code=400,
            )
        existing_ids = {s["id"] for s in current}
        raw_id = str(data.get("id") or "").strip()
        sid = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_id).strip("-") if raw_id else ""
        if not sid or sid in existing_ids:
            sid = f"seed_{secrets.token_hex(4)}"
            while sid in existing_ids:
                sid = f"seed_{secrets.token_hex(4)}"
        title = str(data.get("title") or "").strip()
        if not title:
            title = text[:48].rstrip(" -.,;:") + ("..." if len(text) > 48 else "")
        tag = str(data.get("tag") or "custom").strip().lower() or "custom"
        enabled = bool(data.get("enabled", True))
        pinned_assets = _normalize_pinned_assets(data.get("pinned_assets"))
        new_entry = {
            "id": sid,
            "title": title,
            "tag": tag,
            "text": text,
            "enabled": enabled,
            "pinned_assets": pinned_assets,
        }
        return [new_entry, *current]

    if act in ("update", "toggle", "delete", "pin_asset", "unpin_asset"):
        target_id = str(data.get("id") or "").strip()
        if not target_id:
            raise FilmsValidationError(
                "INVALID_SEED",
                f"Seed action '{act}' requires a seed `id`.",
                status_code=400,
            )
        target_idx = next((i for i, s in enumerate(current) if s["id"] == target_id), None)
        if target_idx is None:
            raise FilmsValidationError(
                "SEED_NOT_FOUND",
                f"Seed '{target_id}' was not found in the Seed Bank.",
                status_code=404,
                details={"seed_id": target_id},
            )
        if act == "delete":
            return [s for i, s in enumerate(current) if i != target_idx]
        target = copy.deepcopy(current[target_idx])
        if act == "toggle":
            if "enabled" in data and data.get("enabled") is not None:
                target["enabled"] = bool(data["enabled"])
            else:
                target["enabled"] = not bool(target["enabled"])
        elif act == "pin_asset":
            asset_ref = str(data.get("asset_id") or data.get("asset_ref") or data.get("asset") or "").strip()
            if not asset_ref:
                raise FilmsValidationError(
                    "INVALID_SEED",
                    "Seed action 'pin_asset' requires `asset_id` or `asset_ref`.",
                    status_code=400,
                )
            pinned = _normalize_pinned_assets(target.get("pinned_assets"))
            if asset_ref not in pinned:
                pinned.append(asset_ref)
            target["pinned_assets"] = pinned
        elif act == "unpin_asset":
            asset_ref = str(data.get("asset_id") or data.get("asset_ref") or data.get("asset") or "").strip()
            pinned = _normalize_pinned_assets(target.get("pinned_assets"))
            if asset_ref:
                pinned = [p for p in pinned if p != asset_ref]
            else:
                pinned = []
            target["pinned_assets"] = pinned
        else:  # update
            if "text" in data:
                new_text = str(data.get("text") or "").strip()
                if not new_text:
                    raise FilmsValidationError(
                        "INVALID_SEED",
                        "Updated seed `text` cannot be empty.",
                        status_code=400,
                    )
                target["text"] = new_text
            if "title" in data and data.get("title") is not None:
                new_title = str(data.get("title") or "").strip()
                if new_title:
                    target["title"] = new_title
            if "tag" in data and data.get("tag") is not None:
                new_tag = str(data.get("tag") or "").strip().lower()
                if new_tag:
                    target["tag"] = new_tag
            if "enabled" in data and data.get("enabled") is not None:
                target["enabled"] = bool(data["enabled"])
            if "pinned_assets" in data and data.get("pinned_assets") is not None:
                target["pinned_assets"] = _normalize_pinned_assets(data.get("pinned_assets"))
        current[target_idx] = target
        return current

    raise FilmsValidationError(
        "INVALID_SEED",
        f"Unsupported seed bank action '{action}'. Use add, update, toggle, delete, reset_defaults, replace, pin_asset, or unpin_asset.",
        status_code=400,
    )


def draw_random_seed(
    seed_bank: Sequence[Mapping[str, Any]],
    *,
    last_seed_id: Optional[str] = None,
    rng: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Draws 1 enabled freeform seed locally in memory (`< 10 ms`, 0 LLM/MCP/network calls).
    Avoids immediate repeat of `last_seed_id` when >= 2 enabled seeds exist.
    Fails fast with `FilmsValidationError("EMPTY_SEED_BANK", status_code=400)` if 0 enabled.
    """
    enabled = [
        copy.deepcopy(dict(s))
        for s in (seed_bank or [])
        if isinstance(s, Mapping) and bool(s.get("enabled", True)) and str(s.get("text") or "").strip()
    ]
    if not enabled:
        raise FilmsValidationError(
            "EMPTY_SEED_BANK",
            "Seed Bank has 0 enabled seeds. Enable or add a freeform seed, or type a custom premise.",
            status_code=400,
            details={"enabled_count": 0},
        )
    last_id = str(last_seed_id or "").strip()
    if len(enabled) >= 2 and last_id:
        candidates = [s for s in enabled if str(s.get("id") or "") != last_id]
        if not candidates:
            candidates = enabled
    else:
        candidates = enabled

    chosen = rng.choice(candidates) if rng is not None else secrets.choice(candidates)
    return {
        "seed": copy.deepcopy(chosen),
        "enabled_count": len(enabled),
    }


def draw_distinct_seeds(
    seed_bank: Sequence[Mapping[str, Any]],
    count: int,
    *,
    avoid_seed_ids: Sequence[str] = (),
    rng: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    Draws `count` distinct enabled scenario seeds locally in memory (< 10 ms, 0 LLM tokens)
    so every clip in a rapid-fire montage showcases a DIFFERENT modern scenario/location.
    """
    enabled = [
        copy.deepcopy(dict(s))
        for s in (seed_bank or [])
        if isinstance(s, Mapping) and bool(s.get("enabled", True)) and str(s.get("text") or "").strip()
    ]
    if not enabled:
        raise FilmsValidationError(
            "EMPTY_SEED_BANK",
            "Seed Bank has 0 enabled seeds. Enable or add freeform seeds first.",
            status_code=400,
            details={"enabled_count": 0},
        )
    avoid_set = {str(x).strip() for x in (avoid_seed_ids or ()) if str(x).strip()}
    preferred = [s for s in enabled if str(s.get("id") or "") not in avoid_set]
    pool = list(preferred) if len(preferred) >= count else list(enabled)
    selected: List[Dict[str, Any]] = []
    while len(selected) < int(count):
        if not pool:
            pool = [copy.deepcopy(s) for s in enabled]
        candidates = pool
        if len(enabled) >= 2 and selected:
            last_id = selected[-1].get("id")
            non_adjacent = [s for s in pool if s.get("id") != last_id]
            if non_adjacent:
                candidates = non_adjacent
            else:
                pool = [copy.deepcopy(s) for s in enabled]
                non_adjacent = [s for s in pool if s.get("id") != last_id]
                if non_adjacent:
                    candidates = non_adjacent
        pick = rng.choice(candidates) if rng is not None else secrets.choice(candidates)
        selected.append(copy.deepcopy(pick))
        pool = [s for s in pool if s.get("id") != pick.get("id")]
    return selected


def get_default_knightcore_camera_styles() -> List[Dict[str, Any]]:
    """Returns a deep copy of the default `knightcore` camera style bank."""
    return copy.deepcopy(KNIGHTCORE_DEFAULT_CAMERA_STYLES)


def normalize_camera_styles(raw_styles: Any) -> List[Dict[str, Any]]:
    """Normalizes a channel's `camera_styles` bank into `{id, label, enabled, text}` records."""
    if not isinstance(raw_styles, (list, tuple)):
        return []
    out: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(raw_styles, start=1):
        if isinstance(item, str):
            text = item.strip()
            if not text:
                continue
            sid = f"cam-style-{idx:02d}"
            label = text[:48]
            enabled = True
        elif isinstance(item, Mapping):
            text = str(item.get("text") or item.get("prompt") or item.get("description") or "").strip()
            if not text:
                continue
            sid = str(item.get("id") or f"cam-style-{idx:02d}").strip() or f"cam-style-{idx:02d}"
            label = str(item.get("label") or item.get("title") or sid).strip()
            enabled = bool(item.get("enabled", True))
        else:
            continue
        if sid in seen_ids:
            sid = f"{sid}-{idx}"
        seen_ids.add(sid)
        out.append({"id": sid, "label": label, "enabled": enabled, "text": text})
    return out


def draw_distinct_camera_styles(
    camera_styles: Sequence[Mapping[str, Any]],
    count: int,
    *,
    avoid_style_ids: Sequence[str] = (),
    rng: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    Draws `count` distinct enabled camera styles locally in memory (< 1 ms, 0 LLM tokens)
    so every clip receives ONE clean, randomly chosen camera style without repeating adjacent clips.
    Returns `[]` cleanly when a channel defines no enabled camera styles.
    """
    enabled = [
        copy.deepcopy(dict(s))
        for s in normalize_camera_styles(camera_styles)
        if bool(s.get("enabled", True)) and str(s.get("text") or "").strip()
    ]
    if not enabled or int(count) <= 0:
        return []
    avoid_set = {str(x).strip() for x in (avoid_style_ids or ()) if str(x).strip()}
    preferred = [s for s in enabled if str(s.get("id") or "") not in avoid_set]
    pool = list(preferred) if len(preferred) >= int(count) else list(enabled)
    selected: List[Dict[str, Any]] = []
    while len(selected) < int(count):
        if not pool:
            pool = [copy.deepcopy(s) for s in enabled]
        candidates = pool
        if len(enabled) >= 2 and selected:
            last_id = selected[-1].get("id")
            non_adjacent = [s for s in pool if s.get("id") != last_id]
            if non_adjacent:
                candidates = non_adjacent
            else:
                pool = [copy.deepcopy(s) for s in enabled]
                non_adjacent = [s for s in pool if s.get("id") != last_id]
                if non_adjacent:
                    candidates = non_adjacent
        pick = rng.choice(candidates) if rng is not None else secrets.choice(candidates)
        selected.append(copy.deepcopy(pick))
        pool = [s for s in pool if s.get("id") != pick.get("id")]
    return selected


def randomize_pool_subset(
    items: Sequence[Mapping[str, Any]],
    *,
    excluded_ids: Sequence[str] = (),
    count: int = 1,
    kind: str = "knight",
    allow_empty: bool = False,
    rng: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    Samples a random unique subset from `items` strictly excluding `excluded_ids` (`< 10 ms`, 0 tokens).
    Fails fast with `EMPTY_KNIGHT_POOL` (`400`) when `kind == "knight"` and eligible pool is empty.
    """
    excl = {str(x).strip() for x in (excluded_ids or []) if str(x).strip()}
    eligible: List[Dict[str, Any]] = []
    for item in items or []:
        if not isinstance(item, Mapping):
            continue
        item_id = str(item.get("id") or item.get("drive_file_id") or "").strip()
        if item_id and item_id in excl:
            continue
        eligible.append(copy.deepcopy(dict(item)))

    norm_kind = str(kind or "knight").strip().lower()
    if not eligible:
        if allow_empty:
            return []
        if norm_kind == "knight":
            raise FilmsValidationError(
                "EMPTY_KNIGHT_POOL",
                "Zero eligible knights in people/ pool. Enable at least 1 knight or upload a knight ortho in people/.",
                status_code=400,
                details={"kind": norm_kind, "eligible_count": 0},
            )
        raise FilmsValidationError(
            "EMPTY_SET_POOL",
            "Zero eligible sets in knightcore/sets/ pool.",
            status_code=400,
            details={"kind": norm_kind, "eligible_count": 0},
        )

    try:
        req_count = int(count)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "INVALID_POOL_CONFIG",
            f"Randomization count must be an integer; got {count!r}.",
            status_code=400,
        ) from exc

    if req_count <= 0:
        if allow_empty:
            return []
        req_count = 1

    max_cap = MAX_TARGET_KNIGHT_COUNT if norm_kind == "knight" else len(eligible)
    k = max(1, min(req_count, len(eligible), max_cap))
    sampler = rng if rng is not None else secrets.SystemRandom()
    return list(sampler.sample(eligible, k))


# ---------------------------------------------------------------------------
# Canonical `<Picture N>` / `<Subject N>` Slot Normalization & 6-Section `Ref2VA`
# ---------------------------------------------------------------------------
_ANGLE_SUBJECT_RE = re.compile(r"<\s*Subject\s+(\d+)\s*>", flags=re.IGNORECASE)
_BARE_SUBJECT_RE = re.compile(r"(?<![A-Za-z0-9_<])Subject\s+(\d+)\b(?!\s*>)", flags=re.IGNORECASE)
_ANGLE_SET_RE = re.compile(r"<\s*set[_\s]*(\d+)\s*>", flags=re.IGNORECASE)
_BARE_SET_UNDERSCORE_RE = re.compile(r"(?<![A-Za-z0-9_./<-])set_(\d+)(?![A-Za-z0-9_./->])", flags=re.IGNORECASE)
_BARE_SET_LABEL_RE = re.compile(r"(?<![A-Za-z0-9_./<-])Set\s+(\d+)\b(?!\s*>)")
_ANGLE_ITEM_RE = re.compile(r"<\s*item[_\s]*(\d+)\s*>", flags=re.IGNORECASE)
_BARE_ITEM_UNDERSCORE_RE = re.compile(r"(?<![A-Za-z0-9_./<-])item_(\d+)(?![A-Za-z0-9_./->])", flags=re.IGNORECASE)
_PICTURE_TOKEN_RE = re.compile(r"<\s*Picture\s+(\d+)\s*>", flags=re.IGNORECASE)
_AUDIO_TOKEN_RE = re.compile(r"<\s*Audio\s+(\d+)\s*>", flags=re.IGNORECASE)
_SPEAKER_ID_RE = re.compile(r"\(\s*S[1-9]\d*(?:\s*,\s*S[1-9]\d*)*\s*\)", flags=re.IGNORECASE)
_DIALOGUE_TAG_RE = re.compile(r"<\s*/?\s*d(?:\s*>|\s+[^>]*>|(?=\s|\[|$))", flags=re.IGNORECASE)
_DIALOGUE_CANON_TAG_TOKEN_RE = re.compile(r"<\s*(/?)\s*d(?=\s|>)([^>]*)>", flags=re.IGNORECASE)
_DIALOGUE_DANGLING_TAG_RE = re.compile(
    r"<\s*/?\s*d(?:\[|(?=\s|$)(?![^<>]*>))",
    flags=re.IGNORECASE,
)
_DIALOGUE_BLOCK_RE = re.compile(r"<\s*d\s*>(.*?)<\s*/\s*d\s*>", flags=re.IGNORECASE | re.DOTALL)
_DIALOGUE_LANG_PREFIX_RE = re.compile(r"^\[\s*([^\[\]]+?)\s*\](.*)$", flags=re.DOTALL)
_VALID_LANG_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9\s\-/]{0,31}$")
_DIALOGUE_DECORATIVE_RE = re.compile(r"(?:~{2,}|[•▪◦])")
_SHOT_MARKER_RE = re.compile(r"\[Shot\s+(\d+)\]", flags=re.IGNORECASE)
_SUMMARY_TASK_PREFIX_RE = re.compile(
    r"^\s*\[(?:\s*(?:video\s+continuation|reference\s+generation|keyframe\s+completion|audio\s+reference)\s*"
    r"(?:\+\s*(?:video\s+continuation|reference\s+generation|keyframe\s+completion|audio\s+reference)\s*)*)\]\s*",
    flags=re.IGNORECASE,
)
_CANNED_SOUNDSCAPE_RE = re.compile(
    r"\s*" + re.escape(CANNED_SOUNDSCAPE_SPEECH_SUFFIX) + r"\s*",
    flags=re.IGNORECASE,
)
_NEGATIVE_SUBTITLE_PHRASE_RE = re.compile(
    r"\b(?:no|without|zero|avoid(?:ing)?|free\s+of)\s+"
    r"(?:any\s+)?"
    r"(?:(?:on[\-\s]?screen|burned[\-\s]?in|embedded|hard[\-\s]?coded)\s+)?"
    r"(?:subtitles?|captions?)\b",
    flags=re.IGNORECASE,
)
_DIALOGUE_EPISODE_AUDIO_PATH_RE = re.compile(
    r"^channels/([a-z0-9][a-z0-9_-]{1,39})/episodes/([^/]+)/dialogue/([^/]+)$"
)
_DIALOGUE_CANONICAL_CHANNEL_PREFIX_RE = re.compile(
    r"^channels/([a-z0-9][a-z0-9_-]{1,39})/"
)


def is_dialogue_track_locked(dialogue_track: Optional[Mapping[str, Any]]) -> bool:
    """Returns True iff `dialogue_track` is a mapping with `mode == 'voice_studio_locked'`."""
    return (
        isinstance(dialogue_track, Mapping)
        and str(dialogue_track.get("mode") or "").strip().lower() == "voice_studio_locked"
    )


def resolve_dialogue_timeline_spec(
    target_frame_count: int,
    *,
    chain_from_previous: bool = False,
) -> Dict[str, Any]:
    """
    Maps an exact standalone (`124`, `243`, `362`) or FS-042 chained (`102`, `153`, `204`, `255`, `306`)
    visible video frame count to MiniMax-H3's exact §4.1 audio-token grid (`40 Hz`, `800` samples/token
    at `32 kHz`, `1,200` samples/token at `48 kHz`) and `max_spoken_end_sec`.
    """
    if isinstance(target_frame_count, bool) or not isinstance(target_frame_count, int):
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TIMELINE_FRAME_COUNT",
            f"Dialogue timeline target_frame_count must be an integer; got {target_frame_count!r}.",
            status_code=400,
            details={
                "target_frame_count": repr(target_frame_count),
                "chain_from_previous": bool(chain_from_previous),
            },
        )
    is_chained = bool(chain_from_previous)
    table = CHAINED_AUDIO_TOKENS_BY_FRAMES if is_chained else STANDALONE_AUDIO_TOKENS_BY_FRAMES
    if target_frame_count not in table:
        mode_label = "chained (51m extension)" if is_chained else "standalone"
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TIMELINE_FRAME_COUNT",
            (
                f"Unsupported {mode_label} frame count {target_frame_count} for voice_studio_locked dialogue timeline. "
                f"Supported {mode_label} frame counts: {list(table.keys())}."
            ),
            status_code=400,
            details={
                "target_frame_count": target_frame_count,
                "chain_from_previous": is_chained,
                "valid_frame_counts": list(table.keys()),
            },
        )
    t_aud = int(table[target_frame_count])
    video_dur_exact = float(target_frame_count) / float(CLIP_FPS)
    audio_dur_exact = float(t_aud) / float(AUDIO_LATENT_HZ)
    max_spoken_end_sec = round(min(video_dur_exact, audio_dur_exact) - DIALOGUE_TAIL_SAFETY_MARGIN_SEC, 4)
    return {
        "target_frame_count": int(target_frame_count),
        "chain_from_previous": is_chained,
        "target_audio_tokens": t_aud,
        "video_duration_sec": round(video_dur_exact, 4),
        "clip_duration_sec": round(audio_dur_exact, 4),
        "guide_sample_rate": DIALOGUE_GUIDE_SAMPLE_RATE,
        "master_sample_rate": DIALOGUE_MASTER_SAMPLE_RATE,
        "guide_sample_count": int(t_aud * DIALOGUE_GUIDE_SAMPLES_PER_TOKEN),
        "master_sample_count": int(t_aud * DIALOGUE_MASTER_SAMPLES_PER_TOKEN),
        "max_spoken_end_sec": max_spoken_end_sec,
        "tail_safety_margin_sec": DIALOGUE_TAIL_SAFETY_MARGIN_SEC,
        "guide_frame_idx": CONTINUATION_OVERLAP_FRAMES if is_chained else 0,
        "window_frames": (CONTINUATION_OVERLAP_FRAMES + target_frame_count) if is_chained else int(target_frame_count),
        "chain_multiplier": (target_frame_count // CONTINUATION_EXTENSION_STRIDE_FRAMES) if is_chained else None,
    }


def recommend_fitting_frame_tier(
    required_end_sec: float,
    *,
    chain_from_previous: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Finds the smallest valid standalone (`124 -> 243 -> 362`) or FS-042 `51m` chained
    (`102 -> 153 -> 204 -> 255 -> 306`) timeline tier satisfying `max_spoken_end_sec + 1e-6 >= required_end_sec`.
    Returns `None` if `required_end_sec` exceeds the maximum tier.
    """
    if isinstance(required_end_sec, bool):
        return None
    try:
        req_val = float(required_end_sec)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(req_val) or req_val < 0.0:
        return None
    is_chained = bool(chain_from_previous)
    table = CHAINED_AUDIO_TOKENS_BY_FRAMES if is_chained else STANDALONE_AUDIO_TOKENS_BY_FRAMES
    standalone_labels = {124: "5s (124f)", 243: "10s (243f)", 362: "15s (362f)"}
    for frame_count in sorted(table.keys()):
        spec = resolve_dialogue_timeline_spec(frame_count, chain_from_previous=is_chained)
        if spec["max_spoken_end_sec"] + 1e-6 >= req_val:
            if is_chained:
                label = f"Chained m={spec['chain_multiplier']} (+{frame_count}f, window {spec['window_frames']}f)"
            else:
                label = standalone_labels.get(frame_count, f"{frame_count}f")
            return {
                **spec,
                "preset_label": label,
                "recommended_frame_count": frame_count,
            }
    return None


def canonicalize_dialogue_spoken_text(text: str) -> str:
    """
    Applies the exact deterministic normalization performed by `format_ref2va_prompt`'s
    `_normalize_valid_dialogue_block`: strip decorative marks, collapse whitespace, and
    append `.` when missing terminal `.!?…。？！` (before optional closing quotes).
    """
    body = str(text or "").strip()
    if not body:
        return ""
    body = _DIALOGUE_DECORATIVE_RE.sub("", body)
    body = re.sub(r"\s+", " ", body).strip()
    if not body:
        return ""
    if not re.search(r'[.!?…\u3002\uff1f\uff01]["\'\u201d\u2019]*$', body):
        body = (
            re.sub(r'(["\'\u201d\u2019]+)$', r'.\1', body)
            if re.search(r'["\'\u201d\u2019]+$', body)
            else (body + ".")
        )
    return body


def compute_dialogue_track_hash(
    *,
    target_frame_count: int,
    target_audio_tokens: int,
    audio_policy: str,
    lines: Sequence[Mapping[str, Any]],
) -> str:
    """
    Computes the deterministic 64-char lowercase SHA-256 hex digest over FS-043 §4.2's
    exact canonical tuple:
      `[target_frame_count, target_audio_tokens, audio_policy, [[line_id, speaker_type,
        character_ref, audio_gcs_path, audio_generation, spoken_text, language,
        round(start_offset_sec, 6), round(gain_db, 4)], ...]]`
    """
    canonical_lines: List[List[Any]] = []
    for ln in (lines or ()):
        if not isinstance(ln, Mapping):
            continue
        raw_char = ln.get("character_ref")
        char_val = str(raw_char).strip() if (raw_char is not None and str(raw_char).strip()) else None
        raw_gen = ln.get("audio_generation")
        gen_val = str(raw_gen).strip() if (raw_gen is not None and str(raw_gen).strip()) else None
        start_val = ln.get("start_offset_sec")
        start_num = round(float(start_val), 6) if start_val is not None else 0.0
        gain_val = ln.get("gain_db")
        gain_num = round(float(gain_val), 4) if gain_val is not None else 0.0
        canonical_lines.append(
            [
                str(ln.get("line_id") or ""),
                str(ln.get("speaker_type") or ""),
                char_val,
                str(ln.get("audio_gcs_path") or ""),
                gen_val,
                str(ln.get("spoken_text") or ""),
                str(ln.get("language") or ""),
                start_num,
                gain_num,
            ]
        )
    payload = [
        int(target_frame_count),
        int(target_audio_tokens),
        str(audio_policy),
        canonical_lines,
    ]
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _normalize_canonical_character_ref_str(raw_ref: Any) -> str:
    s = str(raw_ref or "").strip()
    if s.startswith("gs://"):
        rest = s[5:]
        if "/" in rest:
            s = rest.split("/", 1)[1].strip()
    s = s.lstrip("/")
    if not s or "\x00" in s or "\\" in s or ".." in s.split("/"):
        return ""
    return s


def resolve_dialogue_track_speakers(
    lines: Sequence[Mapping[str, Any]],
    visual_references: Sequence[Mapping[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Resolves every `"character"` line's `character_ref` against normal (`frame_role == 'reference'`,
    `subject_slot is not None`, `kind == 'person'`) visual references, sorts lines stably in
    chronological order `(round(start_offset_sec, 6), orig_idx)`, assigns deterministic global
    speaker tags (`S1`, `S2`, ...) by chronological first vocal appearance, and computes
    simultaneous overlap metadata (`overlapping_line_indices`, `line_overlaps`, `overlap_groups`).
    """
    layout = compute_visual_slot_layout(visual_references or ())
    eligible_by_path: Dict[str, Tuple[str, int]] = {}
    available_character_refs: List[str] = []
    for entry in layout["entries"]:
        if entry["frame_role"] != "reference" or entry["subject_slot"] is None or entry["kind"] != "person":
            continue
        coords = _extract_canonical_ref_coords(
            entry["ref"],
            default_gcs_prefix="refs/people",
            default_drive_rel_prefix="PLATODOOM_FILMS_REFS/people",
        )
        canon_path = _normalize_canonical_character_ref_str(coords.get("object_path") or coords.get("id") or "")
        if canon_path:
            if canon_path not in eligible_by_path:
                eligible_by_path[canon_path] = (canon_path, int(entry["subject_slot"]))
                available_character_refs.append(canon_path)

    indexed: List[Tuple[Tuple[float, int], Dict[str, Any]]] = []
    for orig_idx, raw_ln in enumerate(lines or ()):
        if not isinstance(raw_ln, Mapping):
            continue
        ln = dict(raw_ln)
        line_id = str(ln.get("line_id") or f"line_{orig_idx + 1:02d}")
        speaker_type = str(ln.get("speaker_type") or "").strip().lower()
        if speaker_type == "character":
            raw_char_ref = ln.get("character_ref")
            norm_char_ref = _normalize_canonical_character_ref_str(raw_char_ref)
            matched = eligible_by_path.get(norm_char_ref) if norm_char_ref else None
            if matched is None:
                raise FilmsValidationError(
                    "DIALOGUE_SPEAKER_NOT_IN_CLIP",
                    (
                        f"Dialogue line '{line_id}' references character '{raw_char_ref}', which is not an active "
                        f"on-screen person reference in this clip (pinned keyframes and non-person refs cannot speak). "
                        f"Available character refs: {available_character_refs}."
                    ),
                    status_code=400,
                    details={
                        "line_id": line_id,
                        "character_ref": raw_char_ref,
                        "available_character_refs": list(available_character_refs),
                    },
                )
            ln["character_ref"] = matched[0]
            ln["subject_slot"] = int(matched[1])
        else:
            ln["character_ref"] = None
            ln["subject_slot"] = None

        raw_start = ln.get("start_offset_sec")
        sort_start = round(float(raw_start), 6) if raw_start is not None else float("inf")
        indexed.append(((sort_start, orig_idx), ln))

    indexed.sort(key=lambda item: item[0])
    ordered_lines: List[Dict[str, Any]] = [item[1] for item in indexed]

    speaker_key_to_tag: Dict[Tuple[str, str], str] = {}
    speaker_registry: Dict[str, Dict[str, Any]] = {}
    next_speaker_num = 1
    for ln in ordered_lines:
        stype = str(ln.get("speaker_type") or "")
        if stype == "character":
            skey = ("character", str(ln.get("character_ref") or ""))
        else:
            skey = ("off_screen_narrator", str(ln.get("voice_id") or "").strip().lower())
        tag = speaker_key_to_tag.get(skey)
        if tag is None:
            tag = f"S{next_speaker_num}"
            next_speaker_num += 1
            speaker_key_to_tag[skey] = tag
            speaker_registry[tag] = {
                "speaker_tag": tag,
                "speaker_type": stype,
                "character_ref": ln.get("character_ref"),
                "subject_slot": ln.get("subject_slot"),
                "voice_id": ln.get("voice_id"),
            }
        ln["speaker_tag"] = tag

    # Compute pairwise and connected simultaneous overlap intervals (`max(s_i, s_j) < min(e_i, e_j) - 1e-4`)
    def _tag_sort_key(tag_str: str) -> Tuple[int, str]:
        m = re.match(r"^S(\d+)$", tag_str)
        return (int(m.group(1)), tag_str) if m else (10**9, tag_str)

    n_lines = len(ordered_lines)
    adj: Dict[int, List[int]] = {i: [] for i in range(n_lines)}
    for i in range(n_lines):
        si = ordered_lines[i].get("start_offset_sec")
        ei = ordered_lines[i].get("end_offset_sec")
        if si is None or ei is None:
            continue
        si_f = float(si)
        ei_f = float(ei)
        for j in range(i + 1, n_lines):
            sj = ordered_lines[j].get("start_offset_sec")
            ej = ordered_lines[j].get("end_offset_sec")
            if sj is None or ej is None:
                continue
            sj_f = float(sj)
            ej_f = float(ej)
            if max(si_f, sj_f) < min(ei_f, ej_f) - 1e-4:
                adj[i].append(j)
                adj[j].append(i)

    overlapping_line_indices = sorted(i for i, nbrs in adj.items() if nbrs)
    line_overlaps: Dict[int, Dict[str, Any]] = {}
    for i in overlapping_line_indices:
        involved = sorted({i, *adj[i]})
        tags = sorted({str(ordered_lines[k]["speaker_tag"]) for k in involved}, key=_tag_sort_key)
        compound = "(" + ",".join(tags) + ")"
        line_overlaps[i] = {
            "overlapping_indices": [k for k in involved if k != i],
            "speaker_tags": tags,
            "compound_speaker_tag": compound,
        }

    # Connected overlap groups
    visited: set[int] = set()
    overlap_groups: List[Dict[str, Any]] = []
    for i in overlapping_line_indices:
        if i in visited:
            continue
        stack = [i]
        comp: List[int] = []
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            comp.append(cur)
            for nb in adj[cur]:
                if nb not in visited:
                    stack.append(nb)
        comp.sort()
        tags = sorted({str(ordered_lines[k]["speaker_tag"]) for k in comp}, key=_tag_sort_key)
        overlap_groups.append(
            {
                "line_indices": comp,
                "line_ids": [str(ordered_lines[k].get("line_id") or "") for k in comp],
                "speaker_tags": tags,
                "compound_speaker_tag": "(" + ",".join(tags) + ")",
                "start_sec": round(min(float(ordered_lines[k]["start_offset_sec"]) for k in comp), 6),
                "end_sec": round(max(float(ordered_lines[k]["end_offset_sec"]) for k in comp), 6),
            }
        )

    overlap_metadata: Dict[str, Any] = {
        "has_overlaps": bool(overlapping_line_indices),
        "overlapping_line_indices": overlapping_line_indices,
        "line_overlaps": line_overlaps,
        "overlap_groups": overlap_groups,
        "speakers": speaker_registry,
    }
    return ordered_lines, overlap_metadata


def _validate_dialogue_audio_gcs_path(
    raw_path: Any,
    *,
    line_id: str,
    channel_id: Optional[str] = None,
    episode_id: Optional[str] = None,
    gcs_output_prefix: Optional[str] = None,
    clip_prefix: str = "",
) -> str:
    if isinstance(raw_path, bool) or not isinstance(raw_path, str):
        raise FilmsValidationError(
            "INVALID_DIALOGUE_LINE",
            f"{clip_prefix}Dialogue line '{line_id}' audio_gcs_path must be a canonical GCS path string.",
            status_code=400,
            details={"line_id": line_id, "audio_gcs_path": repr(raw_path)},
        )
    p = raw_path.strip()
    if (
        not p
        or p.startswith("/")
        or p.endswith("/")
        or p.startswith("gs://")
        or "\x00" in p
        or "\\" in p
        or ".." in p.split("/")
    ):
        raise FilmsValidationError(
            "INVALID_DIALOGUE_LINE",
            f"{clip_prefix}Dialogue line '{line_id}' has invalid audio_gcs_path '{raw_path}'.",
            status_code=400,
            details={"line_id": line_id, "audio_gcs_path": raw_path},
        )

    if p.startswith("voice_studio/jobs/"):
        tail = p[len("voice_studio/jobs/") :]
        if not tail or "/" not in tail:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line '{line_id}' Voice Studio audio_gcs_path '{p}' must point to a job output object.",
                status_code=400,
                details={"line_id": line_id, "audio_gcs_path": p},
            )
        return p

    clean_out_prefix = str(gcs_output_prefix or "").strip().strip("/")
    if clean_out_prefix and p.startswith(f"{clean_out_prefix}/dialogue/"):
        tail = p[len(f"{clean_out_prefix}/dialogue/") :]
        if tail and "/" not in tail:
            return p

    m_ep = _DIALOGUE_EPISODE_AUDIO_PATH_RE.fullmatch(p)
    if m_ep is not None:
        path_cid = m_ep.group(1)
        path_ep = m_ep.group(2)
        if channel_id and path_cid != channel_id:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line '{line_id}' audio_gcs_path '{p}' belongs to channel '{path_cid}', expected '{channel_id}'.",
                status_code=400,
                details={"line_id": line_id, "audio_gcs_path": p, "channel_id": channel_id},
            )
        if episode_id and path_ep != episode_id:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line '{line_id}' audio_gcs_path '{p}' belongs to episode '{path_ep}', expected '{episode_id}'.",
                status_code=400,
                details={"line_id": line_id, "audio_gcs_path": p, "episode_id": episode_id},
            )
        return p

    raise FilmsValidationError(
        "INVALID_DIALOGUE_LINE",
        (
            f"{clip_prefix}Dialogue line '{line_id}' audio_gcs_path '{p}' must reside under "
            "'voice_studio/jobs/...' or 'channels/<channel_id>/episodes/<episode_id>/dialogue/...'."
        ),
        status_code=400,
        details={"line_id": line_id, "audio_gcs_path": p},
    )


def _validate_optional_assembled_wav_path(raw_path: Any, *, field_name: str, clip_prefix: str = "") -> Optional[str]:
    if raw_path is None:
        return None
    if isinstance(raw_path, bool) or not isinstance(raw_path, str):
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TRACK",
            f"{clip_prefix}{field_name} must be a canonical GCS path string or null.",
            status_code=400,
            details={"field": field_name, "value": repr(raw_path)},
        )
    p = raw_path.strip()
    if not p:
        return None
    if p.startswith("/") or p.endswith("/") or p.startswith("gs://") or "\x00" in p or "\\" in p or ".." in p.split("/"):
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TRACK",
            f"{clip_prefix}{field_name} has invalid GCS path '{raw_path}'.",
            status_code=400,
            details={"field": field_name, "value": raw_path},
        )
    if not _DIALOGUE_CANONICAL_CHANNEL_PREFIX_RE.match(p):
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TRACK",
            f"{clip_prefix}{field_name} '{p}' must reside under 'channels/<channel_id>/...'.",
            status_code=400,
            details={"field": field_name, "value": p},
        )
    return p


def compute_dialogue_speech_spans(
    lines: Sequence[Mapping[str, Any]],
    *,
    target_audio_tokens: int,
    clip_duration_sec: float,
) -> Dict[str, Any]:
    """
    Computes exact Precision-Override active speech spans (`speech_spans`), merged 40 Hz
    audio-latent token intervals (`speech_token_spans`), and complementary silent intervals
    (`silent_spans`) for hard audio-latent locking (`audio_denoise_mask = 0`, FS-046 §4, EC-09).
    """
    t_aud = max(0, int(target_audio_tokens))
    clip_dur = max(0.0, float(clip_duration_sec))
    speech_spans: List[Dict[str, Any]] = []

    for ln in lines or ():
        if not isinstance(ln, Mapping):
            continue
        raw_s = ln.get("start_offset_sec")
        raw_e = ln.get("end_offset_sec")
        if raw_s is None or raw_e is None:
            continue
        s_sec = max(0.0, min(clip_dur, float(raw_s)))
        e_sec = max(s_sec, min(clip_dur, float(raw_e)))
        s_tok = max(0, min(t_aud, int(math.floor(s_sec * AUDIO_LATENT_HZ + 1e-9))))
        e_tok = max(s_tok, min(t_aud, int(math.ceil(e_sec * AUDIO_LATENT_HZ - 1e-9))))
        speech_spans.append(
            {
                "line_id": str(ln.get("line_id") or ""),
                "start_sec": round(s_sec, 6),
                "end_sec": round(e_sec, 6),
                "speaker_id": str(ln.get("speaker_tag") or "S1"),
                "voice_id": ln.get("voice_id"),
                "character_ref": ln.get("character_ref"),
                "subject_slot": ln.get("subject_slot"),
                "start_token": s_tok,
                "end_token": e_tok,
            }
        )

    speech_spans.sort(key=lambda sp: (sp["start_sec"], sp["end_sec"], sp["line_id"]))

    speech_token_spans: List[List[int]] = []
    for sp in speech_spans:
        s_t = int(sp["start_token"])
        e_t = int(sp["end_token"])
        if e_t <= s_t:
            continue
        if speech_token_spans and s_t <= speech_token_spans[-1][1]:
            speech_token_spans[-1][1] = max(speech_token_spans[-1][1], e_t)
        else:
            speech_token_spans.append([s_t, e_t])

    merged_time: List[Tuple[float, float, int, int]] = []
    for sp in speech_spans:
        ms = float(sp["start_sec"])
        me = float(sp["end_sec"])
        mt_s = int(sp["start_token"])
        mt_e = int(sp["end_token"])
        if merged_time and ms <= merged_time[-1][1] + 1e-6:
            p_s, p_e, p_ts, p_te = merged_time[-1]
            merged_time[-1] = (p_s, max(p_e, me), min(p_ts, mt_s), max(p_te, mt_e))
        else:
            merged_time.append((ms, me, mt_s, mt_e))

    silent_spans: List[Dict[str, Any]] = []
    cursor_sec = 0.0
    cursor_tok = 0
    for ms, me, mt_s, mt_e in merged_time:
        if ms > cursor_sec + 1e-6 or mt_s > cursor_tok:
            silent_spans.append(
                {
                    "start_sec": round(cursor_sec, 6),
                    "end_sec": round(ms, 6),
                    "start_token": cursor_tok,
                    "end_token": mt_s,
                }
            )
        cursor_sec = max(cursor_sec, me)
        cursor_tok = max(cursor_tok, mt_e)
    if clip_dur > cursor_sec + 1e-6 or t_aud > cursor_tok:
        silent_spans.append(
            {
                "start_sec": round(cursor_sec, 6),
                "end_sec": round(clip_dur, 6),
                "start_token": cursor_tok,
                "end_token": t_aud,
            }
        )

    return {
        "speech_spans": speech_spans,
        "speech_token_spans": speech_token_spans,
        "silent_spans": silent_spans,
    }


def validate_room_acoustics_preset(
    raw: Any,
    *,
    default: str = "auto",
) -> str:
    """Validates per-clip `room_acoustics_preset` against `VALID_ROOM_ACOUSTICS_PRESETS` (FS-046)."""
    if raw is None:
        return default
    if isinstance(raw, bool) or not isinstance(raw, str):
        raise FilmsValidationError(
            "INVALID_ROOM_ACOUSTICS_PRESET",
            f"room_acoustics_preset must be one of {VALID_ROOM_ACOUSTICS_PRESETS} (got {type(raw).__name__}).",
            status_code=400,
            details={"value": repr(raw), "valid": list(VALID_ROOM_ACOUSTICS_PRESETS)},
        )
    norm = raw.strip().lower()
    if norm not in VALID_ROOM_ACOUSTICS_PRESETS:
        raise FilmsValidationError(
            "INVALID_ROOM_ACOUSTICS_PRESET",
            f"Unsupported room_acoustics_preset {raw!r}. Valid values: {', '.join(VALID_ROOM_ACOUSTICS_PRESETS)}.",
            status_code=400,
            details={"value": raw, "valid": list(VALID_ROOM_ACOUSTICS_PRESETS)},
        )
    return norm


def resolve_room_acoustics_preset(
    raw: Any,
    *,
    scene_text: str = "",
) -> Dict[str, Any]:
    """Resolves `room_acoustics_preset` (`auto` -> `hallway` / `outdoor` / `subtle_room`) into DSP metadata."""
    req = validate_room_acoustics_preset(raw, default="auto")
    if req == "auto":
        text = str(scene_text or "")
        if _HALLWAY_SCENE_ACOUSTICS_RE.search(text):
            resolved_key = "hallway"
        elif _OUTDOOR_SCENE_ACOUSTICS_RE.search(text):
            resolved_key = "outdoor"
        else:
            resolved_key = "subtle_room"
    else:
        resolved_key = req
    spec = copy.deepcopy(ROOM_ACOUSTICS_PRESET_SPECS[resolved_key])
    return {
        "requested_preset": req,
        **spec,
    }


def validate_clip_voice_mode(
    raw: Any,
    *,
    allow_none: bool = False,
    default: str = "native",
) -> Optional[str]:
    """Strictly validates per-clip `voice_mode` against `VALID_CLIP_VOICE_MODES` (FS-046 §3.1)."""
    if raw is None:
        return None if allow_none else default
    if isinstance(raw, bool) or not isinstance(raw, str):
        raise FilmsValidationError(
            "INVALID_VOICE_MODE",
            f"voice_mode must be one of {VALID_CLIP_VOICE_MODES} (got {type(raw).__name__}).",
            status_code=400,
            details={"value": repr(raw), "valid": list(VALID_CLIP_VOICE_MODES)},
        )
    norm = raw.strip().lower()
    if norm not in VALID_CLIP_VOICE_MODES:
        raise FilmsValidationError(
            "INVALID_VOICE_MODE",
            f"Unsupported voice_mode {raw!r}. Valid values: {', '.join(VALID_CLIP_VOICE_MODES)}.",
            status_code=400,
            details={"value": raw, "valid": list(VALID_CLIP_VOICE_MODES)},
        )
    return norm


def resolve_clip_voice_mode(
    clip_or_mode: Any = None,
    *,
    visual_references: Sequence[Mapping[str, Any]] = (),
    voice_references: Sequence[Mapping[str, Any]] = (),
    dialogue_track: Optional[Mapping[str, Any]] = None,
    voice_swap: Optional[Mapping[str, Any]] = None,
) -> str:
    """
    Deterministic per-clip `voice_mode` resolver (FS-046 §3.1, EC-03):
      - Honors explicit `voice_mode` when provided.
      - Otherwise infers: `precision_override` (locked `dialogue_track`) -> `voice_swap`
        (active `voice_swap` or speaking character ref with `voice_id`) -> `legacy_timbre`
        (legacy `voice_references`) -> `native` (silent or unswapped native dialogue).
    """
    if isinstance(clip_or_mode, Mapping):
        explicit_mode = clip_or_mode.get("voice_mode")
        vis_refs = visual_references if visual_references else (clip_or_mode.get("references") or ())
        v_refs = voice_references if voice_references else (clip_or_mode.get("voice_references") or ())
        dt = dialogue_track if dialogue_track is not None else clip_or_mode.get("dialogue_track")
        vs = voice_swap if voice_swap is not None else clip_or_mode.get("voice_swap")
    else:
        explicit_mode = clip_or_mode
        vis_refs = visual_references
        v_refs = voice_references
        dt = dialogue_track
        vs = voice_swap

    if explicit_mode is not None:
        return validate_clip_voice_mode(explicit_mode, allow_none=False) or "native"

    if is_dialogue_track_locked(dt):
        return "precision_override"

    if isinstance(vs, Mapping) and (
        str(vs.get("voice_id") or "").strip()
        or str(vs.get("master_ref_gcs_path") or "").strip()
        or bool(vs.get("speakers"))
        or bool(vs.get("voice_ids"))
    ):
        return "voice_swap"

    for r in vis_refs or ():
        if not isinstance(r, Mapping):
            continue
        if _norm_ref_kind(r) == "person" and str(r.get("voice_id") or "").strip() and r.get("speaking", True) is not False:
            return "voice_swap"

    if isinstance(v_refs, (list, tuple)) and len(v_refs) > 0:
        return "legacy_timbre"

    return "native"


def validate_clip_voice_swap(
    raw_voice_swap: Optional[Mapping[str, Any]],
    *,
    visual_references: Sequence[Mapping[str, Any]],
    voice_mode: str,
    clip_index: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """
    Validates single-speaker Voice-Swap binding & enforces FS-046 EC-05 fail-fast
    `MULTI_SPEAKER_VOICE_SWAP_CONFLICT` whenever 2+ distinct speaking swapped voices
    are assigned in the same clip.
    """
    clip_prefix = f"Clip {clip_index}: " if clip_index is not None else ""
    eff_mode = validate_clip_voice_mode(voice_mode, default="native") or "native"

    if eff_mode != "voice_swap":
        if raw_voice_swap is not None:
            raise FilmsValidationError(
                "INVALID_VOICE_MODE",
                f"{clip_prefix}voice_swap payload cannot be provided when voice_mode='{eff_mode}'.",
                status_code=400,
                details={"clip_index": clip_index, "voice_mode": eff_mode},
            )
        return None

    if raw_voice_swap is not None and not isinstance(raw_voice_swap, Mapping):
        raise FilmsValidationError(
            "INVALID_VOICE_MODE",
            f"{clip_prefix}voice_swap must be a JSON object or null.",
            status_code=400,
            details={"clip_index": clip_index},
        )

    from platodoom.voice_studio import (
        MAX_VOICE_PITCH_SHIFT_SEMITONES,
        MIN_VOICE_PITCH_SHIFT_SEMITONES,
        VALID_RVC_MODEL_EXTENSIONS,
        VOICE_LIBRARY_PREFIX,
        build_structured_voice_paths,
        evaluate_voice_reference_hygiene,
        resolve_voice_master_ref_gcs_path,
        validate_voice_media_proxy_path,
    )

    refs_list = [dict(r) for r in (visual_references or ()) if isinstance(r, Mapping)]
    layout = compute_visual_slot_layout(refs_list) if refs_list else {"entries": []}

    # Collect every active speaking swapped voice binding from both `raw_voice_swap` and `visual_references`
    candidates: List[Dict[str, Any]] = []
    if isinstance(raw_voice_swap, Mapping):
        raw_vids = raw_voice_swap.get("voice_ids")
        if isinstance(raw_vids, (list, tuple)):
            for item in raw_vids:
                s = str(item or "").strip()
                if s:
                    candidates.append({"raw_ref": s, "source": "voice_swap.voice_ids"})
        raw_spks = raw_voice_swap.get("speakers")
        if isinstance(raw_spks, (list, tuple)):
            for sp in raw_spks:
                if not isinstance(sp, Mapping):
                    continue
                if sp.get("speaking", True) is False:
                    continue
                s = str(sp.get("voice_id") or sp.get("master_ref_gcs_path") or "").strip()
                if s:
                    candidates.append(
                        {
                            "raw_ref": s,
                            "character_ref": str(sp.get("character_ref") or "").strip() or None,
                            "subject_slot": sp.get("subject_slot"),
                            "source": "voice_swap.speakers",
                        }
                    )
        direct_ref = str(raw_voice_swap.get("voice_id") or raw_voice_swap.get("master_ref_gcs_path") or "").strip()
        if direct_ref:
            candidates.append(
                {
                    "raw_ref": direct_ref,
                    "character_ref": str(raw_voice_swap.get("character_ref") or "").strip() or None,
                    "subject_slot": raw_voice_swap.get("subject_slot"),
                    "source": "voice_swap",
                }
            )

    for entry in layout.get("entries") or ():
        ref = entry["ref"]
        if entry["kind"] != "person":
            continue
        chip_vid = str(ref.get("voice_id") or "").strip()
        if chip_vid and ref.get("speaking", True) is not False:
            candidates.append(
                {
                    "raw_ref": chip_vid,
                    "character_ref": str(ref.get("object_path") or ref.get("name") or "").strip() or None,
                    "subject_slot": entry.get("subject_slot"),
                    "source": "visual_reference",
                }
            )

    if not candidates:
        raise FilmsValidationError(
            "MISSING_VOICE_STUDIO_REFERENCE",
            f"{clip_prefix}voice_mode='voice_swap' requires a linked Voice Studio voice_id or master_ref_gcs_path.",
            status_code=400,
            details={"clip_index": clip_index, "voice_id": None},
        )

    # Deduplicate distinct canonical voices (EC-05 single-speaker guard runs before deeper normalization)
    resolved_by_key: Dict[str, Dict[str, Any]] = {}
    distinct_labels: List[str] = []
    first_meta: Optional[Dict[str, Any]] = None
    for cand in candidates:
        res_path = resolve_voice_master_ref_gcs_path(cand["raw_ref"])
        canon_key = str(res_path["master_ref_gcs_path"])
        label = str(res_path["voice_id"] or canon_key)
        if canon_key not in resolved_by_key:
            resolved_by_key[canon_key] = res_path
            distinct_labels.append(label)
        if first_meta is None:
            first_meta = {"resolved": res_path, **cand}
        elif first_meta.get("subject_slot") is None and cand.get("subject_slot") is not None:
            first_meta["subject_slot"] = cand["subject_slot"]
            if not first_meta.get("character_ref") and cand.get("character_ref"):
                first_meta["character_ref"] = cand["character_ref"]

    if len(resolved_by_key) >= 2:
        raise FilmsValidationError(
            "MULTI_SPEAKER_VOICE_SWAP_CONFLICT",
            (
                f"{clip_prefix}Voice-Swap mode supports strictly 1 speaking swapped voice per clip "
                f"(found {len(resolved_by_key)}: {', '.join(distinct_labels)}). "
                "Split into single-speaker clips (1 shot = 1 beat) or switch this clip to voice_mode='precision_override'."
            ),
            status_code=400,
            details={
                "clip_index": clip_index,
                "voice_ids": distinct_labels,
                "recommended_actions": [
                    "split_into_single_speaker_clips",
                    "switch_to_precision_override",
                ],
            },
        )

    assert first_meta is not None
    resolved_voice = first_meta["resolved"]
    vs_map = raw_voice_swap if isinstance(raw_voice_swap, Mapping) else {}

    # Resolve target subject_slot & character_ref cleanly against layout
    eff_char_ref = str(vs_map.get("character_ref") or first_meta.get("character_ref") or "").strip() or None
    raw_slot = vs_map.get("subject_slot") if vs_map.get("subject_slot") is not None else first_meta.get("subject_slot")
    eff_subject_slot: Optional[int] = None
    if raw_slot is not None:
        if isinstance(raw_slot, bool) or not isinstance(raw_slot, int) or raw_slot < 1:
            raise FilmsValidationError(
                "INVALID_VOICE_MODE",
                f"{clip_prefix}voice_swap.subject_slot must be a positive integer (got {raw_slot!r}).",
                status_code=400,
                details={"clip_index": clip_index, "subject_slot": repr(raw_slot)},
            )
        matched_entry = next((e for e in (layout.get("entries") or ()) if e.get("subject_slot") == raw_slot), None)
        if layout.get("entries") and matched_entry is None:
            raise FilmsValidationError(
                "INVALID_VOICE_MODE",
                f"{clip_prefix}voice_swap.subject_slot={raw_slot} does not match any visual subject slot in this clip.",
                status_code=400,
                details={"clip_index": clip_index, "subject_slot": raw_slot},
            )
        if matched_entry is not None and matched_entry.get("kind") in ("set", "style"):
            raise FilmsValidationError(
                "INVALID_SPEAKER_SLOT_KIND",
                f"{clip_prefix}voice_swap.subject_slot={raw_slot} points to non-speaking kind='{matched_entry.get('kind')}'.",
                status_code=400,
                details={"clip_index": clip_index, "subject_slot": raw_slot, "kind": matched_entry.get("kind")},
            )
        eff_subject_slot = int(raw_slot)
        if not eff_char_ref and matched_entry is not None:
            eff_char_ref = str(matched_entry["ref"].get("object_path") or matched_entry["ref"].get("name") or "").strip() or None
    elif eff_char_ref and layout.get("entries"):
        matched_entry = next(
            (
                e
                for e in layout["entries"]
                if e.get("subject_slot") is not None
                and (
                    str(e["ref"].get("object_path") or "").strip() == eff_char_ref
                    or str(e["ref"].get("name") or "").strip() == eff_char_ref
                    or str(e["ref"].get("id") or "").strip() == eff_char_ref
                )
            ),
            None,
        )
        if matched_entry is None:
            raise FilmsValidationError(
                "INVALID_VOICE_MODE",
                f"{clip_prefix}voice_swap.character_ref '{eff_char_ref}' is not attached to this clip.",
                status_code=400,
                details={"clip_index": clip_index, "character_ref": eff_char_ref},
            )
        if matched_entry.get("kind") in ("set", "style"):
            raise FilmsValidationError(
                "INVALID_SPEAKER_SLOT_KIND",
                f"{clip_prefix}voice_swap.character_ref '{eff_char_ref}' has non-speaking kind='{matched_entry.get('kind')}'.",
                status_code=400,
                details={"clip_index": clip_index, "character_ref": eff_char_ref, "kind": matched_entry.get("kind")},
            )
        eff_subject_slot = int(matched_entry["subject_slot"])
        eff_char_ref = str(matched_entry["ref"].get("object_path") or eff_char_ref).strip()
    elif layout.get("entries"):
        first_person = next((e for e in layout["entries"] if e.get("kind") == "person" and e.get("subject_slot") is not None), None)
        if first_person is not None:
            eff_subject_slot = int(first_person["subject_slot"])
            eff_char_ref = str(first_person["ref"].get("object_path") or first_person["ref"].get("name") or "").strip() or None

    raw_lang = vs_map.get("language")
    if raw_lang is None or (
        isinstance(raw_lang, str) and (not raw_lang.strip() or raw_lang.strip().lower() == "auto")
    ):
        eff_lang = "English"
    else:
        valid_langs_lower = {lang.lower(): lang for lang in SUPPORTED_VOICE_LANGUAGES}
        eff_lang = valid_langs_lower.get(str(raw_lang).strip().lower())
        if eff_lang is None:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LANGUAGE",
                f"{clip_prefix}Unsupported voice_swap.language {raw_lang!r}. Valid: {', '.join(SUPPORTED_VOICE_LANGUAGES)}.",
                status_code=400,
                details={"clip_index": clip_index, "language": raw_lang},
            )

    raw_pitch = vs_map.get("pitch_shift_semitones")
    if raw_pitch is None or (isinstance(raw_pitch, str) and not raw_pitch.strip()):
        eff_pitch: Optional[float] = None
    elif isinstance(raw_pitch, bool) or not isinstance(raw_pitch, (int, float)) or not math.isfinite(float(raw_pitch)):
        raise FilmsValidationError(
            "INVALID_VOICE_META",
            f"{clip_prefix}voice_swap.pitch_shift_semitones must be null or a finite number in [{MIN_VOICE_PITCH_SHIFT_SEMITONES}, {MAX_VOICE_PITCH_SHIFT_SEMITONES}].",
            status_code=400,
        )
    else:
        pf = float(raw_pitch)
        if pf < MIN_VOICE_PITCH_SHIFT_SEMITONES or pf > MAX_VOICE_PITCH_SHIFT_SEMITONES:
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"{clip_prefix}voice_swap.pitch_shift_semitones ({pf}) must be within [{MIN_VOICE_PITCH_SHIFT_SEMITONES}, {MAX_VOICE_PITCH_SHIFT_SEMITONES}].",
                status_code=400,
            )
        eff_pitch = round(pf, 3)

    raw_rvc = vs_map.get("rvc_model_gcs_path")
    if raw_rvc is None or (isinstance(raw_rvc, str) and not raw_rvc.strip()):
        eff_rvc: Optional[str] = None
    elif isinstance(raw_rvc, str):
        rvc_str = raw_rvc.strip()
        if rvc_str.lower().startswith("gs://"):
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"{clip_prefix}voice_swap.rvc_model_gcs_path must be a relative GCS object path (got '{raw_rvc}').",
                status_code=400,
            )
        try:
            rvc_clean = validate_voice_media_proxy_path(rvc_str)
        except FilmsError as exc:
            raise FilmsValidationError("INVALID_VOICE_META", f"{clip_prefix}Invalid rvc_model_gcs_path: {exc.message}", status_code=400) from exc
        if Path(rvc_clean).suffix.lower() not in VALID_RVC_MODEL_EXTENSIONS:
            raise FilmsValidationError(
                "INVALID_VOICE_META",
                f"{clip_prefix}voice_swap.rvc_model_gcs_path must end with {VALID_RVC_MODEL_EXTENSIONS} (got '{rvc_clean}').",
                status_code=400,
            )
        if resolved_voice["voice_id"] and rvc_clean.startswith(VOICE_LIBRARY_PREFIX):
            expected_folder = build_structured_voice_paths(resolved_voice["voice_id"])["folder_prefix"]
            if not rvc_clean.startswith(expected_folder):
                raise FilmsValidationError(
                    "INVALID_VOICE_META",
                    f"{clip_prefix}voice_swap.rvc_model_gcs_path must reside under '{expected_folder}' (got '{rvc_clean}').",
                    status_code=400,
                )
        eff_rvc = rvc_clean
    else:
        raise FilmsValidationError("INVALID_VOICE_META", f"{clip_prefix}voice_swap.rvc_model_gcs_path must be a string or null.", status_code=400)

    matched_vref_obj: Optional[Mapping[str, Any]] = None
    for entry in layout.get("entries") or ():
        if entry.get("kind") != "person":
            continue
        r_cand = entry["ref"]
        if (
            (eff_subject_slot is not None and entry.get("subject_slot") == eff_subject_slot)
            or (
                eff_char_ref
                and (
                    str(r_cand.get("object_path") or "").strip() == eff_char_ref
                    or str(r_cand.get("name") or "").strip() == eff_char_ref
                    or str(r_cand.get("id") or "").strip() == eff_char_ref
                )
            )
        ):
            matched_vref_obj = r_cand
            break

    vmeta_hint: Dict[str, Any] = {}
    if isinstance(matched_vref_obj, Mapping):
        if isinstance(matched_vref_obj.get("voice_meta"), Mapping):
            vmeta_hint.update(matched_vref_obj["voice_meta"])
        if matched_vref_obj.get("voice_duration_sec") is not None:
            vmeta_hint["duration_sec"] = matched_vref_obj.get("voice_duration_sec")
        if "voice_cleanup_applied" in matched_vref_obj and matched_vref_obj.get("voice_cleanup_applied") is not None:
            vmeta_hint["cleanup_applied"] = matched_vref_obj.get("voice_cleanup_applied")
        if matched_vref_obj.get("voice_origin"):
            vmeta_hint["origin"] = matched_vref_obj.get("voice_origin")
    if isinstance(vs_map.get("voice_meta"), Mapping):
        vmeta_hint.update(vs_map["voice_meta"])
    for meta_k in ("duration_sec", "cleanup_applied", "origin"):
        if meta_k in vs_map and vs_map.get(meta_k) is not None:
            vmeta_hint[meta_k] = vs_map.get(meta_k)

    if any(k in vmeta_hint for k in ("duration_sec", "cleanup_applied", "origin")):
        voice_ref_advisories = evaluate_voice_reference_hygiene(
            vmeta_hint,
            voice_id=resolved_voice["voice_id"],
            rvc_model_gcs_path=eff_rvc,
            clip_index=clip_index,
        )
    elif isinstance(vs_map.get("voice_ref_advisories"), list) and (
        not vs_map.get("voice_id")
        or str(vs_map.get("voice_id")).strip() == str(resolved_voice["voice_id"] or "")
    ):
        voice_ref_advisories = []
        for adv in vs_map["voice_ref_advisories"]:
            if isinstance(adv, Mapping):
                adv_copy = dict(adv)
                if clip_index is not None and adv_copy.get("clip_index") is None:
                    adv_copy["clip_index"] = clip_index
                voice_ref_advisories.append(adv_copy)
    else:
        voice_ref_advisories = []

    return {
        "voice_id": resolved_voice["voice_id"],
        "master_ref_gcs_path": resolved_voice["master_ref_gcs_path"],
        "character_ref": eff_char_ref,
        "subject_slot": eff_subject_slot,
        "speaker_tag": "S1",
        "language": eff_lang,
        "ref_text": str(vs_map.get("ref_text") or "").strip(),
        "pitch_shift_semitones": eff_pitch,
        "rvc_model_gcs_path": eff_rvc,
        "voice_ref_advisories": voice_ref_advisories,
    }


def has_explicit_spoken_dialogue_input(text: str) -> bool:
    """
    Deterministic O(N) classifier checking whether operator-authored text contains
    explicit spoken words/dialogue content (FS-047 Part 1 — ERR-03, ERR-05, FM-02).
    Detects:
      1. Non-empty `<d>...</d>` dialogue tags containing at least one word char beyond `[Language]`;
      2. Double/curly/angle/corner-quoted spoken text containing at least one word char;
      3. Standalone single-quoted speech (strictly avoiding contractions/possessives and `'90s`);
      4. Explicit speech/dialogue colon directives (`says: ...`, `yells: ...`, `Dialogue: ...`);
      5. Explicit speech verbs followed by comma + spoken clause (`says, Watch out!`);
      6. Direct speech verbs followed by spoken content (`whispers we need to leave now`),
         rejecting pure physical/adverbial/prepositional action tails (`shouts loudly at the sky`).
    """
    raw = str(text or "").strip()
    if not raw:
        return False

    for m in _DIALOGUE_BLOCK_RE.finditer(raw):
        inner = str(m.group(1) or "").strip()
        inner_no_lang = re.sub(r"^\s*\[\s*[^\]]+\s*\]\s*", "", inner).strip()
        if re.search(r"\w", inner_no_lang):
            return True

    # Strip any empty `<d>...</d>` tags so an empty tag never fools speech-verb heuristics below
    cleaned = _DIALOGUE_BLOCK_RE.sub(" ", raw)
    cleaned = _DIALOGUE_TAG_RE.sub(" ", cleaned)

    if _DOUBLE_QUOTED_SPEECH_RE.search(cleaned):
        return True

    for m in _SINGLE_QUOTED_SPEECH_RE.finditer(cleaned):
        inner = str(m.group(1) or "").strip()
        if len(re.findall(r"\w", inner)) >= 2 or bool(re.search(r"[.!?]", inner)):
            return True

    if _DIALOGUE_COLON_DIRECTIVE_RE.search(cleaned):
        return True

    if _DIALOGUE_COMMA_VERB_RE.search(cleaned):
        return True

    for m in _DIALOGUE_DIRECT_VERB_RE.finditer(cleaned):
        tail = str(m.group("tail") or "").strip()
        tail = re.sub(
            r"^(?:(?:<\s*(?:Subject|Picture|Audio)\s+\d+\s*>|\(\s*S\d+\s*\))\s*)+",
            "",
            tail,
            flags=re.IGNORECASE,
        ).strip()
        if not tail or not re.search(r"\w", tail):
            continue
        m_w = re.match(r"([A-Za-z']+)", tail)
        if m_w and m_w.group(1).lower() in _NON_SPEECH_VERB_TAIL_STARTERS:
            continue
        return True

    return False


def validate_voice_swap_dialogue_present(
    operator_text: str,
    *,
    voice_swap: Optional[Mapping[str, Any]] = None,
    clip_index: Optional[int] = None,
) -> None:
    """
    Pre-LLM fail-fast boundary gate for `voice_mode='voice_swap'` (FS-047 Part 1 — ERR-03, ERR-05, FM-02).
    Raises `FilmsValidationError('VOICE_SWAP_MISSING_SPOKEN_DIALOGUE', status_code=400)` whenever
    the operator's clip situation/premise contains zero authored spoken words, preventing the LLM
    compiler from fabricating arbitrary dialogue and clearly explaining `voice_swap` vs
    **Precision Override**.
    """
    if has_explicit_spoken_dialogue_input(operator_text):
        return

    clip_prefix = f"Clip {clip_index}: " if clip_index is not None else ""
    vs = voice_swap if isinstance(voice_swap, Mapping) else {}
    vid = str(vs.get("voice_id") or "").strip() or None
    has_ref_text = bool(str(vs.get("ref_text") or "").strip())
    voice_desc = f" (voice '{vid}')" if vid else ""
    raise FilmsValidationError(
        "VOICE_SWAP_MISSING_SPOKEN_DIALOGUE",
        (
            f"{clip_prefix}Voice Swap{voice_desc} converts spoken words typed in the clip situation box "
            "and ignores the attached Voice Studio reference audio's original words (ref_text), "
            "but no authored spoken dialogue was found in this clip's situation. "
            "Either type what the character should say in situation (using quotes, 'says: ...', or "
            "<d>[English] ...</d>), OR switch this clip to Precision Override "
            "(dialogue_track.mode='voice_studio_locked') to lock an exact pre-recorded Voice Studio audio clip, "
            "OR mute/unlink the voice for a silent clip."
        ),
        status_code=400,
        details={
            "clip_index": clip_index,
            "voice_id": vid,
            "voice_mode": "voice_swap",
            "has_stored_ref_text": has_ref_text,
            "recommended_actions": [
                "add_spoken_dialogue_in_situation",
                "switch_to_precision_override",
                "mute_or_unlink_voice_for_silent_clip",
            ],
        },
    )


def find_fabricated_anatomy_terms(
    prompt_or_sections: Union[str, Mapping[str, str]],
    *,
    allowed_source_text: str = "",
    sections_to_check: Sequence[str] = (
        "subject_definitions",
        "retention_analysis",
        "summary",
        "detailed_description",
        "overall_soundscape",
    ),
) -> List[Dict[str, str]]:
    """
    Deterministic appearance-neutrality scanner (FS-046 §2.1, EC-01, §7.1 #1).
    Detects unrequested fabricated human-anatomy/species/wardrobe terms in compiled
    Ref2VA prose while:
      - stripping `<d>...</d>` spoken dialogue spans before scanning,
      - exempting any term explicitly authored in `allowed_source_text` (operator's
        `situation`/`premise`/`raw_prompt`/`instruction`), and
      - avoiding substring false positives (`handheld`, `armor`, `human`, `manager`, `chair`, `browse`).
    Returns a list of `{"section": ..., "term": ..., "matched": ...}` dicts.
    """
    if isinstance(prompt_or_sections, Mapping):
        raw_map = {str(k): str(v or "") for k, v in prompt_or_sections.items()}
        target_keys = [k for k in sections_to_check if k in raw_map]
        if not target_keys:
            target_keys = list(raw_map.keys())
        sec_items = [(k, raw_map[k]) for k in target_keys]
    else:
        raw_str = str(prompt_or_sections or "")
        if is_ref2va_prompt(raw_str):
            try:
                parsed = parse_ref2va_sections(raw_str)
                sec_items = [(k, str(parsed.get(k) or "")) for k in sections_to_check if k in parsed]
            except Exception:
                sec_items = [("prompt", raw_str)]
        else:
            sec_items = [("prompt", raw_str)]

    source_text = str(allowed_source_text or "")
    exempt_terms: set[str] = set()
    if source_text:
        for term, pat in PROHIBITED_FABRICATED_ANATOMY_PATTERNS:
            if pat.search(source_text):
                exempt_terms.add(term)

    violations: List[Dict[str, str]] = []
    for sec_name, sec_text in sec_items:
        if not sec_text:
            continue
        outside_dialogue = _DIALOGUE_BLOCK_RE.sub(" ", sec_text)
        occupied_spans: List[Tuple[int, int]] = []
        for term, pat in PROHIBITED_FABRICATED_ANATOMY_PATTERNS:
            if term in exempt_terms:
                continue
            for m in pat.finditer(outside_dialogue):
                s_idx, e_idx = m.start(), m.end()
                if any(s_idx >= os_ and e_idx <= oe_ for os_, oe_ in occupied_spans):
                    continue
                occupied_spans.append((s_idx, e_idx))
                violations.append(
                    {
                        "section": sec_name,
                        "term": term,
                        "matched": m.group(0),
                    }
                )
    return violations


def find_fabricated_set_architecture_terms(
    prompt_or_sections: Union[str, Mapping[str, str]],
    *,
    allowed_source_text: str = "",
    sections_to_check: Sequence[str] = (
        "subject_definitions",
        "retention_analysis",
        "summary",
        "detailed_description",
        "overall_soundscape",
    ),
) -> List[Dict[str, str]]:
    """
    Deterministic environment/set-neutrality scanner (FS-047 Part 1 — ERR-04, FM-04).
    Detects unrequested fabricated indoor/backrooms/corridor/fluorescent/ceiling architecture
    prose over an attached `fully_preserved` set reference while:
      - stripping `<d>...</d>` spoken dialogue spans before scanning,
      - exempting any pattern explicitly authored in `allowed_source_text` (operator's
        `situation`/`premise`/`instruction`), and
      - tracking occupied spans per section so longer phrases subsume shorter tokens.
    Returns a list of `{"section": ..., "term": ..., "matched": ...}` dicts.
    """
    if isinstance(prompt_or_sections, Mapping):
        raw_map = {str(k): str(v or "") for k, v in prompt_or_sections.items()}
        target_keys = [k for k in sections_to_check if k in raw_map]
        if not target_keys:
            target_keys = list(raw_map.keys())
        sec_items = [(k, raw_map[k]) for k in target_keys]
    else:
        raw_str = str(prompt_or_sections or "")
        if is_ref2va_prompt(raw_str):
            try:
                parsed = parse_ref2va_sections(raw_str)
                sec_items = [(k, str(parsed.get(k) or "")) for k in sections_to_check if k in parsed]
            except Exception:
                sec_items = [("prompt", raw_str)]
        else:
            sec_items = [("prompt", raw_str)]

    source_text = str(allowed_source_text or "")
    exempt_terms: set[str] = set()
    if source_text:
        for term, pat in PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS:
            if pat.search(source_text):
                exempt_terms.add(term)

    violations: List[Dict[str, str]] = []
    for sec_name, sec_text in sec_items:
        if not sec_text:
            continue
        outside_dialogue = _DIALOGUE_BLOCK_RE.sub(" ", sec_text)
        occupied_spans: List[Tuple[int, int]] = []
        for term, pat in PROHIBITED_FABRICATED_SET_ARCHITECTURE_PATTERNS:
            if term in exempt_terms:
                continue
            for m in pat.finditer(outside_dialogue):
                s_idx, e_idx = m.start(), m.end()
                if any(s_idx >= os_ and e_idx <= oe_ for os_, oe_ in occupied_spans):
                    continue
                occupied_spans.append((s_idx, e_idx))
                violations.append(
                    {
                        "section": sec_name,
                        "term": term,
                        "matched": m.group(0),
                    }
                )
    return violations


def compute_clip_compile_fingerprint(clip: Mapping[str, Any]) -> str:
    """
    Deterministic 64-char SHA-256 hex fingerprint over strictly prompt-driving clip inputs
    (FS-046 §5.2, EC-11). Intentionally excludes `audio_gcs_path`, `audio_generation`,
    `gain_db`, `assembled_*`, `speech_spans`, `prompt`, `seed`, and `needs_recompile` so
    auto-assembly of Precision-Override WAVs during publish never falsely invalidates clean clips.
    """
    if not isinstance(clip, Mapping):
        return hashlib.sha256(b"{}").hexdigest()

    eff_vmode = resolve_clip_voice_mode(clip)
    eff_dmode = resolve_effective_clip_dialogue_mode(clip)
    vs = clip.get("voice_swap")
    if isinstance(vs, Mapping):
        vs_fp: Any = [
            str(vs.get("voice_id") or "").strip() or None,
            str(vs.get("master_ref_gcs_path") or "").strip() or None,
            str(vs.get("character_ref") or "").strip() or None,
            vs.get("subject_slot"),
            normalize_voice_language(vs.get("language") or "English"),
        ]
    else:
        vs_fp = None

    dt = clip.get("dialogue_track")
    if is_dialogue_track_locked(dt):
        dt_lines_fp: List[List[Any]] = []
        for ln in dt.get("lines") or ():
            if not isinstance(ln, Mapping):
                continue
            s_off = ln.get("start_offset_sec")
            d_sec = ln.get("duration_sec")
            dt_lines_fp.append(
                [
                    str(ln.get("line_id") or "").strip(),
                    str(ln.get("speaker_type") or "").strip().lower(),
                    str(ln.get("character_ref") or "").strip() or None,
                    str(ln.get("voice_id") or "").strip() or None,
                    canonicalize_dialogue_spoken_text(str(ln.get("spoken_text") or "")),
                    normalize_voice_language(ln.get("language") or "English"),
                    round(float(s_off), 6) if s_off is not None else None,
                    round(float(d_sec), 6) if d_sec is not None else None,
                ]
            )
        dt_fp: Any = ["voice_studio_locked", dt_lines_fp]
    else:
        dt_fp = None

    vrefs_fp: List[List[Any]] = []
    for vr in clip.get("voice_references") or ():
        if not isinstance(vr, Mapping):
            continue
        vrefs_fp.append(
            [
                str(vr.get("object_path") or vr.get("name") or "").strip(),
                str(vr.get("target_role") or "subject").strip().lower(),
                vr.get("target_subject_slot"),
                normalize_voice_language(vr.get("language") or "English"),
            ]
        )

    refs_fp: List[List[Any]] = []
    for idx, r in enumerate(clip.get("references") or (), start=1):
        if not isinstance(r, Mapping):
            continue
        kt = r.get("keyframe_time_sec")
        refs_fp.append(
            [
                int(r.get("picture_slot") or idx),
                str(r.get("object_path") or r.get("name") or "").strip(),
                _norm_ref_kind(r),
                str(r.get("frame_role") or "reference").strip().lower(),
                str(r.get("retention_mode") or "auto").strip().lower(),
                round(float(kt), 3) if kt is not None else None,
                str(r.get("voice_id") or "").strip() or None,
                bool(r.get("speaking", True)),
            ]
        )

    payload = {
        "situation": str(clip.get("situation") or "").strip(),
        "dialogue_mode": eff_dmode,
        "voice_mode": eff_vmode,
        "voice_swap": vs_fp,
        "dialogue_track": dt_fp,
        "voice_references": vrefs_fp,
        "references": refs_fp,
        "num_frames": int(clip.get("num_frames") or CLIP_NUM_FRAMES),
        "chain_from_previous": bool(clip.get("chain_from_previous", False)),
        "style_signature": str(clip.get("style_signature") or "").strip(),
    }
    raw_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw_bytes).hexdigest()


def mark_clip_needs_recompile(
    clip: Mapping[str, Any],
    *,
    reason: str = "clip_inputs_modified",
) -> Dict[str, Any]:
    """Returns a deep copy of `clip` marked `needs_recompile=True` without touching `clip['prompt']`."""
    out = copy.deepcopy(dict(clip))
    out["needs_recompile"] = True
    out["recompile_reason"] = str(reason or "clip_inputs_modified").strip() or "clip_inputs_modified"
    return out


_ALLOWED_POST_COMPILE_EDIT_KEYS: Tuple[str, ...] = (
    "situation",
    "dialogue_mode",
    "voice_mode",
    "voice_swap",
    "dialogue_track",
    "voice_references",
    "references",
    "room_acoustics_preset",
    "num_frames",
    "chain_from_previous",
    "style_signature",
)


def apply_clip_post_compile_edit(
    clip: Mapping[str, Any],
    patch: Mapping[str, Any],
    *,
    reason: str = "",
) -> Dict[str, Any]:
    """
    Applies structured post-compile input edits strictly WITHOUT mutating `clip['prompt']`
    (zero regex prompt surgery, FS-046 §5.2, EC-11). Flips `needs_recompile=True` with a
    deterministic `recompile_reason` whenever prompt-driving inputs change.
    """
    if not isinstance(clip, Mapping) or not isinstance(patch, Mapping):
        raise FilmsValidationError("INVALID_EPISODE_MANIFEST", "clip and patch must be JSON objects.", status_code=400)
    if "prompt" in patch:
        raise FilmsValidationError(
            "REGEX_PROMPT_SURGERY_FORBIDDEN",
            "Direct post-compile prompt patching is forbidden; edit structured clip inputs and re-compile cleanly.",
            status_code=400,
        )

    updated = copy.deepcopy(dict(clip))
    baseline_fp = str(clip.get("compiled_input_hash") or "").strip() or compute_clip_compile_fingerprint(clip)

    for key in _ALLOWED_POST_COMPILE_EDIT_KEYS:
        if key in patch:
            updated[key] = copy.deepcopy(patch[key])

    eff_ac_req = str(updated.get("room_acoustics_preset") or "auto").strip().lower()
    if "room_acoustics_preset" in patch or ("situation" in patch and eff_ac_req == "auto"):
        ac_res = resolve_room_acoustics_preset(
            updated.get("room_acoustics_preset"),
            scene_text=str(updated.get("situation") or ""),
        )
        updated["room_acoustics_preset"] = ac_res["requested_preset"]
        updated["room_acoustics_resolved"] = ac_res

    new_fp = compute_clip_compile_fingerprint(updated)
    changed = new_fp != baseline_fp

    eff_reason = str(reason or "").strip()
    if not eff_reason and changed:
        old_vmode = resolve_clip_voice_mode(clip)
        new_vmode = resolve_clip_voice_mode(updated)
        if "voice_mode" in patch and old_vmode != new_vmode:
            eff_reason = "voice_mode_changed"
        elif "situation" in patch and str(clip.get("situation") or "").strip() != str(updated.get("situation") or "").strip():
            eff_reason = "spoken_wording_edited"
        elif "dialogue_track" in patch:
            old_dt = clip.get("dialogue_track") if isinstance(clip.get("dialogue_track"), Mapping) else {}
            new_dt = updated.get("dialogue_track") if isinstance(updated.get("dialogue_track"), Mapping) else {}
            old_words = [canonicalize_dialogue_spoken_text(str(l.get("spoken_text") or "")) for l in (old_dt.get("lines") or []) if isinstance(l, Mapping)]
            new_words = [canonicalize_dialogue_spoken_text(str(l.get("spoken_text") or "")) for l in (new_dt.get("lines") or []) if isinstance(l, Mapping)]
            old_times = [(l.get("start_offset_sec"), l.get("duration_sec")) for l in (old_dt.get("lines") or []) if isinstance(l, Mapping)]
            new_times = [(l.get("start_offset_sec"), l.get("duration_sec")) for l in (new_dt.get("lines") or []) if isinstance(l, Mapping)]
            if old_words != new_words:
                eff_reason = "spoken_wording_edited"
            elif old_times != new_times:
                eff_reason = "dialogue_timing_modified"
            else:
                eff_reason = "voice_binding_changed"
        elif "voice_swap" in patch or "voice_references" in patch:
            eff_reason = "voice_binding_changed"
        elif "num_frames" in patch or "chain_from_previous" in patch:
            eff_reason = "clip_duration_changed"
        elif "references" in patch:
            old_voices = [(r.get("voice_id"), r.get("speaking", True)) for r in (clip.get("references") or []) if isinstance(r, Mapping)]
            new_voices = [(r.get("voice_id"), r.get("speaking", True)) for r in (updated.get("references") or []) if isinstance(r, Mapping)]
            eff_reason = "voice_binding_changed" if old_voices != new_voices else "references_modified"
        elif "dialogue_mode" in patch:
            eff_reason = "dialogue_mode_changed"
        else:
            eff_reason = "clip_inputs_modified"

    if changed:
        updated["needs_recompile"] = True
        updated["recompile_reason"] = eff_reason or "clip_inputs_modified"
    elif bool(clip.get("needs_recompile", False)):
        updated["needs_recompile"] = True
        updated["recompile_reason"] = eff_reason or str(clip.get("recompile_reason") or "clip_inputs_modified")

    return updated


def evaluate_clip_recompile_status(clip: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Evaluates whether a compiled clip requires re-compilation before publish/render
    (explicit `needs_recompile=True` OR silent `compiled_input_hash` drift, EC-11).
    """
    compiled_hash = str(clip.get("compiled_input_hash") or "").strip() or None
    current_hash = compute_clip_compile_fingerprint(clip)
    explicit_flag = bool(clip.get("needs_recompile", False))
    hash_drifted = bool(compiled_hash is not None and compiled_hash != current_hash)
    needs = explicit_flag or hash_drifted
    reason = str(clip.get("recompile_reason") or "").strip()
    if needs and not reason:
        reason = "compiled_input_hash_drifted" if hash_drifted else "clip_inputs_modified"
    return {
        "needs_recompile": needs,
        "reason": reason if needs else "",
        "compiled_input_hash": compiled_hash,
        "current_input_hash": current_hash,
        "hash_drifted": hash_drifted,
    }


def validate_dialogue_track(
    raw_track: Optional[Mapping[str, Any]],
    *,
    visual_references: Sequence[Mapping[str, Any]],
    num_frames: int,
    chain_from_previous: bool = False,
    continuation: Optional[Mapping[str, Any]] = None,
    channel_id: Optional[str] = None,
    episode_id: Optional[str] = None,
    clip_index: Optional[int] = None,
    gcs_output_prefix: Optional[str] = None,
    require_assembled: bool = False,
    allow_unprobed_duration: bool = False,
    room_acoustics_preset: Optional[str] = None,
    scene_text: str = "",
    ambient_bed_enabled: Optional[bool] = None,
) -> Optional[Dict[str, Any]]:
    """
    Authoritative FS-043 §4.2 `dialogue_track` schema normalizer & validator.
      - Returns `None` if `raw_track is None` (100% backward-compatible).
      - Returns `{"schema_version": "1.0", "mode": "none", "lines": []}` if `mode == "none"`
        (rejecting non-empty `lines` with `INVALID_DIALOGUE_TRACK`).
      - For `mode == "voice_studio_locked"`: enforces §4.1 exact timeline grid, `1..16` lines,
        strict `SUPPORTED_VOICE_LANGUAGES`, canonical `audio_gcs_path`, `gain_db in [-6.0, +6.0]`,
        EC-08 speaker resolution (`DIALOGUE_SPEAKER_NOT_IN_CLIP`), chronological ordering & `S1..SK`,
        EC-05 hard fit gate (`DIALOGUE_EXCEEDS_CLIP_WINDOW` with exact `overflow_sec` & `recommended_tier`),
        SHA-256 `dialogue_track_hash`, and exact sample-count verification (`T_aud * 800`, `T_aud * 1200`).
    """
    if raw_track is None:
        return None
    clip_prefix = f"Clip {clip_index}: " if clip_index is not None else ""
    if not isinstance(raw_track, Mapping):
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TRACK",
            f"{clip_prefix}dialogue_track must be a JSON object or null.",
            status_code=400,
            details={"clip_index": clip_index},
        )

    raw_sv = raw_track.get("schema_version")
    if raw_sv is None:
        schema_version = DIALOGUE_TRACK_SCHEMA_VERSION
    elif isinstance(raw_sv, str) and raw_sv.strip() == DIALOGUE_TRACK_SCHEMA_VERSION:
        schema_version = DIALOGUE_TRACK_SCHEMA_VERSION
    else:
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TRACK",
            f"{clip_prefix}Unsupported dialogue_track schema_version {raw_sv!r}; expected '{DIALOGUE_TRACK_SCHEMA_VERSION}'.",
            status_code=400,
            details={"clip_index": clip_index, "schema_version": raw_sv},
        )

    raw_mode = raw_track.get("mode")
    if isinstance(raw_mode, bool) or not isinstance(raw_mode, str):
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TRACK",
            f"{clip_prefix}dialogue_track.mode must be one of {VALID_DIALOGUE_TRACK_MODES}; got {raw_mode!r}.",
            status_code=400,
            details={"clip_index": clip_index, "mode": repr(raw_mode)},
        )
    mode = raw_mode.strip().lower()
    if mode not in VALID_DIALOGUE_TRACK_MODES:
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TRACK",
            f"{clip_prefix}Unsupported dialogue_track.mode {raw_mode!r}. Valid values: {', '.join(VALID_DIALOGUE_TRACK_MODES)}.",
            status_code=400,
            details={"clip_index": clip_index, "mode": raw_mode},
        )

    if mode == "none":
        raw_lines = raw_track.get("lines")
        if raw_lines is not None:
            if not isinstance(raw_lines, (list, tuple)) or len(raw_lines) > 0:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TRACK",
                    f"{clip_prefix}dialogue_track with mode='none' must have an empty 'lines' list.",
                    status_code=400,
                    details={"clip_index": clip_index},
                )
        return {
            "schema_version": schema_version,
            "mode": "none",
            "lines": [],
        }

    # mode == "voice_studio_locked"
    raw_policy = raw_track.get("audio_policy")
    if raw_policy is None:
        audio_policy = VALID_DIALOGUE_AUDIO_POLICIES[0]
    elif isinstance(raw_policy, str) and raw_policy.strip().lower() in VALID_DIALOGUE_AUDIO_POLICIES:
        audio_policy = raw_policy.strip().lower()
    else:
        raise FilmsValidationError(
            "INVALID_DIALOGUE_TRACK",
            (
                f"{clip_prefix}Unsupported dialogue_track.audio_policy {raw_policy!r}. "
                f"Valid values: {', '.join(VALID_DIALOGUE_AUDIO_POLICIES)}."
            ),
            status_code=400,
            details={"clip_index": clip_index, "audio_policy": raw_policy},
        )

    expected_target_frames = effective_clip_visible_frames(
        int(num_frames),
        chain_from_previous=bool(chain_from_previous),
        continuation=continuation,
    )
    raw_target_frames = raw_track.get("target_frame_count")
    if raw_target_frames is not None:
        if isinstance(raw_target_frames, bool) or not isinstance(raw_target_frames, int):
            raise FilmsValidationError(
                "INVALID_DIALOGUE_TIMELINE_FRAME_COUNT",
                f"{clip_prefix}dialogue_track.target_frame_count must be an integer; got {raw_target_frames!r}.",
                status_code=400,
                details={"clip_index": clip_index, "target_frame_count": repr(raw_target_frames)},
            )
        if int(raw_target_frames) != int(expected_target_frames):
            raise FilmsValidationError(
                "INVALID_DIALOGUE_TIMELINE_FRAME_COUNT",
                (
                    f"{clip_prefix}dialogue_track.target_frame_count ({raw_target_frames}) does not match "
                    f"clip visible frame count ({expected_target_frames})."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "target_frame_count": raw_target_frames,
                    "expected_target_frame_count": expected_target_frames,
                    "chain_from_previous": bool(chain_from_previous),
                },
            )

    timeline = resolve_dialogue_timeline_spec(
        expected_target_frames,
        chain_from_previous=bool(chain_from_previous),
    )

    raw_t_aud = raw_track.get("target_audio_tokens")
    if raw_t_aud is not None:
        if isinstance(raw_t_aud, bool) or not isinstance(raw_t_aud, int) or int(raw_t_aud) != timeline["target_audio_tokens"]:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_TIMELINE_FRAME_COUNT",
                (
                    f"{clip_prefix}dialogue_track.target_audio_tokens ({raw_t_aud!r}) does not match "
                    f"expected T_aud={timeline['target_audio_tokens']} for {expected_target_frames}f."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "target_audio_tokens": raw_t_aud,
                    "expected_audio_tokens": timeline["target_audio_tokens"],
                },
            )

    raw_lines = raw_track.get("lines")
    if not isinstance(raw_lines, (list, tuple)) or len(raw_lines) == 0:
        raise FilmsValidationError(
            "DIALOGUE_TRACK_EMPTY",
            f"{clip_prefix}dialogue_track with mode='voice_studio_locked' requires 1..{DIALOGUE_MAX_LINES_PER_CLIP} dialogue lines.",
            status_code=400,
            details={"clip_index": clip_index},
        )
    if len(raw_lines) > DIALOGUE_MAX_LINES_PER_CLIP:
        raise FilmsValidationError(
            "DIALOGUE_LINE_LIMIT_EXCEEDED",
            f"{clip_prefix}dialogue_track has {len(raw_lines)} lines, exceeding maximum {DIALOGUE_MAX_LINES_PER_CLIP} lines per clip.",
            status_code=400,
            details={
                "clip_index": clip_index,
                "line_count": len(raw_lines),
                "max_lines": DIALOGUE_MAX_LINES_PER_CLIP,
            },
        )

    valid_langs_lower = {lang.lower(): lang for lang in SUPPORTED_VOICE_LANGUAGES}
    seen_line_ids: set[str] = set()
    parsed_lines: List[Dict[str, Any]] = []
    prev_end_sec: Optional[float] = None

    for idx, raw_ln in enumerate(raw_lines, start=1):
        if not isinstance(raw_ln, Mapping):
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line #{idx} must be a JSON object.",
                status_code=400,
                details={"clip_index": clip_index, "line_index": idx},
            )

        raw_lid = raw_ln.get("line_id")
        if raw_lid is None:
            line_id = f"line_{idx:02d}"
        elif isinstance(raw_lid, str) and raw_lid.strip() and "\x00" not in raw_lid and "\n" not in raw_lid and "\r" not in raw_lid:
            line_id = raw_lid.strip()
        else:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line #{idx} has invalid line_id {raw_lid!r}.",
                status_code=400,
                details={"clip_index": clip_index, "line_index": idx, "line_id": repr(raw_lid)},
            )
        if line_id in seen_line_ids:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Duplicate dialogue line_id '{line_id}'. Every line_id within a clip must be unique.",
                status_code=400,
                details={"clip_index": clip_index, "line_id": line_id},
            )
        seen_line_ids.add(line_id)

        raw_stype = raw_ln.get("speaker_type")
        if isinstance(raw_stype, bool) or not isinstance(raw_stype, str):
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line '{line_id}' speaker_type must be one of {VALID_DIALOGUE_SPEAKER_TYPES}.",
                status_code=400,
                details={"clip_index": clip_index, "line_id": line_id, "speaker_type": repr(raw_stype)},
            )
        speaker_type = raw_stype.strip().lower()
        if speaker_type not in VALID_DIALOGUE_SPEAKER_TYPES:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line '{line_id}' unsupported speaker_type {raw_stype!r}. Valid: {', '.join(VALID_DIALOGUE_SPEAKER_TYPES)}.",
                status_code=400,
                details={"clip_index": clip_index, "line_id": line_id, "speaker_type": raw_stype},
            )

        raw_char = raw_ln.get("character_ref")
        if speaker_type == "character":
            if raw_char is not None and not isinstance(raw_char, str):
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_LINE",
                    f"{clip_prefix}Dialogue line '{line_id}' character_ref must be a string.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id},
                )
            char_ref_val: Optional[str] = raw_char.strip() if isinstance(raw_char, str) else None
        else:
            if raw_char is not None and (not isinstance(raw_char, str) or raw_char.strip() != ""):
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_LINE",
                    f"{clip_prefix}Dialogue line '{line_id}' has speaker_type='off_screen_narrator' and must have character_ref=null.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id, "character_ref": raw_char},
                )
            char_ref_val = None

        raw_vid = raw_ln.get("voice_id")
        if raw_vid is not None and (isinstance(raw_vid, bool) or not isinstance(raw_vid, str)):
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line '{line_id}' voice_id must be a string or null.",
                status_code=400,
                details={"clip_index": clip_index, "line_id": line_id},
            )
        voice_id_val = raw_vid.strip() if isinstance(raw_vid, str) and raw_vid.strip() else None

        raw_tid = raw_ln.get("take_id")
        if raw_tid is not None and (isinstance(raw_tid, bool) or not isinstance(raw_tid, str)):
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line '{line_id}' take_id must be a string or null.",
                status_code=400,
                details={"clip_index": clip_index, "line_id": line_id},
            )
        take_id_val = raw_tid.strip() if isinstance(raw_tid, str) and raw_tid.strip() else None

        audio_gcs_path = _validate_dialogue_audio_gcs_path(
            raw_ln.get("audio_gcs_path"),
            line_id=line_id,
            channel_id=channel_id,
            episode_id=episode_id,
            gcs_output_prefix=gcs_output_prefix,
            clip_prefix=clip_prefix,
        )

        raw_gen = raw_ln.get("audio_generation")
        if raw_gen is not None and (isinstance(raw_gen, bool) or not isinstance(raw_gen, (str, int))):
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line '{line_id}' audio_generation must be a string or null.",
                status_code=400,
                details={"clip_index": clip_index, "line_id": line_id},
            )
        audio_gen_val = str(raw_gen).strip() if (raw_gen is not None and str(raw_gen).strip()) else None

        raw_spoken = raw_ln.get("spoken_text")
        if isinstance(raw_spoken, bool) or not isinstance(raw_spoken, str) or not raw_spoken.strip():
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LINE",
                f"{clip_prefix}Dialogue line '{line_id}' requires non-empty spoken_text.",
                status_code=400,
                details={"clip_index": clip_index, "line_id": line_id},
            )
        spoken_text = re.sub(r"\s+", " ", raw_spoken).strip()

        raw_lang = raw_ln.get("language")
        if isinstance(raw_lang, bool) or not isinstance(raw_lang, str) or not raw_lang.strip():
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LANGUAGE",
                (
                    f"{clip_prefix}Dialogue line '{line_id}' requires a valid language from "
                    f"{list(SUPPORTED_VOICE_LANGUAGES)}; got {raw_lang!r}."
                ),
                status_code=400,
                details={"clip_index": clip_index, "line_id": line_id, "language": repr(raw_lang)},
            )
        canon_lang = valid_langs_lower.get(raw_lang.strip().lower())
        if canon_lang is None:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_LANGUAGE",
                (
                    f"{clip_prefix}Dialogue line '{line_id}' unsupported language {raw_lang!r}. "
                    f"Supported MiniMax-H3 languages: {', '.join(SUPPORTED_VOICE_LANGUAGES)}."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "line_id": line_id,
                    "language": raw_lang,
                    "supported_languages": list(SUPPORTED_VOICE_LANGUAGES),
                },
            )

        raw_gain = raw_ln.get("gain_db")
        if raw_gain is None:
            gain_db = 0.0
        else:
            if isinstance(raw_gain, bool):
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_GAIN",
                    f"{clip_prefix}Dialogue line '{line_id}' gain_db must be numeric within [{DIALOGUE_MIN_GAIN_DB}, {DIALOGUE_MAX_GAIN_DB}].",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id, "gain_db": raw_gain},
                )
            try:
                gain_db = float(raw_gain)
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_GAIN",
                    f"{clip_prefix}Dialogue line '{line_id}' gain_db must be numeric; got {raw_gain!r}.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id, "gain_db": repr(raw_gain)},
                ) from exc
            if not math.isfinite(gain_db) or gain_db < DIALOGUE_MIN_GAIN_DB - 1e-9 or gain_db > DIALOGUE_MAX_GAIN_DB + 1e-9:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_GAIN",
                    (
                        f"{clip_prefix}Dialogue line '{line_id}' gain_db={gain_db} is outside allowed range "
                        f"[{DIALOGUE_MIN_GAIN_DB}, +{DIALOGUE_MAX_GAIN_DB}] dB."
                    ),
                    status_code=400,
                    details={
                        "clip_index": clip_index,
                        "line_id": line_id,
                        "gain_db": gain_db,
                        "min_gain_db": DIALOGUE_MIN_GAIN_DB,
                        "max_gain_db": DIALOGUE_MAX_GAIN_DB,
                    },
                )
            gain_db = round(gain_db, 4)

        raw_dur = raw_ln.get("duration_sec")
        if raw_dur is None:
            if not allow_unprobed_duration:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TIMING",
                    f"{clip_prefix}Dialogue line '{line_id}' requires positive duration_sec > 0.0.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id},
                )
            duration_sec: Optional[float] = None
        else:
            if isinstance(raw_dur, bool):
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TIMING",
                    f"{clip_prefix}Dialogue line '{line_id}' duration_sec must be numeric > 0.0.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id, "duration_sec": raw_dur},
                )
            try:
                dur_f = float(raw_dur)
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TIMING",
                    f"{clip_prefix}Dialogue line '{line_id}' duration_sec must be numeric > 0.0; got {raw_dur!r}.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id, "duration_sec": repr(raw_dur)},
                ) from exc
            if not math.isfinite(dur_f) or dur_f <= 0.0:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TIMING",
                    f"{clip_prefix}Dialogue line '{line_id}' duration_sec ({dur_f}) must be strictly > 0.0.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id, "duration_sec": dur_f},
                )
            duration_sec = round(dur_f, 6)

        raw_start = raw_ln.get("start_offset_sec")
        if raw_start is None:
            if idx == 1:
                start_offset_sec: Optional[float] = DIALOGUE_DEFAULT_LINE1_OFFSET_SEC
            elif prev_end_sec is not None:
                start_offset_sec = round(prev_end_sec + DIALOGUE_DEFAULT_TURN_GAP_SEC, 6)
            elif allow_unprobed_duration:
                start_offset_sec = None
            else:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TIMING",
                    f"{clip_prefix}Dialogue line '{line_id}' missing start_offset_sec.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id},
                )
        else:
            if isinstance(raw_start, bool):
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TIMING",
                    f"{clip_prefix}Dialogue line '{line_id}' start_offset_sec must be numeric >= 0.0.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id, "start_offset_sec": raw_start},
                )
            try:
                start_f = float(raw_start)
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TIMING",
                    f"{clip_prefix}Dialogue line '{line_id}' start_offset_sec must be numeric >= 0.0; got {raw_start!r}.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id, "start_offset_sec": repr(raw_start)},
                ) from exc
            if not math.isfinite(start_f) or start_f < 0.0:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_TIMING",
                    f"{clip_prefix}Dialogue line '{line_id}' start_offset_sec ({start_f}) must be >= 0.0.",
                    status_code=400,
                    details={"clip_index": clip_index, "line_id": line_id, "start_offset_sec": start_f},
                )
            start_offset_sec = round(start_f, 6)

        end_offset_sec = (
            round(start_offset_sec + duration_sec, 6)
            if (start_offset_sec is not None and duration_sec is not None)
            else None
        )
        prev_end_sec = end_offset_sec

        norm_line: Dict[str, Any] = {
            "line_id": line_id,
            "speaker_type": speaker_type,
            "character_ref": char_ref_val,
            "subject_slot": None,
            "speaker_tag": "",
            "voice_id": voice_id_val,
            "take_id": take_id_val,
            "audio_gcs_path": audio_gcs_path,
            "spoken_text": spoken_text,
            "language": canon_lang,
            "start_offset_sec": start_offset_sec,
            "duration_sec": duration_sec,
            "end_offset_sec": end_offset_sec,
            "gain_db": gain_db,
        }
        if audio_gen_val is not None:
            norm_line["audio_generation"] = audio_gen_val
        parsed_lines.append(norm_line)

    ordered_lines, _overlap_meta = resolve_dialogue_track_speakers(parsed_lines, visual_references)

    # EC-05 Hard Duration Fit Gate (never silently truncate spoken audio!)
    known_ends = [float(ln["end_offset_sec"]) for ln in ordered_lines if ln.get("end_offset_sec") is not None]
    if known_ends:
        max_end_sec = max(known_ends)
        max_allowed = float(timeline["max_spoken_end_sec"])
        if max_end_sec > max_allowed + 1e-6:
            overflow_sec = round(max_end_sec - max_allowed, 4)
            recommended_tier = recommend_fitting_frame_tier(
                max_end_sec,
                chain_from_previous=bool(chain_from_previous),
            )
            rec_msg = (
                f" Smallest fitting tier: {recommended_tier['preset_label']} "
                f"(max spoken end {recommended_tier['max_spoken_end_sec']:.4f}s)."
                if recommended_tier is not None
                else " Dialogue exceeds the maximum supported clip tier; split lines across multiple clips or tighten timing."
            )
            raise FilmsValidationError(
                "DIALOGUE_EXCEEDS_CLIP_WINDOW",
                (
                    f"{clip_prefix}Dialogue track ends at {max_end_sec:.4f}s, exceeding clip window ceiling "
                    f"{max_allowed:.4f}s (target {timeline['target_frame_count']}f / {timeline['clip_duration_sec']:.3f}s "
                    f"minus {DIALOGUE_TAIL_SAFETY_MARGIN_SEC:.2f}s tail margin) by +{overflow_sec:.4f}s.{rec_msg}"
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "target_frame_count": timeline["target_frame_count"],
                    "chain_from_previous": bool(chain_from_previous),
                    "clip_duration_sec": timeline["clip_duration_sec"],
                    "max_spoken_end_sec": max_allowed,
                    "actual_end_sec": round(max_end_sec, 6),
                    "overflow_sec": overflow_sec,
                    "tail_safety_margin_sec": DIALOGUE_TAIL_SAFETY_MARGIN_SEC,
                    "recommended_tier": recommended_tier,
                    "recommended_frame_count": (
                        recommended_tier["recommended_frame_count"] if recommended_tier is not None else None
                    ),
                },
            )

    computed_hash = compute_dialogue_track_hash(
        target_frame_count=timeline["target_frame_count"],
        target_audio_tokens=timeline["target_audio_tokens"],
        audio_policy=audio_policy,
        lines=ordered_lines,
    )

    assembled_master_path = _validate_optional_assembled_wav_path(
        raw_track.get("assembled_master_48k_gcs_path"),
        field_name="assembled_master_48k_gcs_path",
        clip_prefix=clip_prefix,
    )
    assembled_guide_path = _validate_optional_assembled_wav_path(
        raw_track.get("assembled_guide_32k_gcs_path"),
        field_name="assembled_guide_32k_gcs_path",
        clip_prefix=clip_prefix,
    )

    raw_guide_samples = raw_track.get("assembled_guide_sample_count")
    if raw_guide_samples is not None:
        if (
            isinstance(raw_guide_samples, bool)
            or not isinstance(raw_guide_samples, int)
            or raw_guide_samples != timeline["guide_sample_count"]
            or (raw_guide_samples % DIALOGUE_GUIDE_SAMPLES_PER_TOKEN) != 0
        ):
            raise FilmsValidationError(
                "DIALOGUE_GUIDE_SAMPLE_MISMATCH",
                (
                    f"{clip_prefix}assembled_guide_sample_count ({raw_guide_samples!r}) does not match "
                    f"exact T_aud * 800 = {timeline['guide_sample_count']}."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "assembled_guide_sample_count": raw_guide_samples,
                    "expected_guide_sample_count": timeline["guide_sample_count"],
                    "target_audio_tokens": timeline["target_audio_tokens"],
                },
            )
        assembled_guide_samples: Optional[int] = int(raw_guide_samples)
    else:
        assembled_guide_samples = None

    raw_master_samples = raw_track.get("assembled_master_sample_count")
    if raw_master_samples is not None:
        if (
            isinstance(raw_master_samples, bool)
            or not isinstance(raw_master_samples, int)
            or raw_master_samples != timeline["master_sample_count"]
        ):
            raise FilmsValidationError(
                "DIALOGUE_GUIDE_SAMPLE_MISMATCH",
                (
                    f"{clip_prefix}assembled_master_sample_count ({raw_master_samples!r}) does not match "
                    f"exact T_aud * 1200 = {timeline['master_sample_count']}."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "assembled_master_sample_count": raw_master_samples,
                    "expected_master_sample_count": timeline["master_sample_count"],
                    "target_audio_tokens": timeline["target_audio_tokens"],
                },
            )
        assembled_master_samples: Optional[int] = int(raw_master_samples)
    else:
        assembled_master_samples = None

    if require_assembled:
        if (
            not assembled_master_path
            or not assembled_guide_path
            or assembled_guide_samples != timeline["guide_sample_count"]
            or assembled_master_samples != timeline["master_sample_count"]
        ):
            raise FilmsValidationError(
                "DIALOGUE_NOT_ASSEMBLED",
                (
                    f"{clip_prefix}voice_studio_locked dialogue_track requires assembled 48 kHz master and "
                    "32 kHz guide GCS WAV paths and exact sample counts before publishing."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "assembled_master_48k_gcs_path": assembled_master_path,
                    "assembled_guide_32k_gcs_path": assembled_guide_path,
                    "assembled_guide_sample_count": assembled_guide_samples,
                    "assembled_master_sample_count": assembled_master_samples,
                },
            )
        raw_hash = str(raw_track.get("dialogue_track_hash") or "").strip().lower()
        if raw_hash and raw_hash != computed_hash:
            raise FilmsValidationError(
                "DIALOGUE_NOT_ASSEMBLED",
                (
                    f"{clip_prefix}dialogue_track_hash '{raw_hash}' is stale (expected '{computed_hash}'); "
                    "re-assemble clip dialogue track before publishing."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "provided_hash": raw_hash,
                    "expected_hash": computed_hash,
                },
            )

    eff_acoustics_raw = (
        room_acoustics_preset
        if room_acoustics_preset is not None
        else raw_track.get("room_acoustics_preset")
    )
    acoustics_resolved = resolve_room_acoustics_preset(eff_acoustics_raw, scene_text=scene_text)
    eff_ambient_bed = (
        bool(ambient_bed_enabled)
        if ambient_bed_enabled is not None
        else bool(raw_track.get("ambient_bed_enabled", True))
    )
    spans_bundle = compute_dialogue_speech_spans(
        ordered_lines,
        target_audio_tokens=timeline["target_audio_tokens"],
        clip_duration_sec=timeline["clip_duration_sec"],
    )

    return {
        "schema_version": schema_version,
        "mode": "voice_studio_locked",
        "audio_policy": audio_policy,
        "target_frame_count": timeline["target_frame_count"],
        "target_audio_tokens": timeline["target_audio_tokens"],
        "clip_duration_sec": timeline["clip_duration_sec"],
        "audio_vae_crop_input": False,
        "room_acoustics_preset": acoustics_resolved["requested_preset"],
        "room_acoustics_resolved": acoustics_resolved,
        "ambient_bed_enabled": eff_ambient_bed,
        "speech_spans": spans_bundle["speech_spans"],
        "speech_token_spans": spans_bundle["speech_token_spans"],
        "silent_spans": spans_bundle["silent_spans"],
        "lines": ordered_lines,
        "assembled_master_48k_gcs_path": assembled_master_path,
        "assembled_guide_32k_gcs_path": assembled_guide_path,
        "assembled_guide_sample_count": assembled_guide_samples,
        "assembled_master_sample_count": assembled_master_samples,
        "dialogue_track_hash": computed_hash,
    }


def find_negative_subtitle_phrasing(
    prompt_or_sections: Union[str, Mapping[str, str]],
) -> Optional[Tuple[str, str]]:
    """
    Scans a Ref2VA prompt or section mapping for negative subtitle/caption phrasing
    (`'no subtitles'`, `'without captions'`, etc., per ComfyUI `#18311`), strictly
    stripping `<d>...</d>` spoken dialogue spans BEFORE scanning so character speech
    mentioning subtitles is never rejected.
    Returns `(section_name, matched_phrase)` on violation, or `None` if clean.
    """
    if isinstance(prompt_or_sections, Mapping):
        sec_map = {str(k): str(v or "") for k, v in prompt_or_sections.items()}
    else:
        raw_str = str(prompt_or_sections or "")
        if is_ref2va_prompt(raw_str):
            try:
                sec_map = parse_ref2va_sections(raw_str)
            except Exception:
                sec_map = {"prompt": raw_str}
        else:
            sec_map = {"prompt": raw_str}

    for sec_name, sec_text in sec_map.items():
        if not sec_text:
            continue
        outside_dialogue = _DIALOGUE_BLOCK_RE.sub(" ", sec_text)
        m = _NEGATIVE_SUBTITLE_PHRASE_RE.search(outside_dialogue)
        if m is not None:
            return (sec_name, m.group(0))
    return None


def validate_dialogue_locked_prompt_integrity(
    detailed_description: str,
    dialogue_track: Mapping[str, Any],
    *,
    clip_index: Optional[int] = None,
) -> List[Dict[str, str]]:
    """
    Post-compile FS-043 §5 #4 verbatim integrity gate: extracts every `<d>[Language] ...</d>`
    block from `detailed_description` and verifies exact 1-to-1 chronological alignment with
    `dialogue_track["lines"]` (exact count, exact language, exact canonicalized spoken_text).
    """
    clip_prefix = f"Clip {clip_index}: " if clip_index is not None else ""
    blocks = validate_dialogue_tags_syntax(
        detailed_description,
        section_name="detailed_description",
        clip_index=clip_index,
    )
    expected_lines = [ln for ln in (dialogue_track.get("lines") or ()) if isinstance(ln, Mapping)]

    if len(blocks) != len(expected_lines):
        mismatch_idx = min(len(blocks), len(expected_lines))
        exp_ln = expected_lines[mismatch_idx] if mismatch_idx < len(expected_lines) else None
        raise FilmsValidationError(
            "DIALOGUE_VERBATIM_MISMATCH",
            (
                f"{clip_prefix}Compiled detailed_description contains {len(blocks)} <d> dialogue block(s), "
                f"but dialogue_track requires exactly {len(expected_lines)} chronological verbatim line(s)."
            ),
            status_code=400,
            details={
                "clip_index": clip_index,
                "expected_count": len(expected_lines),
                "found_count": len(blocks),
                "mismatch_index": mismatch_idx,
                "line_id": exp_ln.get("line_id") if exp_ln else None,
                "expected_language": normalize_voice_language(exp_ln.get("language")) if exp_ln else None,
                "found_language": None,
                "expected_text": canonicalize_dialogue_spoken_text(str(exp_ln.get("spoken_text") or "")) if exp_ln else None,
                "found_text": None,
            },
        )

    verified: List[Dict[str, str]] = []
    for idx, (raw_block, exp_ln) in enumerate(zip(blocks, expected_lines)):
        lm = _DIALOGUE_LANG_PREFIX_RE.match(raw_block)
        assert lm is not None
        found_lang = normalize_voice_language(lm.group(1).strip())
        found_text = canonicalize_dialogue_spoken_text(lm.group(2).strip())
        exp_lang = normalize_voice_language(exp_ln.get("language"))
        exp_text = canonicalize_dialogue_spoken_text(str(exp_ln.get("spoken_text") or ""))
        line_id = str(exp_ln.get("line_id") or f"line_{idx + 1:02d}")
        if found_lang != exp_lang or found_text != exp_text:
            raise FilmsValidationError(
                "DIALOGUE_VERBATIM_MISMATCH",
                (
                    f"{clip_prefix}Dialogue line #{idx + 1} ('{line_id}') failed verbatim integrity check: "
                    f"expected <d>[{exp_lang}] {exp_text}</d>, found <d>[{found_lang}] {found_text}</d>."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "expected_count": len(expected_lines),
                    "found_count": len(blocks),
                    "mismatch_index": idx,
                    "line_id": line_id,
                    "expected_language": exp_lang,
                    "found_language": found_lang,
                    "expected_text": exp_text,
                    "found_text": found_text,
                },
            )
        verified.append(
            {
                "line_id": line_id,
                "language": found_lang,
                "spoken_text": found_text,
            }
        )
    return verified


def validate_dialogue_mode(
    raw: Any,
    *,
    field_label: str = "dialogue_mode",
    allow_none: bool = False,
    default: str = "non_verbal_only",
) -> Optional[str]:
    """
    Strictly validates a dialogue_mode value against `VALID_DIALOGUE_MODES`
    (`"non_verbal_only"`, `"dialogue_allowed"`). Rejects booleans, integers,
    non-strings, empty strings, and unrecognized strings with HTTP 400
    `INVALID_DIALOGUE_MODE` (zero silent coercion).
    """
    if raw is None:
        return None if allow_none else default
    if isinstance(raw, bool) or not isinstance(raw, str):
        raise FilmsValidationError(
            "INVALID_DIALOGUE_MODE",
            f"{field_label} must be a string ({', '.join(VALID_DIALOGUE_MODES)}); "
            f"got {type(raw).__name__} ({raw!r}).",
            status_code=400,
            details={"field": field_label, "value": raw, "valid": list(VALID_DIALOGUE_MODES)},
        )
    norm = raw.strip().lower()
    if norm not in VALID_DIALOGUE_MODES:
        raise FilmsValidationError(
            "INVALID_DIALOGUE_MODE",
            f"Unsupported {field_label} {raw!r}. Valid values: {', '.join(VALID_DIALOGUE_MODES)}.",
            status_code=400,
            details={"field": field_label, "value": raw, "valid": list(VALID_DIALOGUE_MODES)},
        )
    return norm


def resolve_effective_clip_dialogue_mode(
    clip: Mapping[str, Any],
    *,
    episode_dialogue_mode: str = "non_verbal_only",
) -> str:
    """
    Deterministic 4-tier per-clip `dialogue_mode` resolver (FS-031 + FS-043 Part 2):
      0. Locked `clip["dialogue_track"]` (`mode == "voice_studio_locked"`) -> `"dialogue_allowed"` (unconditional)
      1. `>= 1` attached `<Audio 1..3>` voice_references -> `"dialogue_allowed"` (unconditional)
      2. Explicit `clip["dialogue_mode"]` in `VALID_DIALOGUE_MODES` -> honor clip override
      3. Fallback (legacy pre-FS-031 clips lacking per-clip `dialogue_mode`) -> `episode_dialogue_mode`
    """
    ep_dm = validate_dialogue_mode(
        episode_dialogue_mode,
        field_label="episode dialogue_mode",
        default="non_verbal_only",
    ) or "non_verbal_only"
    if isinstance(clip, Mapping):
        if is_dialogue_track_locked(clip.get("dialogue_track")):
            return "dialogue_allowed"
        raw_vm = str(clip.get("voice_mode") or "").strip().lower()
        if raw_vm == "voice_swap" or bool(clip.get("voice_swap")):
            return "dialogue_allowed"
        if raw_vm != "native":
            for _r in clip.get("references") or ():
                if (
                    isinstance(_r, Mapping)
                    and _norm_ref_kind(_r) == "person"
                    and str(_r.get("voice_id") or "").strip()
                    and _r.get("speaking", True) is not False
                ):
                    return "dialogue_allowed"
        raw_voices = clip.get("voice_references")
        if isinstance(raw_voices, (list, tuple)) and len(raw_voices) > 0:
            return "dialogue_allowed"
        if "dialogue_mode" in clip and clip.get("dialogue_mode") is not None:
            return validate_dialogue_mode(
                clip.get("dialogue_mode"),
                field_label="clip dialogue_mode",
            ) or ep_dm
    return ep_dm


def extract_dialogue_blocks(text: str) -> List[str]:
    """Extracts trimmed inner dialogue strings from all well-formed `<d>...</d>` blocks."""
    raw = str(text or "")
    if not raw:
        return []
    out: List[str] = []
    for m in _DIALOGUE_BLOCK_RE.finditer(raw):
        inner = m.group(1).strip()
        if inner:
            out.append(inner)
    return out


def validate_dialogue_tags_syntax(
    text: str,
    *,
    section_name: str = "detailed_description",
    clip_index: Optional[int] = None,
) -> List[str]:
    """
    Validates official MiniMax-H3 `<d>[Language] ...</d>` structural tag integrity:
      - Zero dangling/malformed `<d` tags missing `>` or carrying unsupported attributes
      - Strict balance (zero nested `<d>`, zero stray `</d>`, zero unclosed `<d>`)
      - Non-empty `<d>...</d>` blocks
      - Required leading `[Language]` bracket (e.g. `[English]`, `[Spanish]`, `[Japanese]`;
        rejects `[unclear]` as a language tag) followed by non-empty spoken text
    Raises `FilmsValidationError("INVALID_DIALOGUE_SYNTAX", ..., status_code=400)` on any defect.
    """
    raw = str(text or "")
    prefix = f"Clip {clip_index}: " if clip_index is not None else ""

    dangling = _DIALOGUE_DANGLING_TAG_RE.search(raw)
    if dangling is not None:
        snippet = raw[dangling.start():dangling.start() + 48].splitlines()[0].strip()
        raise FilmsValidationError(
            "INVALID_DIALOGUE_SYNTAX",
            f"{prefix}{section_name}: contains malformed/unclosed dialogue tag near {snippet!r}. "
            "Use exact '<d>[Language] Spoken words.</d>' syntax.",
            status_code=400,
            details={"section": section_name, "clip_index": clip_index, "snippet": snippet},
        )

    depth = 0
    open_end = -1
    spans: List[Tuple[int, int]] = []
    for m in _DIALOGUE_CANON_TAG_TOKEN_RE.finditer(raw):
        is_close = bool(m.group(1))
        attr_tail = (m.group(2) or "").strip()
        if attr_tail:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_SYNTAX",
                f"{prefix}{section_name}: dialogue tag {m.group(0)!r} must not include attributes; "
                "use exact '<d>[Language] ...</d>' tags.",
                status_code=400,
                details={"section": section_name, "clip_index": clip_index, "tag": m.group(0)},
            )
        if not is_close:
            if depth > 0:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_SYNTAX",
                    f"{prefix}{section_name}: contains nested `<d>` tag. Close each `<d>[Language] ...</d>` block before opening another.",
                    status_code=400,
                    details={"section": section_name, "clip_index": clip_index},
                )
            depth = 1
            open_end = m.end()
        else:
            if depth == 0:
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_SYNTAX",
                    f"{prefix}{section_name}: contains unmatched closing `</d>` tag without a matching `<d>` opening tag. "
                    "Use exact '<d>[Language] ...</d>' syntax.",
                    status_code=400,
                    details={"section": section_name, "clip_index": clip_index},
                )
            depth = 0
            spans.append((open_end, m.start()))

    if depth != 0:
        raise FilmsValidationError(
            "INVALID_DIALOGUE_SYNTAX",
            f"{prefix}{section_name}: contains an unclosed `<d>` tag missing its closing `</d>`. "
            "Use exact '<d>[Language] ...</d>' syntax.",
            status_code=400,
            details={"section": section_name, "clip_index": clip_index},
        )

    validated_blocks: List[str] = []
    for s_idx, e_idx in spans:
        inner = raw[s_idx:e_idx].strip()
        if not inner:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_SYNTAX",
                f"{prefix}{section_name}: contains an empty `<d></d>` dialogue block. "
                "Provide '<d>[Language] Spoken words.</d>' or remove the empty tag.",
                status_code=400,
                details={"section": section_name, "clip_index": clip_index},
            )
        lm = _DIALOGUE_LANG_PREFIX_RE.match(inner)
        if lm is None:
            raise FilmsValidationError(
                "INVALID_DIALOGUE_SYNTAX",
                f"{prefix}{section_name}: dialogue block '<d>{inner}</d>' is missing the required leading `[Language]` bracket; "
                f"use '<d>[English] {inner}</d>'.",
                status_code=400,
                details={"section": section_name, "clip_index": clip_index, "block": inner},
            )
        lang_str = lm.group(1).strip()
        spoken_body = lm.group(2).strip()
        if not _VALID_LANG_NAME_RE.match(lang_str) or lang_str.lower() == "unclear":
            raise FilmsValidationError(
                "INVALID_DIALOGUE_SYNTAX",
                f"{prefix}{section_name}: invalid dialogue language bracket '[{lang_str}]' inside `<d>...</d>`. "
                "Lead with a valid language name such as '[English]', '[Spanish]', or '[Japanese]'.",
                status_code=400,
                details={"section": section_name, "clip_index": clip_index, "language": lang_str},
            )
        if not spoken_body or not re.search(r"[^\W_]|\[unclear\]", spoken_body, flags=re.IGNORECASE | re.UNICODE):
            raise FilmsValidationError(
                "INVALID_DIALOGUE_SYNTAX",
                f"{prefix}{section_name}: dialogue block '<d>{inner}</d>' has no spoken words after '[{lang_str}]'. "
                "Use '<d>[Language] Spoken words.</d>'.",
                status_code=400,
                details={"section": section_name, "clip_index": clip_index, "block": inner},
            )
        validated_blocks.append(inner)
    return validated_blocks


def normalize_voice_language(raw_lang: Any) -> str:
    val = str(raw_lang or "").strip()
    if not val or val.lower() == "auto":
        return "English"
    low = val.lower()
    for canon in SUPPORTED_VOICE_LANGUAGES:
        if canon.lower() == low:
            return canon
    return val[:32]


def clean_voice_label(ref: Mapping[str, Any], *, fallback: str = "voice") -> str:
    """Derives a clean human-readable voice reference label (e.g. 'duke raspy' or 'Sir Galahad')."""
    explicit = str(ref.get("voice_label") or "").strip()
    if explicit:
        return explicit
    display_name = str(ref.get("display_name") or "").strip()
    if display_name:
        return display_name
    raw_label = str(ref.get("label") or "").strip()
    if raw_label and not re.fullmatch(r"(?:voice|audio)\s*\d+", raw_label, flags=re.IGNORECASE):
        return raw_label

    obj_path = str(ref.get("object_path") or "").strip()
    if not obj_path:
        gcs_uri = str(ref.get("gcs_uri") or "").strip()
        if gcs_uri.startswith("gs://") and "/" in gcs_uri[5:]:
            obj_path = gcs_uri[5:].split("/", 1)[1].strip()
    m_struct = _STRUCTURED_VOICE_MASTER_RE.fullmatch(obj_path) if obj_path else None
    if m_struct is not None:
        humanized = _humanize_voice_slug(m_struct.group(1))
        if humanized:
            return humanized

    fname = os.path.basename(str(ref.get("drive_name") or ref.get("name") or "")).strip()
    raw_voice_id = str(ref.get("voice_id") or "").strip()
    if fname.lower() == "master_ref.wav" and raw_voice_id:
        humanized = _humanize_voice_slug(raw_voice_id)
        if humanized:
            return humanized
    if fname:
        stem = os.path.splitext(fname)[0]
        cleaned = re.sub(r"[_\-]+", " ", stem)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if cleaned:
            return cleaned
    return fallback


def normalize_voice_references(
    raw_voices: Sequence[Mapping[str, Any]],
    *,
    visual_references: Sequence[Mapping[str, Any]] = (),
) -> List[Dict[str, Any]]:
    """
    Normalizes and validates `0..3` clip voice references (`<Audio 1..M>`) with deterministic
    contiguous `audio_slot` (`1..M`) and global speaker IDs (`S1..SM`), enforcing MiniMax-H3's
    `<= 3` voice ceiling, `<= 12` mixed reference ceiling, and `<= 15s` combined duration budget.
    """
    voice_list = [dict(v) for v in (raw_voices or []) if isinstance(v, Mapping)]
    if len(voice_list) > MAX_VOICE_REFS_PER_CLIP:
        raise FilmsValidationError(
            "REF_CONTEXT_OVERFLOW",
            f"Clip has {len(voice_list)} voice references, exceeding MiniMax-H3's ceiling of {MAX_VOICE_REFS_PER_CLIP}.",
            status_code=400,
        )
    if visual_references and (len(visual_references) + len(voice_list) > MAX_MIXED_REFS_PER_CLIP):
        raise FilmsValidationError(
            "REF_CONTEXT_OVERFLOW",
            (
                f"Clip has {len(visual_references)} visual + {len(voice_list)} voice references "
                f"({len(visual_references) + len(voice_list)} total), exceeding MiniMax-H3's mixed ceiling of {MAX_MIXED_REFS_PER_CLIP}."
            ),
            status_code=400,
        )

    layout = compute_visual_slot_layout(visual_references)
    person_slots_by_fid: Dict[str, int] = {}
    person_slots: List[int] = []
    valid_subject_slots: set[int] = set()
    for entry in layout["entries"]:
        subj_slot = entry["subject_slot"]
        if subj_slot is None:
            continue
        valid_subject_slots.add(subj_slot)
        ref = entry["ref"]
        rk = str(ref.get("kind") or "").strip().lower()
        rc = str(ref.get("category") or "").strip().lower()
        if rk == "person" or rc == "people":
            person_slots.append(subj_slot)
            for key_cand in (ref.get("object_path"), ref.get("id"), ref.get("drive_file_id")):
                rfid = str(key_cand or "").strip()
                if rfid:
                    person_slots_by_fid[rfid] = subj_slot

    used_person_slots: set[int] = set()
    total_dur = 0.0
    out: List[Dict[str, Any]] = []
    for slot_idx, v in enumerate(voice_list, start=1):
        validate_voice_no_retention_override(v, slot_label=f"Voice reference #{slot_idx}")
        coords = _extract_canonical_ref_coords(
            v,
            default_gcs_prefix="refs/voices",
            default_drive_rel_prefix="PLATODOOM_FILMS_REFS/voices",
        )
        fid = coords["id"]
        fname = coords["name"]
        if not fid and not fname:
            raise FilmsValidationError(
                "MISSING_ASSET",
                f"Voice reference #{slot_idx} is missing object_path/id and filename.",
                status_code=400,
            )
        raw_dur = v.get("duration_sec")
        dur_val: Optional[float] = None
        if raw_dur is not None and raw_dur != "":
            try:
                dur_f = float(raw_dur)
                if dur_f > 0:
                    dur_val = round(dur_f, 2)
                    if dur_val < (MIN_VOICE_DURATION_SEC - VOICE_DURATION_TOLERANCE_SEC) or dur_val > (
                        MAX_VOICE_DURATION_SEC + VOICE_DURATION_TOLERANCE_SEC
                    ):
                        raise FilmsValidationError(
                            "INVALID_VOICE_DURATION",
                            (
                                f"Voice reference '{fname or fid}' is {dur_val:.2f}s. "
                                f"MiniMax-H3 requires each voice sample to be {MIN_VOICE_DURATION_SEC:.0f}–{MAX_VOICE_DURATION_SEC:.0f}s."
                            ),
                            status_code=400,
                            details={"duration_sec": dur_val, "min_sec": MIN_VOICE_DURATION_SEC, "max_sec": MAX_VOICE_DURATION_SEC},
                        )
                    total_dur += dur_val
            except FilmsValidationError:
                raise
            except (TypeError, ValueError):
                dur_val = None

        raw_role = str(v.get("target_role") or "").strip().lower()
        target_fid = str(v.get("target_subject_id") or "").strip()
        raw_target_slot = v.get("target_subject_slot")
        target_slot: Optional[int] = None

        if raw_role == "narrator":
            target_role = "narrator"
            target_slot = None
        else:
            if target_fid and target_fid in person_slots_by_fid:
                target_slot = person_slots_by_fid[target_fid]
            elif raw_target_slot is not None and str(raw_target_slot).strip() != "":
                try:
                    cand_slot = int(raw_target_slot)
                    if (not visual_references) or (cand_slot in valid_subject_slots):
                        target_slot = cand_slot
                except (TypeError, ValueError):
                    target_slot = None
            if target_slot is None and person_slots:
                unbound = [ps for ps in person_slots if ps not in used_person_slots]
                target_slot = unbound[0] if unbound else person_slots[min(slot_idx - 1, len(person_slots) - 1)]
            if target_slot is not None:
                target_role = "subject"
                used_person_slots.add(target_slot)
            else:
                target_role = "narrator"

        vlbl = clean_voice_label(v, fallback=f"voice {slot_idx}")
        lang = normalize_voice_language(v.get("language"))
        raw_spk = str(v.get("speaker_id") or "").strip().upper()
        spk_id = raw_spk if re.fullmatch(r"S[1-9]\d*", raw_spk) else f"S{slot_idx}"
        entry: Dict[str, Any] = {
            "audio_slot": slot_idx,
            "voice_id": str(v.get("voice_id") or f"voice_{slot_idx}"),
            "speaker_id": spk_id,
            "kind": "voice",
            "category": "voices",
            "label": str(v.get("label") or vlbl),
            "voice_label": vlbl,
            "id": coords["id"],
            "name": coords["name"],
            "object_path": coords["object_path"],
            "gcs_uri": coords["gcs_uri"],
            "generation": coords["generation"],
            "drive_file_id": coords["drive_file_id"],
            "drive_name": coords["drive_name"],
            "drive_rel_path": coords["drive_rel_path"],
            "size_bytes": int(v.get("size_bytes") or 0),
            "duration_sec": dur_val,
            "target_role": target_role,
            "target_subject_slot": target_slot,
            "target_subject_id": target_fid or None,
            "language": lang,
        }
        out.append(entry)

    if total_dur > (MAX_TOTAL_VOICE_DURATION_SEC + VOICE_DURATION_TOLERANCE_SEC):
        raise FilmsValidationError(
            "VOICE_DURATION_EXCEEDED",
            (
                f"Combined voice reference duration ({total_dur:.2f}s across {len(out)} clip(s)) exceeds "
                f"MiniMax-H3's {MAX_TOTAL_VOICE_DURATION_SEC:.0f}s total reference audio ceiling."
            ),
            status_code=400,
            details={"total_duration_sec": round(total_dur, 2), "max_total_sec": MAX_TOTAL_VOICE_DURATION_SEC},
        )
    return out


def clean_asset_label(ref: Mapping[str, Any], *, fallback_kind: str = "object") -> str:
    """Derives a clean human-readable asset label (e.g. 'rpg launcher') for Ref2VA binding."""
    explicit = str(ref.get("asset_label") or "").strip()
    if explicit:
        return explicit
    raw_label = str(ref.get("label") or "").strip()
    if raw_label and not re.fullmatch(r"(?:subject|set|item|ref|picture)\s*\d+", raw_label, flags=re.IGNORECASE):
        return raw_label
    fname = os.path.basename(str(ref.get("drive_name") or ref.get("name") or "")).strip()
    if fname:
        stem = os.path.splitext(fname)[0]
        cleaned = re.sub(r"[_\-]+", " ", stem)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if cleaned:
            return cleaned
    return fallback_kind


def strip_canned_soundscape_suffix(text: str) -> str:
    """Removes the deprecated canned speech-ban boilerplate sentence from soundscape prose."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    cleaned = _CANNED_SOUNDSCAPE_RE.sub(" ", raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ;,.")
    if cleaned and cleaned[-1] not in ".!?":
        cleaned = cleaned + "."
    return cleaned


def is_ref2va_prompt(prompt: str) -> bool:
    """Returns True when `prompt` uses the 6-section MiniMax-H3 Ref2VA header layout."""
    text = str(prompt or "").lstrip()
    if not text:
        return False
    if text.startswith("subject_definitions:"):
        return True
    lines = [ln.strip() for ln in text.splitlines()]
    return all(any(ln == h or ln.startswith(h + " ") for ln in lines) for h in REF2VA_SECTION_HEADERS)


def parse_ref2va_sections(prompt: str) -> Dict[str, str]:
    """
    Strictly parses the 6 canonical lowercase MiniMax-H3 `Ref2VA` sections in exact order.
    Raises `FilmsValidationError("INVALID_REF2VA_SCHEMA", status_code=400)` if any header
    is missing, duplicated, out of order, or has an empty body.
    """
    raw = str(prompt or "")
    if not raw.strip():
        raise FilmsValidationError(
            "INVALID_REF2VA_SCHEMA",
            "Ref2VA prompt is empty; expected 6 lowercase sections in canonical order.",
            status_code=400,
        )

    header_set = set(REF2VA_SECTION_HEADERS)
    seen_order: List[str] = []
    buckets: Dict[str, List[str]] = {}
    current_hdr: Optional[str] = None

    for line in raw.splitlines():
        stripped = line.strip()
        matched_hdr: Optional[str] = None
        trailing_val = ""
        for hdr in REF2VA_SECTION_HEADERS:
            if stripped == hdr:
                matched_hdr = hdr
                trailing_val = ""
                break
            if stripped.startswith(hdr) and (len(stripped) > len(hdr) and stripped[len(hdr)].isspace()):
                matched_hdr = hdr
                trailing_val = stripped[len(hdr):].strip()
                break
        if matched_hdr is not None:
            if matched_hdr in buckets:
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"Duplicate Ref2VA section header '{matched_hdr}'.",
                    status_code=400,
                    details={"duplicate_header": matched_hdr},
                )
            seen_order.append(matched_hdr)
            buckets[matched_hdr] = [trailing_val] if trailing_val else []
            current_hdr = matched_hdr
        elif current_hdr is not None:
            buckets[current_hdr].append(line)
        elif stripped:
            # Unexpected non-blank preamble before `subject_definitions:`
            if stripped.split()[0].lower() in header_set:
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"Ref2VA header '{stripped}' must use exact lowercase syntax in canonical order.",
                    status_code=400,
                )

    if tuple(seen_order) != REF2VA_SECTION_HEADERS:
        missing = [h for h in REF2VA_SECTION_HEADERS if h not in seen_order]
        raise FilmsValidationError(
            "INVALID_REF2VA_SCHEMA",
            f"Ref2VA prompt must contain exact lowercase headers in order {list(REF2VA_SECTION_HEADERS)}; "
            f"got {seen_order} (missing={missing}).",
            status_code=400,
            details={"expected": list(REF2VA_SECTION_HEADERS), "found": seen_order, "missing": missing},
        )

    sections: Dict[str, str] = {}
    for hdr in REF2VA_SECTION_HEADERS:
        key = hdr.rstrip(":")
        body = "\n".join(buckets[hdr]).strip()
        if not body:
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                f"Ref2VA section '{hdr}' cannot be empty.",
                status_code=400,
                details={"empty_section": hdr},
            )
        sections[key] = body
    return sections


def _norm_ref_kind(ref: Mapping[str, Any]) -> str:
    raw_k = str(ref.get("kind") or "").strip().lower()
    cat = str(ref.get("category") or "").strip().lower()
    obj_path = str(ref.get("object_path") or ref.get("gcs_object_path") or ref.get("drive_rel_path") or "").strip().lower()
    if raw_k == "style" or cat == "styles" or "/styles/" in obj_path or obj_path.startswith("refs/styles/"):
        return "style"
    if raw_k in ("person", "weapon", "prop", "vehicle", "set"):
        return raw_k
    sub = str(ref.get("asset_subfolder") or "").strip().lower()
    if cat == "people" or "/people/" in obj_path or obj_path.startswith("refs/people/"):
        return "person"
    if cat == "assets" or sub in ASSET_SUBFOLDER_TO_KIND or "/assets/" in obj_path:
        return ASSET_SUBFOLDER_TO_KIND.get(sub, "prop")
    return "set"


def _flatten_section_lines(raw_val: Any) -> List[str]:
    if raw_val is None:
        return []
    if isinstance(raw_val, str):
        return [ln.strip() for ln in raw_val.splitlines() if ln.strip()]
    if isinstance(raw_val, Mapping):
        out: List[str] = []
        for k, v in raw_val.items():
            line = str(v or "").strip()
            if not line:
                continue
            k_str = str(k).strip()
            if k_str and k_str.lower() not in line.lower():
                out.append(f"{k_str}: {line}")
            else:
                out.append(line)
        return out
    if isinstance(raw_val, (list, tuple)):
        out = []
        for entry in raw_val:
            if isinstance(entry, str) and entry.strip():
                out.extend([ln.strip() for ln in entry.splitlines() if ln.strip()])
            elif isinstance(entry, Mapping):
                txt = str(entry.get("line") or entry.get("text") or entry.get("definition") or "").strip()
                if txt:
                    out.append(txt)
        return out
    return []


def _default_retention_explanation(
    kind: str,
    prov_info: Mapping[str, Any],
    is_stylized: bool,
    *,
    marker: Optional[str] = None,
    frame_role: str = "reference",
) -> str:
    eff_marker = str(marker or prov_info.get("recommended_marker") or "fully_preserved").strip().lower()
    return build_default_retention_explanation(
        kind,
        eff_marker,
        prov_info,
        is_stylized,
        frame_role=frame_role,
    )


_RETENTION_MARKER_RE = re.compile(
    r"\b(fully_preserved|partially_preserved|attribute_transfer|weak_reference)\b",
    re.IGNORECASE,
)
_LEADING_MARKER_TOKEN_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_]*)\b(.*)$", re.DOTALL)


def _parse_retention_analysis_line(line: str) -> Dict[str, Any]:
    """
    Strict leading-token parser for a `retention_analysis:` line.
    Splits on the first `:` so markers mentioned inside the prose explanation never
    mask or spoof the leading MiniMax-H3 relationship marker immediately after `:`.
    """
    text = str(line or "").strip()
    if ":" not in text:
        return {
            "has_colon": False,
            "head_part": text,
            "tail_part": "",
            "scope_str": "",
            "raw_marker": "",
            "after_marker": "",
            "has_dash_explanation": False,
            "explanation": "",
        }
    head_part, tail_part = text.split(":", 1)
    head_part = head_part.strip()
    tail_part = tail_part.strip()
    scope_str = ""
    scope_match = re.search(r"\(([^)]+)\)", head_part)
    if scope_match and _SHOT_MARKER_RE.search(scope_match.group(1)):
        scope_str = scope_match.group(1).strip()

    raw_marker = ""
    after_marker = tail_part
    m_tok = _LEADING_MARKER_TOKEN_RE.match(tail_part)
    if m_tok:
        raw_marker = m_tok.group(1).strip().lower()
        after_marker = m_tok.group(2).strip()

    has_dash_explanation = False
    explanation = ""
    m_dash = re.match(r"^[\-\u2013\u2014]\s*(.+)$", after_marker)
    if m_dash:
        cand_expl = m_dash.group(1).strip()
        if cand_expl.strip(" .!?,;:-\u2013\u2014"):
            has_dash_explanation = True
            explanation = cand_expl

    return {
        "has_colon": True,
        "head_part": head_part,
        "tail_part": tail_part,
        "scope_str": scope_str,
        "raw_marker": raw_marker,
        "after_marker": after_marker,
        "has_dash_explanation": has_dash_explanation,
        "explanation": explanation,
    }


def format_ref2va_prompt(
    *,
    detailed_description: str,
    overall_soundscape: str,
    references: Sequence[Mapping[str, Any]],
    voice_references: Sequence[Mapping[str, Any]] = (),
    summary: str = "",
    render_profile: Optional[Mapping[str, Any]] = None,
    music_mode: str = "external_bed_only",
    non_diegetic_music: str = "N/A",
    subject_definitions: Optional[Union[Sequence[Any], Mapping[Any, Any], str]] = None,
    retention_analysis: Optional[Union[Sequence[Any], Mapping[Any, Any], str]] = None,
    style_opening: str = "",
    visual_style: Optional[Mapping[str, Any]] = None,
    chain_from_previous: bool = False,
    visible_duration_sec: Optional[float] = None,
    auto_anchor_missing_subjects: bool = True,
    dialogue_track: Optional[Mapping[str, Any]] = None,
    voice_mode: str = "native",
    dialogue_mode: Optional[str] = None,
) -> str:
    """
    Thin structural 6-section MiniMax-H3 `Ref2VA` prompt assembler.
    Supports independent `<Picture 1..K>` vs `<Subject 1..S>` numbering (normal references
    get sequential `<Subject 1..S>` citing `<Picture k>`, pinned keyframes `start_frame` /
    `middle_frame` / `end_frame` stand alone as `<Picture k>` with zero `<Subject>` wrapper),
    dynamic `summary:` task-type tags (`video continuation`, `reference generation`,
    `keyframe completion`, `audio reference`), strictly appearance-neutral subject defaults,
    official retention markers + explanations, conditional `r34l1sm` trigger injection ONLY
    when `use_realism_lora=True` on non-talking clips (unconditionally suppressed on talking,
    Voice-Swap, and Precision-Override clips), and `non_diegetic_music: N/A` lock.
    """
    refs_list = [dict(r) for r in (references or []) if isinstance(r, Mapping)]
    if not (1 <= len(refs_list) <= MAX_REFS_PER_CLIP):
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Ref2VA formatting requires 1..{MAX_REFS_PER_CLIP} references; got {len(refs_list)}.",
            status_code=400,
        )
    layout = compute_visual_slot_layout(refs_list)
    dialogue_locked = is_dialogue_track_locked(dialogue_track)
    eff_voice_mode = validate_clip_voice_mode(voice_mode, default="native") or "native"
    if dialogue_locked:
        eff_voice_mode = "precision_override"
    forbid_audio_tokens = dialogue_locked or eff_voice_mode in ("voice_swap", "precision_override")
    if forbid_audio_tokens:
        voices_list: List[Dict[str, Any]] = []
        has_voices = False
        # Fail fast if any leaked `<Audio N>` token appears in any raw section on Voice-Swap or Precision-Override clips
        for _sec_lbl, _raw_val in (
            ("subject_definitions", "\n".join(_flatten_section_lines(subject_definitions))),
            ("summary", str(summary or "")),
            ("retention_analysis", "\n".join(_flatten_section_lines(retention_analysis))),
            ("style_opening", str(style_opening or "")),
            ("detailed_description", str(detailed_description or "")),
            ("overall_soundscape", str(overall_soundscape or "")),
            ("non_diegetic_music", str(non_diegetic_music or "")),
        ):
            _am_leak = _AUDIO_TOKEN_RE.search(_raw_val)
            if _am_leak is not None:
                mode_lbl = "Voice-Swap" if eff_voice_mode == "voice_swap" else "Dialogue-locked"
                raise FilmsValidationError(
                    "INVALID_AUDIO_SLOT",
                    (
                        f"{mode_lbl} clip forbids legacy <Audio {int(_am_leak.group(1))}> references "
                        f"(found in {_sec_lbl}:). Emit 0 <Audio N> references."
                    ),
                    status_code=400,
                    details={"audio_slot": int(_am_leak.group(1)), "voice_count": 0, "section": _sec_lbl},
                )
    else:
        voices_list = normalize_voice_references(voice_references, visual_references=refs_list) if voice_references else []
        has_voices = len(voices_list) > 0

    style_subject_slots = list(layout["style_subject_slots"])
    eff_visual_style = resolve_visual_style(
        episode_style=visual_style,
        has_style_reference=bool(style_subject_slots),
        style_ref_slots=style_subject_slots,
    )
    is_stylized = bool(eff_visual_style.get("is_stylized"))

    ret_info_by_pic: Dict[int, Dict[str, Any]] = {}
    for entry in layout["entries"]:
        pic_slot = entry["picture_slot"]
        ref = entry["ref"]
        validate_visual_retention_mode(
            ref.get("retention_mode"),
            field_label=f"Visual reference #{pic_slot} retention_mode",
        )
        ret_info_by_pic[pic_slot] = resolve_effective_visual_retention(ref, eff_visual_style)

    is_talking_clip = bool(
        dialogue_locked
        or eff_voice_mode in ("voice_swap", "precision_override")
        or has_voices
        or str(dialogue_mode or "").strip().lower() == "dialogue_allowed"
        or _DIALOGUE_TAG_RE.search(str(detailed_description or ""))
    )
    if is_talking_clip:
        use_realism = False
    elif isinstance(render_profile, Mapping):
        wf = str(render_profile.get("workflow_mode") or "").strip().lower()
        use_realism = (
            False
            if wf in ("draft_turbo_8step", "draft_turbo_4step", "final_base_zero_lora")
            else bool(render_profile.get("use_realism_lora", True))
        )
    else:
        default_rp_uses_realism = bool(
            RENDER_PROFILE_REGISTRY.get(DEFAULT_RENDER_PROFILE_ID, {}).get("use_realism_lora", False)
        )
        use_realism = (not is_stylized) and default_rp_uses_realism

    max_pic_slot = layout["pic_count"]
    max_subj_slot = layout["subject_count"]
    max_audio_slot = len(voices_list)
    keyframe_slots_set = layout["keyframe_slots_set"]
    pic_to_subject = layout["pic_to_subject"]
    subject_to_pic = layout["subject_to_pic"]

    def _convert_picture_token_for_scene(match: re.Match[str]) -> str:
        k = int(match.group(1))
        if k in keyframe_slots_set:
            return f"<Picture {k}>"
        if k in pic_to_subject:
            return f"<Subject {pic_to_subject[k]}>"
        return "another character"

    def _clamp_or_format_subject_slot(match: re.Match[str]) -> str:
        n = int(match.group(1))
        if 1 <= n <= max_subj_slot:
            return f"<Subject {n}>"
        return "another character"

    def _clamp_or_format_audio_slot(match: re.Match[str]) -> str:
        n = int(match.group(1))
        if 1 <= n <= max_audio_slot:
            return f"<Audio {n}>"
        return ""

    def _to_subject_tokens(text_in: str, *, preserve_newlines: bool = False) -> str:
        t = str(text_in or "").strip()
        if not t:
            return ""
        t = _PICTURE_TOKEN_RE.sub(_convert_picture_token_for_scene, t)
        t = _ANGLE_SUBJECT_RE.sub(_clamp_or_format_subject_slot, t)
        t = _BARE_SUBJECT_RE.sub(_clamp_or_format_subject_slot, t)
        if max_audio_slot > 0:
            t = _AUDIO_TOKEN_RE.sub(_clamp_or_format_audio_slot, t)
        set_subj_slots = [
            e["subject_slot"]
            for e in layout["entries"]
            if e["subject_slot"] is not None and e["kind"] == "set"
        ]
        item_subj_slots = [
            e["subject_slot"]
            for e in layout["entries"]
            if e["subject_slot"] is not None and e["kind"] in ("weapon", "prop", "vehicle")
        ]
        if set_subj_slots:
            def _sub_set(m: re.Match[str]) -> str:
                n = int(m.group(1))
                slot = set_subj_slots[n - 1] if 1 <= n <= len(set_subj_slots) else set_subj_slots[0]
                return f"<Subject {slot}>"
            t = _ANGLE_SET_RE.sub(_sub_set, t)
            t = _BARE_SET_UNDERSCORE_RE.sub(_sub_set, t)
        if item_subj_slots:
            def _sub_item(m: re.Match[str]) -> str:
                n = int(m.group(1))
                slot = item_subj_slots[n - 1] if 1 <= n <= len(item_subj_slots) else item_subj_slots[0]
                return f"<Subject {slot}>"
            t = _ANGLE_ITEM_RE.sub(_sub_item, t)
            t = _BARE_ITEM_UNDERSCORE_RE.sub(_sub_item, t)
        if preserve_newlines:
            lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in t.splitlines()]
            return "\n".join(ln for ln in lines if ln).strip()
        return re.sub(r"[ \t]{2,}", " ", t).strip()

    desc_raw = _to_subject_tokens(detailed_description, preserve_newlines=True)

    # Deterministically normalize spacing/decorative marks & terminal punctuation ONLY on valid
    # `<d>[Language] ...</d>` blocks (leave malformed `<d>` blocks untouched so validate_ref2va_prompt
    # fails fast with INVALID_DIALOGUE_SYNTAX instead of silently repairing broken syntax).
    def _normalize_valid_dialogue_block(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        if not inner:
            return match.group(0)
        lm = _DIALOGUE_LANG_PREFIX_RE.match(inner)
        if lm is None:
            return match.group(0)
        lang_str = lm.group(1).strip()
        if not _VALID_LANG_NAME_RE.match(lang_str) or lang_str.lower() == "unclear":
            return match.group(0)
        body = lm.group(2).strip()
        if not body:
            return match.group(0)
        body = _DIALOGUE_DECORATIVE_RE.sub("", body)
        body = re.sub(r"\s+", " ", body).strip()
        if not body:
            return match.group(0)
        if not re.search(r'[.!?…\u3002\uff1f\uff01]["\'\u201d\u2019]*$', body):
            body = (
                re.sub(r'(["\'\u201d\u2019]+)$', r'.\1', body)
                if re.search(r'["\'\u201d\u2019]+$', body)
                else (body + ".")
            )
        return f"<d>[{lang_str}] {body}</d>"

    desc_raw = _DIALOGUE_BLOCK_RE.sub(_normalize_valid_dialogue_block, desc_raw)
    # Strip leading legacy `r34l1sm.` prefix from detailed_description (trigger belongs in summary: only)
    desc_raw = re.sub(r"^\s*r34l1sm\b[\.,:\s]*", "", desc_raw, flags=re.IGNORECASE).strip()
    if not use_realism:
        desc_raw = re.sub(r"\br34l1sm\b[\.,:\s]*", "", desc_raw, flags=re.IGNORECASE).strip()

    # Separate pre-[Shot 1] style opening line from chronological [Shot 1..N] prose
    eff_style_opening = _to_subject_tokens(style_opening)
    eff_style_opening = re.sub(r"^\s*\[Shot\s+\d+\]\s*", "", eff_style_opening, flags=re.IGNORECASE).strip()
    eff_style_opening = re.sub(r"\br34l1sm\b[\.,:\s]*", "", eff_style_opening, flags=re.IGNORECASE).strip()
    eff_style_opening = re.sub(r"\s*\n+\s*", " ", eff_style_opening).strip()

    shots_body = desc_raw
    first_shot_match = _SHOT_MARKER_RE.search(shots_body)
    if first_shot_match is not None:
        pre_shot = shots_body[:first_shot_match.start()].strip()
        post_shot = shots_body[first_shot_match.start():].strip()
        if pre_shot and not eff_style_opening:
            eff_style_opening = re.sub(r"\s*\n+\s*", " ", pre_shot).strip()
        shots_body = post_shot
    if not eff_style_opening:
        eff_style_opening = build_default_style_opening(eff_visual_style, style_ref_slots=style_subject_slots)
    if not use_realism:
        eff_style_opening = re.sub(r"\br34l1sm\b[\.,:\s]*", "", eff_style_opening, flags=re.IGNORECASE).strip()

    if not shots_body:
        shots_body = (
            "[Shot 1] Medium-wide dynamic framing capturing the physical action clearly in frame."
            if is_stylized
            else "[Shot 1] Candid handheld view capturing the physical action in frame."
        )
    elif not _SHOT_MARKER_RE.search(shots_body):
        shots_body = f"[Shot 1] {shots_body}"

    # Zero-ghost safety net for pinned keyframes in detailed_description: ensure every pinned <Picture k>
    # has an official MiniMax-H3 anchor phrase in `shots_body` if not already cited there.
    for entry in layout["entries"]:
        if entry["subject_slot"] is not None:
            continue
        k = entry["picture_slot"]
        role = entry["frame_role"]
        pic_pat = re.compile(rf"<\s*Picture\s+{k}\s*>", flags=re.IGNORECASE)
        if not pic_pat.search(shots_body):
            if role == "start_frame":
                m_s1 = re.match(r"^(\[Shot\s+1\][ \t]*)", shots_body, flags=re.IGNORECASE)
                if m_s1:
                    rest = shots_body[m_s1.end():].strip()
                    shots_body = f"{m_s1.group(1)}Opening cleanly, the shot begins from <Picture {k}>. {rest}".strip()
                else:
                    shots_body = f"Opening cleanly, the shot begins from <Picture {k}>. {shots_body}".strip()
            elif role == "middle_frame":
                t_val = entry.get("keyframe_time_sec")
                t_clause = f" at {float(t_val):.1f}s" if t_val is not None else ""
                shots_body = shots_body.rstrip() + f" Midway through{t_clause}, the shot's keyframe corresponds to <Picture {k}>."
            elif role == "end_frame":
                shots_body = shots_body.rstrip() + f" At the conclusion, the shot ends on <Picture {k}>."

    desc_body = f"{eff_style_opening}\n{shots_body}"

    # Detect all [Shot k] markers present in shots_body for retention_analysis defaults
    shot_nums = sorted({int(m.group(1)) for m in _SHOT_MARKER_RE.finditer(shots_body)}) or [1]
    shot_list_str = ", ".join(f"[Shot {n}]" for n in shot_nums)
    last_shot_num = shot_nums[-1]

    summary_clean = _to_subject_tokens(summary)
    summary_clean = _SUMMARY_TASK_PREFIX_RE.sub("", summary_clean).strip()
    summary_clean = re.sub(r"\br34l1sm\b[\.,:\s]*", "", summary_clean, flags=re.IGNORECASE).strip()
    if not summary_clean:
        plain_desc = re.sub(r"^\s*\[Shot\s+\d+\]\s*", "", shots_body, flags=re.IGNORECASE).strip()
        plain_desc = re.sub(r"<\s*d\b[^>]*>.*?<\s*/\s*d\s*>", " ", plain_desc, flags=re.IGNORECASE | re.DOTALL)
        plain_desc = _DIALOGUE_TAG_RE.sub(" ", plain_desc)
        plain_desc = re.sub(r"\s+([.,;:!?])", r"\1", plain_desc)
        plain_desc = re.sub(r"\s+", " ", plain_desc).strip()
        first_sentence = re.split(r"(?<=[.!?])\s+", plain_desc, maxsplit=1)[0].strip()
        summary_clean = first_sentence or plain_desc

    # Auto-anchor missing `<Subject 1..S>` into summary ONLY when `auto_anchor_missing_subjects=True`
    # (e.g., Verbatim mode or direct utility formatting). LLM-compiled runs pass `False` so dropped
    # or collided references fail fast with `GHOST_REFERENCE_IMAGE` instead of being silently masked.
    combined_scene_text = f"{summary_clean}\n{desc_body}"
    if auto_anchor_missing_subjects:
        for entry in layout["entries"]:
            s_slot = entry["subject_slot"]
            pic_slot = entry["picture_slot"]
            ref = entry["ref"]
            if s_slot is None:
                continue
            pat = re.compile(rf"<\s*Subject\s+{s_slot}\s*>", flags=re.IGNORECASE)
            if not pat.search(combined_scene_text):
                kind = entry["kind"]
                locked_marker = ret_info_by_pic[pic_slot]["locked_marker"]
                if locked_marker == "attribute_transfer":
                    if kind == "style":
                        suffix = f" Rendered in the visual style of <Subject {s_slot}>."
                    else:
                        suffix = f" Rendered with visual attributes transferred from <Subject {s_slot}>."
                elif locked_marker == "weak_reference":
                    suffix = f" Loosely inspired by the mood and composition of <Subject {s_slot}>."
                elif kind == "style":
                    suffix = f" Rendered with visual style cues from <Subject {s_slot}>."
                elif kind == "set":
                    suffix = f" Set inside <Subject {s_slot}>."
                elif kind in ("weapon", "prop", "vehicle"):
                    albl = clean_asset_label(ref, fallback_kind=kind)
                    suffix = f" Featuring <Subject {s_slot}> ({albl}) in the action."
                else:
                    suffix = f" With <Subject {s_slot}> in frame."
                summary_clean = (summary_clean.rstrip(". ") + "." + suffix).strip()
                combined_scene_text = f"{summary_clean}\n{desc_body}"

    # Ensure every attached voice reference `<Audio 1..M>` is cited in summary or detailed_description (0 ghost voices)
    for v in voices_list:
        aslot = int(v["audio_slot"])
        apat = re.compile(rf"<\s*Audio\s+{aslot}\s*>", flags=re.IGNORECASE)
        if not apat.search(combined_scene_text):
            if v.get("target_role") == "subject" and v.get("target_subject_slot"):
                tslot = int(v["target_subject_slot"])
                vsuffix = f" Uses <Audio {aslot}> as the voice-timbre reference for <Subject {tslot}>."
            else:
                vsuffix = f" Uses <Audio {aslot}> as the voice-timbre reference for the off-screen narrator."
            summary_clean = (summary_clean.rstrip(". ") + "." + vsuffix).strip()
            combined_scene_text = f"{summary_clean}\n{desc_body}"

    expected_tags = build_expected_summary_task_tags(
        chain_from_previous=bool(chain_from_previous),
        has_normal_references=max_subj_slot > 0,
        has_keyframes=bool(keyframe_slots_set),
        has_voices=has_voices,
    )
    task_prefix = "[" + " + ".join(expected_tags) + "]"
    summary_prefix = f"{task_prefix} r34l1sm " if use_realism else f"{task_prefix} "
    summary_line = f"{summary_prefix}{summary_clean}".strip()

    # Parse optional LLM-authored subject_definitions lines cleanly by independent `<Subject s>`,
    # standalone pinned `<Picture k>`, and `<Audio j>`.
    llm_subject_defs: Dict[int, str] = {}
    llm_keyframe_defs: Dict[int, str] = {}
    llm_audio_defs: Dict[int, str] = {}
    for raw_line in _flatten_section_lines(subject_definitions):
        line = re.sub(r"^\s*[-*•]\s*", "", raw_line).strip()
        if not use_realism:
            line = re.sub(r"\br34l1sm\b[\.,:\s]*", "", line, flags=re.IGNORECASE).strip()
        if not line:
            continue
        am = _AUDIO_TOKEN_RE.search(line)
        if am and not _ANGLE_SUBJECT_RE.match(line) and not _PICTURE_TOKEN_RE.match(line):
            aslot = int(am.group(1))
            if 1 <= aslot <= max_audio_slot and aslot not in llm_audio_defs:
                line = _AUDIO_TOKEN_RE.sub(
                    lambda m: f"<Audio {int(m.group(1))}>" if 1 <= int(m.group(1)) <= max_audio_slot else "",
                    line,
                )
                line = _ANGLE_SUBJECT_RE.sub(
                    lambda m: f"<Subject {int(m.group(1))}>" if 1 <= int(m.group(1)) <= max_subj_slot else "the speaker",
                    line,
                )
                llm_audio_defs[aslot] = re.sub(r"\s+", " ", line).strip()
            continue

        # Standalone pinned keyframe definition line MUST start with `<Picture k>` where k is a pinned keyframe slot
        lead_pic = re.match(r"^<\s*Picture\s+(\d+)\s*>", line, flags=re.IGNORECASE)
        if lead_pic:
            pk = int(lead_pic.group(1))
            if pk in keyframe_slots_set and pk not in llm_keyframe_defs:
                norm_kf = _PICTURE_TOKEN_RE.sub(
                    lambda m: f"<Picture {int(m.group(1))}>" if 1 <= int(m.group(1)) <= max_pic_slot else f"<Picture {pk}>",
                    line,
                )
                norm_kf = _ANGLE_SUBJECT_RE.sub(
                    lambda m: f"<Subject {int(m.group(1))}>" if 1 <= int(m.group(1)) <= max_subj_slot else "the subject",
                    norm_kf,
                )
                llm_keyframe_defs[pk] = re.sub(r"\s+", " ", norm_kf).strip()
            continue

        sm = _ANGLE_SUBJECT_RE.search(line) or _BARE_SUBJECT_RE.search(line)
        pm = _PICTURE_TOKEN_RE.search(line)
        subj_num: Optional[int] = None
        if sm:
            cand_s = int(sm.group(1))
            if 1 <= cand_s <= max_subj_slot:
                subj_num = cand_s
        elif pm:
            cand_p = int(pm.group(1))
            if cand_p in pic_to_subject:
                subj_num = pic_to_subject[cand_p]

        if subj_num is not None and subj_num not in llm_subject_defs:
            expected_pic = subject_to_pic[subj_num]
            cited_pics = [int(m.group(1)) for m in _PICTURE_TOKEN_RE.finditer(line)]
            if cited_pics and expected_pic not in cited_pics:
                # Line explicitly cited a different `<Picture ...>` (e.g., an LLM mistakenly wrapped a keyframe in <Subject>)
                continue

            def _norm_sub_def(m: re.Match[str]) -> str:
                n = int(m.group(1))
                return f"<Subject {n}>" if 1 <= n <= max_subj_slot else f"<Subject {subj_num}>"

            def _norm_pic_def(m: re.Match[str]) -> str:
                n = int(m.group(1))
                return f"<Picture {n}>" if 1 <= n <= max_pic_slot else f"<Picture {expected_pic}>"

            norm_ln = _ANGLE_SUBJECT_RE.sub(_norm_sub_def, line)
            norm_ln = _BARE_SUBJECT_RE.sub(_norm_sub_def, norm_ln)
            norm_ln = _PICTURE_TOKEN_RE.sub(_norm_pic_def, norm_ln)
            if not re.search(rf"<\s*Subject\s+{subj_num}\s*>", norm_ln, flags=re.IGNORECASE):
                norm_ln = f"<Subject {subj_num}>: {norm_ln}"
            if not re.search(rf"<\s*Picture\s+{expected_pic}\s*>", norm_ln, flags=re.IGNORECASE):
                norm_ln = norm_ln.rstrip(". ") + f" (from <Picture {expected_pic}>)."
            llm_subject_defs[subj_num] = re.sub(r"\s+", " ", norm_ln).strip()

    # Parse optional LLM-authored retention_analysis lines cleanly
    llm_subject_ret: Dict[int, str] = {}
    llm_keyframe_ret: Dict[int, str] = {}
    llm_audio_ret: Dict[int, str] = {}
    for raw_line in _flatten_section_lines(retention_analysis):
        line = re.sub(r"^\s*[-*•]\s*", "", raw_line).strip()
        line = _SPEAKER_ID_RE.sub("", line)
        if not use_realism:
            line = re.sub(r"\br34l1sm\b[\.,:\s]*", "", line, flags=re.IGNORECASE).strip()
        line = re.sub(r"\s+", " ", line).strip()
        if not line:
            continue
        head = line.split(":", 1)[0]
        am = _AUDIO_TOKEN_RE.search(head) or _AUDIO_TOKEN_RE.search(line)
        if am and not _ANGLE_SUBJECT_RE.match(head) and not _PICTURE_TOKEN_RE.match(head):
            aslot = int(am.group(1))
            if 1 <= aslot <= max_audio_slot and aslot not in llm_audio_ret:
                llm_audio_ret[aslot] = line
            continue
        lead_pic_ret = re.match(r"^<\s*Picture\s+(\d+)\s*>", head, flags=re.IGNORECASE)
        if lead_pic_ret:
            pk = int(lead_pic_ret.group(1))
            if pk in keyframe_slots_set and pk not in llm_keyframe_ret:
                llm_keyframe_ret[pk] = line
            elif pk in pic_to_subject and pic_to_subject[pk] not in llm_subject_ret:
                llm_subject_ret[pic_to_subject[pk]] = line
            continue
        sm = (
            _ANGLE_SUBJECT_RE.search(head)
            or _BARE_SUBJECT_RE.search(head)
            or _ANGLE_SUBJECT_RE.search(line)
            or _BARE_SUBJECT_RE.search(line)
        )
        if sm:
            s_num = int(sm.group(1))
            if 1 <= s_num <= max_subj_slot and s_num not in llm_subject_ret:
                llm_subject_ret[s_num] = line

    subj_def_lines: List[str] = []
    retention_lines: List[str] = []
    for entry in layout["entries"]:
        pic_slot = entry["picture_slot"]
        s_slot = entry["subject_slot"]
        role = entry["frame_role"]
        kind = entry["kind"]
        ref = entry["ref"]
        prov_info = resolve_effective_clip_provenance(ref, eff_visual_style)
        ret_info = ret_info_by_pic[pic_slot]
        locked_marker = ret_info["locked_marker"]

        if s_slot is None:
            # Pinned Keyframe (`start_frame` / `middle_frame` / `end_frame`) -> standalone `<Picture k>`
            cand_kf_def = llm_keyframe_defs.get(pic_slot)
            if cand_kf_def:
                subj_def_lines.append(cand_kf_def)
            elif role == "start_frame":
                subj_def_lines.append(
                    f"<Picture {pic_slot}> is the first frame of [Shot 1], establishing the opening framing, subject pose, and lighting."
                )
            elif role == "middle_frame":
                t_val = entry.get("keyframe_time_sec")
                t_clause = f" at {float(t_val):.1f}s" if t_val is not None else ""
                subj_def_lines.append(
                    f"<Picture {pic_slot}> is the keyframe of [Shot 1], establishing the mid-clip composition and spatial transition{t_clause}."
                )
            else:  # end_frame
                subj_def_lines.append(
                    f"<Picture {pic_slot}> is the last frame of [Shot {last_shot_num}], establishing the concluding framing and destination state."
                )

            role_scope_label = (
                "[Shot 1] first frame"
                if role == "start_frame"
                else (
                    "[Shot 1] keyframe"
                    if role == "middle_frame"
                    else f"[Shot {last_shot_num}] last frame"
                )
            )
            default_expl = _default_retention_explanation(
                kind, prov_info, is_stylized, marker=locked_marker, frame_role=role
            )
            cand_kf_ret = llm_keyframe_ret.get(pic_slot)
            if cand_kf_ret:
                parsed_ret = _parse_retention_analysis_line(cand_kf_ret)
                scope_str = parsed_ret["scope_str"] or role_scope_label
                emitted_marker = parsed_ret["raw_marker"]
                if emitted_marker and emitted_marker != locked_marker:
                    raw_expl = parsed_ret["explanation"]
                    if not raw_expl and parsed_ret["after_marker"]:
                        raw_expl = re.sub(r"^[\-\u2013\u2014:\.,\s]+", "", parsed_ret["after_marker"]).strip()
                    raw_expl = _to_subject_tokens(raw_expl)
                    raw_expl = _SPEAKER_ID_RE.sub("", raw_expl)
                    raw_expl = re.sub(r"\s+([.,;:!?])", r"\1", raw_expl)
                    raw_expl = re.sub(r"\s+", " ", raw_expl).strip()
                    if raw_expl and raw_expl[-1] not in ".!?":
                        raw_expl += "."
                    retention_lines.append(
                        f"<Picture {pic_slot}> ({scope_str}): {emitted_marker} - {raw_expl}"
                        if raw_expl
                        else f"<Picture {pic_slot}> ({scope_str}): {emitted_marker}"
                    )
                else:
                    expl = parsed_ret["explanation"]
                    if not expl and parsed_ret["after_marker"]:
                        cand_e = re.sub(r"^[\-\u2013\u2014:\.,\s]+", "", parsed_ret["after_marker"]).strip()
                        if cand_e.strip(" .!?,;:-\u2013\u2014"):
                            expl = cand_e
                    if not expl:
                        expl = default_expl
                    expl = _to_subject_tokens(expl)
                    expl = _SPEAKER_ID_RE.sub("", expl)
                    expl = re.sub(r"\s+([.,;:!?])", r"\1", expl)
                    expl = re.sub(r"\s+", " ", expl).strip()
                    if expl and expl[-1] not in ".!?":
                        expl += "."
                    retention_lines.append(f"<Picture {pic_slot}> ({scope_str}): {locked_marker} - {expl}")
            else:
                retention_lines.append(f"<Picture {pic_slot}> ({role_scope_label}): {locked_marker} - {default_expl}")
            continue

        # Normal visual reference (`frame_role == "reference"`) -> `<Subject s>` citing `<Picture k>`
        # Preserve compiler-authored definitions verbatim so invalid definitions (e.g. "location environment"
        # on a person/prop/style) surface to fail-fast validation rather than being silently laundered.
        cand_def = llm_subject_defs.get(s_slot)
        if cand_def:
            subj_def_lines.append(cand_def)
        else:
            albl = clean_asset_label(ref, fallback_kind=kind) if kind in ("weapon", "prop", "vehicle") else ""
            if locked_marker == "attribute_transfer":
                if kind == "style":
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the visual rendering style from <Picture {pic_slot}> "
                        f"(surface texture, shading model, form language, and color palette only; "
                        f"its depicted subjects, objects, and layout remain separate from target scene content)."
                    )
                elif kind == "person":
                    subj_def_lines.append(
                        f"<Subject {s_slot}> supplies transferable visual attributes from the character in <Picture {pic_slot}> "
                        f"(such as color palette, markings, or visual treatment) applied onto the target scene."
                    )
                elif kind in ("weapon", "prop", "vehicle"):
                    subj_def_lines.append(
                        f"<Subject {s_slot}> supplies transferable visual attributes from the {kind} ({albl}) in <Picture {pic_slot}> "
                        f"(such as finish, color scheme, or design motifs) applied onto the target scene."
                    )
                else:
                    subj_def_lines.append(
                        f"<Subject {s_slot}> supplies transferable lighting, color palette, and surface atmosphere cues "
                        f"from <Picture {pic_slot}> applied onto the target scene."
                    )
            elif locked_marker == "weak_reference":
                if kind == "style":
                    subj_def_lines.append(
                        f"<Subject {s_slot}> serves as loose stylistic, atmospheric, and color-mood inspiration from <Picture {pic_slot}>."
                    )
                elif kind == "person":
                    subj_def_lines.append(
                        f"<Subject {s_slot}> serves as loose visual archetype, styling, and mood inspiration from <Picture {pic_slot}>."
                    )
                elif kind in ("weapon", "prop", "vehicle"):
                    subj_def_lines.append(
                        f"<Subject {s_slot}> serves as loose category, aesthetic, and mood inspiration from the {kind} ({albl}) in <Picture {pic_slot}>."
                    )
                else:
                    subj_def_lines.append(
                        f"<Subject {s_slot}> serves as loose spatial, compositional, and atmospheric inspiration from <Picture {pic_slot}>."
                    )
            elif kind == "style":
                if locked_marker == "fully_preserved":
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the visual style and compositional reference from <Picture {pic_slot}>, "
                        f"preserving its rendering treatment, color palette, shading, and recognizable visual elements."
                    )
                else:
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the visual style reference from <Picture {pic_slot}>, "
                        f"retaining recognizable stylistic elements and motifs while adapting them to the scene."
                    )
            elif kind == "person":
                if locked_marker == "fully_preserved":
                    if is_stylized and prov_info["provenance"] == "stylized":
                        subj_def_lines.append(
                            f"<Subject {s_slot}> is the already-stylized character in <Picture {pic_slot}>, retaining recognizable visual identity, silhouette, proportions, markings, and existing stylized visual treatment."
                        )
                    else:
                        subj_def_lines.append(
                            f"<Subject {s_slot}> is the character depicted in <Picture {pic_slot}>, preserving full visual identity, silhouette, proportions, markings, and surface traits directly from the reference image."
                        )
                elif not is_stylized:
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the character depicted in <Picture {pic_slot}>, retaining recognizable visual identity, silhouette, and proportions while allowing surface details, framing, and lighting to adapt."
                    )
                elif prov_info["provenance"] == "stylized":
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the already-stylized character in <Picture {pic_slot}>, retaining core visual identity and silhouette while adapting surface details and stylized lighting to the scene."
                    )
                else:
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the character based on identity anchors from <Picture {pic_slot}> "
                        f"(recognizable silhouette, proportions, and primary color markings, rendered in the active target visual style)."
                    )
            elif kind in ("weapon", "prop", "vehicle"):
                if locked_marker == "fully_preserved":
                    if is_stylized and prov_info["provenance"] == "stylized":
                        subj_def_lines.append(
                            f"<Subject {s_slot}> is the already-stylized {kind} ({albl}) in <Picture {pic_slot}>, retaining its design and existing stylized rendering."
                        )
                    else:
                        subj_def_lines.append(
                            f"<Subject {s_slot}> is the {kind} ({albl}) in <Picture {pic_slot}>, preserving its shape, proportions, and material details."
                        )
                elif not is_stylized:
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the {kind} ({albl}) in <Picture {pic_slot}>, retaining recognizable silhouette and core design while allowing surface details and lighting to adapt."
                    )
                elif prov_info["provenance"] == "stylized":
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the already-stylized {kind} ({albl}) in <Picture {pic_slot}>, retaining core silhouette while adapting stylized details to the action."
                    )
                else:
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the {kind} ({albl}) based on silhouette and design cues from <Picture {pic_slot}>, rendered in the active target visual style."
                    )
            else:  # set
                if locked_marker == "fully_preserved":
                    if is_stylized and prov_info["provenance"] == "stylized":
                        subj_def_lines.append(
                            f"<Subject {s_slot}> is the already-stylized environment in <Picture {pic_slot}>, preserving its spatial layout and existing stylized surfaces."
                        )
                    else:
                        subj_def_lines.append(
                            f"<Subject {s_slot}> is the environment in <Picture {pic_slot}>, preserving its full spatial layout, environmental elements, surface details, and lighting."
                        )
                elif not is_stylized:
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the environment in <Picture {pic_slot}>, supplying spatial layout and environmental context."
                    )
                elif prov_info["provenance"] == "stylized":
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the already-stylized environment in <Picture {pic_slot}>, retaining spatial layout while adapting framing and lighting."
                    )
                else:
                    subj_def_lines.append(
                        f"<Subject {s_slot}> is the environment layout inspired by <Picture {pic_slot}>, rebuilt with geometry, surfaces, and lighting native to the active target visual style."
                    )

        # Retention analysis line: preserve explicit contradictory markers verbatim so
        # `validate_ref2va_prompt` fails fast instead of silently masking slot inversions;
        # fill canonical defaults when `retention_analysis` is omitted (e.g. Verbatim mode).
        default_expl = _default_retention_explanation(kind, prov_info, is_stylized, marker=locked_marker)
        cand_ret = llm_subject_ret.get(s_slot)
        if cand_ret:
            parsed_ret = _parse_retention_analysis_line(cand_ret)
            scope_str = parsed_ret["scope_str"] or f"appears in {shot_list_str}"
            emitted_marker = parsed_ret["raw_marker"]
            if emitted_marker and emitted_marker != locked_marker:
                raw_expl = parsed_ret["explanation"]
                if not raw_expl and parsed_ret["after_marker"]:
                    raw_expl = re.sub(r"^[\-\u2013\u2014:\.,\s]+", "", parsed_ret["after_marker"]).strip()
                raw_expl = _to_subject_tokens(raw_expl)
                raw_expl = _SPEAKER_ID_RE.sub("", raw_expl)
                raw_expl = re.sub(r"\s+([.,;:!?])", r"\1", raw_expl)
                raw_expl = re.sub(r"\s+", " ", raw_expl).strip()
                if raw_expl and raw_expl[-1] not in ".!?":
                    raw_expl += "."
                retention_lines.append(
                    f"<Subject {s_slot}> ({scope_str}): {emitted_marker} - {raw_expl}"
                    if raw_expl
                    else f"<Subject {s_slot}> ({scope_str}): {emitted_marker}"
                )
            else:
                expl = parsed_ret["explanation"]
                if not expl and parsed_ret["after_marker"]:
                    cand_e = re.sub(r"^[\-\u2013\u2014:\.,\s]+", "", parsed_ret["after_marker"]).strip()
                    if cand_e.strip(" .!?,;:-\u2013\u2014"):
                        expl = cand_e
                if not expl:
                    expl = default_expl
                expl = _to_subject_tokens(expl)
                expl = _SPEAKER_ID_RE.sub("", expl)
                expl = re.sub(r"\s+([.,;:!?])", r"\1", expl)
                expl = re.sub(r"\s+", " ", expl).strip()
                if expl and expl[-1] not in ".!?":
                    expl += "."
                retention_lines.append(f"<Subject {s_slot}> ({scope_str}): {locked_marker} - {expl}")
        else:
            retention_lines.append(f"<Subject {s_slot}> (appears in {shot_list_str}): {locked_marker} - {default_expl}")

    for v in voices_list:
        aslot = int(v["audio_slot"])
        spk = str(v["speaker_id"])
        lang = str(v.get("language") or "English")
        cand_aud_def = llm_audio_defs.get(aslot)
        if cand_aud_def and re.search(rf"<\s*Audio\s+{aslot}\s*>", cand_aud_def, flags=re.IGNORECASE):
            subj_def_lines.append(cand_aud_def)
        elif v.get("target_role") == "subject" and v.get("target_subject_slot"):
            tslot = int(v["target_subject_slot"])
            subj_def_lines.append(
                f"<Audio {aslot}> is the voice-timbre reference for <Subject {tslot}> ({spk}), containing a spoken {lang} vocal layer."
            )
        else:
            subj_def_lines.append(
                f"<Audio {aslot}> is the voice-timbre reference for the off-screen narrator ({spk}), containing a spoken {lang} vocal layer."
            )

        cand_aud_ret = llm_audio_ret.get(aslot)
        default_aud_expl = (
            f"its vocal timbre and delivery guide the spoken dialogue of <Subject {int(v['target_subject_slot'])}> without copying the original signal."
            if (v.get("target_role") == "subject" and v.get("target_subject_slot"))
            else "its vocal timbre and delivery guide the off-screen narration without copying the original signal."
        )
        if cand_aud_ret:
            parsed_aud = _parse_retention_analysis_line(cand_aud_ret)
            emitted_aud_marker = parsed_aud["raw_marker"]
            if emitted_aud_marker and emitted_aud_marker != "reference":
                raw_expl = parsed_aud["explanation"]
                if not raw_expl and parsed_aud["after_marker"]:
                    raw_expl = re.sub(r"^[\-\u2013\u2014:\.,\s]+", "", parsed_aud["after_marker"]).strip()
                raw_expl = _SPEAKER_ID_RE.sub("", raw_expl)
                raw_expl = re.sub(r"\s+([.,;:!?])", r"\1", raw_expl)
                raw_expl = re.sub(r"\s+", " ", raw_expl).strip()
                if raw_expl and raw_expl[-1] not in ".!?":
                    raw_expl += "."
                retention_lines.append(
                    f"<Audio {aslot}>: {emitted_aud_marker} - {raw_expl}"
                    if raw_expl
                    else f"<Audio {aslot}>: {emitted_aud_marker}"
                )
            else:
                expl = parsed_aud["explanation"]
                if not expl and parsed_aud["after_marker"]:
                    cand_e = re.sub(r"^[\-\u2013\u2014:\.,\s]+", "", parsed_aud["after_marker"]).strip()
                    if cand_e.strip(" .!?,;:-\u2013\u2014"):
                        expl = cand_e
                if not expl:
                    expl = default_aud_expl
                expl = _SPEAKER_ID_RE.sub("", expl)
                expl = re.sub(r"\s+([.,;:!?])", r"\1", expl)
                expl = re.sub(r"\s+", " ", expl).strip()
                if expl and expl[-1] not in ".!?":
                    expl += "."
                retention_lines.append(f"<Audio {aslot}>: reference - {expl}")
        else:
            retention_lines.append(f"<Audio {aslot}>: reference - {default_aud_expl}")

    sound_no_d = re.sub(
        r"<\s*d\b[^>]*>.*?<\s*/\s*d\s*>",
        " ",
        str(overall_soundscape or ""),
        flags=re.IGNORECASE | re.DOTALL,
    )
    sound_no_d = _DIALOGUE_TAG_RE.sub(" ", sound_no_d)
    sound_no_d = re.sub(r"\s+([.,;:!?])", r"\1", sound_no_d)
    sound_no_d = re.sub(r"\s+", " ", sound_no_d).strip()
    sound_clean = strip_canned_soundscape_suffix(sound_no_d)
    if not use_realism:
        sound_clean = re.sub(r"\br34l1sm\b[\.,:\s]*", "", sound_clean, flags=re.IGNORECASE).strip()
    if not sound_clean or not re.search(r"[A-Za-z0-9]", sound_clean):
        sound_clean = "Natural ambient room tone and physical impact sounds matching the visible action."

    eff_music_mode = str(music_mode or "external_bed_only").strip().lower()
    if eff_music_mode == "external_bed_only":
        music_line = "N/A"
    else:
        music_line = str(non_diegetic_music or "").strip() or "N/A"
        if not use_realism:
            music_line = re.sub(r"\br34l1sm\b[\.,:\s]*", "", music_line, flags=re.IGNORECASE).strip() or "N/A"

    return (
        "subject_definitions:\n"
        + "\n".join(subj_def_lines)
        + "\n\nsummary:\n"
        + summary_line
        + "\n\nretention_analysis:\n"
        + "\n".join(retention_lines)
        + "\n\ndetailed_description:\n"
        + desc_body
        + "\n\noverall_soundscape:\n"
        + sound_clean
        + "\n\nnon_diegetic_music:\n"
        + music_line
    )


_DIRECT_SPEAKER_SLOT_RE = re.compile(
    r"<\s*Subject\s+(\d+)\s*>\s*\(\s*S[1-9]\d*(?:\s*,\s*S[1-9]\d*)*\s*\)",
    flags=re.IGNORECASE,
)
_COMPOUND_SPEAKER_SLOT_RE = re.compile(
    r"<\s*Subject\s+(\d+)\s*>\s+(?:and|&)\s+<\s*Subject\s+(\d+)\s*>\s*\(\s*S[1-9]\d*(?:\s*,\s*S[1-9]\d*)+\s*\)",
    flags=re.IGNORECASE,
)


def _find_invalid_speaker_slot_bindings(
    detailed_description: str,
    subject_definitions: str,
    layout: Mapping[str, Any],
) -> Optional[Tuple[int, str, str]]:
    """
    Detect any spoken speaker binding (`<Subject s> (Sx)` or compound `<Subject a> and <Subject b> (S1,S2)`)
    assigned to a visual reference whose attached `kind` is `"set"` or `"style"`.
    Checks `subject_definitions` unconditionally and `detailed_description` whenever `<d>` dialogue is present.
    Returns `(subject_slot, kind, section_name)` on first match, else `None`.
    """
    kind_by_subject: Dict[int, str] = {
        int(e["subject_slot"]): str(e["kind"])
        for e in (layout.get("entries") or [])
        if e.get("subject_slot") is not None
    }
    if not kind_by_subject:
        return None

    def _scan_text(txt: str, section_name: str) -> Optional[Tuple[int, str, str]]:
        if not txt:
            return None
        for m in _DIRECT_SPEAKER_SLOT_RE.finditer(txt):
            slot = int(m.group(1))
            k = kind_by_subject.get(slot)
            if k in ("set", "style"):
                return (slot, k, section_name)
        for m in _COMPOUND_SPEAKER_SLOT_RE.finditer(txt):
            for grp_idx in (1, 2):
                slot = int(m.group(grp_idx))
                k = kind_by_subject.get(slot)
                if k in ("set", "style"):
                    return (slot, k, section_name)
        return None

    bad_def = _scan_text(str(subject_definitions or ""), "subject_definitions")
    if bad_def is not None:
        return bad_def

    desc_str = str(detailed_description or "")
    if _DIALOGUE_TAG_RE.search(desc_str):
        bad_desc = _scan_text(desc_str, "detailed_description")
        if bad_desc is not None:
            return bad_desc
    return None


def validate_ref2va_prompt(
    prompt: str,
    references: Sequence[Mapping[str, Any]],
    *,
    voice_references: Sequence[Mapping[str, Any]] = (),
    render_profile: Optional[Mapping[str, Any]] = None,
    dialogue_mode: str = "non_verbal_only",
    visual_style: Optional[Mapping[str, Any]] = None,
    strict_style_sections: bool = False,
    clip_index: Optional[int] = None,
    chain_from_previous: bool = False,
    visible_duration_sec: Optional[float] = None,
    window_duration_sec: Optional[float] = None,
    overlap_frames: int = CONTINUATION_OVERLAP_FRAMES,
    dialogue_track: Optional[Mapping[str, Any]] = None,
    voice_mode: str = "native",
    enforce_appearance_neutrality: bool = False,
    operator_text: str = "",
) -> Dict[str, str]:
    """
    Technical-only MiniMax-H3 `Ref2VA` prompt validator:
      1. Exact 6 lowercase headers in order and non-empty (`INVALID_REF2VA_SCHEMA`).
      2. `1 <= len(references) <= 9` and independent `<Picture 1..K>` vs `<Subject 1..S>`
         exact bijection (normal references `-> <Subject s>` citing `<Picture k>`, pinned
         keyframes `->` standalone `<Picture k>` without `<Subject>` wrapper), with zero
         out-of-range slots (`INVALID_PICTURE_SLOT`) and zero ghost references
         (`GHOST_REFERENCE_IMAGE`).
      3. Dynamic `summary:` task-type tag validation (`video continuation`, `reference generation`,
         `keyframe completion`, `audio reference`) with zero duplicates or missing tags.
      4. `retention_analysis:` forbids `(Sx)` speaker IDs unconditionally, verifies official
         visual markers, allows `fully_preserved` on character references and pinned keyframes
         even under stylization (FS-046 §2.2), and enforces `attribute_transfer` for `kind == "style"`.
      5. `detailed_description:` validates `[Shot N] At MM:SS.mmm` sequential monotonicity &
         duration bounds (`INVALID_SHOT_TIMECODE`).
      6. `0 <= len(voice_references) <= 3` and `len(references) + len(voice_references) <= 12`:
         100% `<Audio 1..M>` bijection (`reference` marker, never `fully_copy`); Voice-Swap and
         Precision-Override enforce strictly 0 `<Audio N>` references.
      7. Turbo / Base Zero-LoRA / Realism-off / Talking-clip guard forbidding `r34l1sm`
         (`FORBIDDEN_PROFILE_COMBO`, FS-046 §3.2).
      8. Appearance-neutrality guard (`FABRICATED_ANATOMY_TERM`, FS-046 §2.1) when enabled.
    """
    dm = validate_dialogue_mode(dialogue_mode, field_label="dialogue_mode") or "non_verbal_only"
    eff_voice_mode = validate_clip_voice_mode(voice_mode, default="native") or "native"
    sections = parse_ref2va_sections(prompt)
    refs_list = [r for r in (references or []) if isinstance(r, Mapping)]
    ref_count = len(refs_list)
    if not (1 <= ref_count <= MAX_REFS_PER_CLIP):
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Ref2VA prompt requires 1..{MAX_REFS_PER_CLIP} references; got {ref_count}.",
            status_code=400,
        )
    layout = compute_visual_slot_layout(refs_list)
    subject_count = layout["subject_count"]
    keyframe_slots_set = layout["keyframe_slots_set"]
    dialogue_locked = is_dialogue_track_locked(dialogue_track)
    if dialogue_locked:
        eff_voice_mode = "precision_override"
    voices_list = (
        []
        if (dialogue_locked or eff_voice_mode in ("voice_swap", "precision_override"))
        else (normalize_voice_references(voice_references, visual_references=refs_list) if voice_references else [])
    )
    voice_count = len(voices_list)
    clip_prefix = f"Clip {clip_index}: " if clip_index is not None else ""

    style_subject_slots = list(layout["style_subject_slots"])
    eff_visual_style = (
        resolve_visual_style(
            episode_style=visual_style,
            has_style_reference=bool(style_subject_slots),
            style_ref_slots=style_subject_slots,
        )
        if (visual_style is not None or style_subject_slots)
        else resolve_visual_style(episode_style=None)
    )
    is_stylized = bool(eff_visual_style.get("is_stylized"))
    enforce_style_sections = bool(strict_style_sections or is_stylized)

    # 1. Check all `<Picture k>` (1..K), `<Subject s>` (1..S), and `<Audio j>` (1..M) indices are within bounds
    for m in _PICTURE_TOKEN_RE.finditer(prompt):
        slot = int(m.group(1))
        if slot < 1 or slot > ref_count:
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"{clip_prefix}Ref2VA prompt references <Picture {slot}>, outside valid picture slot range 1..{ref_count}.",
                status_code=400,
                details={"slot": slot, "ref_count": ref_count},
            )
    for m in _ANGLE_SUBJECT_RE.finditer(prompt):
        slot = int(m.group(1))
        if subject_count == 0 or slot < 1 or slot > subject_count:
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"{clip_prefix}Ref2VA prompt references <Subject {slot}>, outside valid normal-reference subject slot range 1..{subject_count}.",
                status_code=400,
                details={"slot": slot, "subject_count": subject_count, "ref_count": ref_count},
            )
    for m in _AUDIO_TOKEN_RE.finditer(prompt):
        aslot = int(m.group(1))
        if voice_count == 0 or aslot < 1 or aslot > voice_count:
            raise FilmsValidationError(
                "INVALID_AUDIO_SLOT",
                f"{clip_prefix}Ref2VA prompt references <Audio {aslot}>, outside valid voice reference slot range 1..{voice_count}.",
                status_code=400,
                details={"audio_slot": aslot, "voice_count": voice_count},
            )

    # 2. Verify exact bijection in `subject_definitions:`, `retention_analysis:`, and scene body
    subj_def_body = sections["subject_definitions"]
    subj_def_lines = [ln.strip() for ln in subj_def_body.splitlines() if ln.strip()]
    ret_body = sections["retention_analysis"]
    ret_lines = [ln.strip() for ln in ret_body.splitlines() if ln.strip()]
    scene_body = sections["summary"] + "\n" + sections["detailed_description"]

    if _SPEAKER_ID_RE.search(ret_body):
        raise FilmsValidationError(
            "INVALID_REF2VA_SCHEMA",
            f"{clip_prefix}retention_analysis: must not contain speaker IDs such as (S1) or (S1,S2) per MiniMax-H3 Ref2VA syntax.",
            status_code=400,
        )

    for entry in layout["entries"]:
        pic_slot = entry["picture_slot"]
        s_slot = entry["subject_slot"]
        role = entry["frame_role"]
        kind = entry["kind"]
        ref = entry["ref"]
        pic_re = re.compile(rf"<\s*Picture\s+{pic_slot}\s*>", flags=re.IGNORECASE)
        lead_pic_re = re.compile(rf"^<\s*Picture\s+{pic_slot}\s*>(?=$|\s|[:.,;(\-])", flags=re.IGNORECASE)

        validate_visual_retention_mode(
            ref.get("retention_mode"),
            field_label=f"Visual reference #{pic_slot} retention_mode",
        )
        ret_info = resolve_effective_visual_retention(ref, eff_visual_style)

        if s_slot is None:
            # Pinned keyframe: MUST have standalone `<Picture k>` head line in subject_definitions:,
            # MUST NOT be wrapped by `<Subject ...>` definition, MUST be cited in scene body,
            # MUST have `<Picture k>` head line in retention_analysis:.
            wrapped_as_subj = [
                ln for ln in subj_def_lines
                if re.match(r"^<\s*Subject\s+\d+\s*>", ln, flags=re.IGNORECASE) and pic_re.search(ln)
            ]
            if wrapped_as_subj:
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}Pinned keyframe <Picture {pic_slot}> ({role}) must be a standalone <Picture {pic_slot}> line in subject_definitions:, not wrapped in <Subject>.",
                    status_code=400,
                    details={"picture_slot": pic_slot, "frame_role": role},
                )
            matched_kf_defs = [ln for ln in subj_def_lines if lead_pic_re.match(ln)]
            if not matched_kf_defs:
                raise FilmsValidationError(
                    "GHOST_REFERENCE_IMAGE",
                    f"{clip_prefix}Pinned keyframe <Picture {pic_slot}> ({role}) is missing a standalone <Picture {pic_slot}> entry in subject_definitions:.",
                    status_code=400,
                    details={"picture_slot": pic_slot, "frame_role": role},
                )
            if not pic_re.search(scene_body):
                raise FilmsValidationError(
                    "GHOST_REFERENCE_IMAGE",
                    f"{clip_prefix}Pinned keyframe <Picture {pic_slot}> ({role}) is never cited in summary: or detailed_description:.",
                    status_code=400,
                    details={"picture_slot": pic_slot, "frame_role": role},
                )
            matched_kf_rets = [ln for ln in ret_lines if lead_pic_re.match(ln.split(":", 1)[0])]
            if not matched_kf_rets:
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}Pinned keyframe <Picture {pic_slot}> ({role}) is missing a <Picture {pic_slot}> entry in retention_analysis:.",
                    status_code=400,
                    details={"picture_slot": pic_slot, "frame_role": role},
                )
            ret_ln = matched_kf_rets[0]
            parsed_ret = _parse_retention_analysis_line(ret_ln)
            marker = parsed_ret["raw_marker"]
            if marker in FORBIDDEN_AUDIO_ONLY_RETENTION_MARKERS:
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}<Picture {pic_slot}> in retention_analysis: uses audio-only marker '{marker}'.",
                    status_code=400,
                    details={"picture_slot": pic_slot, "marker": marker, "line": ret_ln},
                )
            if marker not in VALID_OFFICIAL_VISUAL_RETENTION_MARKERS:
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}<Picture {pic_slot}> in retention_analysis: must lead with an official visual marker "
                    f"({', '.join(VALID_OFFICIAL_VISUAL_RETENTION_MARKERS)}); got '{marker or '(missing)'}'.",
                    status_code=400,
                    details={"picture_slot": pic_slot, "marker": marker, "line": ret_ln},
                )
            if marker != ret_info["locked_marker"]:
                raise FilmsValidationError(
                    "SLOT_SEMANTIC_MISMATCH",
                    (
                        f"{clip_prefix}<Picture {pic_slot}> in retention_analysis: uses '{marker}', "
                        f"contradicting locked retention marker '{ret_info['locked_marker']}' "
                        f"(kind='{kind}', retention_mode='{ret_info['retention_mode']}')."
                    ),
                    status_code=400,
                    details={
                        "picture_slot": pic_slot,
                        "kind": kind,
                        "retention_mode": ret_info["retention_mode"],
                        "expected_marker": ret_info["locked_marker"],
                        "actual_marker": marker,
                        "line": ret_ln,
                    },
                )
            if (enforce_style_sections or ret_info["is_manual_override"]) and not parsed_ret["has_dash_explanation"]:
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}<Picture {pic_slot}> in retention_analysis: must include a '- <explanation>' clause after '{marker}'.",
                    status_code=400,
                    details={"picture_slot": pic_slot, "line": ret_ln},
                )
            continue

        # Normal visual reference (`frame_role == "reference"`) -> independent `<Subject s>` citing `<Picture k>`
        sub_re = re.compile(rf"<\s*Subject\s+{s_slot}\s*>", flags=re.IGNORECASE)
        matched_def_lines = [
            ln for ln in subj_def_lines
            if sub_re.search(ln) and pic_re.search(ln) and not lead_pic_re.match(ln)
        ]
        if not matched_def_lines:
            raise FilmsValidationError(
                "GHOST_REFERENCE_IMAGE",
                f"{clip_prefix}Attached reference slot {pic_slot} (<Picture {pic_slot}>) is not bound to <Subject {s_slot}> in subject_definitions:.",
                status_code=400,
                details={"picture_slot": pic_slot, "subject_slot": s_slot, "ref_count": ref_count},
            )

        if kind in ("person", "weapon", "prop", "vehicle", "style"):
            for dline in matched_def_lines:
                if "location environment" in dline.lower():
                    raise FilmsValidationError(
                        "INVALID_REF2VA_SCHEMA",
                        f"{clip_prefix}{kind} reference at slot {pic_slot} must not be defined as 'location environment' in subject_definitions:.",
                        status_code=400,
                        details={"slot": pic_slot, "kind": kind},
                    )

        if not (sub_re.search(scene_body) or pic_re.search(scene_body)):
            raise FilmsValidationError(
                "GHOST_REFERENCE_IMAGE",
                f"{clip_prefix}Attached reference slot {pic_slot} (<Subject {s_slot}> / <Picture {pic_slot}>) is never cited in summary: or detailed_description:.",
                status_code=400,
                details={"picture_slot": pic_slot, "subject_slot": s_slot, "ref_count": ref_count},
            )

        head_matched_ret = [ln for ln in ret_lines if sub_re.search(ln.split(":", 1)[0])]
        matched_ret_lines = head_matched_ret or [ln for ln in ret_lines if sub_re.search(ln)]
        if not matched_ret_lines:
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                f"{clip_prefix}Attached reference slot {pic_slot} (<Subject {s_slot}>) is missing from retention_analysis:.",
                status_code=400,
                details={"picture_slot": pic_slot, "subject_slot": s_slot},
            )
        ret_ln = matched_ret_lines[0]
        parsed_ret = _parse_retention_analysis_line(ret_ln)
        marker = parsed_ret["raw_marker"]
        if marker in FORBIDDEN_AUDIO_ONLY_RETENTION_MARKERS:
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                f"{clip_prefix}<Subject {s_slot}> in retention_analysis: uses audio-only marker '{marker}', which is forbidden on visual slots. "
                f"Use an official MiniMax-H3 visual marker ({', '.join(VALID_OFFICIAL_VISUAL_RETENTION_MARKERS)}).",
                status_code=400,
                details={"slot": pic_slot, "subject_slot": s_slot, "marker": marker, "line": ret_ln},
            )
        if marker not in VALID_OFFICIAL_VISUAL_RETENTION_MARKERS:
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                f"{clip_prefix}<Subject {s_slot}> in retention_analysis: must lead with an official MiniMax-H3 visual marker "
                f"({', '.join(VALID_OFFICIAL_VISUAL_RETENTION_MARKERS)}); got '{marker or '(missing)'}'.",
                status_code=400,
                details={"slot": pic_slot, "subject_slot": s_slot, "marker": marker, "line": ret_ln},
            )

        if not ret_info["is_manual_override"]:
            if kind == "style" and marker != "attribute_transfer":
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}Style Reference <Subject {s_slot}> must use 'attribute_transfer' in retention_analysis:, got '{marker}'.",
                    status_code=400,
                    details={"slot": pic_slot, "subject_slot": s_slot, "marker": marker},
                )
            if is_stylized and kind not in ("style", "person", "set"):
                if ret_info["provenance"] != "stylized" and marker == "fully_preserved":
                    raise FilmsValidationError(
                        "INVALID_REF2VA_SCHEMA",
                        f"{clip_prefix}Raw photo <Subject {s_slot}> cannot use 'fully_preserved' while stylized mode is active; "
                        f"use 'partially_preserved' (or mark the reference as already stylized, or set an explicit manual override).",
                        status_code=400,
                        details={"slot": pic_slot, "subject_slot": s_slot, "marker": marker, "provenance": ret_info["provenance"]},
                    )

        if marker != ret_info["locked_marker"]:
            raise FilmsValidationError(
                "SLOT_SEMANTIC_MISMATCH",
                (
                    f"{clip_prefix}<Subject {s_slot}> in retention_analysis: uses '{marker}', "
                    f"contradicting locked retention marker '{ret_info['locked_marker']}' "
                    f"(kind='{kind}', retention_mode='{ret_info['retention_mode']}')."
                ),
                status_code=400,
                details={
                    "slot": pic_slot,
                    "subject_slot": s_slot,
                    "kind": kind,
                    "retention_mode": ret_info["retention_mode"],
                    "expected_marker": ret_info["locked_marker"],
                    "actual_marker": marker,
                    "line": ret_ln,
                },
            )

        if enforce_style_sections or ret_info["is_manual_override"]:
            if not parsed_ret["has_dash_explanation"]:
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}<Subject {s_slot}> in retention_analysis: must include a '- <explanation>' clause after '{marker}'.",
                    status_code=400,
                    details={"slot": pic_slot, "subject_slot": s_slot, "line": ret_ln},
                )

    # 2b. Verify dedicated pre-[Shot 1] style opening line when strict_style_sections or stylized mode is active
    if enforce_style_sections:
        desc_text = sections["detailed_description"]
        shot_m = _SHOT_MARKER_RE.search(desc_text)
        if shot_m is None:
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                f"{clip_prefix}detailed_description: must contain a dedicated style opening line above '[Shot 1]'.",
                status_code=400,
            )
        pre_shot_text = desc_text[:shot_m.start()]
        if not pre_shot_text.strip() or "\n" not in pre_shot_text:
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                f"{clip_prefix}detailed_description: must place a non-empty style opening sentence on its own line immediately above '[Shot 1]'.",
                status_code=400,
            )

    # 2b-bis. Reject spoken speaker bindings on non-speaking `set` / `style` visual slots
    bad_speaker = _find_invalid_speaker_slot_bindings(
        sections["detailed_description"],
        sections["subject_definitions"],
        layout,
    )
    if bad_speaker is not None:
        bad_s, bad_k, bad_sec = bad_speaker
        raise FilmsValidationError(
            "INVALID_SPEAKER_SLOT_KIND",
            (
                f"{clip_prefix}<Subject {bad_s}> has kind='{bad_k}' and cannot be assigned an on-screen "
                f"spoken speaker ID (Sx) in {bad_sec}:."
            ),
            status_code=400,
            details={
                "clip_index": clip_index,
                "subject_slot": bad_s,
                "kind": bad_k,
                "section": bad_sec,
            },
        )

    # 2c. Validate `[Shot N]` sequential ordering and `At MM:SS.mmm` cut timecodes in detailed_description:
    validate_detailed_description_shot_timecodes(
        sections["detailed_description"],
        visible_duration_sec=visible_duration_sec,
        clip_index=clip_index,
        chain_from_previous=bool(chain_from_previous),
        overlap_frames=int(overlap_frames),
        window_duration_sec=window_duration_sec,
    )

    # 3. Validate dynamic `summary:` task-type bracket tags & voice `<Audio 1..M>` bijection
    expected_tags = build_expected_summary_task_tags(
        chain_from_previous=bool(chain_from_previous),
        has_normal_references=subject_count > 0,
        has_keyframes=bool(keyframe_slots_set),
        has_voices=voice_count > 0,
    )
    allowed_known_tags = {
        "video continuation",
        "reference generation",
        "keyframe completion",
        "audio reference",
    }
    summary_text = sections["summary"]
    m_bracket = re.match(r"^\s*\[([^\]]+)\]", summary_text)
    if m_bracket is not None:
        raw_tags = [re.sub(r"\s+", " ", part.strip().lower()) for part in m_bracket.group(1).split("+")]
        if any(not t for t in raw_tags) or len(raw_tags) != len(set(raw_tags)):
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                f"{clip_prefix}summary: task-type bracket '[{m_bracket.group(1)}]' contains empty or duplicate tags.",
                status_code=400,
                details={"expected_tags": expected_tags, "found_tags": raw_tags},
            )
        if not set(raw_tags).issubset(allowed_known_tags) or set(raw_tags) != set(expected_tags):
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                (
                    f"{clip_prefix}summary: task-type bracket must match "
                    f"'[{' + '.join(expected_tags)}]'; got '[{m_bracket.group(1)}]'."
                ),
                status_code=400,
                details={"expected_tags": expected_tags, "found_tags": raw_tags},
            )
    else:
        if chain_from_previous or bool(keyframe_slots_set) or voice_count > 0 or dialogue_locked:
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                f"{clip_prefix}summary: must start with '[{' + '.join(expected_tags)}]'.",
                status_code=400,
                details={"expected_tags": expected_tags},
            )
        if re.search(r"\[[^\]]*(?:audio\s+reference|video\s+continuation|keyframe\s+completion)[^\]]*\]", summary_text, flags=re.IGNORECASE):
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                f"{clip_prefix}summary: contains unexpected task-type tag for an unchained non-keyframe clip with 0 voices.",
                status_code=400,
            )

    if voice_count > 0:
        for v in voices_list:
            aslot = int(v["audio_slot"])
            aud_re = re.compile(rf"<\s*Audio\s+{aslot}\s*>", flags=re.IGNORECASE)
            matched_aud_defs = [ln for ln in subj_def_lines if aud_re.search(ln)]
            if not matched_aud_defs:
                raise FilmsValidationError(
                    "GHOST_VOICE_REFERENCE",
                    f"{clip_prefix}Attached voice reference <Audio {aslot}> is not defined in subject_definitions:.",
                    status_code=400,
                    details={"audio_slot": aslot, "voice_count": voice_count},
                )
            matched_aud_rets = [ln for ln in ret_lines if aud_re.search(ln)]
            if not matched_aud_rets:
                raise FilmsValidationError(
                    "GHOST_VOICE_REFERENCE",
                    f"{clip_prefix}Attached voice reference <Audio {aslot}> is missing from retention_analysis:.",
                    status_code=400,
                    details={"audio_slot": aslot, "voice_count": voice_count},
                )
            aud_parsed = _parse_retention_analysis_line(matched_aud_rets[0])
            aud_marker = aud_parsed["raw_marker"]
            if aud_marker in ("fully_copy", "partially_copy") or any(
                "fully_copy" in ln.lower() or "partially_copy" in ln.lower() for ln in matched_aud_rets
            ):
                bad_aud = aud_marker if aud_marker in ("fully_copy", "partially_copy") else "fully_copy"
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}Voice-timbre reference <Audio {aslot}> must use 'reference' (never '{bad_aud}') in retention_analysis: to avoid raw audio bleed.",
                    status_code=400,
                    details={"audio_slot": aslot, "marker": bad_aud},
                )
            if aud_marker in VALID_OFFICIAL_VISUAL_RETENTION_MARKERS:
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}Voice-timbre reference <Audio {aslot}> cannot use visual-only marker '{aud_marker}' in retention_analysis:; use 'reference'.",
                    status_code=400,
                    details={"audio_slot": aslot, "marker": aud_marker},
                )
            if aud_marker != "reference":
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"{clip_prefix}Voice reference <Audio {aslot}> in retention_analysis: must lead with the 'reference' relationship marker; got '{aud_marker or '(missing)'}'.",
                    status_code=400,
                    details={"audio_slot": aslot, "marker": aud_marker},
                )
            if not aud_re.search(scene_body):
                raise FilmsValidationError(
                    "GHOST_VOICE_REFERENCE",
                    f"{clip_prefix}Attached voice reference <Audio {aslot}> is never cited in summary: or detailed_description:.",
                    status_code=400,
                    details={"audio_slot": aslot, "voice_count": voice_count},
                )

    # 4. 8-Step Turbo / Base Zero-LoRA / Realism-off / Talking-clip guard (FS-046 §3.2)
    eff_dm = (
        "dialogue_allowed"
        if (voice_count > 0 or dialogue_locked or eff_voice_mode in ("voice_swap", "precision_override"))
        else dm
    )
    if (
        dialogue_locked
        or eff_voice_mode in ("voice_swap", "precision_override")
        or eff_dm == "dialogue_allowed"
    ) and re.search(r"\br34l1sm\b", prompt, flags=re.IGNORECASE):
        raise FilmsValidationError(
            "FORBIDDEN_PROFILE_COMBO",
            f"{clip_prefix}Realism trigger token `r34l1sm` is forbidden on talking clips (FS-046 §3.2; Realism LoRA is disabled for speech).",
            status_code=400,
            details={
                "clip_index": clip_index,
                "dialogue_locked": dialogue_locked,
                "voice_mode": eff_voice_mode,
                "dialogue_mode": eff_dm,
            },
        )
    if isinstance(render_profile, Mapping):
        wf = str(render_profile.get("workflow_mode") or "").strip().lower()
        use_lora = render_profile.get("use_realism_lora")
        if wf in ("draft_turbo_8step", "draft_turbo_4step", "final_base_zero_lora") or use_lora is False:
            if re.search(r"\br34l1sm\b", prompt, flags=re.IGNORECASE):
                raise FilmsValidationError(
                    "FORBIDDEN_PROFILE_COMBO",
                    "Realism trigger token `r34l1sm` is forbidden when `turbo_8step`, Base Zero-LoRA, or `use_realism_lora=False` is active.",
                    status_code=400,
                    details={"workflow_mode": wf, "use_realism_lora": use_lora},
                )
    elif is_stylized and re.search(r"\br34l1sm\b", prompt, flags=re.IGNORECASE):
        raise FilmsValidationError(
            "FORBIDDEN_PROFILE_COMBO",
            "Realism trigger token `r34l1sm` is forbidden when a stylized visual style is active.",
            status_code=400,
        )

    # 5. Per-clip dialogue guard & official MiniMax-H3 `<d>[Language] ...</d>` technical checks
    if eff_dm == "non_verbal_only":
        if _DIALOGUE_TAG_RE.search(prompt):
            raise FilmsValidationError(
                "SPOKEN_WORDS_EXCEEDED",
                f"{clip_prefix}Spoken dialogue tags `<d>...</d>` are forbidden when clip dialogue_mode is 'non_verbal_only'.",
                status_code=400,
                details={"dialogue_mode": eff_dm, "clip_index": clip_index},
            )
    else:
        for sec_key in (
            "subject_definitions",
            "summary",
            "retention_analysis",
            "overall_soundscape",
            "non_diegetic_music",
        ):
            if _DIALOGUE_TAG_RE.search(sections[sec_key]):
                raise FilmsValidationError(
                    "INVALID_DIALOGUE_SYNTAX",
                    f"{clip_prefix}Spoken dialogue tags `<d>...</d>` are only permitted in detailed_description:, not in {sec_key}:.",
                    status_code=400,
                    details={"section": sec_key, "clip_index": clip_index},
                )
        validate_dialogue_tags_syntax(
            sections["detailed_description"],
            section_name="detailed_description",
            clip_index=clip_index,
        )

    # 6. FS-043 Part 2 dialogue-locked checks: ComfyUI #18311 clean-frame guard & verbatim <d> alignment
    if dialogue_locked and isinstance(dialogue_track, Mapping):
        bad_sub = find_negative_subtitle_phrasing(sections)
        if bad_sub is not None:
            bad_sec, bad_phrase = bad_sub
            raise FilmsValidationError(
                "FORBIDDEN_NEGATIVE_SUBTITLE_PHRASING",
                (
                    f"{clip_prefix}{bad_sec}: contains forbidden negative subtitle phrasing '{bad_phrase}' "
                    "(ComfyUI #18311). Use positive clean-frame wording instead."
                ),
                status_code=400,
                details={"clip_index": clip_index, "section": bad_sec, "phrase": bad_phrase},
            )
        validate_dialogue_locked_prompt_integrity(
            sections["detailed_description"],
            dialogue_track,
            clip_index=clip_index,
        )

    # 7. FS-046 §2.1 Appearance-neutrality & FS-047 Part 1 Set-neutrality gates
    if enforce_appearance_neutrality:
        anat_violations = find_fabricated_anatomy_terms(
            sections,
            allowed_source_text=operator_text,
        )
        if anat_violations:
            first_v = anat_violations[0]
            raise FilmsValidationError(
                "FABRICATED_ANATOMY_TERM",
                (
                    f"{clip_prefix}{first_v['section']}: contains unrequested fabricated anatomy/appearance term "
                    f"'{first_v['matched']}' ('{first_v['term']}'). Describe <Subject N> strictly neutrally from <Picture K> pixels."
                ),
                status_code=400,
                details={
                    "clip_index": clip_index,
                    "section": first_v["section"],
                    "term": first_v["term"],
                    "matched": first_v["matched"],
                    "violations": anat_violations,
                },
            )
        has_fully_preserved_set_ref = any(
            entry["kind"] == "set"
            and entry["frame_role"] == "reference"
            and resolve_effective_visual_retention(entry["ref"], eff_visual_style)["locked_marker"] == "fully_preserved"
            for entry in layout["entries"]
        )
        if has_fully_preserved_set_ref:
            raw_desc_for_set = str(sections.get("detailed_description") or "")
            desc_shot_m = _SHOT_MARKER_RE.search(raw_desc_for_set)
            if desc_shot_m is not None:
                pre_shot_style_opening = raw_desc_for_set[: desc_shot_m.start()]
                shot_action_body = raw_desc_for_set[desc_shot_m.start() :]
            else:
                pre_shot_style_opening = ""
                shot_action_body = raw_desc_for_set

            non_style_sections = {
                "subject_definitions": str(sections.get("subject_definitions") or ""),
                "retention_analysis": str(sections.get("retention_analysis") or ""),
                "summary": str(sections.get("summary") or ""),
                "detailed_description": shot_action_body,
                "overall_soundscape": str(sections.get("overall_soundscape") or ""),
            }
            set_arch_violations = find_fabricated_set_architecture_terms(
                non_style_sections,
                allowed_source_text=operator_text,
            )
            if pre_shot_style_opening.strip():
                style_allowed_source = " ".join(
                    p
                    for p in (
                        str(operator_text or "").strip(),
                        str((eff_visual_style or {}).get("prompt") or "").strip(),
                    )
                    if p
                )
                set_arch_violations.extend(
                    find_fabricated_set_architecture_terms(
                        {"detailed_description": pre_shot_style_opening},
                        allowed_source_text=style_allowed_source,
                    )
                )
            if set_arch_violations:
                first_sv = set_arch_violations[0]
                raise FilmsValidationError(
                    "FABRICATED_SET_ARCHITECTURE_TERM",
                    (
                        f"{clip_prefix}{first_sv['section']}: contains unrequested fabricated indoor/set architecture term "
                        f"'{first_sv['matched']}' ('{first_sv['term']}') over a fully_preserved set reference. "
                        "Describe the attached set strictly neutrally from <Picture K> pixels without inventing corridors, hallways, ceilings, or fluorescent lighting."
                    ),
                    status_code=400,
                    details={
                        "clip_index": clip_index,
                        "section": first_sv["section"],
                        "term": first_sv["term"],
                        "matched": first_sv["matched"],
                        "violations": set_arch_violations,
                    },
                )

    return sections


def normalize_clip_picture_tokens(
    prompt: str,
    references: Sequence[Mapping[str, Any]],
) -> str:
    """
    Normalizes reference placeholders against `references`:
      - For 6-section `Ref2VA` prompts: preserves canonical `<Subject 1..K>` and `<Picture 1..K>`
        bindings while translating any out-of-band `<set_m>`, `set_m`, `<item_m>`, `item_m`
        placeholders into their assigned `<Subject {slot}>`.
      - For legacy flat single-line prompts: deterministically translates `<Subject k>`, `Subject k`,
        `<set_m>`, `set_m`, `<Set m>`, `Set m`, `<item_m>`, and `item_m` into `<Picture {slot}>`.
    Fails fast with `INVALID_PICTURE_SLOT` (`400`) on unassigned placeholders.
    """
    text = str(prompt or "")
    if not text:
        return text

    subject_num_to_slot: Dict[int, int] = {}
    item_num_to_slot: Dict[int, int] = {}
    set_num_to_slot: Dict[int, int] = {}
    person_ordinal = 0
    item_ordinal = 0
    set_ordinal = 0

    for idx, ref in enumerate(references or [], start=1):
        if not isinstance(ref, Mapping):
            continue
        try:
            slot = int(ref.get("picture_slot") or idx)
        except (TypeError, ValueError):
            slot = idx
        kind = _norm_ref_kind(ref)

        label = str(ref.get("label") or "").strip()
        set_id = str(ref.get("set_id") or "").strip()
        item_id = str(ref.get("item_id") or "").strip()

        matched_subj = False
        matched_set = False
        matched_item = False
        if label:
            ms = re.fullmatch(r"subject\s*(\d+)", label, flags=re.IGNORECASE)
            if ms:
                subject_num_to_slot[int(ms.group(1))] = slot
                matched_subj = True
            mst = re.fullmatch(r"set[\s_]*(\d+)", label, flags=re.IGNORECASE)
            if mst:
                set_num_to_slot[int(mst.group(1))] = slot
                matched_set = True
            mit = re.fullmatch(r"item[\s_]*(\d+)", label, flags=re.IGNORECASE)
            if mit:
                item_num_to_slot[int(mit.group(1))] = slot
                matched_item = True
        if set_id:
            mst2 = re.fullmatch(r"set[\s_]*(\d+)", set_id, flags=re.IGNORECASE)
            if mst2:
                set_num_to_slot[int(mst2.group(1))] = slot
                matched_set = True
        if item_id:
            mit2 = re.fullmatch(r"item[\s_]*(\d+)", item_id, flags=re.IGNORECASE)
            if mit2:
                item_num_to_slot[int(mit2.group(1))] = slot
                matched_item = True

        if kind == "person":
            person_ordinal += 1
            if not matched_subj and person_ordinal not in subject_num_to_slot:
                subject_num_to_slot[person_ordinal] = slot
        elif kind in ("weapon", "prop", "vehicle"):
            item_ordinal += 1
            if not matched_item and item_ordinal not in item_num_to_slot:
                item_num_to_slot[item_ordinal] = slot
        elif kind == "style":
            pass
        else:
            set_ordinal += 1
            if not matched_set and set_ordinal not in set_num_to_slot:
                set_num_to_slot[set_ordinal] = slot

    layout = compute_visual_slot_layout(references or ())
    ref2va_set_to_subj: Dict[int, int] = {}
    ref2va_item_to_subj: Dict[int, int] = {}
    r2v_set_ord = 0
    r2v_item_ord = 0
    for entry in layout["entries"]:
        s_slot = entry["subject_slot"]
        if s_slot is None:
            continue
        r_kind = entry["kind"]
        r_ref = entry["ref"]
        r_lbl = str(r_ref.get("label") or "").strip()
        r_set_id = str(r_ref.get("set_id") or "").strip()
        r_item_id = str(r_ref.get("item_id") or "").strip()
        if r_kind in ("weapon", "prop", "vehicle"):
            r2v_item_ord += 1
            mit = re.fullmatch(r"item[\s_]*(\d+)", r_item_id or r_lbl, flags=re.IGNORECASE)
            ref2va_item_to_subj[int(mit.group(1)) if mit else r2v_item_ord] = s_slot
        elif r_kind == "set":
            r2v_set_ord += 1
            mst = re.fullmatch(r"set[\s_]*(\d+)", r_set_id or r_lbl, flags=re.IGNORECASE)
            ref2va_set_to_subj[int(mst.group(1)) if mst else r2v_set_ord] = s_slot

    if is_ref2va_prompt(text):
        def _replace_set_ref2va(match: re.Match[str]) -> str:
            num = int(match.group(1))
            slot = ref2va_set_to_subj.get(num)
            if slot is None:
                raise FilmsValidationError(
                    "INVALID_PICTURE_SLOT",
                    f"Prompt references unassigned set placeholder '{match.group(0)}' (available sets: {sorted(ref2va_set_to_subj.keys())}).",
                    status_code=400,
                    details={"placeholder": match.group(0), "available_sets": sorted(ref2va_set_to_subj.keys())},
                )
            return f"<Subject {slot}>"

        def _replace_item_ref2va(match: re.Match[str]) -> str:
            num = int(match.group(1))
            slot = ref2va_item_to_subj.get(num)
            if slot is None:
                raise FilmsValidationError(
                    "INVALID_PICTURE_SLOT",
                    f"Prompt references unassigned item placeholder '{match.group(0)}' (available items: {sorted(ref2va_item_to_subj.keys())}).",
                    status_code=400,
                    details={"placeholder": match.group(0), "available_items": sorted(ref2va_item_to_subj.keys())},
                )
            return f"<Subject {slot}>"

        text = _ANGLE_SET_RE.sub(_replace_set_ref2va, text)
        text = _BARE_SET_UNDERSCORE_RE.sub(_replace_set_ref2va, text)
        text = _ANGLE_ITEM_RE.sub(_replace_item_ref2va, text)
        text = _BARE_ITEM_UNDERSCORE_RE.sub(_replace_item_ref2va, text)
        text = _ANGLE_SUBJECT_RE.sub(lambda m: f"<Subject {int(m.group(1))}>", text)
        text = _PICTURE_TOKEN_RE.sub(lambda m: f"<Picture {int(m.group(1))}>", text)
        return text

    def _replace_subject(match: re.Match[str]) -> str:
        num = int(match.group(1))
        slot = subject_num_to_slot.get(num)
        if slot is None:
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"Prompt references unassigned subject placeholder '{match.group(0)}' (available subjects: {sorted(subject_num_to_slot.keys())}).",
                status_code=400,
                details={"placeholder": match.group(0), "available_subjects": sorted(subject_num_to_slot.keys())},
            )
        return f"<Picture {slot}>"

    def _replace_set(match: re.Match[str]) -> str:
        num = int(match.group(1))
        slot = set_num_to_slot.get(num)
        if slot is None:
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"Prompt references unassigned set placeholder '{match.group(0)}' (available sets: {sorted(set_num_to_slot.keys())}).",
                status_code=400,
                details={"placeholder": match.group(0), "available_sets": sorted(set_num_to_slot.keys())},
            )
        return f"<Picture {slot}>"

    def _replace_item(match: re.Match[str]) -> str:
        num = int(match.group(1))
        slot = item_num_to_slot.get(num)
        if slot is None:
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"Prompt references unassigned item placeholder '{match.group(0)}' (available items: {sorted(item_num_to_slot.keys())}).",
                status_code=400,
                details={"placeholder": match.group(0), "available_items": sorted(item_num_to_slot.keys())},
            )
        return f"<Picture {slot}>"

    text = _ANGLE_SUBJECT_RE.sub(_replace_subject, text)
    text = _BARE_SUBJECT_RE.sub(_replace_subject, text)
    text = _ANGLE_SET_RE.sub(_replace_set, text)
    text = _BARE_SET_UNDERSCORE_RE.sub(_replace_set, text)
    text = _BARE_SET_LABEL_RE.sub(_replace_set, text)
    text = _ANGLE_ITEM_RE.sub(_replace_item, text)
    text = _BARE_ITEM_UNDERSCORE_RE.sub(_replace_item, text)
    text = _PICTURE_TOKEN_RE.sub(lambda m: f"<Picture {int(m.group(1))}>", text)
    return text


def validate_picture_tokens(prompt: str, ref_count: int) -> List[int]:
    """
    Validates that every `<Picture N>` (and `<Subject N>` in 6-section `Ref2VA` prompts)
    satisfies `1 <= N <= ref_count` and that no unresolved placeholders remain.
    Returns sorted unique slot indices referenced.
    """
    text = str(prompt or "")
    limit = int(ref_count)
    if is_ref2va_prompt(text):
        for leftover_re in (_ANGLE_SET_RE, _BARE_SET_UNDERSCORE_RE, _ANGLE_ITEM_RE, _BARE_ITEM_UNDERSCORE_RE):
            leftover = leftover_re.search(text)
            if leftover:
                raise FilmsValidationError(
                    "INVALID_PICTURE_SLOT",
                    f"Unresolved reference placeholder '{leftover.group(0)}' found in Ref2VA prompt; expected <Subject 1..{limit}> / <Picture 1..{limit}>.",
                    status_code=400,
                    details={"placeholder": leftover.group(0), "ref_count": limit},
                )
        used_slots: set[int] = set()
        for pat in (_PICTURE_TOKEN_RE, _ANGLE_SUBJECT_RE):
            for match in pat.finditer(text):
                slot = int(match.group(1))
                if slot < 1 or slot > limit:
                    raise FilmsValidationError(
                        "INVALID_PICTURE_SLOT",
                        f"Prompt references slot {slot} ({match.group(0)}), outside valid reference slot range 1..{limit}.",
                        status_code=400,
                        details={"slot": slot, "ref_count": limit},
                    )
                used_slots.add(slot)
        return sorted(used_slots)

    for leftover_re in (
        _ANGLE_SUBJECT_RE,
        _BARE_SUBJECT_RE,
        _ANGLE_SET_RE,
        _BARE_SET_UNDERSCORE_RE,
        _ANGLE_ITEM_RE,
        _BARE_ITEM_UNDERSCORE_RE,
    ):
        leftover = leftover_re.search(text)
        if leftover:
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"Unresolved reference placeholder '{leftover.group(0)}' found in clip prompt; expected canonical <Picture 1..{limit}>.",
                status_code=400,
                details={"placeholder": leftover.group(0), "ref_count": limit},
            )

    used_slots = set()
    for match in _PICTURE_TOKEN_RE.finditer(text):
        slot = int(match.group(1))
        if slot < 1 or slot > limit:
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"Prompt references <Picture {slot}>, outside valid reference slot range 1..{limit}.",
                status_code=400,
                details={"slot": slot, "ref_count": limit},
            )
        used_slots.add(slot)
    return sorted(used_slots)


def list_render_profiles(channel_kind: Optional[str] = None) -> List[Dict[str, Any]]:
    """Returns canonical render profiles in deterministic operator order for the channel kind."""
    if channel_kind is not None and normalize_channel_kind(channel_kind) == CHANNEL_KIND_CHARACTER_SWAP:
        from platodoom.character_swap import list_character_swap_render_profiles

        return list_character_swap_render_profiles()
    return [
        copy.deepcopy(RENDER_PROFILE_REGISTRY["turbo_8step"]),
        copy.deepcopy(RENDER_PROFILE_REGISTRY["base_20step"]),
        copy.deepcopy(RENDER_PROFILE_REGISTRY["base_30step"]),
        copy.deepcopy(RENDER_PROFILE_REGISTRY["realism_30step"]),
    ]


# ---------------------------------------------------------------------------
# Sticky Render Profile Normalization & Hard Safety Invariant
# ---------------------------------------------------------------------------
_CHARACTER_SWAP_PROFILE_IDS_FOR_GUARD: frozenset[str] = frozenset(
    {
        "swap_turbo_8step",
        "swap_hero_30step",
        "swap_turbo",
        "swap_hero",
        "swap_8step",
        "swap_30step",
        "fl2v_turbo_8step",
        "swap_undistilled_30step",
    }
)


def normalize_channel_kind(raw_kind: Any, *, channel_id: Optional[str] = None) -> str:
    val = str(raw_kind or "").strip().lower().replace("-", "_")
    if val in ("character_swap", "swap", "v2v", "video_to_video"):
        return CHANNEL_KIND_CHARACTER_SWAP
    if val in ("ref2va", "episode", "ref2va_episode"):
        return CHANNEL_KIND_REF2VA
    if not val:
        cid_low = str(channel_id or "").strip().lower()
        if cid_low == CHARACTER_SWAP_CHANNEL_ID:
            return CHANNEL_KIND_CHARACTER_SWAP
        return CHANNEL_KIND_REF2VA
    raise FilmsValidationError(
        "INVALID_CHANNEL_KIND",
        f"Unsupported channel_kind '{raw_kind}'. Choose 'ref2va' or 'character_swap'.",
        status_code=400,
    )


def get_channel_kind(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """Determines whether a channel is `'ref2va'` or `'character_swap'`."""
    cid = validate_channel_id(channel_id)
    if cid == KNIGHTCORE_CHANNEL_ID:
        return CHANNEL_KIND_REF2VA
    if cid == CHARACTER_SWAP_CHANNEL_ID:
        return CHANNEL_KIND_CHARACTER_SWAP
    cfg = dict(config) if isinstance(config, Mapping) else load_user_config(env=dict(env) if env is not None else None)
    films_block = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
    channels_block = films_block.get("channels") if isinstance(films_block.get("channels"), Mapping) else {}
    raw_ch = channels_block.get(cid) if isinstance(channels_block.get(cid), Mapping) else {}
    raw_kind = raw_ch.get("channel_kind")
    if raw_kind:
        return normalize_channel_kind(raw_kind, channel_id=cid)
    rp = str(raw_ch.get("render_profile") or "").strip().lower()
    if rp in _CHARACTER_SWAP_PROFILE_IDS_FOR_GUARD:
        return CHANNEL_KIND_CHARACTER_SWAP
    return CHANNEL_KIND_REF2VA


def _parse_validated_steps(steps: Any) -> Optional[int]:
    if steps is None or (isinstance(steps, str) and not steps.strip()):
        return None
    if isinstance(steps, bool):
        raise FilmsValidationError(
            "INVALID_RENDER_PROFILE",
            f"Render steps must be an integer, not bool ({steps!r}).",
            status_code=400,
        )
    if isinstance(steps, float):
        if not steps.is_integer():
            raise FilmsValidationError(
                "INVALID_RENDER_PROFILE",
                f"Render steps must be a whole integer; got {steps}.",
                status_code=400,
            )
        return int(steps)
    if isinstance(steps, int):
        return steps
    if isinstance(steps, str) and re.fullmatch(r"\s*[+-]?\d+\s*", steps):
        return int(steps.strip())
    raise FilmsValidationError(
        "INVALID_RENDER_PROFILE",
        f"Render steps must be an integer; got {steps!r}.",
        status_code=400,
    )


def resolve_render_profile(
    profile_id: Optional[Union[str, Mapping[str, Any]]] = None,
    *,
    workflow_mode: Optional[str] = None,
    use_realism_lora: Optional[bool] = None,
    realism_lora_strength: Optional[float] = None,
    steps: Optional[int] = None,
    strict: bool = True,
    channel_kind: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Normalizes render profile selection and enforces channel-kind isolation + hard safety guards:
      - If `channel_kind == "character_swap"`: delegates strictly to `resolve_character_swap_profile`.
      - If `channel_kind == "ref2va"` (or omitted): supports `realism_30step`, `base_30step`,
        `base_20step`, and `turbo_8step`, validates `steps` strictly, enforces Turbo & Base Zero-LoRA
        guards, and promotes `(realism_30step, use_realism_lora=False)` cleanly to Base Zero-LoRA.
    """
    if isinstance(profile_id, Mapping):
        rp_map = profile_id
        profile_id = rp_map.get("profile_id")
        if workflow_mode is None:
            workflow_mode = rp_map.get("workflow_mode")
        if use_realism_lora is None and "use_realism_lora" in rp_map:
            use_realism_lora = rp_map.get("use_realism_lora")
        if realism_lora_strength is None and "realism_lora_strength" in rp_map:
            realism_lora_strength = rp_map.get("realism_lora_strength")
        if steps is None and rp_map.get("steps") is not None:
            steps = rp_map.get("steps")
        if channel_kind is None and rp_map.get("channel_kind"):
            channel_kind = str(rp_map.get("channel_kind"))

    eff_kind = normalize_channel_kind(channel_kind) if channel_kind else CHANNEL_KIND_REF2VA
    if eff_kind == CHANNEL_KIND_CHARACTER_SWAP:
        from platodoom.character_swap import resolve_character_swap_profile

        return resolve_character_swap_profile(
            profile_id=profile_id,
            workflow_mode=workflow_mode,
            use_realism_lora=use_realism_lora,
            realism_lora_strength=realism_lora_strength,
            strict=strict,
        )

    for raw_check in (profile_id, workflow_mode):
        if raw_check is not None and str(raw_check).strip().lower() in _CHARACTER_SWAP_PROFILE_IDS_FOR_GUARD:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                f"Character Swap profile '{raw_check}' is forbidden on Ref2VA episode channels. "
                "Choose 'realism_30step', 'base_30step', 'base_20step', or 'turbo_8step'.",
                status_code=400,
                details={"requested_profile": str(raw_check), "channel_kind": CHANNEL_KIND_REF2VA},
            )

    parsed_steps = _parse_validated_steps(steps)

    resolved_id: Optional[str] = None
    if profile_id is not None and str(profile_id).strip():
        raw_id = str(profile_id).strip().lower()
        resolved_id = _RENDER_PROFILE_ALIASES.get(raw_id)
        if resolved_id is None:
            raise FilmsValidationError(
                "INVALID_RENDER_PROFILE",
                f"Unknown render profile '{profile_id}'. Choose one of: {', '.join(RENDER_PROFILE_REGISTRY.keys())}.",
                status_code=400,
                details={"requested_profile": raw_id, "valid_profiles": list(RENDER_PROFILE_REGISTRY.keys())},
            )

    if workflow_mode is not None and str(workflow_mode).strip():
        norm_wf = str(workflow_mode).strip().lower()
        wf_mapped = _WORKFLOW_MODE_TO_PROFILE_ID.get(norm_wf)
        if wf_mapped is None:
            raise FilmsValidationError(
                "INVALID_WORKFLOW_MODE",
                f"Unknown workflow_mode '{workflow_mode}'. Valid modes: {', '.join(_WORKFLOW_MODE_TO_PROFILE_ID.keys())}.",
                status_code=400,
            )
        if resolved_id is None:
            resolved_id = wf_mapped
        elif RENDER_PROFILE_REGISTRY[resolved_id]["workflow_mode"] != norm_wf and wf_mapped != resolved_id:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                f"render_profile '{resolved_id}' does not match workflow_mode '{norm_wf}'.",
                status_code=400,
            )

    if resolved_id is None:
        resolved_id = DEFAULT_RENDER_PROFILE_ID

    base = copy.deepcopy(RENDER_PROFILE_REGISTRY[resolved_id])
    eff_wf = base["workflow_mode"]

    if eff_wf in ("draft_turbo_8step", "draft_turbo_4step"):
        if parsed_steps is not None and parsed_steps != 8:
            raise FilmsValidationError(
                "INVALID_RENDER_PROFILE",
                f"8-step Turbo profile requires steps == 8; got {parsed_steps}.",
                status_code=400,
                details={"profile_id": resolved_id, "steps": parsed_steps},
            )
        if strict and use_realism_lora is True:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                "FORBIDDEN COMBINATION: 8-step Turbo (`draft_turbo_8step`) cannot be combined with "
                "Realism LoRA (`use_realism_lora=True`). Disable Realism LoRA or switch to `realism_30step`.",
                status_code=400,
                details={
                    "profile_id": resolved_id,
                    "workflow_mode": eff_wf,
                    "use_realism_lora": True,
                },
            )
        if strict and realism_lora_strength is not None and float(realism_lora_strength) > 0.0:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                "FORBIDDEN COMBINATION: 8-step Turbo requires `realism_lora_strength == 0.0` with Realism LoRA disabled.",
                status_code=400,
                details={
                    "profile_id": resolved_id,
                    "workflow_mode": eff_wf,
                    "realism_lora_strength": float(realism_lora_strength),
                },
            )
        base["use_realism_lora"] = False
        base["realism_lora_strength"] = 0.0
        base["realism_trigger_token"] = ""
        return base

    if parsed_steps is not None:
        if parsed_steps < MIN_BASE_STEPS or parsed_steps > MAX_BASE_STEPS:
            raise FilmsValidationError(
                "INVALID_RENDER_PROFILE",
                f"Render steps must be between {MIN_BASE_STEPS} and {MAX_BASE_STEPS} (UI options: 20 or 30); got {parsed_steps}.",
                status_code=400,
                details={"profile_id": resolved_id, "steps": parsed_steps},
            )

    if eff_wf == "final_base_zero_lora":
        if strict and use_realism_lora is True:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                "FORBIDDEN COMBINATION: Base Zero-LoRA stylized profile cannot enable Realism LoRA (`use_realism_lora=True`).",
                status_code=400,
                details={"profile_id": resolved_id, "workflow_mode": eff_wf, "use_realism_lora": True},
            )
        if strict and realism_lora_strength is not None and float(realism_lora_strength) > 0.0:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                "FORBIDDEN COMBINATION: Base Zero-LoRA stylized profile requires `realism_lora_strength == 0.0`.",
                status_code=400,
                details={"profile_id": resolved_id, "workflow_mode": eff_wf, "realism_lora_strength": float(realism_lora_strength)},
            )
        eff_steps = parsed_steps if parsed_steps is not None else int(base["steps"])
        if eff_steps == 20:
            base = copy.deepcopy(RENDER_PROFILE_REGISTRY["base_20step"])
        elif eff_steps == 30:
            base = copy.deepcopy(RENDER_PROFILE_REGISTRY["base_30step"])
        else:
            base["steps"] = eff_steps
        base["use_realism_lora"] = False
        base["realism_lora_strength"] = 0.0
        base["realism_trigger_token"] = ""
        base["lora_repo"] = ""
        base["lora_filename"] = ""
        base["shift_video"] = 12.0
        base["shift_audio"] = 3.0
        return base

    # Non-turbo Realism profile (`realism_30step`): promote cleanly to Base Zero-LoRA if `use_realism_lora=False`
    if use_realism_lora is False:
        eff_steps = parsed_steps if parsed_steps is not None else DEFAULT_BASE_STEPS
        promoted = copy.deepcopy(
            RENDER_PROFILE_REGISTRY["base_20step"] if eff_steps == 20 else RENDER_PROFILE_REGISTRY["base_30step"]
        )
        promoted["steps"] = eff_steps
        return promoted

    if parsed_steps is not None:
        base["steps"] = parsed_steps
    base["use_realism_lora"] = True
    if realism_lora_strength is not None:
        strength_val = float(realism_lora_strength)
        if not (0.0 < strength_val <= 1.25):
            raise FilmsValidationError(
                "INVALID_RENDER_PROFILE",
                f"realism_lora_strength must be within (0.0, 1.25]; got {strength_val}.",
                status_code=400,
            )
        base["realism_lora_strength"] = round(strength_val, 3)
    base["realism_trigger_token"] = "r34l1sm"
    base["shift_video"] = 12.0
    base["shift_audio"] = 3.0
    return base


def resolve_effective_render_profile_for_style(
    requested_profile: Any = None,
    *,
    visual_style: Optional[Mapping[str, Any]] = None,
    steps: Optional[int] = None,
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    env: Optional[Mapping[str, str]] = None,
    strict: bool = True,
    has_precision_override: bool = False,
    has_talking_clips: bool = False,
) -> Dict[str, Any]:
    """
    Resolves the effective Ref2VA render profile with FS-028 visual-style & FS-046 routing:
      - Preserves `turbo_8step` as the default across BOTH photorealistic and stylized channels
        (attaching `stylized_turbo_advisory=True` when stylized, and non-blocking
        `precision_override_turbo_advisory=True` when `has_precision_override=True`, EC-08).
      - Stylized episode/clip (or Style Reference attached): auto-switches `realism_30step`
        to `base_20step` (`DEFAULT_BASE_STEPS=20`) or `base_30step` when `steps=30`
        (`final_base_zero_lora`, `auto_switched_from_realism=True`).
      - Talking clips (`has_talking_clips=True`) with `use_realism_lora=True` auto-route to
        `base_20step` (or `base_30step` when `steps=30`, `talking_clip_realism_disabled=True`, §3.2).
      - Never silently overrides an operator's sticky `base_20step` / `base_30step` back to
        `realism_30step` or `turbo_8step` (EC-07).
    """
    eff_style = resolve_visual_style(
        episode_style=visual_style,
        has_style_reference=True
        if isinstance(visual_style, Mapping) and bool(visual_style.get("triggered_by_style_ref"))
        else None,
    )
    is_stylized = bool(eff_style.get("is_stylized"))

    req_steps = steps
    if isinstance(requested_profile, Mapping):
        if req_steps is None and requested_profile.get("steps") is not None:
            req_steps = requested_profile.get("steps")
        resolved = resolve_render_profile(
            profile_id=requested_profile.get("profile_id") or requested_profile.get("render_profile_id"),
            workflow_mode=requested_profile.get("workflow_mode"),
            use_realism_lora=requested_profile.get("use_realism_lora"),
            realism_lora_strength=requested_profile.get("realism_lora_strength"),
            steps=req_steps,
            strict=strict,
            channel_kind=CHANNEL_KIND_REF2VA,
        )
    elif isinstance(requested_profile, str) and requested_profile.strip():
        resolved = resolve_render_profile(
            profile_id=requested_profile.strip(),
            steps=req_steps,
            strict=strict,
            channel_kind=CHANNEL_KIND_REF2VA,
        )
    else:
        sticky = get_sticky_render_profile(channel_id, env=env)
        resolved = resolve_render_profile(
            profile_id=sticky.get("profile_id"),
            steps=req_steps if (req_steps is not None and sticky.get("workflow_mode") != "draft_turbo_8step") else None,
            strict=strict,
            channel_kind=CHANNEL_KIND_REF2VA,
        )

    def _attach_precision_advisory(rp_obj: Dict[str, Any]) -> Dict[str, Any]:
        if has_precision_override and rp_obj.get("profile_id") == "turbo_8step":
            rp_obj["precision_override_turbo_advisory"] = True
            rp_obj["precision_override_advisory_message"] = (
                "Precision Override audio conditioning performs best on 20-Step Base (Max Detail); "
                "8-Step Turbo remains active and may yield softer lip-sync alignment."
            )
        return rp_obj

    wf = str(resolved.get("workflow_mode") or "").strip().lower()
    if is_stylized:
        if wf in ("draft_turbo_8step", "draft_turbo_4step"):
            resolved["auto_switched_from_realism"] = False
            resolved["stylized_turbo_advisory"] = True
            return _attach_precision_advisory(resolved)
        if wf != "final_base_zero_lora":
            eff_steps = _parse_validated_steps(req_steps)
            if eff_steps is None:
                prefs = get_channel_preferences(channel_id, env=env)
                eff_steps = int(prefs.get("base_steps") or DEFAULT_BASE_STEPS)
            base_rp = resolve_render_profile(
                "base_20step" if eff_steps == 20 else "base_30step",
                steps=eff_steps,
                strict=strict,
                channel_kind=CHANNEL_KIND_REF2VA,
            )
            base_rp["auto_switched_from_realism"] = True
            if has_talking_clips:
                base_rp["talking_clip_realism_disabled"] = True
            return _attach_precision_advisory(base_rp)
        if req_steps is not None:
            resolved = resolve_render_profile(
                resolved["profile_id"],
                steps=req_steps,
                strict=strict,
                channel_kind=CHANNEL_KIND_REF2VA,
            )
        resolved["auto_switched_from_realism"] = False
        return _attach_precision_advisory(resolved)

    # Photorealistic mode: disable Realism LoRA on talking clips (FS-046 §3.2)
    if has_talking_clips and bool(resolved.get("use_realism_lora")):
        eff_steps = _parse_validated_steps(req_steps)
        if eff_steps is None:
            prefs = get_channel_preferences(channel_id, env=env)
            eff_steps = int(prefs.get("base_steps") or DEFAULT_BASE_STEPS)
        base_rp = resolve_render_profile(
            "base_20step" if eff_steps == 20 else "base_30step",
            steps=eff_steps,
            strict=strict,
            channel_kind=CHANNEL_KIND_REF2VA,
        )
        base_rp["auto_switched_from_realism"] = True
        base_rp["talking_clip_realism_disabled"] = True
        return _attach_precision_advisory(base_rp)

    resolved["auto_switched_from_realism"] = False
    return _attach_precision_advisory(resolved)


def _read_raw_user_config_channel(
    channel_id: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Reads raw on-disk `films.channels.<channel_id>` keys from `~/.platodoom/config.json`
    without `DEFAULT_USER_CONFIG_SCHEMA` deep-merge so fresh workspaces default cleanly
    to FS-046's `turbo_8step` and `base_steps=20` without touching `platodoom/config.py`.
    """
    try:
        cfg_path = resolve_user_config_path(env=dict(env) if env is not None else None)
        if not cfg_path.is_file():
            return {}
        raw_doc = json.loads(cfg_path.read_text(encoding="utf-8"))
        if not isinstance(raw_doc, Mapping):
            return {}
        films_raw = raw_doc.get("films")
        if not isinstance(films_raw, Mapping):
            return {}
        ch_map = films_raw.get("channels")
        if not isinstance(ch_map, Mapping):
            return {}
        ch_raw = ch_map.get(channel_id)
        return dict(ch_raw) if isinstance(ch_raw, Mapping) else {}
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# Persistent Channel Preferences & Sticky Render Profile (`~/.platodoom/config.json`)
# ---------------------------------------------------------------------------
def get_active_channel_id(
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """Reads `films.active_channel_id` from `~/.platodoom/config.json` (defaulting to `'knightcore'`)."""
    cfg = dict(config) if isinstance(config, Mapping) else load_user_config(env=dict(env) if env is not None else None)
    films_block = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
    raw = str(films_block.get("active_channel_id") or KNIGHTCORE_CHANNEL_ID).strip().lower()
    if raw and CHANNEL_ID_RE.fullmatch(raw):
        return raw
    return KNIGHTCORE_CHANNEL_ID


def _align_unpersisted_channel_defaults(
    cfg: Dict[str, Any],
    *,
    env: Optional[Mapping[str, str]] = None,
) -> None:
    """
    Prevents `platodoom/config.py`'s legacy `knightcore` defaults (`realism_30step`, `base_steps=30`)
    from leaking onto disk whenever `save_user_config` writes `~/.platodoom/config.json` on a fresh
    workspace where those keys were never explicitly persisted by the operator.
    """
    films_block = cfg.get("films")
    if not isinstance(films_block, dict):
        return
    channels_block = films_block.get("channels")
    if not isinstance(channels_block, dict):
        return
    for ch_id, ch_obj in channels_block.items():
        if not isinstance(ch_obj, dict):
            continue
        ch_kind = str(ch_obj.get("channel_kind") or "").strip().lower()
        if ch_kind == CHANNEL_KIND_CHARACTER_SWAP or ch_id == CHARACTER_SWAP_CHANNEL_ID:
            continue
        raw_disk_ch = _read_raw_user_config_channel(str(ch_id), env=env)
        if "render_profile" not in raw_disk_ch:
            ch_obj["render_profile"] = DEFAULT_RENDER_PROFILE_ID
        if "base_steps" not in raw_disk_ch:
            ch_obj["base_steps"] = DEFAULT_BASE_STEPS


def set_active_channel_id(
    channel_id: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """Validates and atomically persists `films.active_channel_id` in `~/.platodoom/config.json`."""
    cid = validate_channel_id(channel_id)
    eff_env = dict(env) if env is not None else None
    cfg = load_user_config(env=eff_env)
    _align_unpersisted_channel_defaults(cfg, env=eff_env)
    films_block = dict(cfg.get("films")) if isinstance(cfg.get("films"), Mapping) else {}
    films_block["active_channel_id"] = cid
    cfg["films"] = films_block
    save_user_config(cfg, env=eff_env)
    return cid


def get_channel_preferences(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    cid = validate_channel_id(channel_id)
    cfg = dict(config) if isinstance(config, Mapping) else load_user_config(env=dict(env) if env is not None else None)
    films_block = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
    channels_block = films_block.get("channels") if isinstance(films_block.get("channels"), Mapping) else {}
    raw_ch = channels_block.get(cid) if isinstance(channels_block.get(cid), Mapping) else {}

    channel_kind = get_channel_kind(cid, config=cfg, env=env)
    backend = str(raw_ch.get("compiler_backend") or DEFAULT_COMPILER_BACKEND).strip().lower()
    if backend not in VALID_COMPILER_BACKENDS:
        backend = DEFAULT_COMPILER_BACKEND

    if channel_kind == CHANNEL_KIND_CHARACTER_SWAP:
        from platodoom.character_swap import (
            DEFAULT_SAM_CONFIG,
            DEFAULT_SWAP_RENDER_PROFILE_ID,
            DEFAULT_SWAP_STYLE,
            VALID_SAM_SELECTIONS,
            VALID_SWAP_RESOLUTION_CAPS,
            normalize_swap_style,
            resolve_character_swap_profile,
        )

        raw_profile = raw_ch.get("render_profile") or DEFAULT_SWAP_RENDER_PROFILE_ID
        try:
            resolved_profile = resolve_character_swap_profile(str(raw_profile), strict=False)
        except FilmsValidationError:
            resolved_profile = resolve_character_swap_profile(DEFAULT_SWAP_RENDER_PROFILE_ID, strict=False)

        default_title = (
            "character-swap — Video-to-Video Character Swap (V1.5)"
            if cid == CHARACTER_SWAP_CHANNEL_ID
            else f"{cid} — Character Swap Channel"
        )
        display_title = str(raw_ch.get("display_title") or "").strip() or default_title
        default_sam_target = str(raw_ch.get("default_sam_target") or DEFAULT_SAM_CONFIG["target_description"]).strip() or "person"
        default_sam_selection = str(raw_ch.get("default_sam_selection") or DEFAULT_SAM_CONFIG["selection"]).strip().lower()
        if default_sam_selection not in VALID_SAM_SELECTIONS:
            default_sam_selection = "largest"
        try:
            default_sam_index = max(0, int(raw_ch.get("default_sam_index", 0) or 0))
        except (TypeError, ValueError):
            default_sam_index = 0
        try:
            default_sam_expansion_px = max(0, min(160, int(raw_ch.get("default_sam_expansion_px", 64))))
        except (TypeError, ValueError):
            default_sam_expansion_px = 64
        try:
            default_sam_detect_threshold = max(0.05, min(0.99, float(raw_ch.get("default_sam_detect_threshold", 0.35))))
        except (TypeError, ValueError):
            default_sam_detect_threshold = 0.35
        try:
            default_sam_track_threshold = max(0.05, min(0.99, float(raw_ch.get("default_sam_track_threshold", 0.50))))
        except (TypeError, ValueError):
            default_sam_track_threshold = 0.50
        default_sam_recover_empty_frames = bool(raw_ch.get("default_sam_recover_empty_frames", True))
        default_resolution_cap = str(raw_ch.get("default_resolution_cap") or "768").strip()
        if default_resolution_cap not in VALID_SWAP_RESOLUTION_CAPS:
            default_resolution_cap = "768"
        default_prompt_refiner = bool(raw_ch.get("default_prompt_refiner", True))
        default_swap_style = normalize_swap_style(
            raw_ch.get("default_swap_style"),
            default=DEFAULT_SWAP_STYLE,
            strict=False,
        )
        watermark_enabled = bool(raw_ch.get("watermark_enabled", True))

        return {
            "channel_id": cid,
            "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
            "display_title": display_title,
            "render_profile": resolved_profile["profile_id"],
            "sticky_render_profile": resolved_profile,
            "compiler_backend": backend,
            "default_swap_style": default_swap_style,
            "default_prompt_refiner": default_prompt_refiner,
            "default_sam_target": default_sam_target,
            "default_sam_selection": default_sam_selection,
            "default_sam_index": default_sam_index,
            "default_sam_expansion_px": default_sam_expansion_px,
            "default_sam_detect_threshold": round(default_sam_detect_threshold, 3),
            "default_sam_track_threshold": round(default_sam_track_threshold, 3),
            "default_sam_recover_empty_frames": default_sam_recover_empty_frames,
            "default_resolution_cap": default_resolution_cap,
            "watermark_enabled": watermark_enabled,
        }

    raw_disk_ch = _read_raw_user_config_channel(cid, env=env) if not isinstance(config, Mapping) else None
    if raw_disk_ch is not None:
        raw_profile = raw_disk_ch.get("render_profile") or DEFAULT_RENDER_PROFILE_ID
    else:
        raw_profile = raw_ch.get("render_profile") or DEFAULT_RENDER_PROFILE_ID
    try:
        resolved_profile = resolve_render_profile(str(raw_profile), strict=False, channel_kind=CHANNEL_KIND_REF2VA)
    except FilmsValidationError:
        resolved_profile = resolve_render_profile(DEFAULT_RENDER_PROFILE_ID, strict=False, channel_kind=CHANNEL_KIND_REF2VA)

    try:
        clip_count = int(raw_ch.get("default_clip_count") or DEFAULT_EPISODE_CLIPS)
    except (TypeError, ValueError):
        clip_count = DEFAULT_EPISODE_CLIPS
    clip_count = max(MIN_EPISODE_CLIPS, min(SEED_BANK_MONTAGE_MAX_CLIPS, clip_count))

    autopilot = bool(raw_ch.get("autopilot", False))

    try:
        target_knight_count = int(raw_ch.get("target_knight_count") or DEFAULT_TARGET_KNIGHT_COUNT)
    except (TypeError, ValueError):
        target_knight_count = DEFAULT_TARGET_KNIGHT_COUNT
    target_knight_count = max(MIN_TARGET_KNIGHT_COUNT, min(MAX_TARGET_KNIGHT_COUNT, target_knight_count))

    raw_excl_subj = raw_ch.get("excluded_subject_ids")
    excluded_subject_ids = (
        list(dict.fromkeys(str(x).strip() for x in raw_excl_subj if str(x).strip()))
        if isinstance(raw_excl_subj, (list, tuple))
        else []
    )
    raw_excl_sets = raw_ch.get("excluded_set_ids")
    excluded_set_ids = (
        list(dict.fromkeys(str(x).strip() for x in raw_excl_sets if str(x).strip()))
        if isinstance(raw_excl_sets, (list, tuple))
        else []
    )
    raw_excl_items = raw_ch.get("excluded_item_ids")
    excluded_item_ids = (
        list(dict.fromkeys(str(x).strip() for x in raw_excl_items if str(x).strip()))
        if isinstance(raw_excl_items, (list, tuple))
        else []
    )

    default_title = (
        "knightcore — Candid Late-Night Physical Comedy"
        if cid == KNIGHTCORE_CHANNEL_ID
        else f"{cid} — Custom Channel"
    )
    display_title = str(raw_ch.get("display_title") or "").strip() or default_title

    raw_vibe = raw_ch.get("aesthetic_vibe")
    if raw_vibe is None:
        aesthetic_vibe = KNIGHTCORE_DEFAULT_AESTHETIC_VIBE if cid == KNIGHTCORE_CHANNEL_ID else ""
    else:
        aesthetic_vibe = str(raw_vibe).strip()

    dialogue_mode = str(raw_ch.get("dialogue_mode") or "non_verbal_only").strip().lower()
    if dialogue_mode not in VALID_DIALOGUE_MODES:
        dialogue_mode = "non_verbal_only"

    music_mode = str(raw_ch.get("music_mode") or "external_bed_only").strip().lower()
    if music_mode not in VALID_MUSIC_MODES:
        music_mode = "external_bed_only"

    episode_mode = str(raw_ch.get("episode_mode") or "multi_scenario_montage").strip().lower()
    if episode_mode not in VALID_EPISODE_MODES:
        episode_mode = "multi_scenario_montage"

    raw_last_seed = raw_ch.get("last_random_seed_id")
    last_random_seed_id = str(raw_last_seed).strip() if raw_last_seed is not None and str(raw_last_seed).strip() else None

    raw_seed_bank = raw_ch.get("seed_bank")
    if raw_seed_bank is None:
        resolved_seed_bank = get_default_knightcore_seed_bank() if cid == KNIGHTCORE_CHANNEL_ID else []
    elif isinstance(raw_seed_bank, list):
        if cid == KNIGHTCORE_CHANNEL_ID:
            resolved_seed_bank, _ = upgrade_legacy_seed_bank(raw_seed_bank, from_version=None)
        else:
            resolved_seed_bank = normalize_seed_bank(raw_seed_bank, allow_empty=True)
    else:
        resolved_seed_bank = get_default_knightcore_seed_bank() if cid == KNIGHTCORE_CHANNEL_ID else []

    watermark_enabled = bool(raw_ch.get("watermark_enabled", True))
    aspect_info = resolve_aspect_ratio_dimensions(
        raw_ch.get("aspect_ratio") or DEFAULT_ASPECT_RATIO,
        render_profile=resolved_profile,
        strict=False,
    )

    try:
        raw_dvs = raw_ch.get("default_visual_style")
        norm_dvs = normalize_visual_style_input(raw_dvs) if raw_dvs is not None else None
        default_visual_style = norm_dvs if (norm_dvs and norm_dvs.get("is_stylized")) else None
    except ValueError:
        default_visual_style = None

    try:
        raw_bs_src = (
            raw_disk_ch.get("base_steps")
            if raw_disk_ch is not None
            else raw_ch.get("base_steps")
        )
        raw_bs = _parse_validated_steps(raw_bs_src)
        base_steps = raw_bs if (raw_bs is not None and MIN_BASE_STEPS <= raw_bs <= MAX_BASE_STEPS) else DEFAULT_BASE_STEPS
    except FilmsValidationError:
        base_steps = DEFAULT_BASE_STEPS

    return {
        "channel_id": cid,
        "channel_kind": CHANNEL_KIND_REF2VA,
        "display_title": display_title,
        "aesthetic_vibe": aesthetic_vibe,
        "default_visual_style": default_visual_style,
        "visual_style": resolve_visual_style(channel_default_style=default_visual_style),
        "base_steps": base_steps,
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "aspect_ratio": aspect_info["aspect_ratio"],
        "width": aspect_info["production_width"],
        "height": aspect_info["production_height"],
        "draft_width": aspect_info["draft_width"],
        "draft_height": aspect_info["draft_height"],
        "render_profile": resolved_profile["profile_id"],
        "sticky_render_profile": resolved_profile,
        "compiler_backend": backend,
        "default_clip_count": clip_count,
        "autopilot": autopilot,
        "target_knight_count": target_knight_count,
        "excluded_subject_ids": excluded_subject_ids,
        "excluded_set_ids": excluded_set_ids,
        "excluded_item_ids": excluded_item_ids,
        "last_random_seed_id": last_random_seed_id,
        "seed_bank": resolved_seed_bank,
        "watermark_enabled": watermark_enabled,
    }


def save_channel_preferences(
    patch: Mapping[str, Any],
    *,
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    cid = validate_channel_id(channel_id)
    eff_env = dict(env) if env is not None else None
    cfg = load_user_config(env=eff_env)
    _align_unpersisted_channel_defaults(cfg, env=eff_env)
    films_block = dict(cfg.get("films")) if isinstance(cfg.get("films"), Mapping) else {}
    channels_block = dict(films_block.get("channels")) if isinstance(films_block.get("channels"), Mapping) else {}
    current_ch = dict(channels_block.get(cid)) if isinstance(channels_block.get(cid), Mapping) else {}
    raw_disk_ch = _read_raw_user_config_channel(cid, env=eff_env)

    existing_kind = get_channel_kind(cid, config=cfg, env=eff_env)
    if "channel_kind" in patch and patch.get("channel_kind") is not None:
        req_kind = normalize_channel_kind(patch.get("channel_kind"), channel_id=cid)
        if cid == KNIGHTCORE_CHANNEL_ID and req_kind != CHANNEL_KIND_REF2VA:
            raise FilmsValidationError("INVALID_CHANNEL_KIND", "'knightcore' is a built-in Ref2VA channel.", status_code=400)
        if cid == CHARACTER_SWAP_CHANNEL_ID and req_kind != CHANNEL_KIND_CHARACTER_SWAP:
            raise FilmsValidationError("INVALID_CHANNEL_KIND", "'character-swap' is a built-in Character Swap channel.", status_code=400)
        eff_kind = req_kind
    else:
        eff_kind = existing_kind
    current_ch["channel_kind"] = eff_kind
    if eff_kind == CHANNEL_KIND_REF2VA:
        if "render_profile" not in raw_disk_ch:
            current_ch["render_profile"] = DEFAULT_RENDER_PROFILE_ID
        if "base_steps" not in raw_disk_ch:
            current_ch["base_steps"] = DEFAULT_BASE_STEPS

    if "display_title" in patch and patch.get("display_title") is not None:
        title_str = str(patch["display_title"]).strip()
        if title_str:
            current_ch["display_title"] = title_str

    if "compiler_backend" in patch and patch.get("compiler_backend") is not None:
        backend = str(patch["compiler_backend"]).strip().lower()
        if backend not in VALID_COMPILER_BACKENDS:
            raise FilmsValidationError(
                "INVALID_COMPILER_BACKEND",
                f"Unsupported compiler_backend '{backend}'. Choose one of: {', '.join(VALID_COMPILER_BACKENDS)}.",
                status_code=400,
            )
        current_ch["compiler_backend"] = backend

    if (
        "render_profile" in patch
        or "profile_id" in patch
        or "workflow_mode" in patch
        or "use_realism_lora" in patch
        or "use_fl2v_turbo" in patch
    ):
        req_profile = patch.get("render_profile") or patch.get("profile_id")
        req_wf = patch.get("workflow_mode")
        req_lora = patch.get("use_realism_lora")
        req_strength = patch.get("realism_lora_strength")
        strict_flag = bool(patch.get("strict", True))
        if eff_kind == CHANNEL_KIND_CHARACTER_SWAP:
            from platodoom.character_swap import resolve_character_swap_profile

            resolved = resolve_character_swap_profile(
                profile_id=str(req_profile) if req_profile is not None else None,
                workflow_mode=str(req_wf) if req_wf is not None else None,
                use_fl2v_turbo=bool(patch["use_fl2v_turbo"]) if patch.get("use_fl2v_turbo") is not None else None,
                use_realism_lora=bool(req_lora) if req_lora is not None else None,
                realism_lora_strength=float(req_strength) if req_strength is not None else None,
                strict=strict_flag,
            )
        else:
            req_steps_val = patch.get("steps")
            if isinstance(req_profile, Mapping):
                if req_steps_val is None and req_profile.get("steps") is not None:
                    req_steps_val = req_profile.get("steps")
                req_profile = req_profile.get("profile_id") or req_profile.get("render_profile_id")
            resolved = resolve_render_profile(
                profile_id=str(req_profile) if req_profile is not None else None,
                workflow_mode=str(req_wf) if req_wf is not None else None,
                use_realism_lora=bool(req_lora) if req_lora is not None else None,
                realism_lora_strength=float(req_strength) if req_strength is not None else None,
                steps=req_steps_val,
                strict=strict_flag,
                channel_kind=CHANNEL_KIND_REF2VA,
            )
        current_ch["render_profile"] = resolved["profile_id"]

    if eff_kind == CHANNEL_KIND_CHARACTER_SWAP:
        from platodoom.character_swap import (
            DEFAULT_SWAP_STYLE,
            VALID_SAM_SELECTIONS,
            VALID_SWAP_RESOLUTION_CAPS,
            normalize_swap_style,
        )

        if "default_swap_style" in patch and patch.get("default_swap_style") is not None:
            current_ch["default_swap_style"] = normalize_swap_style(
                patch["default_swap_style"],
                default=DEFAULT_SWAP_STYLE,
                strict=True,
            )
        if "default_prompt_refiner" in patch and patch.get("default_prompt_refiner") is not None:
            current_ch["default_prompt_refiner"] = bool(patch["default_prompt_refiner"])
        if "default_sam_target" in patch and patch.get("default_sam_target") is not None:
            current_ch["default_sam_target"] = str(patch["default_sam_target"]).strip() or "person"
        if "default_sam_selection" in patch and patch.get("default_sam_selection") is not None:
            sel = str(patch["default_sam_selection"]).strip().lower()
            if sel not in VALID_SAM_SELECTIONS:
                raise FilmsValidationError("INVALID_SAM_CONFIG", f"Unsupported default_sam_selection '{sel}'.", status_code=400)
            current_ch["default_sam_selection"] = sel
        if "default_sam_index" in patch and patch.get("default_sam_index") is not None:
            current_ch["default_sam_index"] = max(0, int(patch["default_sam_index"]))
        if "default_sam_expansion_px" in patch and patch.get("default_sam_expansion_px") is not None:
            exp_v = int(patch["default_sam_expansion_px"])
            if not (0 <= exp_v <= 160):
                raise FilmsValidationError("INVALID_SAM_CONFIG", f"default_sam_expansion_px must be 0–160; got {exp_v}.", status_code=400)
            current_ch["default_sam_expansion_px"] = exp_v
        if "default_sam_detect_threshold" in patch and patch.get("default_sam_detect_threshold") is not None:
            current_ch["default_sam_detect_threshold"] = round(max(0.05, min(0.99, float(patch["default_sam_detect_threshold"]))), 3)
        if "default_sam_track_threshold" in patch and patch.get("default_sam_track_threshold") is not None:
            current_ch["default_sam_track_threshold"] = round(max(0.05, min(0.99, float(patch["default_sam_track_threshold"]))), 3)
        if "default_sam_recover_empty_frames" in patch and patch.get("default_sam_recover_empty_frames") is not None:
            current_ch["default_sam_recover_empty_frames"] = bool(patch["default_sam_recover_empty_frames"])
        if "default_resolution_cap" in patch and patch.get("default_resolution_cap") is not None:
            cap = str(patch["default_resolution_cap"]).strip()
            if cap not in VALID_SWAP_RESOLUTION_CAPS:
                raise FilmsValidationError("INVALID_RESOLUTION_CAP", f"default_resolution_cap must be '768' or '480'; got {cap!r}.", status_code=400)
            current_ch["default_resolution_cap"] = cap
    else:
        if "aesthetic_vibe" in patch:
            vibe_val = patch.get("aesthetic_vibe")
            current_ch["aesthetic_vibe"] = None if vibe_val is None else str(vibe_val).strip()

        if "default_visual_style" in patch or "visual_style" in patch:
            raw_dvs = patch["default_visual_style"] if "default_visual_style" in patch else patch.get("visual_style")
            try:
                norm_dvs = normalize_visual_style_input(raw_dvs)
            except ValueError as exc:
                raise FilmsValidationError("INVALID_CHANNEL_SETTINGS", str(exc), status_code=400) from exc
            current_ch["default_visual_style"] = norm_dvs if (norm_dvs and norm_dvs.get("is_stylized")) else None

        if "base_steps" in patch and patch.get("base_steps") is not None:
            parsed_bs = _parse_validated_steps(patch.get("base_steps"))
            if parsed_bs is None or parsed_bs < MIN_BASE_STEPS or parsed_bs > MAX_BASE_STEPS:
                raise FilmsValidationError(
                    "INVALID_RENDER_PROFILE",
                    f"base_steps must be an integer between {MIN_BASE_STEPS} and {MAX_BASE_STEPS}; got {patch.get('base_steps')!r}.",
                    status_code=400,
                )
            current_ch["base_steps"] = parsed_bs

        if "dialogue_mode" in patch and patch.get("dialogue_mode") is not None:
            current_ch["dialogue_mode"] = validate_dialogue_mode(
                patch["dialogue_mode"],
                field_label="dialogue_mode",
            )

        if "music_mode" in patch and patch.get("music_mode") is not None:
            mm = str(patch["music_mode"]).strip().lower()
            if mm not in VALID_MUSIC_MODES:
                raise FilmsValidationError(
                    "INVALID_CHANNEL_SETTINGS",
                    f"Unsupported music_mode '{mm}'. Valid: {', '.join(VALID_MUSIC_MODES)}.",
                    status_code=400,
                )
            current_ch["music_mode"] = mm

        if "episode_mode" in patch and patch.get("episode_mode") is not None:
            em = str(patch["episode_mode"]).strip().lower()
            if em not in VALID_EPISODE_MODES:
                raise FilmsValidationError(
                    "INVALID_CHANNEL_SETTINGS",
                    f"Unsupported episode_mode '{em}'. Valid: {', '.join(VALID_EPISODE_MODES)}.",
                    status_code=400,
                )
            current_ch["episode_mode"] = em

        if "aspect_ratio" in patch and patch.get("aspect_ratio") is not None:
            ar_info = resolve_aspect_ratio_dimensions(patch["aspect_ratio"], strict=True)
            current_ch["aspect_ratio"] = ar_info["aspect_ratio"]

        if "default_clip_count" in patch and patch.get("default_clip_count") is not None:
            raw_cc = patch["default_clip_count"]
            if isinstance(raw_cc, bool):
                raise FilmsValidationError(
                    "CLIP_LIMIT_EXCEEDED",
                    f"default_clip_count must be an integer between {MIN_EPISODE_CLIPS} and {SEED_BANK_MONTAGE_MAX_CLIPS}.",
                    status_code=400,
                )
            try:
                cc = int(raw_cc)
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError(
                    "CLIP_LIMIT_EXCEEDED",
                    f"default_clip_count must be an integer between {MIN_EPISODE_CLIPS} and {SEED_BANK_MONTAGE_MAX_CLIPS}.",
                    status_code=400,
                ) from exc
            if cc < MIN_EPISODE_CLIPS or cc > SEED_BANK_MONTAGE_MAX_CLIPS:
                raise FilmsValidationError(
                    "CLIP_LIMIT_EXCEEDED",
                    f"default_clip_count must be between {MIN_EPISODE_CLIPS} and {SEED_BANK_MONTAGE_MAX_CLIPS}; got {cc}.",
                    status_code=400,
                )
            current_ch["default_clip_count"] = cc

        if "autopilot" in patch and patch.get("autopilot") is not None:
            current_ch["autopilot"] = bool(patch["autopilot"])

        if "target_knight_count" in patch and patch.get("target_knight_count") is not None:
            try:
                tk = int(patch["target_knight_count"])
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError(
                    "INVALID_POOL_CONFIG",
                    f"target_knight_count must be an integer between {MIN_TARGET_KNIGHT_COUNT} and {MAX_TARGET_KNIGHT_COUNT}.",
                    status_code=400,
                ) from exc
            if tk < MIN_TARGET_KNIGHT_COUNT or tk > MAX_TARGET_KNIGHT_COUNT:
                raise FilmsValidationError(
                    "INVALID_POOL_CONFIG",
                    f"target_knight_count must be between {MIN_TARGET_KNIGHT_COUNT} and {MAX_TARGET_KNIGHT_COUNT}; got {tk}.",
                    status_code=400,
                )
            current_ch["target_knight_count"] = tk

        if "excluded_subject_ids" in patch and patch.get("excluded_subject_ids") is not None:
            raw_es = patch["excluded_subject_ids"]
            if not isinstance(raw_es, (list, tuple)):
                raise FilmsValidationError("INVALID_POOL_CONFIG", "excluded_subject_ids must be a list of strings.", status_code=400)
            current_ch["excluded_subject_ids"] = list(dict.fromkeys(str(x).strip() for x in raw_es if str(x).strip()))

        if "excluded_set_ids" in patch and patch.get("excluded_set_ids") is not None:
            raw_eset = patch["excluded_set_ids"]
            if not isinstance(raw_eset, (list, tuple)):
                raise FilmsValidationError("INVALID_POOL_CONFIG", "excluded_set_ids must be a list of strings.", status_code=400)
            current_ch["excluded_set_ids"] = list(dict.fromkeys(str(x).strip() for x in raw_eset if str(x).strip()))

        if "excluded_item_ids" in patch and patch.get("excluded_item_ids") is not None:
            raw_eitem = patch["excluded_item_ids"]
            if not isinstance(raw_eitem, (list, tuple)):
                raise FilmsValidationError("INVALID_POOL_CONFIG", "excluded_item_ids must be a list of strings.", status_code=400)
            current_ch["excluded_item_ids"] = list(dict.fromkeys(str(x).strip() for x in raw_eitem if str(x).strip()))

        if "last_random_seed_id" in patch:
            val = patch.get("last_random_seed_id")
            current_ch["last_random_seed_id"] = str(val).strip() if val is not None and str(val).strip() else None

        if "seed_bank" in patch:
            sb = patch.get("seed_bank")
            if sb is None:
                current_ch["seed_bank"] = None
            else:
                current_ch["seed_bank"] = normalize_seed_bank(sb, allow_empty=True)

    if "watermark_enabled" in patch and patch.get("watermark_enabled") is not None:
        current_ch["watermark_enabled"] = bool(patch["watermark_enabled"])
    elif isinstance(patch.get("post_processing"), Mapping):
        pp_wm = patch["post_processing"].get("watermark")
        if isinstance(pp_wm, Mapping) and pp_wm.get("enabled") is not None:
            current_ch["watermark_enabled"] = bool(pp_wm["enabled"])

    if bool(patch.get("set_active")):
        films_block["active_channel_id"] = cid

    channels_block[cid] = current_ch
    films_block["channels"] = channels_block
    cfg["films"] = films_block
    save_user_config(cfg, env=eff_env)
    return get_channel_preferences(cid, config=cfg, env=eff_env)


def get_sticky_render_profile(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    config: Optional[Mapping[str, Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Reads persistent sticky render profile from `~/.platodoom/config.json`."""
    prefs = get_channel_preferences(channel_id, config=config, env=env)
    return copy.deepcopy(prefs["sticky_render_profile"])


def set_sticky_render_profile(
    profile_id: str,
    *,
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    env: Optional[Mapping[str, str]] = None,
    workflow_mode: Optional[str] = None,
    use_realism_lora: Optional[bool] = None,
    realism_lora_strength: Optional[float] = None,
    strict: bool = True,
) -> Dict[str, Any]:
    """Validates and atomically persists the active sticky render profile (`0o600`)."""
    ch_kind = get_channel_kind(channel_id, env=env)
    resolved = resolve_render_profile(
        profile_id=profile_id,
        workflow_mode=workflow_mode,
        use_realism_lora=use_realism_lora,
        realism_lora_strength=realism_lora_strength,
        strict=strict,
        channel_kind=ch_kind,
    )
    save_channel_preferences(
        {"render_profile": resolved["profile_id"], "strict": True},
        channel_id=channel_id,
        env=env,
    )
    return resolved


def build_default_channel_manifest(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    env: Optional[Mapping[str, str]] = None,
    config: Optional[Mapping[str, Any]] = None,
    overrides: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    cid = validate_channel_id(channel_id)
    prefs = get_channel_preferences(cid, config=config, env=env)
    ov = overrides if isinstance(overrides, Mapping) else {}
    ch_kind = normalize_channel_kind(ov.get("channel_kind") or prefs.get("channel_kind"), channel_id=cid)
    sticky = prefs["sticky_render_profile"]

    if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
        from platodoom.character_swap import (
            CHARACTER_SWAP_BACKING_NOTEBOOK,
            CHARACTER_SWAP_NOTEBOOK_NAME,
            DEFAULT_SWAP_INSTRUCTION,
            DEFAULT_SWAP_STYLE,
            normalize_swap_style,
            resolve_character_swap_profile,
        )

        if ov.get("render_profile") or ov.get("profile_id"):
            sticky = resolve_character_swap_profile(str(ov.get("render_profile") or ov.get("profile_id")), strict=True)
        display_title = str(ov.get("display_title") or "").strip() or prefs["display_title"]
        default_sam_target = str(ov.get("default_sam_target") or prefs.get("default_sam_target") or "person").strip() or "person"
        default_sam_selection = str(ov.get("default_sam_selection") or prefs.get("default_sam_selection") or "largest").strip().lower()
        default_sam_index = int(ov.get("default_sam_index", prefs.get("default_sam_index", 0)) or 0)
        default_sam_expansion_px = int(ov.get("default_sam_expansion_px", prefs.get("default_sam_expansion_px", 64)))
        default_resolution_cap = str(ov.get("default_resolution_cap") or prefs.get("default_resolution_cap") or "768").strip()
        default_prompt_refiner = bool(
            ov.get("default_prompt_refiner")
            if ov.get("default_prompt_refiner") is not None
            else prefs.get("default_prompt_refiner", True)
        )
        default_swap_style = normalize_swap_style(
            ov.get("default_swap_style")
            if ov.get("default_swap_style") is not None
            else prefs.get("default_swap_style"),
            default=DEFAULT_SWAP_STYLE,
            strict=True,
        )
        from platodoom.watermark import normalize_watermark_config

        wm_cfg = normalize_watermark_config(
            ov.get("watermark_enabled") if ov.get("watermark_enabled") is not None else prefs.get("watermark_enabled", True)
        )
        return {
            "schema_version": 2,
            "channel_id": cid,
            "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
            "display_title": display_title,
            "description": str(ov.get("description") or "").strip()
            or "Video-to-Video Character Swap V1.5 powered by H3 Relay 2.0 + SAM 3.1.",
            "backing_notebook": CHARACTER_SWAP_BACKING_NOTEBOOK,
            "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
            "sticky_render_profile": {
                "profile_id": sticky["profile_id"],
                "workflow_mode": sticky["workflow_mode"],
                "use_fl2v_turbo": sticky["use_fl2v_turbo"],
                "use_realism_lora": False,
                "realism_lora_strength": 0.0,
                "realism_trigger_token": "",
                "steps": sticky["steps"],
                "sampler": sticky["sampler"],
                "scheduler": sticky["scheduler"],
            },
            "default_swap_style": default_swap_style,
            "default_prompt_refiner": default_prompt_refiner,
            "default_instruction": DEFAULT_SWAP_INSTRUCTION,
            "default_sam_config": {
                "target_description": default_sam_target,
                "selection": default_sam_selection,
                "index": default_sam_index,
                "expansion_px": default_sam_expansion_px,
                "detect_threshold": float(prefs.get("default_sam_detect_threshold", 0.35)),
                "track_threshold": float(prefs.get("default_sam_track_threshold", 0.50)),
                "recover_empty_frames": bool(prefs.get("default_sam_recover_empty_frames", True)),
            },
            "default_resolution_cap": default_resolution_cap,
            "watermark_enabled": wm_cfg["enabled"],
            "post_processing": {"watermark": wm_cfg},
            "updated_at": _utc_now_iso(),
        }

    display_title = str(ov.get("display_title") or "").strip() or prefs["display_title"]
    aesthetic_vibe = (
        str(ov.get("aesthetic_vibe")).strip()
        if "aesthetic_vibe" in ov and ov.get("aesthetic_vibe") is not None
        else prefs["aesthetic_vibe"]
    )
    dialogue_mode = validate_dialogue_mode(
        ov["dialogue_mode"]
        if ("dialogue_mode" in ov and ov.get("dialogue_mode") is not None)
        else prefs.get("dialogue_mode"),
        field_label="dialogue_mode",
        default="non_verbal_only",
    ) or "non_verbal_only"
    music_mode = str(ov.get("music_mode") or prefs["music_mode"] or "external_bed_only").strip().lower()
    if music_mode not in VALID_MUSIC_MODES:
        raise FilmsValidationError(
            "INVALID_CHANNEL_SETTINGS",
            f"Unsupported music_mode '{music_mode}'. Valid: {', '.join(VALID_MUSIC_MODES)}.",
            status_code=400,
        )
    episode_mode = str(ov.get("episode_mode") or prefs["episode_mode"] or "multi_scenario_montage").strip().lower()
    if episode_mode not in VALID_EPISODE_MODES:
        raise FilmsValidationError(
            "INVALID_CHANNEL_SETTINGS",
            f"Unsupported episode_mode '{episode_mode}'. Valid: {', '.join(VALID_EPISODE_MODES)}.",
            status_code=400,
        )

    aspect_info = resolve_aspect_ratio_dimensions(
        ov.get("aspect_ratio") if ov.get("aspect_ratio") is not None else prefs.get("aspect_ratio", DEFAULT_ASPECT_RATIO),
        render_profile=sticky,
        strict=True,
    )
    resolved_aesthetics_md = (
        aesthetic_vibe
        if aesthetic_vibe
        else load_channel_aesthetics_markdown(cid)
    )
    style_bible = {
        "version": KNIGHTCORE_STYLE_BIBLE_VERSION,
        "aesthetic_vibe": resolved_aesthetics_md,
        "disambiguation_rule": (
            f"Preserve <Picture 1..K> identity faithfully as <Subject 1..K> for channel '{cid}' "
            "without carrying over the reference image background."
        ),
        "aspect_ratio": aspect_info["aspect_ratio"],
        "resolution": aspect_info["resolution"],
        "draft_resolution": aspect_info["draft_resolution"],
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
    }
    description = str(ov.get("description") or "").strip() or (
        "Candid 2000s / late-night found-footage physical comedy in everyday modern settings "
        "using native 6-section MiniMax-H3 Ref2VA prompting."
        if cid == KNIGHTCORE_CHANNEL_ID
        else (resolved_aesthetics_md[:220] if resolved_aesthetics_md else f"Custom MiniMax-H3 Ref2VA channel '{cid}'.")
    )
    disamb = style_bible["disambiguation_rule"]

    if "seed_bank" in ov and ov.get("seed_bank") is not None:
        seed_bank = normalize_seed_bank(ov["seed_bank"], allow_empty=True)
    else:
        seed_bank = copy.deepcopy(prefs["seed_bank"])

    if "camera_styles" in ov and ov.get("camera_styles") is not None:
        camera_styles = normalize_camera_styles(ov["camera_styles"])
    else:
        camera_styles = get_default_knightcore_camera_styles()

    from platodoom.watermark import normalize_watermark_config

    wm_cfg = normalize_watermark_config(
        ov.get("watermark_enabled") if ov.get("watermark_enabled") is not None else prefs.get("watermark_enabled", True)
    )

    raw_dvs_ov = ov["default_visual_style"] if "default_visual_style" in ov else (ov.get("visual_style") if "visual_style" in ov else prefs.get("default_visual_style"))
    norm_dvs_manifest = normalize_visual_style_input(raw_dvs_ov) if raw_dvs_ov is not None else None
    manifest_default_visual_style = norm_dvs_manifest if (norm_dvs_manifest and norm_dvs_manifest.get("is_stylized")) else None
    manifest_base_steps = int(ov.get("base_steps") or prefs.get("base_steps") or DEFAULT_BASE_STEPS)

    return {
        "schema_version": 2,
        "channel_id": cid,
        "channel_kind": CHANNEL_KIND_REF2VA,
        "display_title": display_title,
        "description": description,
        "aesthetic_vibe": style_bible["aesthetic_vibe"],
        "aesthetics_markdown": resolved_aesthetics_md,
        "default_visual_style": manifest_default_visual_style,
        "base_steps": manifest_base_steps,
        "disambiguation_rule": disamb,
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "default_clip_count": int(ov.get("default_clip_count") or prefs["default_clip_count"]),
        "min_clips": MIN_EPISODE_CLIPS,
        "max_clips": None,
        "seed_bank_montage_min_clips": SEED_BANK_MONTAGE_MIN_CLIPS,
        "seed_bank_montage_max_clips": SEED_BANK_MONTAGE_MAX_CLIPS,
        "clip_duration_sec": CLIP_DURATION_SEC,
        "clip_num_frames": CLIP_NUM_FRAMES,
        "fps": CLIP_FPS,
        "aspect_ratio": aspect_info["aspect_ratio"],
        "width": aspect_info["production_width"],
        "height": aspect_info["production_height"],
        "draft_width": aspect_info["draft_width"],
        "draft_height": aspect_info["draft_height"],
        "sticky_render_profile": {
            "profile_id": sticky["profile_id"],
            "workflow_mode": sticky["workflow_mode"],
            "use_realism_lora": sticky["use_realism_lora"],
            "realism_lora_strength": sticky["realism_lora_strength"],
            "realism_trigger_token": sticky.get("realism_trigger_token", ""),
            "steps": sticky.get("steps", DEFAULT_BASE_STEPS),
        },
        "style_bible": style_bible,
        "camera_styles": camera_styles,
        "seed_bank": seed_bank,
        "music_mix_defaults": get_knightcore_music_mix_defaults(),
        "watermark_enabled": wm_cfg["enabled"],
        "post_processing": {"watermark": wm_cfg},
        "updated_at": _utc_now_iso(),
    }


# ---------------------------------------------------------------------------
# Pure-Stdlib Audio Filename Sanitizer & Magic-Byte Inspector (`.mp3`, `.wav`)
# ---------------------------------------------------------------------------
_MPEG_SAMPLE_RATES: Dict[int, Tuple[int, int, int]] = {
    3: (44100, 48000, 32000),  # MPEG Version 1
    2: (22050, 24000, 16000),  # MPEG Version 2
    0: (11025, 12000, 8000),   # MPEG Version 2.5
}

_SUPPORTED_AUDIO_EXTS: Dict[str, Tuple[str, ...]] = {
    "MP3": (".mp3",),
    "WAV": (".wav",),
    "FLAC": (".flac",),
    "OGG": (".ogg",),
    "M4A": (".m4a",),
}
_EXTENDED_VOICE_AUDIO_EXTS: Tuple[str, ...] = (".wav", ".mp3", ".m4a", ".flac", ".ogg")


def sanitize_audio_filename(filename: str, expected_ext: Optional[str] = None) -> str:
    """Strips path traversal/control characters and normalizes `.mp3` / `.wav` filenames."""
    text = str(filename or "").replace("\x00", "").replace("\\", "/")
    base = os.path.basename(text)
    base = re.sub(r"[\x00-\x1f\x7f]+", "", base)
    base = re.sub(r'[/:*?"<>|]+', "_", base)
    base = base.strip().lstrip(".").strip()
    if not base or base in (".", ".."):
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            "Audio filename is empty or contains only unsafe characters.",
            status_code=400,
        )

    stem, ext = os.path.splitext(base)
    stem = stem.strip().strip(".")
    ext_lower = ext.lower()
    if not stem:
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            f"Audio filename '{filename}' has no valid basename.",
            status_code=400,
        )

    if not ext_lower and expected_ext:
        ext_lower = expected_ext if expected_ext.startswith(".") else f".{expected_ext}"
        ext_lower = ext_lower.lower()

    max_stem_len = max(1, 180 - len(ext_lower))
    if len(stem) > max_stem_len:
        stem = stem[:max_stem_len].rstrip("._ ") or "music_track"

    return f"{stem}{ext_lower}"


def _parse_wav_payload(data: bytes) -> Dict[str, Any]:
    if len(data) < 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            "Corrupted or truncated WAV file: missing RIFF/WAVE header.",
            status_code=400,
        )
    offset = 12
    total = len(data)
    audio_format: Optional[int] = None
    channels: Optional[int] = None
    sample_rate: Optional[int] = None
    byte_rate: Optional[int] = None
    bits_per_sample: Optional[int] = None
    data_chunk_size: Optional[int] = None

    while offset + 8 <= total:
        chunk_id = data[offset : offset + 4]
        chunk_size = struct.unpack("<I", data[offset + 4 : offset + 8])[0]
        chunk_start = offset + 8
        chunk_end = min(total, chunk_start + chunk_size)

        if chunk_id == b"fmt ":
            if chunk_end - chunk_start < 16:
                raise FilmsValidationError(
                    "INVALID_AUDIO_FORMAT",
                    "Corrupted WAV file: truncated 'fmt ' chunk.",
                    status_code=400,
                )
            audio_format, channels, sample_rate, byte_rate, _block_align, bits_per_sample = struct.unpack(
                "<HHIIHH", data[chunk_start : chunk_start + 16]
            )
        elif chunk_id == b"data":
            data_chunk_size = chunk_size

        # RIFF chunks are word-aligned (even byte boundary)
        step = chunk_size + (chunk_size & 1)
        if step == 0 and chunk_id == b"\x00\x00\x00\x00":
            break
        offset = chunk_start + step

    if channels is None or sample_rate is None or channels < 1 or channels > 8 or sample_rate < 8000:
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            "Corrupted WAV file: missing or invalid 'fmt ' audio parameters.",
            status_code=400,
        )

    duration_sec: Optional[float] = None
    if byte_rate and byte_rate > 0 and data_chunk_size is not None and data_chunk_size > 0:
        duration_sec = round(float(data_chunk_size) / float(byte_rate), 2)

    return {
        "format": "WAV",
        "mime_type": "audio/wav",
        "canonical_ext": ".wav",
        "audio_format": audio_format,
        "sample_rate": int(sample_rate),
        "channels": int(channels),
        "bits_per_sample": int(bits_per_sample or 16),
        "duration_sec": duration_sec,
    }


def _find_mpeg_audio_frame(data: bytes, start_offset: int, max_scan: int = 8192) -> Optional[Tuple[int, int]]:
    """Finds a valid MPEG audio frame header (11-bit sync + valid version/layer/bitrate/samplerate)."""
    limit = min(len(data) - 4, start_offset + max_scan)
    i = max(0, start_offset)
    while i <= limit:
        if data[i] == 0xFF and (data[i + 1] & 0xE0) == 0xE0:
            b1 = data[i + 1]
            b2 = data[i + 2]
            b3 = data[i + 3]
            version_bits = (b1 >> 3) & 0x03  # 01 is reserved
            layer_bits = (b1 >> 1) & 0x03    # 00 is reserved; 01 is Layer III (MP3)
            bitrate_idx = (b2 >> 4) & 0x0F   # 0x0F is invalid
            sr_idx = (b2 >> 2) & 0x03        # 0x03 is reserved
            if version_bits != 1 and layer_bits != 0 and bitrate_idx != 0x0F and sr_idx != 0x03:
                sr_table = _MPEG_SAMPLE_RATES.get(version_bits)
                if sr_table:
                    sample_rate = sr_table[sr_idx]
                    channel_mode = (b3 >> 6) & 0x03
                    channels = 1 if channel_mode == 3 else 2
                    return sample_rate, channels
        i += 1
    return None


def _parse_mp3_payload(data: bytes) -> Dict[str, Any]:
    size = len(data)
    if size < 4:
        raise FilmsValidationError("INVALID_AUDIO_FORMAT", "Truncated MP3 payload.", status_code=400)

    scan_start = 0
    has_id3 = False
    if data[:3] == b"ID3":
        if size < 10:
            raise FilmsValidationError("INVALID_AUDIO_FORMAT", "Truncated MP3 ID3v2 header.", status_code=400)
        # ID3v2 size uses 4 synchsafe 7-bit bytes
        if any(b & 0x80 for b in data[6:10]):
            raise FilmsValidationError("INVALID_AUDIO_FORMAT", "Malformed MP3 ID3v2 synchsafe tag size.", status_code=400)
        tag_size = ((data[6] & 0x7F) << 21) | ((data[7] & 0x7F) << 14) | ((data[8] & 0x7F) << 7) | (data[9] & 0x7F)
        has_id3 = True
        scan_start = 10 + tag_size

    frame_info = _find_mpeg_audio_frame(data, scan_start) if scan_start + 4 <= size else None
    if frame_info is None and not has_id3:
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            "Invalid MP3 payload: missing ID3 header and valid MPEG audio frame sync.",
            status_code=400,
        )

    sample_rate = frame_info[0] if frame_info else 44100
    channels = frame_info[1] if frame_info else 2
    return {
        "format": "MP3",
        "mime_type": "audio/mpeg",
        "canonical_ext": ".mp3",
        "sample_rate": int(sample_rate),
        "channels": int(channels),
        "bits_per_sample": None,
        "duration_sec": None,
    }


def _probe_audio_with_ffprobe(data: bytes, ext: str = ".audio") -> Optional[Dict[str, Any]]:
    """Uses local `ffprobe` when installed to measure exact duration/sample_rate/channels for any codec."""
    fp_bin = shutil.which("ffprobe")
    if not fp_bin:
        return None
    suffix = ext if ext.startswith(".") else f".{ext}"
    tmp_path: Optional[str] = None
    try:
        with tempfile.NamedTemporaryFile(prefix="platodoom_audio_probe_", suffix=suffix, delete=False) as tf:
            tf.write(data)
            tmp_path = tf.name
        proc = subprocess.run(
            [
                fp_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=codec_type,sample_rate,channels,duration",
                "-of",
                "json",
                tmp_path,
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        info = json.loads(proc.stdout)
        streams = [s for s in (info.get("streams") or []) if s.get("codec_type") == "audio"]
        if not streams:
            return None
        a0 = streams[0]
        raw_dur = (info.get("format") or {}).get("duration") or a0.get("duration")
        dur_val = round(float(raw_dur), 2) if raw_dur not in (None, "", "N/A") else None
        sr_val = int(a0.get("sample_rate") or 0) or None
        ch_val = int(a0.get("channels") or 0) or None
        return {
            "duration_sec": dur_val,
            "sample_rate": sr_val,
            "channels": ch_val,
        }
    except Exception:
        return None
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _parse_flac_payload(data: bytes) -> Dict[str, Any]:
    if len(data) < 42 or data[:4] != b"fLaC":
        raise FilmsValidationError("INVALID_AUDIO_FORMAT", "Corrupted or truncated FLAC file.", status_code=400)
    # Metadata block 0 is STREAMINFO (34 bytes starting at offset 8)
    block_type = data[4] & 0x7F
    block_len = (data[5] << 16) | (data[6] << 8) | data[7]
    sample_rate = 44100
    channels = 1
    bits_per_sample = 16
    duration_sec: Optional[float] = None
    if block_type == 0 and block_len >= 34 and len(data) >= 8 + 34:
        si = data[8:42]
        # bytes 10..17: 20-bit sample rate, 3-bit (channels-1), 5-bit (bps-1), 36-bit total samples
        packed = int.from_bytes(si[10:18], "big")
        sr = (packed >> 44) & 0xFFFFF
        ch = ((packed >> 41) & 0x7) + 1
        bps = ((packed >> 36) & 0x1F) + 1
        total_samples = packed & 0xFFFFFFFFF
        if sr >= 8000:
            sample_rate = sr
        if 1 <= ch <= 8:
            channels = ch
        bits_per_sample = bps
        if total_samples > 0 and sample_rate > 0:
            duration_sec = round(float(total_samples) / float(sample_rate), 2)
    return {
        "format": "FLAC",
        "mime_type": "audio/flac",
        "canonical_ext": ".flac",
        "sample_rate": int(sample_rate),
        "channels": int(channels),
        "bits_per_sample": int(bits_per_sample),
        "duration_sec": duration_sec,
    }


def _parse_ogg_payload(data: bytes) -> Dict[str, Any]:
    if len(data) < 28 or data[:4] != b"OggS":
        raise FilmsValidationError("INVALID_AUDIO_FORMAT", "Corrupted or truncated OGG file.", status_code=400)
    sample_rate = 48000
    channels = 1
    pre_skip = 0
    duration_sec: Optional[float] = None
    opus_idx = data.find(b"OpusHead", 0, 512)
    vorbis_idx = data.find(b"\x01vorbis", 0, 512)
    if opus_idx >= 0 and opus_idx + 19 <= len(data):
        channels = max(1, int(data[opus_idx + 9]))
        pre_skip = struct.unpack_from("<H", data, opus_idx + 10)[0]
        sample_rate = 48000  # RFC 7845: Opus granule clock is always 48 kHz
    elif vorbis_idx >= 0 and vorbis_idx + 16 <= len(data):
        channels = max(1, int(data[vorbis_idx + 11]))
        sr = struct.unpack_from("<I", data, vorbis_idx + 12)[0]
        if sr >= 8000:
            sample_rate = sr
    # Find last valid OggS page granule position to compute duration
    search_end = len(data)
    while search_end >= 27:
        pos = data.rfind(b"OggS", 0, search_end)
        if pos < 0:
            break
        if pos + 14 <= len(data):
            granule = struct.unpack_from("<Q", data, pos + 6)[0]
            if granule != 0xFFFFFFFFFFFFFFFF and granule > pre_skip and sample_rate > 0:
                duration_sec = round(float(granule - pre_skip) / float(sample_rate), 2)
                break
        search_end = pos
    return {
        "format": "OGG",
        "mime_type": "audio/ogg",
        "canonical_ext": ".ogg",
        "sample_rate": int(sample_rate),
        "channels": int(channels),
        "bits_per_sample": None,
        "duration_sec": duration_sec,
    }


def _parse_m4a_payload(data: bytes) -> Dict[str, Any]:
    if len(data) < 12 or data[4:8] != b"ftyp":
        raise FilmsValidationError("INVALID_AUDIO_FORMAT", "Corrupted or truncated M4A file.", status_code=400)
    duration_sec: Optional[float] = None
    mvhd_pos = data.find(b"mvhd")
    if mvhd_pos >= 4 and mvhd_pos + 24 <= len(data):
        payload = mvhd_pos + 4
        version = data[payload]
        if version == 0 and payload + 20 <= len(data):
            timescale, dur_units = struct.unpack_from(">II", data, payload + 12)
            if timescale > 0 and dur_units > 0:
                duration_sec = round(float(dur_units) / float(timescale), 2)
        elif version == 1 and payload + 32 <= len(data):
            timescale = struct.unpack_from(">I", data, payload + 20)[0]
            dur_units = struct.unpack_from(">Q", data, payload + 24)[0]
            if timescale > 0 and dur_units > 0:
                duration_sec = round(float(dur_units) / float(timescale), 2)
    return {
        "format": "M4A",
        "mime_type": "audio/mp4",
        "canonical_ext": ".m4a",
        "sample_rate": 44100,
        "channels": 1,
        "bits_per_sample": None,
        "duration_sec": duration_sec,
    }


def inspect_audio_payload(
    data: bytes,
    filename: str = "music.mp3",
    *,
    max_bytes: int = MAX_AUDIO_UPLOAD_BYTES,
    allow_extended_formats: bool = False,
) -> Dict[str, Any]:
    """
    Magic-byte & header validator for audio uploads (`.mp3`/`.wav`, plus `.m4a`/`.flac`/`.ogg`
    when `allow_extended_formats=True`). Uses `ffprobe` when available for exact duration/stream
    metadata with pure-stdlib fallbacks.
    """
    allowed_set = _EXTENDED_VOICE_AUDIO_EXTS if allow_extended_formats else (".mp3", ".wav")
    allowed_desc = ", ".join(allowed_set)
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            f"Audio file is empty (0 bytes). Upload a valid audio file ({allowed_desc}).",
            status_code=400,
        )
    raw = bytes(data)
    size_bytes = len(raw)
    if size_bytes > int(max_bytes):
        limit_mb = int(max_bytes) / (1024 * 1024)
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            f"Audio file size ({size_bytes:,} bytes) exceeds the {limit_mb:.0f} MiB limit.",
            status_code=400,
        )

    clean_initial = sanitize_audio_filename(filename)
    stem, ext = os.path.splitext(clean_initial)
    ext_lower = ext.lower()
    if ext_lower and ext_lower not in allowed_set:
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            f"Unsupported audio extension '{ext_lower}'. Accepted formats: {allowed_desc}.",
            status_code=400,
        )

    if size_bytes >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        parsed = _parse_wav_payload(raw)
    elif raw[:3] == b"ID3" or (size_bytes >= 4 and raw[0] == 0xFF and (raw[1] & 0xE0) == 0xE0):
        parsed = _parse_mp3_payload(raw)
    elif allow_extended_formats and size_bytes >= 4 and raw[:4] == b"fLaC":
        parsed = _parse_flac_payload(raw)
    elif allow_extended_formats and size_bytes >= 4 and raw[:4] == b"OggS":
        parsed = _parse_ogg_payload(raw)
    elif allow_extended_formats and size_bytes >= 12 and raw[4:8] == b"ftyp":
        parsed = _parse_m4a_payload(raw)
    else:
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            f"File '{clean_initial}' failed audio magic-byte verification ({allowed_desc}).",
            status_code=400,
        )

    fmt = parsed["format"]
    allowed_exts = _SUPPORTED_AUDIO_EXTS[fmt]
    if ext_lower and ext_lower not in allowed_exts:
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            f"File '{clean_initial}' has extension '{ext_lower}' but actual audio payload is {fmt}.",
            status_code=400,
        )

    final_ext = ext_lower or parsed["canonical_ext"]
    final_name = f"{stem}{final_ext}"
    if parsed.get("duration_sec") is None or fmt in ("OGG", "M4A"):
        probed = _probe_audio_with_ffprobe(raw, ext=final_ext)
        if probed:
            if probed.get("duration_sec") is not None:
                parsed["duration_sec"] = probed["duration_sec"]
            if probed.get("sample_rate"):
                parsed["sample_rate"] = probed["sample_rate"]
            if probed.get("channels"):
                parsed["channels"] = probed["channels"]

    needs_resample = parsed["sample_rate"] != 48000 or parsed["channels"] != 2
    return {
        "format": fmt,
        "mime_type": parsed["mime_type"],
        "filename": final_name,
        "size_bytes": size_bytes,
        "sample_rate": parsed["sample_rate"],
        "channels": parsed["channels"],
        "bits_per_sample": parsed.get("bits_per_sample"),
        "duration_sec": parsed.get("duration_sec"),
        "needs_48khz_stereo_norm": needs_resample,
    }


def inspect_voice_audio_payload(
    data: bytes,
    filename: str = "voice.wav",
    *,
    max_bytes: int = MAX_VOICE_UPLOAD_BYTES,
    min_duration_sec: float = MIN_VOICE_DURATION_SEC,
    max_duration_sec: float = MAX_VOICE_DURATION_SEC,
    tolerance_sec: float = VOICE_DURATION_TOLERANCE_SEC,
) -> Dict[str, Any]:
    """
    Validates a Voice Reference audio file (`.wav`, `.mp3`, `.m4a`, `.flac`, `.ogg`,
    `<= max_bytes`) and enforces the configured duration window (defaults to MiniMax-H3's
    `2–15s` ± `0.25s` voice sample window).
    """
    info = inspect_audio_payload(
        data,
        filename=filename,
        max_bytes=max_bytes,
        allow_extended_formats=True,
    )
    dur = info.get("duration_sec")
    min_dur = float(min_duration_sec)
    max_dur = float(max_duration_sec)
    tol = max(0.0, float(tolerance_sec))
    if dur is None or dur <= 0:
        raise FilmsValidationError(
            "INVALID_VOICE_DURATION",
            (
                f"Could not determine duration of voice sample '{info['filename']}'. "
                f"Upload a clean {min_dur:.0f}–{max_dur:.0f}s .wav, .mp3, .m4a, .flac, or .ogg recording "
                "(install ffmpeg/ffprobe for compressed formats)."
            ),
            status_code=400,
        )
    if dur < (min_dur - tol) or dur > (max_dur + tol):
        raise FilmsValidationError(
            "INVALID_VOICE_DURATION",
            (
                f"Voice sample '{info['filename']}' is {dur:.2f}s. "
                f"MiniMax-H3 requires voice references between {min_dur:.0f} and {max_dur:.0f} seconds."
            ),
            status_code=400,
            details={"duration_sec": dur, "min_sec": min_dur, "max_sec": max_dur},
        )
    return info


# ---------------------------------------------------------------------------
# Dialogue Word Counter & Episode Manifest Validation
# ---------------------------------------------------------------------------
_STAGE_CUE_BRACKET_RE = re.compile(r"\[[^\]]*\]|\([^)]*\)")
_SPOKEN_WORD_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]"
    r"|[^\W_\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]+"
    r"(?:['’][^\W_\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uac00-\ud7af]+)*",
    flags=re.UNICODE,
)


def count_spoken_words(text: Optional[str]) -> int:
    """Counts spoken dialogue words deterministically after stripping bracketed SFX/stage cues."""
    raw = str(text or "").strip()
    if not raw:
        return 0
    cleaned = _STAGE_CUE_BRACKET_RE.sub(" ", raw)
    return len(_SPOKEN_WORD_RE.findall(cleaned))


def generate_episode_id(channel_id: str = KNIGHTCORE_CHANNEL_ID) -> str:
    validate_channel_id(channel_id)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"ep_{ts}_{secrets.token_hex(2)}"


def _sanitize_episode_id(raw_episode_id: Any) -> str:
    ep = re.sub(r"[^A-Za-z0-9._-]+", "_", str(raw_episode_id or "").strip()).strip("._-")
    if not ep:
        return generate_episode_id()
    if len(ep) > 96:
        ep = ep[:96].rstrip("._-") or generate_episode_id()
    return ep


_CLIP_LOCAL_ASSET_KEYS: Tuple[str, ...] = (
    "picture_slot",
    "frame_role",
    "keyframe_time_sec",
    "_middleTimeTouched",
    "selected",
)


def normalize_episode_level_assets(
    raw_assets: Mapping[str, Any],
    *,
    collected_style_refs: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Normalizes episode-level `assets` (`subjects`, `items`, `sets`, `styles`, `voices`, `music`):
      - Strips clip-local / transient fields (`picture_slot`, `frame_role`, `keyframe_time_sec`,
        `_middleTimeTouched`, `selected`) so top-level `episode.json -> assets` never leaks or
        duplicates per-clip slots.
      - Deduplicates entries within each visual category by canonical identity key preserving order.
      - Re-assigns globally unique sequential episode-level IDs (`set_1..set_M`, `item_1..item_P`,
        `style_1..style_Q`).
    """
    src = raw_assets if isinstance(raw_assets, Mapping) else {}

    def _clean_cat(entries: Sequence[Any], *, id_field: Optional[str] = None, id_prefix: str = "") -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        seen: set[str] = set()
        for raw in entries or ():
            if not isinstance(raw, Mapping):
                continue
            item = copy.deepcopy(dict(raw))
            for k in _CLIP_LOCAL_ASSET_KEYS:
                item.pop(k, None)
            ident = str(
                item.get("object_path")
                or item.get("gcs_object_path")
                or item.get("drive_rel_path")
                or item.get("gcs_uri")
                or item.get("id")
                or item.get("drive_file_id")
                or item.get("name")
                or item.get("drive_name")
                or ""
            ).strip().lower()
            if ident:
                if ident in seen:
                    continue
                seen.add(ident)
            if id_field and id_prefix:
                item[id_field] = f"{id_prefix}{len(out) + 1}"
            out.append(item)
        return out

    raw_styles_seq: List[Any] = list(src.get("styles") or [])
    if collected_style_refs:
        raw_styles_seq.extend(collected_style_refs.values())

    return {
        "subjects": _clean_cat(src.get("subjects") or ()),
        "items": _clean_cat(src.get("items") or (), id_field="item_id", id_prefix="item_"),
        "sets": _clean_cat(src.get("sets") or (), id_field="set_id", id_prefix="set_"),
        "styles": _clean_cat(raw_styles_seq, id_field="style_id", id_prefix="style_"),
        "voices": copy.deepcopy(list(src.get("voices") or [])),
        "music": copy.deepcopy(src.get("music")) if isinstance(src.get("music"), Mapping) else None,
    }


def validate_episode_manifest(
    manifest: Mapping[str, Any],
    *,
    strict_profile: bool = True,
    gcs_bucket: Optional[str] = None,
    require_assembled_dialogue: bool = False,
    reject_stale_clips: bool = False,
    enforce_appearance_neutrality: bool = False,
) -> Dict[str, Any]:
    """
    Validates and returns a normalized deep copy of `episode.json` enforcing technical contracts:
      - Valid `channel_id` slug (`CHANNEL_ID_RE`), unbounded `clip_count >= 1`, contiguous `clip_index == 1..N`
      - Valid `aspect_ratio` (`"9:16"` default -> `768x1344` / `544x960`; `"16:9"` -> `1344x768` / `960x544`),
        32-pixel alignment, preserving pre-existing `16:9` episodes without forced mutation
      - Every clip: `num_frames` in `VALID_CLIP_NUM_FRAMES` (`<= 362`), `fps == 24`, non-empty `prompt`,
        and exact FS-042 `39f`/`51m` relay continuation when `chain_from_previous=True` (unlimited chain runs)
      - Per-clip caps via `validate_clip_reference_caps`: `1..9` visual refs, `0..3` voice refs (`<= 15.0s`),
        `<= 12` mixed total refs
      - Channel-scoped `dialogue_mode`: `"non_verbal_only"` enforces 0 spoken words & zero `<d>` tags
        (auto-upgrades to `"dialogue_allowed"` when voice references are attached)
      - 6-section `Ref2VA` prompts pass `validate_ref2va_prompt`; flat prompts pass `validate_picture_tokens`
      - Render profile passes `resolve_render_profile(..., strict=strict_profile)`
    """
    if not isinstance(manifest, Mapping):
        raise FilmsValidationError("INVALID_EPISODE_MANIFEST", "Episode manifest must be a JSON object.")

    cid = validate_channel_id(str(manifest.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
    episode_id = _sanitize_episode_id(manifest.get("episode_id"))
    eff_bucket = str(gcs_bucket or manifest.get("gcs_bucket") or "").strip() or None

    raw_ep_dialogue_mode = validate_dialogue_mode(
        manifest.get("dialogue_mode") if "dialogue_mode" in manifest else None,
        field_label="episode dialogue_mode",
        default="non_verbal_only",
    ) or "non_verbal_only"
    music_mode = str(manifest.get("music_mode") or "external_bed_only").strip().lower()
    if music_mode not in VALID_MUSIC_MODES:
        raise FilmsValidationError(
            "INVALID_CHANNEL_SETTINGS",
            f"Unsupported episode music_mode '{music_mode}'. Valid: {', '.join(VALID_MUSIC_MODES)}.",
            status_code=400,
        )
    episode_mode = str(manifest.get("episode_mode") or "multi_scenario_montage").strip().lower()
    if episode_mode not in VALID_EPISODE_MODES:
        raise FilmsValidationError(
            "INVALID_CHANNEL_SETTINGS",
            f"Unsupported episode episode_mode '{episode_mode}'. Valid: {', '.join(VALID_EPISODE_MODES)}.",
            status_code=400,
        )

    raw_clips = manifest.get("clips")
    if not isinstance(raw_clips, list):
        raise FilmsValidationError("CLIP_LIMIT_EXCEEDED", "Episode manifest must contain a 'clips' list.")

    clip_count_raw = manifest.get("clip_count", len(raw_clips))
    if isinstance(clip_count_raw, bool):
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {clip_count_raw!r}.",
            status_code=400,
        )
    try:
        clip_count = int(clip_count_raw)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {clip_count_raw!r}.",
            status_code=400,
        ) from exc

    if clip_count < MIN_EPISODE_CLIPS:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Episode clip_count must be an integer >= {MIN_EPISODE_CLIPS}; got {clip_count_raw!r}.",
            status_code=400,
        )
    if len(raw_clips) != clip_count:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Episode clip_count ({clip_count}) does not match number of clips provided ({len(raw_clips)}).",
            status_code=400,
        )

    raw_rp = manifest.get("render_profile")
    if isinstance(raw_rp, Mapping):
        resolved_rp = resolve_render_profile(
            profile_id=raw_rp.get("profile_id") or raw_rp.get("render_profile_id"),
            workflow_mode=raw_rp.get("workflow_mode"),
            use_realism_lora=raw_rp.get("use_realism_lora"),
            realism_lora_strength=raw_rp.get("realism_lora_strength"),
            steps=raw_rp.get("steps"),
            strict=strict_profile,
        )
    elif isinstance(raw_rp, str) and raw_rp.strip():
        resolved_rp = resolve_render_profile(raw_rp.strip(), steps=manifest.get("steps"), strict=strict_profile)
    else:
        resolved_rp = resolve_render_profile(DEFAULT_RENDER_PROFILE_ID, steps=manifest.get("steps"), strict=strict_profile)

    raw_video_spec = manifest.get("video_spec") if isinstance(manifest.get("video_spec"), Mapping) else {}
    raw_ar = raw_video_spec.get("aspect_ratio") or manifest.get("aspect_ratio")
    has_explicit_dims = raw_video_spec.get("width") is not None or raw_video_spec.get("height") is not None

    if has_explicit_dims:
        try:
            width = int(raw_video_spec.get("width", 0))
            height = int(raw_video_spec.get("height", 0))
        except (TypeError, ValueError) as exc:
            raise FilmsValidationError("INVALID_VIDEO_SPEC", "Video width and height must be positive integers.", status_code=400) from exc
        if width <= 0 or height <= 0 or (width % 32) != 0 or (height % 32) != 0:
            raise FilmsValidationError(
                "INVALID_VIDEO_SPEC",
                f"Video dimensions ({width}x{height}) must be positive multiples of 32.",
                status_code=400,
            )
        dim_to_ar = {
            ASPECT_RATIO_PRESETS["9:16"]["production"]: "9:16",
            ASPECT_RATIO_PRESETS["9:16"]["turbo_draft"]: "9:16",
            ASPECT_RATIO_PRESETS["16:9"]["production"]: "16:9",
            ASPECT_RATIO_PRESETS["16:9"]["turbo_draft"]: "16:9",
        }
        inferred_ar = dim_to_ar.get((width, height))
        if inferred_ar is None:
            allowed_str = ", ".join(f"{w}x{h}" for (w, h) in dim_to_ar)
            raise FilmsValidationError(
                "INVALID_VIDEO_SPEC",
                f"Unsupported Ref2VA video dimensions {width}x{height}. Supported presets: {allowed_str}.",
                status_code=400,
            )
        if raw_ar is not None and str(raw_ar).strip() != "":
            ar_info = resolve_aspect_ratio_dimensions(raw_ar, render_profile=resolved_rp, strict=True)
            if ar_info["aspect_ratio"] != inferred_ar:
                raise FilmsValidationError(
                    "INVALID_VIDEO_SPEC",
                    f"Video dimensions {width}x{height} ({inferred_ar}) do not match declared aspect_ratio '{ar_info['aspect_ratio']}'.",
                    status_code=400,
                )
            aspect_ratio = ar_info["aspect_ratio"]
        else:
            aspect_ratio = inferred_ar
    else:
        ar_info = resolve_aspect_ratio_dimensions(
            raw_ar if (raw_ar is not None and str(raw_ar).strip() != "") else DEFAULT_ASPECT_RATIO,
            render_profile=resolved_rp,
            strict=True,
        )
        aspect_ratio = ar_info["aspect_ratio"]
        width = ar_info["production_width"]
        height = ar_info["production_height"]

    fps = int(raw_video_spec.get("fps", CLIP_FPS))
    num_frames = validate_clip_num_frames(
        raw_video_spec.get("num_frames"),
        allowed_frames=VALID_CLIP_NUM_FRAMES,
        default=CLIP_NUM_FRAMES,
        allow_default_if_none=True,
    )
    clip_duration = float(raw_video_spec.get("clip_duration_sec", clip_duration_for_frames(num_frames)))
    video_crf = float(raw_video_spec.get("video_crf", 14.0))
    export_profile = str(raw_video_spec.get("export_profile") or "mp4_hq").strip()

    if fps != CLIP_FPS:
        raise FilmsValidationError(
            "INVALID_VIDEO_SPEC",
            f"Episode clips must use {VALID_CLIP_NUM_FRAMES} frames @ {CLIP_FPS} fps; got {num_frames}f @ {fps}fps.",
            status_code=400,
        )
    if not (0.0 <= video_crf <= 51.0):
        raise FilmsValidationError("INVALID_VIDEO_SPEC", f"video_crf must be within [0.0, 51.0]; got {video_crf}.")

    raw_assets = manifest.get("assets") if isinstance(manifest.get("assets"), Mapping) else {}

    has_any_style_ref = bool(raw_assets.get("styles")) or any(
        isinstance(r, Mapping) and _norm_ref_kind(r) == "style"
        for c in raw_clips
        if isinstance(c, Mapping)
        for r in (c.get("references") or [])
    )
    try:
        eff_visual_style = resolve_visual_style(
            episode_style=manifest.get("visual_style"),
            has_style_reference=has_any_style_ref,
        )
    except ValueError as exc:
        raise FilmsValidationError("INVALID_EPISODE_MANIFEST", str(exc), status_code=400) from exc

    normalized_clips: List[Dict[str, Any]] = []
    collected_style_refs: Dict[str, Dict[str, Any]] = {}
    for expected_idx, raw_clip in enumerate(raw_clips, start=1):
        if not isinstance(raw_clip, Mapping):
            raise FilmsValidationError("INVALID_EPISODE_MANIFEST", f"Clip #{expected_idx} must be an object.")
        c_idx = int(raw_clip.get("clip_index", expected_idx))
        if c_idx != expected_idx:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Clips must have contiguous clip_index 1..{clip_count}; expected {expected_idx} at position {expected_idx}, got {c_idx}.",
                status_code=400,
            )
        prompt_text = str(raw_clip.get("prompt") or "").strip()
        if not prompt_text:
            raise FilmsValidationError(
                "EMPTY_CLIP_PROMPT",
                f"Clip {expected_idx} has an empty prompt. Every clip requires a non-empty prompt.",
                status_code=400,
            )
        c_frames = validate_clip_num_frames(
            raw_clip.get("num_frames", num_frames),
            allowed_frames=VALID_CLIP_NUM_FRAMES,
            default=num_frames,
            allow_default_if_none=True,
        )
        c_fps = int(raw_clip.get("fps", CLIP_FPS))
        chain_from_prev = bool(raw_clip.get("chain_from_previous", False))
        if expected_idx == 1 and chain_from_prev:
            raise FilmsValidationError(
                "INVALID_CHAIN_ON_FIRST_CLIP",
                "Clip 1 cannot set chain_from_previous=true.",
                status_code=400,
                details={"clip_index": expected_idx},
            )
        if chain_from_prev and episode_mode != "custom_clip_builder":
            raise FilmsValidationError(
                "INVALID_CHAIN_MODE",
                f"Clip {expected_idx} cannot set chain_from_previous=true in episode_mode='{episode_mode}'; chaining is exclusive to 'custom_clip_builder'.",
                status_code=400,
                details={"clip_index": expected_idx, "episode_mode": episode_mode},
            )
        raw_cont = raw_clip.get("continuation")
        c_continuation = resolve_clip_continuation(
            c_frames,
            chain_from_previous=chain_from_prev,
            raw_continuation=raw_cont,
        )
        expected_c_dur = effective_clip_visible_duration_sec(
            c_frames,
            chain_from_previous=chain_from_prev,
            continuation=c_continuation,
        )
        c_dur = float(raw_clip.get("duration_sec", expected_c_dur))
        if c_fps != CLIP_FPS or abs(c_dur - expected_c_dur) > 0.35:
            raise FilmsValidationError(
                "INVALID_VIDEO_SPEC",
                f"Clip {expected_idx} must use {VALID_CLIP_NUM_FRAMES} frames @ {CLIP_FPS}fps (~{expected_c_dur}s); got {c_dur}s ({c_frames}f @ {c_fps}fps).",
                status_code=400,
            )

        raw_refs = raw_clip.get("references")
        if not isinstance(raw_refs, list):
            raise FilmsValidationError(
                "MISSING_VISUAL_REFS",
                f"Clip {expected_idx} must include at least 1 reference image (1..{MAX_REFS_PER_CLIP}).",
                status_code=400,
            )
        raw_voice_refs = raw_clip.get("voice_references")
        if raw_voice_refs is not None and not isinstance(raw_voice_refs, list):
            raise FilmsValidationError("INVALID_EPISODE_MANIFEST", f"Clip {expected_idx} voice_references must be a list.")

        raw_dialogue_track = raw_clip.get("dialogue_track")
        clip_dialogue_locked = is_dialogue_track_locked(raw_dialogue_track)
        validate_clip_reference_caps(raw_refs, () if clip_dialogue_locked else (raw_voice_refs or ()))

        norm_refs: List[Dict[str, Any]] = []
        person_ord = 0
        item_ord = 0
        set_ord = 0
        style_ord = 0
        for slot_idx, ref in enumerate(raw_refs, start=1):
            if not isinstance(ref, Mapping):
                raise FilmsValidationError("INVALID_EPISODE_MANIFEST", f"Clip {expected_idx} reference #{slot_idx} must be an object.")
            ret_mode = validate_visual_retention_mode(
                ref.get("retention_mode"),
                field_label=f"Clip {expected_idx} reference #{slot_idx} retention_mode",
            )
            raw_kind = str(ref.get("kind") or "").strip().lower()
            raw_cat = str(ref.get("category") or "").strip().lower()
            raw_sub = str(ref.get("asset_subfolder") or "").strip().lower()
            obj_hint = str(ref.get("object_path") or ref.get("gcs_uri") or ref.get("drive_rel_path") or "").strip().lower()

            if raw_kind == "style" or raw_cat == "styles" or "/styles/" in obj_hint or obj_hint.startswith("refs/styles/"):
                kind = "style"
                category = "styles"
                style_ord += 1
                coords = _extract_canonical_ref_coords(
                    ref,
                    default_gcs_prefix="refs/styles",
                    default_drive_rel_prefix="PLATODOOM_FILMS_REFS/styles",
                    gcs_bucket=eff_bucket,
                )
                if not coords["id"] and not coords["name"]:
                    raise FilmsValidationError(
                        "MISSING_ASSET",
                        f"Clip {expected_idx} reference #{slot_idx} is missing object_path/id and filename.",
                        status_code=400,
                    )
                ref_entry: Dict[str, Any] = {
                    "picture_slot": slot_idx,
                    "kind": kind,
                    "label": str(ref.get("label") or f"Style {style_ord}"),
                    "style_id": str(ref.get("style_id") or f"style_{style_ord}"),
                    "category": category,
                    "retention_mode": ret_mode,
                    **coords,
                }
                skey = coords.get("object_path") or coords.get("id") or coords.get("name") or f"style_{style_ord}"
                if skey not in collected_style_refs:
                    collected_style_refs[skey] = copy.deepcopy(ref_entry)
            elif raw_kind in ("weapon", "prop", "vehicle") or raw_cat == "assets" or raw_sub in VALID_ASSET_SUBFOLDERS:
                subfolder = raw_sub if raw_sub in VALID_ASSET_SUBFOLDERS else KIND_TO_ASSET_SUBFOLDER.get(raw_kind, "props")
                kind = raw_kind if raw_kind in ("weapon", "prop", "vehicle") else ASSET_SUBFOLDER_TO_KIND.get(subfolder, "prop")
                category = "assets"
                item_ord += 1
                coords = _extract_canonical_ref_coords(
                    ref,
                    default_gcs_prefix=f"refs/assets/{subfolder}",
                    default_drive_rel_prefix=f"PLATODOOM_FILMS_REFS/assets/{subfolder}",
                    gcs_bucket=eff_bucket,
                )
                if not coords["id"] and not coords["name"]:
                    raise FilmsValidationError(
                        "MISSING_ASSET",
                        f"Clip {expected_idx} reference #{slot_idx} is missing object_path/id and filename.",
                        status_code=400,
                    )
                albl = clean_asset_label(ref, fallback_kind=kind)
                prov, slbl = normalize_reference_provenance(
                    ref.get("provenance"),
                    already_stylized=ref.get("already_stylized"),
                    style_label=ref.get("style_label"),
                )
                ref_entry = {
                    "picture_slot": slot_idx,
                    "kind": kind,
                    "label": str(ref.get("label") or albl),
                    "asset_label": albl,
                    "asset_subfolder": subfolder,
                    "item_id": str(ref.get("item_id") or f"item_{item_ord}"),
                    "category": category,
                    "provenance": prov,
                    "already_stylized": prov == "stylized",
                    "style_label": slbl,
                    **coords,
                }
                if ref.get("provenance_override"):
                    ref_entry["provenance_override"] = str(ref.get("provenance_override")).strip().lower()
                if ref.get("keep_as_is") is not None:
                    ref_entry["keep_as_is"] = bool(ref.get("keep_as_is"))
            elif raw_kind == "person" or raw_cat == "people":
                kind = "person"
                category = "people"
                person_ord += 1
                coords = _extract_canonical_ref_coords(
                    ref,
                    default_gcs_prefix="refs/people",
                    default_drive_rel_prefix="PLATODOOM_FILMS_REFS/people",
                    gcs_bucket=eff_bucket,
                )
                if not coords["id"] and not coords["name"]:
                    raise FilmsValidationError(
                        "MISSING_ASSET",
                        f"Clip {expected_idx} reference #{slot_idx} is missing object_path/id and filename.",
                        status_code=400,
                    )
                prov, slbl = normalize_reference_provenance(
                    ref.get("provenance"),
                    already_stylized=ref.get("already_stylized"),
                    style_label=ref.get("style_label"),
                )
                ref_entry = {
                    "picture_slot": slot_idx,
                    "kind": kind,
                    "label": str(ref.get("label") or f"Subject {person_ord}"),
                    "category": category,
                    "provenance": prov,
                    "already_stylized": prov == "stylized",
                    "style_label": slbl,
                    **coords,
                }
                if ref.get("provenance_override"):
                    ref_entry["provenance_override"] = str(ref.get("provenance_override")).strip().lower()
                if ref.get("keep_as_is") is not None:
                    ref_entry["keep_as_is"] = bool(ref.get("keep_as_is"))
            else:
                kind = "set"
                is_shared_scene = (
                    raw_cat == "scenes"
                    or raw_kind == "scene"
                    or obj_hint.startswith("refs/scenes/")
                    or "/scenes/" in obj_hint
                )
                category = "scenes" if is_shared_scene else "sets"
                set_ord += 1
                coords = _extract_canonical_ref_coords(
                    ref,
                    default_gcs_prefix="refs/scenes" if is_shared_scene else f"channels/{cid}/sets",
                    default_drive_rel_prefix=(
                        "PLATODOOM_FILMS_REFS/scenes"
                        if is_shared_scene
                        else f"{DEFAULT_STUDIO_ROOT_NAME}/channels/{cid}/sets"
                    ),
                    gcs_bucket=eff_bucket,
                )
                if coords.get("object_path") and str(coords["object_path"]).startswith("refs/scenes/"):
                    category = "scenes"
                if not coords["id"] and not coords["name"]:
                    raise FilmsValidationError(
                        "MISSING_ASSET",
                        f"Clip {expected_idx} reference #{slot_idx} is missing object_path/id and filename.",
                        status_code=400,
                    )
                ref_entry = {
                    "picture_slot": slot_idx,
                    "kind": kind,
                    "label": str(ref.get("label") or f"Set {set_ord}"),
                    "set_id": str(ref.get("set_id") or f"set_{set_ord}"),
                    "category": category,
                    **coords,
                }
                if ref.get("provenance") or ref.get("already_stylized"):
                    prov, slbl = normalize_reference_provenance(
                        ref.get("provenance"),
                        already_stylized=ref.get("already_stylized"),
                        style_label=ref.get("style_label"),
                    )
                    ref_entry["provenance"] = prov
                    ref_entry["already_stylized"] = prov == "stylized"
                    ref_entry["style_label"] = slbl
                if ref.get("provenance_override"):
                    ref_entry["provenance_override"] = str(ref.get("provenance_override")).strip().lower()
                if ref.get("keep_as_is") is not None:
                    ref_entry["keep_as_is"] = bool(ref.get("keep_as_is"))
            ref_entry["retention_mode"] = ret_mode
            if "frame_role" in ref:
                ref_entry["frame_role"] = ref.get("frame_role")
            if "keyframe_time_sec" in ref:
                ref_entry["keyframe_time_sec"] = ref.get("keyframe_time_sec")
            if ref.get("voice_id") is not None and str(ref.get("voice_id") or "").strip():
                ref_entry["voice_id"] = str(ref.get("voice_id")).strip()
            if "speaking" in ref and ref.get("speaking") is not None:
                ref_entry["speaking"] = bool(ref.get("speaking"))
            norm_refs.append(ref_entry)

        norm_refs = validate_clip_frame_roles(
            norm_refs,
            visible_duration_sec=expected_c_dur,
            num_frames=c_frames,
            chain_from_previous=chain_from_prev,
            continuation=c_continuation,
            clip_index=expected_idx,
        )

        clip_voice_mode = resolve_clip_voice_mode(
            raw_clip.get("voice_mode"),
            visual_references=norm_refs,
            voice_references=raw_voice_refs or (),
            dialogue_track=raw_dialogue_track,
            voice_swap=raw_clip.get("voice_swap"),
        )
        if clip_voice_mode == "precision_override" and not clip_dialogue_locked:
            raise FilmsValidationError(
                "INVALID_VOICE_MODE",
                f"Clip {expected_idx}: voice_mode='precision_override' requires dialogue_track.mode='voice_studio_locked'.",
                status_code=400,
                details={"clip_index": expected_idx, "voice_mode": clip_voice_mode},
            )
        if clip_voice_mode == "voice_swap":
            if clip_dialogue_locked:
                raise FilmsValidationError(
                    "INVALID_VOICE_MODE",
                    f"Clip {expected_idx}: voice_mode='voice_swap' cannot be combined with dialogue_track.mode='voice_studio_locked'.",
                    status_code=400,
                    details={"clip_index": expected_idx, "voice_mode": clip_voice_mode},
                )
            if raw_voice_refs:
                raise FilmsValidationError(
                    "INVALID_VOICE_MODE",
                    f"Clip {expected_idx}: voice_mode='voice_swap' forbids legacy voice_references (<Audio N>).",
                    status_code=400,
                    details={"clip_index": expected_idx, "voice_mode": clip_voice_mode},
                )

        norm_voice_swap = validate_clip_voice_swap(
            raw_clip.get("voice_swap"),
            visual_references=norm_refs,
            voice_mode=clip_voice_mode,
            clip_index=expected_idx,
        )

        norm_voice_refs = (
            []
            if (clip_dialogue_locked or clip_voice_mode == "voice_swap")
            else (
                normalize_voice_references(raw_voice_refs or [], visual_references=norm_refs)
                if raw_voice_refs
                else []
            )
        )
        if eff_bucket:
            for vr in norm_voice_refs:
                if vr.get("object_path") and not vr.get("gcs_uri"):
                    vr["gcs_uri"] = f"gs://{eff_bucket}/{vr['object_path']}"

        clip_scene_hint = " ".join(
            part
            for part in (
                str(raw_clip.get("situation") or "").strip(),
                str(manifest.get("premise") or "").strip(),
            )
            if part
        )
        raw_acoustics = (
            raw_clip.get("room_acoustics_preset")
            if raw_clip.get("room_acoustics_preset") is not None
            else (raw_dialogue_track.get("room_acoustics_preset") if isinstance(raw_dialogue_track, Mapping) else None)
        )
        clip_acoustics_resolved = resolve_room_acoustics_preset(raw_acoustics, scene_text=clip_scene_hint)
        clip_acoustics_preset = clip_acoustics_resolved["requested_preset"]

        norm_dialogue_track = validate_dialogue_track(
            raw_dialogue_track,
            visual_references=norm_refs,
            num_frames=c_frames,
            chain_from_previous=chain_from_prev,
            continuation=c_continuation,
            channel_id=cid,
            episode_id=episode_id,
            clip_index=expected_idx,
            gcs_output_prefix=str(manifest.get("gcs_output_prefix") or "").strip() or None,
            require_assembled=require_assembled_dialogue,
            room_acoustics_preset=clip_acoustics_preset,
            scene_text=clip_scene_hint,
        )

        explicit_clip_dm = (
            validate_dialogue_mode(
                raw_clip["dialogue_mode"],
                field_label=f"Clip {expected_idx} dialogue_mode",
                allow_none=True,
            )
            if "dialogue_mode" in raw_clip
            else None
        )
        clip_dialogue_mode = resolve_effective_clip_dialogue_mode(
            {
                "dialogue_mode": explicit_clip_dm,
                "voice_mode": clip_voice_mode,
                "voice_swap": norm_voice_swap,
                "references": norm_refs,
                "voice_references": norm_voice_refs,
                "dialogue_track": norm_dialogue_track,
            },
            episode_dialogue_mode=raw_ep_dialogue_mode,
        )

        spoken_dialogue = str(raw_clip.get("spoken_dialogue") or "").strip()
        computed_words = count_spoken_words(spoken_dialogue)
        declared_words = raw_clip.get("spoken_word_count")
        effective_words = max(
            computed_words,
            int(declared_words) if isinstance(declared_words, int) and not spoken_dialogue else computed_words,
        )
        if clip_dialogue_mode == "non_verbal_only":
            if effective_words > MAX_SPOKEN_WORDS_PER_CLIP or _DIALOGUE_TAG_RE.search(prompt_text):
                raise FilmsValidationError(
                    "SPOKEN_WORDS_EXCEEDED",
                    f"Clip {expected_idx} contains spoken dialogue ({effective_words} words or <d> tag), "
                    f"forbidden when Clip {expected_idx} dialogue_mode='non_verbal_only'.",
                    status_code=400,
                    details={
                        "clip_index": expected_idx,
                        "spoken_word_count": effective_words,
                        "max_words": MAX_SPOKEN_WORDS_PER_CLIP,
                        "dialogue_mode": clip_dialogue_mode,
                    },
                )

        prompt_text = normalize_clip_picture_tokens(prompt_text, norm_refs)
        c_window_dur = effective_clip_window_duration_sec(
            c_frames,
            chain_from_previous=chain_from_prev,
            continuation=c_continuation,
        )
        c_ov_frames = (
            int(c_continuation["overlap_frames"])
            if (chain_from_prev and isinstance(c_continuation, Mapping) and c_continuation.get("overlap_frames") is not None)
            else CONTINUATION_OVERLAP_FRAMES
        )
        clip_operator_text = " ".join(
            part
            for part in (
                str(raw_clip.get("situation") or "").strip(),
                str(manifest.get("premise") or "").strip(),
            )
            if part
        )
        validated_secs: Optional[Dict[str, str]] = None
        if is_ref2va_prompt(prompt_text):
            validated_secs = validate_ref2va_prompt(
                prompt_text,
                norm_refs,
                voice_references=norm_voice_refs,
                render_profile=resolved_rp,
                dialogue_mode=clip_dialogue_mode,
                visual_style=eff_visual_style,
                strict_style_sections=bool(eff_visual_style.get("is_stylized")),
                clip_index=expected_idx,
                chain_from_previous=chain_from_prev,
                visible_duration_sec=expected_c_dur,
                window_duration_sec=c_window_dur,
                overlap_frames=c_ov_frames,
                dialogue_track=norm_dialogue_track,
                voice_mode=clip_voice_mode,
                enforce_appearance_neutrality=enforce_appearance_neutrality,
                operator_text=clip_operator_text,
            )
        else:
            validate_picture_tokens(prompt_text, len(norm_refs))
            if clip_dialogue_locked or clip_voice_mode == "voice_swap":
                m_aud_flat = _AUDIO_TOKEN_RE.search(prompt_text)
                if m_aud_flat is not None:
                    raise FilmsValidationError(
                        "INVALID_AUDIO_SLOT",
                        f"Clip {expected_idx}: {clip_voice_mode} clip forbids <Audio {int(m_aud_flat.group(1))}> references.",
                        status_code=400,
                        details={"audio_slot": int(m_aud_flat.group(1)), "voice_count": 0},
                    )
            if (
                clip_dialogue_locked
                or clip_voice_mode in ("voice_swap", "precision_override")
                or clip_dialogue_mode == "dialogue_allowed"
            ) and re.search(r"\br34l1sm\b", prompt_text, flags=re.IGNORECASE):
                raise FilmsValidationError(
                    "FORBIDDEN_PROFILE_COMBO",
                    f"Clip {expected_idx}: Realism trigger token `r34l1sm` is forbidden on talking clips (FS-046 §3.2).",
                    status_code=400,
                )
            if clip_dialogue_locked:
                bad_sub_flat = find_negative_subtitle_phrasing({"prompt": prompt_text})
                if bad_sub_flat is not None:
                    raise FilmsValidationError(
                        "FORBIDDEN_NEGATIVE_SUBTITLE_PHRASING",
                        f"Clip {expected_idx}: prompt contains forbidden negative subtitle phrasing '{bad_sub_flat[1]}' (ComfyUI #18311).",
                        status_code=400,
                        details={"clip_index": expected_idx, "section": "prompt", "phrase": bad_sub_flat[1]},
                    )
            if (resolved_rp["workflow_mode"] in ("draft_turbo_8step", "draft_turbo_4step", "final_base_zero_lora") or not resolved_rp["use_realism_lora"]) and re.search(
                r"\br34l1sm\b", prompt_text, flags=re.IGNORECASE
            ):
                raise FilmsValidationError(
                    "FORBIDDEN_PROFILE_COMBO",
                    "Realism trigger token `r34l1sm` is forbidden when `turbo_8step`, Base Zero-LoRA, or `use_realism_lora=False` is active.",
                    status_code=400,
                )
            if clip_dialogue_mode == "non_verbal_only":
                if _DIALOGUE_TAG_RE.search(prompt_text):
                    raise FilmsValidationError(
                        "SPOKEN_WORDS_EXCEEDED",
                        f"Clip {expected_idx}: Spoken dialogue tags `<d>...</d>` are forbidden when clip dialogue_mode is 'non_verbal_only'.",
                        status_code=400,
                        details={"clip_index": expected_idx, "dialogue_mode": clip_dialogue_mode},
                    )
            else:
                validate_dialogue_tags_syntax(
                    prompt_text,
                    section_name="prompt",
                    clip_index=expected_idx,
                )
                if clip_dialogue_locked and norm_dialogue_track is not None:
                    validate_dialogue_locked_prompt_integrity(
                        prompt_text,
                        norm_dialogue_track,
                        clip_index=expected_idx,
                    )
            if enforce_appearance_neutrality:
                anat_flat = find_fabricated_anatomy_terms({"prompt": prompt_text}, allowed_source_text=clip_operator_text)
                if anat_flat:
                    first_v = anat_flat[0]
                    raise FilmsValidationError(
                        "FABRICATED_ANATOMY_TERM",
                        f"Clip {expected_idx}: prompt contains unrequested fabricated anatomy term '{first_v['matched']}'.",
                        status_code=400,
                        details={"clip_index": expected_idx, "section": "prompt", "term": first_v["term"], "violations": anat_flat},
                    )
                has_fp_set_flat = any(
                    _norm_ref_kind(r) == "set"
                    and normalize_frame_role(r.get("frame_role")) == "reference"
                    and resolve_effective_visual_retention(r, eff_visual_style)["locked_marker"] == "fully_preserved"
                    for r in norm_refs
                )
                if has_fp_set_flat:
                    set_arch_flat = find_fabricated_set_architecture_terms(
                        {"prompt": prompt_text},
                        allowed_source_text=clip_operator_text,
                    )
                    if set_arch_flat:
                        first_sv = set_arch_flat[0]
                        raise FilmsValidationError(
                            "FABRICATED_SET_ARCHITECTURE_TERM",
                            (
                                f"Clip {expected_idx}: prompt contains unrequested fabricated indoor/set architecture term "
                                f"'{first_sv['matched']}' ('{first_sv['term']}') over a fully_preserved set reference."
                            ),
                            status_code=400,
                            details={
                                "clip_index": expected_idx,
                                "section": "prompt",
                                "term": first_sv["term"],
                                "matched": first_sv["matched"],
                                "violations": set_arch_flat,
                            },
                        )

        if clip_dialogue_mode == "dialogue_allowed":
            d_source = validated_secs["detailed_description"] if validated_secs is not None else prompt_text
            d_blocks = extract_dialogue_blocks(d_source)
            if d_blocks:
                spoken_dialogue = " ".join(d_blocks)
                effective_words = count_spoken_words(spoken_dialogue)
            else:
                spoken_dialogue = str(raw_clip.get("spoken_dialogue") or "").strip()
                effective_words = count_spoken_words(spoken_dialogue)
        else:
            spoken_dialogue = ""
            effective_words = 0

        try:
            seed_val = int(raw_clip.get("seed"))
            if seed_val < 0:
                seed_val = secrets.randbelow(2**31 - 1) + 1
        except (TypeError, ValueError):
            seed_val = secrets.randbelow(2**31 - 1) + 1

        clip_out: Dict[str, Any] = {
            "clip_index": expected_idx,
            "beat_role": str(raw_clip.get("beat_role") or f"clip_{expected_idx}"),
            "shot_scale": str(raw_clip.get("shot_scale") or ""),
            "camera_motion": str(raw_clip.get("camera_motion") or ""),
            "sfx_notes": str(raw_clip.get("sfx_notes") or ""),
            "duration_sec": round(c_dur, 2),
            "num_frames": c_frames,
            "fps": CLIP_FPS,
            "chain_from_previous": chain_from_prev,
            "continuation": c_continuation,
            "seed": seed_val,
            "prompt": prompt_text,
            "dialogue_mode": clip_dialogue_mode,
            "voice_mode": clip_voice_mode,
            "voice_swap": norm_voice_swap,
            "room_acoustics_preset": clip_acoustics_preset,
            "room_acoustics_resolved": clip_acoustics_resolved,
            "needs_recompile": bool(raw_clip.get("needs_recompile", False)),
            "recompile_reason": str(raw_clip.get("recompile_reason") or "").strip(),
            "spoken_dialogue": spoken_dialogue,
            "spoken_word_count": effective_words,
            "references": norm_refs,
            "voice_references": norm_voice_refs,
        }
        if raw_clip.get("compiled_input_hash"):
            clip_out["compiled_input_hash"] = str(raw_clip.get("compiled_input_hash")).strip()
        if raw_clip.get("situation"):
            clip_out["situation"] = str(raw_clip.get("situation"))
        if raw_clip.get("camera_style_id"):
            clip_out["camera_style_id"] = str(raw_clip.get("camera_style_id"))
        if raw_clip.get("camera_style_label"):
            clip_out["camera_style_label"] = str(raw_clip.get("camera_style_label"))
        if raw_clip.get("style_signature"):
            clip_out["style_signature"] = str(raw_clip.get("style_signature"))
        if norm_dialogue_track is not None:
            clip_out["dialogue_track"] = norm_dialogue_track
        normalized_clips.append(clip_out)

    # FS-046 EC-11 fail-fast gate blocking stale post-compile clips before publish/render
    if reject_stale_clips:
        stale_indices: List[int] = []
        stale_reasons: Dict[int, str] = {}
        for c_item in normalized_clips:
            rc_status = evaluate_clip_recompile_status(c_item)
            if rc_status["needs_recompile"]:
                ci = int(c_item["clip_index"])
                stale_indices.append(ci)
                stale_reasons[ci] = rc_status["reason"]
        if stale_indices:
            raise FilmsValidationError(
                "CLIP_NEEDS_RECOMPILE",
                (
                    f"Episode cannot be published because {len(stale_indices)} clip(s) require re-compilation "
                    f"after post-compile edits: clip(s) {stale_indices}. Re-compile stale clips first."
                ),
                status_code=400,
                details={
                    "stale_clip_indices": stale_indices,
                    "reasons": stale_reasons,
                },
            )

    # Partition & validate render segments (unlimited chain length under FS-042 Choice A relay)
    partition_episode_render_segments(normalized_clips)

    # Synchronize shared chain-run root seed across every contiguous chained run (FS-038 §2.2 #3)
    cur_root_seed: Optional[int] = None
    for clip_item in normalized_clips:
        if clip_item.get("chain_from_previous") and cur_root_seed is not None:
            clip_item["seed"] = cur_root_seed
        else:
            cur_root_seed = int(clip_item["seed"])

    assets_out = normalize_episode_level_assets(
        raw_assets,
        collected_style_refs=collected_style_refs,
    )
    for _vis_cat in ("subjects", "items", "sets", "styles"):
        for _a_idx, _a_item in enumerate(assets_out.get(_vis_cat) or [], start=1):
            if isinstance(_a_item, dict) and "retention_mode" in _a_item:
                _a_item["retention_mode"] = validate_visual_retention_mode(
                    _a_item.get("retention_mode"),
                    field_label=f"Episode assets.{_vis_cat}[{_a_idx}].retention_mode",
                )
    for _v_idx, _v_item in enumerate(assets_out.get("voices") or [], start=1):
        if isinstance(_v_item, Mapping):
            validate_voice_no_retention_override(
                _v_item,
                slot_label=f"Episode assets.voices[{_v_idx}]",
            )
    has_person_ref = any(
        isinstance(s, Mapping) and (s.get("object_path") or s.get("gcs_uri") or s.get("drive_file_id") or s.get("id") or s.get("drive_name") or s.get("name"))
        for s in (assets_out.get("subjects") or [])
    ) or any(
        r.get("kind") == "person" or r.get("category") == "people"
        for clip in normalized_clips
        for r in (clip.get("references") or [])
    )
    has_item_ref = any(
        isinstance(it, Mapping) and (it.get("object_path") or it.get("gcs_uri") or it.get("drive_file_id") or it.get("id") or it.get("drive_name") or it.get("name"))
        for it in (assets_out.get("items") or [])
    ) or any(
        r.get("kind") in ("weapon", "prop", "vehicle") or r.get("category") == "assets"
        for clip in normalized_clips
        for r in (clip.get("references") or [])
    )
    has_any_visual_ref = any(
        bool(clip.get("references"))
        for clip in normalized_clips
    )
    if not has_person_ref and not (cid != KNIGHTCORE_CHANNEL_ID and has_item_ref) and not (
        episode_mode == "custom_clip_builder" and has_any_visual_ref
    ):
        raise FilmsValidationError(
            "MISSING_ASSET",
            "Episode manifest must include at least one subject reference from people/ (<Picture 1..K>).",
            status_code=400,
        )
    if assets_out["music"] is not None:
        m_coords = _extract_canonical_ref_coords(
            assets_out["music"],
            default_gcs_prefix=f"channels/{cid}/music",
            default_drive_rel_prefix=f"{DEFAULT_STUDIO_ROOT_NAME}/channels/{cid}/music",
            gcs_bucket=eff_bucket,
        )
        assets_out["music"].update(m_coords)
        mix_defaults = get_knightcore_music_mix_defaults()
        user_mix = assets_out["music"].get("mix_config")
        merged_mix = dict(mix_defaults)
        if isinstance(user_mix, Mapping):
            merged_mix.update(user_mix)
        xfade = float(merged_mix.get("cut_audio_crossfade_sec", merged_mix.get("cut_crossfade_sec", 0.15)))
        xfade = max(0.10, min(0.20, xfade))
        merged_mix["cut_audio_crossfade_sec"] = round(xfade, 3)
        merged_mix["cut_crossfade_sec"] = round(xfade, 3)
        assets_out["music"]["mix_config"] = merged_mix

    raw_tel = manifest.get("compiler_telemetry") if isinstance(manifest.get("compiler_telemetry"), Mapping) else {}
    telemetry_out = {
        "level2_enabled": bool(raw_tel.get("level2_enabled", True)),
        "backend": str(raw_tel.get("backend") or DEFAULT_COMPILER_BACKEND),
        "latency_ms": float(raw_tel.get("latency_ms", 0.0) or 0.0),
        "reroll_history": copy.deepcopy(list(raw_tel.get("reroll_history") or [])),
    }

    from platodoom.gcs_storage import GCSStorageError, normalize_video_metadata
    from platodoom.watermark import extract_watermark_enabled, normalize_watermark_config

    try:
        human_meta = normalize_video_metadata(manifest, strict=True)
    except GCSStorageError as exc:
        raise FilmsValidationError(
            exc.code,
            exc.message,
            status_code=400,
            details=exc.details,
        ) from exc

    raw_pp = manifest.get("post_processing") if isinstance(manifest.get("post_processing"), Mapping) else {}
    wm_raw = raw_pp.get("watermark") if "watermark" in raw_pp else manifest.get("watermark_enabled")
    wm_cfg = normalize_watermark_config(
        wm_raw,
        default_enabled=extract_watermark_enabled(manifest, default_enabled=True),
    )

    eff_ref_image_size = resolve_ref_image_size(
        normalized_clips,
        requested_ref_image_size=manifest.get("ref_image_size"),
        is_stylized=bool(eff_visual_style.get("is_stylized")),
        visual_style=eff_visual_style,
    )
    try:
        eff_ref_image_max_edge_px = validate_ref_image_max_edge_px(
            manifest.get("ref_image_max_edge_px"),
            default=REF_IMAGE_MAX_EDGE_PX,
        )
    except ValueError as exc:
        raise FilmsValidationError(
            "INVALID_REF_IMAGE_RESOLUTION",
            str(exc),
            status_code=400,
            details={"ref_image_max_edge_px": manifest.get("ref_image_max_edge_px"), "max_allowed": REF_IMAGE_MAX_EDGE_PX},
        ) from exc

    summary_dialogue_mode = (
        "dialogue_allowed"
        if any(c.get("dialogue_mode") == "dialogue_allowed" for c in normalized_clips)
        else "non_verbal_only"
    )
    has_any_precision_override = any(c.get("voice_mode") == "precision_override" for c in normalized_clips)

    rp_out: Dict[str, Any] = {
        "profile_id": resolved_rp["profile_id"],
        "display_label": resolved_rp["display_label"],
        "workflow_mode": resolved_rp["workflow_mode"],
        "backing_notebook": resolved_rp.get("backing_notebook", "notebooks/MiniMax_H3_Episode_Engine.ipynb"),
        "notebook_name": resolved_rp.get("notebook_name", "MiniMax_H3_Episode_Engine.ipynb"),
        "lora_repo": resolved_rp.get("lora_repo", ""),
        "lora_filename": resolved_rp.get("lora_filename", ""),
        "use_realism_lora": resolved_rp["use_realism_lora"],
        "realism_lora_strength": resolved_rp["realism_lora_strength"],
        "realism_trigger_token": resolved_rp.get("realism_trigger_token", ""),
        "steps": resolved_rp["steps"],
        "sampler": resolved_rp["sampler"],
        "scheduler": resolved_rp["scheduler"],
        "shift_video": float(resolved_rp.get("shift_video", 12.0)),
        "shift_audio": float(resolved_rp.get("shift_audio", 3.0)),
        "custom_sigmas": resolved_rp.get("custom_sigmas"),
    }
    if resolved_rp.get("quantization"):
        rp_out["quantization"] = resolved_rp["quantization"]
    if resolved_rp["profile_id"] == "turbo_8step" and has_any_precision_override:
        rp_out["precision_override_turbo_advisory"] = True
        rp_out["precision_override_advisory_message"] = (
            "Precision Override audio conditioning performs best on 20-Step Base (Max Detail); "
            "8-Step Turbo remains active and may yield softer lip-sync alignment."
        )

    out_ep: Dict[str, Any] = {
        "schema_version": 2,
        "episode_id": episode_id,
        "channel_id": cid,
        "creator": human_meta["creator"],
        "title": human_meta["title"],
        "description": human_meta["description"],
        "dialogue_mode": summary_dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "aspect_ratio": aspect_ratio,
        "visual_style": eff_visual_style,
        "ref_image_size": eff_ref_image_size,
        "ref_image_max_edge_px": eff_ref_image_max_edge_px,
        "created_at": str(manifest.get("created_at") or _utc_now_iso()),
        "premise": str(manifest.get("premise") or "").strip(),
        "clip_count": clip_count,
        "zero_cross_clip_carryover": not any(bool(c.get("chain_from_previous")) for c in normalized_clips),
        "video_spec": {
            "aspect_ratio": aspect_ratio,
            "width": width,
            "height": height,
            "fps": fps,
            "num_frames": num_frames,
            "clip_duration_sec": clip_duration,
            "export_profile": export_profile,
            "video_crf": video_crf,
        },
        "render_profile": rp_out,
        "watermark_enabled": wm_cfg["enabled"],
        "post_processing": {
            "watermark": wm_cfg,
        },
        "assets": assets_out,
        "clips": normalized_clips,
        "compiler_telemetry": telemetry_out,
    }
    if eff_bucket:
        out_ep["gcs_bucket"] = eff_bucket
    return out_ep


# ---------------------------------------------------------------------------
# Google Drive Channel Pack Store (`PLATODOOM_FILMS/channels/knightcore/...`)
# ---------------------------------------------------------------------------
class ChannelDriveStore:
    """
    Composes `FilmsDriveClient` to manage `PLATODOOM_FILMS/channels/<channel_id>/`
    (`channel.json`, `sets/`, `music/`, `episodes/<episode_id>/`) without ever
    touching `FilmsDriveClient.ensure_reference_folders()`'s 4-folder invariant.
    """

    def __init__(
        self,
        drive_client: FilmsDriveClient,
        *,
        studio_root_name: Optional[str] = None,
    ) -> None:
        self.drive_client = drive_client
        self._studio_root_override = studio_root_name

    def get_studio_root_name(self, override: Optional[str] = None) -> str:
        eff_env = self.drive_client._eff_env()
        raw = (
            override
            or self._studio_root_override
            or str(eff_env.get("PLATODOOM_STUDIO_ROOT_NAME") or "").strip()
            or DEFAULT_STUDIO_ROOT_NAME
        )
        return sanitize_refs_root_name(raw)

    def ensure_channel_pack_folders(
        self,
        channel_id: str = KNIGHTCORE_CHANNEL_ID,
        studio_root_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Thread-safe idempotent lookup/creation of:
          `<StudioRoot>/channels/<channel_id>/{sets, music, episodes}`
        Cached under the disjoint `"channel_roots"` namespace inside
        `~/.platodoom/films_drive_folders.json` (never touching `<RefsRoot>` entries).
        """
        cid = validate_channel_id(channel_id)
        root_name = self.get_studio_root_name(studio_root_name)

        with self.drive_client._folder_lock:
            self.drive_client.auth_manager.get_valid_access_token()
            user_email = self.drive_client.auth_manager.get_signed_in_email() or "default"
            cache_key = f"{user_email}::channel::{root_name}::{cid}"
            cache = self.drive_client._load_folders_cache()
            channel_roots = cache.get("channel_roots")
            if not isinstance(channel_roots, dict):
                channel_roots = {}
            cached = channel_roots.get(cache_key) if isinstance(channel_roots.get(cache_key), dict) else {}

            # 1. Studio root (`PLATODOOM_FILMS`)
            studio_info = self.drive_client._verify_folder_id(
                str(cached.get("studio_root_id") or ""), root_name
            )
            if studio_info is None:
                studio_info = self.drive_client._find_or_create_folder(root_name, "root")
            studio_id = studio_info["id"]

            # 2. `channels/`
            channels_info = self.drive_client._verify_folder_id(
                str(cached.get("channels_folder_id") or ""), "channels", expected_parent_id=studio_id
            )
            if channels_info is None:
                channels_info = self.drive_client._find_or_create_folder("channels", studio_id)
            channels_id = channels_info["id"]

            # 3. `<channel_id>/` (e.g. `knightcore/`)
            ch_info = self.drive_client._verify_folder_id(
                str(cached.get("channel_folder_id") or ""), cid, expected_parent_id=channels_id
            )
            if ch_info is None:
                ch_info = self.drive_client._find_or_create_folder(cid, channels_id)
            ch_id = ch_info["id"]

            # 4. Subfolders: `sets`, `music`, `episodes`
            cached_subs = cached.get("subfolders") if isinstance(cached.get("subfolders"), dict) else {}
            subs_out: Dict[str, Dict[str, str]] = {}
            for sub_name in ("sets", "music", "episodes"):
                sub_cached_id = ""
                if isinstance(cached_subs.get(sub_name), dict):
                    sub_cached_id = str(cached_subs[sub_name].get("id") or "")
                sub_info = self.drive_client._verify_folder_id(sub_cached_id, sub_name, expected_parent_id=ch_id)
                if sub_info is None:
                    sub_info = self.drive_client._find_or_create_folder(sub_name, ch_id)
                subs_out[sub_name] = {
                    "id": sub_info["id"],
                    "name": sub_name,
                    "web_view_link": sub_info["web_view_link"],
                }

            entry = {
                "studio_root_name": root_name,
                "channel_id": cid,
                "user_email": user_email,
                "studio_root_id": studio_id,
                "studio_web_link": studio_info["web_view_link"],
                "channels_folder_id": channels_id,
                "channel_folder_id": ch_id,
                "channel_web_link": ch_info["web_view_link"],
                "subfolders": subs_out,
                "verified_at": _utc_now_iso(),
            }
            channel_roots[cache_key] = entry
            cache["channel_roots"] = channel_roots
            self.drive_client._save_folders_cache(cache)
            return entry

    def _find_named_file_in_folder(self, folder_id: str, filename: str) -> Optional[Dict[str, Any]]:
        q = (
            f"name = '{_escape_drive_query_literal(filename)}' and "
            f"'{_escape_drive_query_literal(folder_id)}' in parents and "
            "trashed = false and mimeType != 'application/vnd.google-apps.folder'"
        )
        params = urllib.parse.urlencode({"q": q, "fields": "files(id,name,size,mimeType,modifiedTime,webViewLink)", "pageSize": 5})
        _, _, res = self.drive_client._drive_request("GET", f"{self.drive_client.drive_api_base}/files?{params}")
        files = res.get("files") if isinstance(res, dict) else []
        return files[0] if files else None

    def read_json_file(self, file_id: str) -> Dict[str, Any]:
        fid = str(file_id or "").strip()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "Drive file_id is required.")
        url = f"{self.drive_client.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?alt=media"
        _, _, raw_bytes = self.drive_client._drive_request("GET", url, timeout=30.0, expect_json=False)
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except Exception as exc:
            raise FilmsDriveError(
                "DRIVE_INVALID_JSON",
                f"Drive file '{fid}' did not contain valid UTF-8 JSON: {exc}",
                status_code=502,
            ) from exc
        if not isinstance(parsed, dict):
            raise FilmsDriveError(
                "DRIVE_INVALID_JSON",
                f"Drive JSON file '{fid}' must contain a top-level JSON object.",
                status_code=502,
            )
        return parsed

    def upsert_json_file(
        self,
        folder_id: str,
        filename: str,
        payload: Mapping[str, Any],
    ) -> Dict[str, Any]:
        raw_bytes = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        mime_type = "application/json"
        fields_q = "id,name,size,mimeType,modifiedTime,parents,webViewLink"
        existing = self._find_named_file_in_folder(folder_id, filename)

        if existing and existing.get("id"):
            eid = str(existing["id"])
            url = (
                f"{self.drive_client.drive_upload_api_base}/files/{urllib.parse.quote(eid, safe='')}"
                f"?uploadType=media&fields={urllib.parse.quote(fields_q, safe='(),')}"
            )
            _, _, uploaded = self.drive_client._drive_request(
                "PATCH",
                url,
                data=raw_bytes,
                headers={"Content-Type": f"{mime_type}; charset=UTF-8"},
                timeout=30.0,
            )
            mode = "replace"
        else:
            boundary = f"platodoom_chjson_{secrets.token_hex(12)}"
            meta_bytes = json.dumps({"name": filename, "parents": [folder_id], "mimeType": mime_type}).encode("utf-8")
            body = (
                f"--{boundary}\r\n"
                "Content-Type: application/json; charset=UTF-8\r\n\r\n"
            ).encode("utf-8") + meta_bytes + (
                f"\r\n--{boundary}\r\n"
                f"Content-Type: {mime_type}\r\n\r\n"
            ).encode("utf-8") + raw_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
            url = f"{self.drive_client.drive_upload_api_base}/files?uploadType=multipart&fields={urllib.parse.quote(fields_q, safe='(),')}"
            _, _, uploaded = self.drive_client._drive_request(
                "POST",
                url,
                data=body,
                headers={"Content-Type": f"multipart/related; boundary={boundary}"},
                timeout=30.0,
            )
            mode = "create"

        fid = str(uploaded.get("id") or "")
        return {
            "id": fid,
            "name": str(uploaded.get("name") or filename),
            "size_bytes": int(uploaded.get("size") or len(raw_bytes)),
            "mime_type": str(uploaded.get("mimeType") or mime_type),
            "modified_time": str(uploaded.get("modifiedTime") or ""),
            "web_view_link": str(uploaded.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view"),
            "mode": mode,
        }

    def upsert_notebook_file(
        self,
        folder_id: str,
        filename: str,
        notebook_obj: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """Uploads or updates a `.ipynb` notebook with native Google Colaboratory MIME types."""
        raw_bytes = (json.dumps(notebook_obj, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
        drive_mime = "application/vnd.google.colaboratory"
        media_mime = "application/ipynb+json"
        fields_q = "id,name,size,mimeType,modifiedTime,parents,webViewLink"
        existing = self._find_named_file_in_folder(folder_id, filename)

        if existing and existing.get("id"):
            eid = str(existing["id"])
            url = (
                f"{self.drive_client.drive_upload_api_base}/files/{urllib.parse.quote(eid, safe='')}"
                f"?uploadType=media&fields={urllib.parse.quote(fields_q, safe='(),')}"
            )
            _, _, uploaded = self.drive_client._drive_request(
                "PATCH",
                url,
                data=raw_bytes,
                headers={"Content-Type": media_mime},
                timeout=30.0,
            )
            mode = "replace"
        else:
            boundary = f"platodoom_chnb_{secrets.token_hex(12)}"
            meta_bytes = json.dumps({"name": filename, "parents": [folder_id], "mimeType": drive_mime}).encode("utf-8")
            body = (
                f"--{boundary}\r\n"
                "Content-Type: application/json; charset=UTF-8\r\n\r\n"
            ).encode("utf-8") + meta_bytes + (
                f"\r\n--{boundary}\r\n"
                f"Content-Type: {media_mime}\r\n\r\n"
            ).encode("utf-8") + raw_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
            url = f"{self.drive_client.drive_upload_api_base}/files?uploadType=multipart&fields={urllib.parse.quote(fields_q, safe='(),')}"
            _, _, uploaded = self.drive_client._drive_request(
                "POST",
                url,
                data=body,
                headers={"Content-Type": f"multipart/related; boundary={boundary}"},
                timeout=30.0,
            )
            mode = "create"

        fid = str(uploaded.get("id") or "")
        return {
            "id": fid,
            "name": str(uploaded.get("name") or filename),
            "size_bytes": int(uploaded.get("size") or len(raw_bytes)),
            "mime_type": str(uploaded.get("mimeType") or drive_mime),
            "modified_time": str(uploaded.get("modifiedTime") or ""),
            "web_view_link": str(uploaded.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view"),
            "colab_url": f"https://colab.research.google.com/drive/{fid}",
            "mode": mode,
        }

    def ensure_character_swap_channel_folders(
        self,
        channel_id: str = CHARACTER_SWAP_CHANNEL_ID,
        studio_root_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Thread-safe idempotent lookup/creation of:
          `<StudioRoot>/channels/<channel_id>/jobs/`
        Strictly provisions ONLY `jobs/` for Character Swap channels (never unused Ref2VA
        `sets/`, `music/`, or `episodes/` folders) and never touches `<RefsRoot>` invariants.
        """
        cid = validate_channel_id(channel_id)
        root_name = self.get_studio_root_name(studio_root_name)

        with self.drive_client._folder_lock:
            self.drive_client.auth_manager.get_valid_access_token()
            user_email = self.drive_client.auth_manager.get_signed_in_email() or "default"
            cache_key = f"{user_email}::swap_channel::{root_name}::{cid}"
            cache = self.drive_client._load_folders_cache()
            channel_roots = cache.get("channel_roots")
            if not isinstance(channel_roots, dict):
                channel_roots = {}
            cached = channel_roots.get(cache_key) if isinstance(channel_roots.get(cache_key), dict) else {}

            studio_info = self.drive_client._verify_folder_id(
                str(cached.get("studio_root_id") or ""), root_name
            )
            if studio_info is None:
                studio_info = self.drive_client._find_or_create_folder(root_name, "root")
            studio_id = studio_info["id"]

            channels_info = self.drive_client._verify_folder_id(
                str(cached.get("channels_folder_id") or ""), "channels", expected_parent_id=studio_id
            )
            if channels_info is None:
                channels_info = self.drive_client._find_or_create_folder("channels", studio_id)
            channels_id = channels_info["id"]

            ch_info = self.drive_client._verify_folder_id(
                str(cached.get("channel_folder_id") or ""), cid, expected_parent_id=channels_id
            )
            if ch_info is None:
                ch_info = self.drive_client._find_or_create_folder(cid, channels_id)
            ch_id = ch_info["id"]

            cached_subs = cached.get("subfolders") if isinstance(cached.get("subfolders"), dict) else {}
            jobs_cached_id = str((cached_subs.get("jobs") or {}).get("id") or "") if isinstance(cached_subs.get("jobs"), dict) else ""
            jobs_info = self.drive_client._verify_folder_id(jobs_cached_id, "jobs", expected_parent_id=ch_id)
            if jobs_info is None:
                jobs_info = self.drive_client._find_or_create_folder("jobs", ch_id)

            entry = {
                "studio_root_name": root_name,
                "channel_id": cid,
                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                "user_email": user_email,
                "studio_root_id": studio_id,
                "studio_web_link": studio_info["web_view_link"],
                "channels_folder_id": channels_id,
                "channel_folder_id": ch_id,
                "channel_web_link": ch_info["web_view_link"],
                "subfolders": {
                    "jobs": {
                        "id": jobs_info["id"],
                        "name": "jobs",
                        "web_view_link": jobs_info["web_view_link"],
                    }
                },
                "verified_at": _utc_now_iso(),
            }
            channel_roots[cache_key] = entry
            cache["channel_roots"] = channel_roots
            self.drive_client._save_folders_cache(cache)
            return entry

    def _find_folder_readonly(self, name: str, parent_id: str) -> Optional[str]:
        q = (
            f"name = '{_escape_drive_query_literal(name)}' and "
            "mimeType = 'application/vnd.google-apps.folder' and "
            f"'{_escape_drive_query_literal(parent_id)}' in parents and "
            "trashed = false"
        )
        params = urllib.parse.urlencode({"q": q, "fields": "files(id,name)", "pageSize": 5})
        _, _, res = self.drive_client._drive_request("GET", f"{self.drive_client.drive_api_base}/files?{params}")
        files = res.get("files") if isinstance(res, dict) else []
        return str(files[0]["id"]) if files and files[0].get("id") else None

    def list_channels(
        self,
        *,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Lists all available channels across both kinds (`ref2va` and `character_swap`) by merging
        `~/.platodoom/config.json` (`films.channels`), built-in `'knightcore'` and `'character-swap'`,
        and (when Drive-authenticated) valid child folders under `<StudioRoot>/channels/`.
        """
        eff_env = dict(env) if env is not None else dict(self.drive_client._eff_env())
        cfg = load_user_config(env=eff_env)
        films_block = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
        local_channels = films_block.get("channels") if isinstance(films_block.get("channels"), Mapping) else {}

        channel_ids: List[str] = [KNIGHTCORE_CHANNEL_ID, CHARACTER_SWAP_CHANNEL_ID]
        for raw_cid in sorted(local_channels.keys()):
            norm_cid = str(raw_cid or "").strip().lower()
            if norm_cid and CHANNEL_ID_RE.fullmatch(norm_cid) and norm_cid not in channel_ids:
                channel_ids.append(norm_cid)

        drive_folder_ids: Dict[str, str] = {}
        authed = bool(self.drive_client.auth_manager.get_public_auth_status().get("authenticated"))
        if authed:
            try:
                root_name = self.get_studio_root_name()
                studio_id = self._find_folder_readonly(root_name, "root")
                channels_id = self._find_folder_readonly("channels", studio_id) if studio_id else None
                if channels_id:
                    q = (
                        f"'{_escape_drive_query_literal(channels_id)}' in parents and "
                        "mimeType = 'application/vnd.google-apps.folder' and trashed = false"
                    )
                    params = urllib.parse.urlencode({"q": q, "fields": "files(id,name)", "pageSize": 100})
                    _, _, res = self.drive_client._drive_request(
                        "GET", f"{self.drive_client.drive_api_base}/files?{params}"
                    )
                    for folder in (res.get("files") or []):
                        fname = str(folder.get("name") or "").strip().lower()
                        fid = str(folder.get("id") or "")
                        if fname and CHANNEL_ID_RE.fullmatch(fname):
                            if fid:
                                drive_folder_ids[fname] = fid
                            if fname not in channel_ids:
                                channel_ids.append(fname)
            except Exception:
                pass

        # Keep built-in `knightcore` and `character-swap` first, followed by alphabetical custom channels
        builtin_order = [KNIGHTCORE_CHANNEL_ID, CHARACTER_SWAP_CHANNEL_ID]
        ordered_ids = builtin_order + sorted(c for c in channel_ids if c not in builtin_order)
        summaries: List[Dict[str, Any]] = []
        for cid in ordered_ids:
            # If a custom channel exists only on Drive (not yet in local config), probe its channel.json once for channel_kind
            if cid not in local_channels and cid not in builtin_order and cid in drive_folder_ids:
                try:
                    cjson = self._find_named_file_in_folder(drive_folder_ids[cid], "channel.json")
                    if cjson and cjson.get("id"):
                        remote_m = self.read_json_file(str(cjson["id"]))
                        rkind = str(remote_m.get("channel_kind") or "").strip().lower()
                        if rkind in VALID_CHANNEL_KINDS:
                            cfg.setdefault("films", {}).setdefault("channels", {}).setdefault(cid, {})["channel_kind"] = rkind
                            if remote_m.get("display_title"):
                                cfg["films"]["channels"][cid]["display_title"] = str(remote_m["display_title"])
                            srp = remote_m.get("sticky_render_profile")
                            if isinstance(srp, Mapping) and srp.get("profile_id"):
                                cfg["films"]["channels"][cid]["render_profile"] = str(srp["profile_id"])
                            if remote_m.get("default_swap_style"):
                                cfg["films"]["channels"][cid]["default_swap_style"] = str(remote_m["default_swap_style"])
                except Exception:
                    pass
            prefs = get_channel_preferences(cid, config=cfg, env=eff_env)
            ckind = prefs.get("channel_kind", CHANNEL_KIND_REF2VA)
            entry: Dict[str, Any] = {
                "channel_id": cid,
                "channel_kind": ckind,
                "display_title": prefs["display_title"],
                "render_profile": prefs["render_profile"],
            }
            if ckind == CHANNEL_KIND_CHARACTER_SWAP:
                entry["default_swap_style"] = prefs.get("default_swap_style", "true_replace")
                entry["default_sam_target"] = prefs.get("default_sam_target", "person")
                entry["default_resolution_cap"] = prefs.get("default_resolution_cap", "768")
                entry["default_prompt_refiner"] = bool(prefs.get("default_prompt_refiner", True))
            else:
                entry["aesthetic_vibe"] = prefs["aesthetic_vibe"]
                entry["dialogue_mode"] = prefs["dialogue_mode"]
                entry["music_mode"] = prefs["music_mode"]
                entry["episode_mode"] = prefs["episode_mode"]
                entry["default_clip_count"] = prefs["default_clip_count"]
            summaries.append(entry)
        return {
            "ok": True,
            "active_channel_id": get_active_channel_id(config=cfg, env=eff_env),
            "channels": summaries,
        }

    def create_channel(
        self,
        payload: Mapping[str, Any],
        *,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Creates a new channel (`ref2va` or `character_swap`) under `~/.platodoom/config.json` and
        (when Drive-authenticated) `PLATODOOM_FILMS/channels/<channel_id>/channel.json`.
        Validates slug strictly via `CHANNEL_ID_RE` and enforces channel-kind profile isolation.
        """
        if not isinstance(payload, Mapping):
            raise FilmsValidationError("INVALID_CHANNEL_SETTINGS", "Channel creation payload must be a JSON object.", status_code=400)
        eff_env = dict(env) if env is not None else dict(self.drive_client._eff_env())
        cid = validate_channel_id(str(payload.get("channel_id") or ""))
        ch_kind = normalize_channel_kind(payload.get("channel_kind"), channel_id=cid)
        set_active = bool(payload.get("set_active", True))

        if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
            from platodoom.character_swap import (
                DEFAULT_SWAP_RENDER_PROFILE_ID,
                DEFAULT_SWAP_STYLE,
                normalize_swap_style,
                resolve_character_swap_profile,
            )

            req_rp = payload.get("render_profile") or payload.get("profile_id") or DEFAULT_SWAP_RENDER_PROFILE_ID
            resolved_rp = resolve_character_swap_profile(str(req_rp), strict=True)
            swap_style = normalize_swap_style(
                payload.get("default_swap_style"),
                default=DEFAULT_SWAP_STYLE,
                strict=True,
            )
            display_title = str(payload.get("display_title") or "").strip() or (
                "character-swap — Video-to-Video Character Swap (V1.5)"
                if cid == CHARACTER_SWAP_CHANNEL_ID
                else f"{cid} — Character Swap Channel"
            )
            prefs_patch: Dict[str, Any] = {
                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                "display_title": display_title,
                "render_profile": resolved_rp["profile_id"],
                "default_swap_style": swap_style,
                "default_sam_target": str(payload.get("default_sam_target") or "person").strip() or "person",
                "default_sam_selection": str(payload.get("default_sam_selection") or "largest").strip().lower(),
                "default_sam_index": int(payload.get("default_sam_index") or 0),
                "default_sam_expansion_px": int(payload.get("default_sam_expansion_px", 64)),
                "default_resolution_cap": str(payload.get("default_resolution_cap") or "768").strip(),
                "default_prompt_refiner": bool(payload.get("default_prompt_refiner", True)),
                "set_active": set_active,
            }
            if payload.get("compiler_backend"):
                prefs_patch["compiler_backend"] = payload["compiler_backend"]

            prefs = save_channel_preferences(prefs_patch, channel_id=cid, env=eff_env)
            manifest = build_default_channel_manifest(
                cid,
                env=eff_env,
                overrides={
                    "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                    "display_title": display_title,
                    "render_profile": resolved_rp["profile_id"],
                    "default_swap_style": prefs["default_swap_style"],
                    "default_sam_target": prefs["default_sam_target"],
                    "default_sam_selection": prefs["default_sam_selection"],
                    "default_sam_index": prefs["default_sam_index"],
                    "default_sam_expansion_px": prefs["default_sam_expansion_px"],
                    "default_resolution_cap": prefs["default_resolution_cap"],
                    "default_prompt_refiner": prefs["default_prompt_refiner"],
                },
            )
            authed = bool(self.drive_client.auth_manager.get_public_auth_status().get("authenticated"))
            drive_synced = False
            if authed:
                self.ensure_character_swap_channel_folders(cid)
                self.write_channel_manifest(cid, manifest)
                drive_synced = True

            listing = self.list_channels(env=eff_env)
            return {
                "ok": True,
                "channel_id": cid,
                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                "active_channel_id": listing["active_channel_id"],
                "channel_manifest": manifest,
                "preferences": prefs,
                "channels": listing["channels"],
                "drive_synced": drive_synced,
            }

        dialogue_mode = validate_dialogue_mode(
            payload["dialogue_mode"] if ("dialogue_mode" in payload and payload.get("dialogue_mode") is not None) else None,
            field_label="dialogue_mode",
            default="non_verbal_only",
        ) or "non_verbal_only"
        music_mode = str(payload.get("music_mode") or "external_bed_only").strip().lower()
        if music_mode not in VALID_MUSIC_MODES:
            raise FilmsValidationError(
                "INVALID_CHANNEL_SETTINGS",
                f"Unsupported music_mode '{music_mode}'. Valid: {', '.join(VALID_MUSIC_MODES)}.",
                status_code=400,
            )
        episode_mode = str(payload.get("episode_mode") or "multi_scenario_montage").strip().lower()
        if episode_mode not in VALID_EPISODE_MODES:
            raise FilmsValidationError(
                "INVALID_CHANNEL_SETTINGS",
                f"Unsupported episode_mode '{episode_mode}'. Valid: {', '.join(VALID_EPISODE_MODES)}.",
                status_code=400,
            )

        display_title = str(payload.get("display_title") or "").strip() or (
            "knightcore — Candid Late-Night Physical Comedy" if cid == KNIGHTCORE_CHANNEL_ID else f"{cid} — Custom Channel"
        )
        aesthetic_vibe = (
            str(payload.get("aesthetic_vibe")).strip()
            if payload.get("aesthetic_vibe") is not None
            else (KNIGHTCORE_DEFAULT_AESTHETIC_VIBE if cid == KNIGHTCORE_CHANNEL_ID else "")
        )
        raw_sb = payload.get("seed_bank")
        seed_bank = (
            normalize_seed_bank(raw_sb, allow_empty=True)
            if raw_sb is not None
            else (get_default_knightcore_seed_bank() if cid == KNIGHTCORE_CHANNEL_ID else [])
        )

        prefs_patch = {
            "channel_kind": CHANNEL_KIND_REF2VA,
            "display_title": display_title,
            "aesthetic_vibe": aesthetic_vibe,
            "dialogue_mode": dialogue_mode,
            "music_mode": music_mode,
            "episode_mode": episode_mode,
            "seed_bank": seed_bank,
            "set_active": set_active,
        }
        if payload.get("default_clip_count") is not None:
            prefs_patch["default_clip_count"] = payload["default_clip_count"]
        if payload.get("render_profile") or payload.get("profile_id"):
            prefs_patch["render_profile"] = payload.get("render_profile") or payload.get("profile_id")

        prefs = save_channel_preferences(prefs_patch, channel_id=cid, env=eff_env)
        manifest = build_default_channel_manifest(
            cid,
            env=eff_env,
            overrides={
                "channel_kind": CHANNEL_KIND_REF2VA,
                "display_title": display_title,
                "aesthetic_vibe": aesthetic_vibe,
                "dialogue_mode": dialogue_mode,
                "music_mode": music_mode,
                "episode_mode": episode_mode,
                "seed_bank": seed_bank,
            },
        )
        authed = bool(self.drive_client.auth_manager.get_public_auth_status().get("authenticated"))
        drive_synced = False
        if authed:
            self.ensure_channel_pack_folders(cid)
            self.write_channel_manifest(cid, manifest)
            drive_synced = True

        listing = self.list_channels(env=eff_env)
        return {
            "ok": True,
            "channel_id": cid,
            "channel_kind": CHANNEL_KIND_REF2VA,
            "active_channel_id": listing["active_channel_id"],
            "channel_manifest": manifest,
            "preferences": prefs,
            "channels": listing["channels"],
            "drive_synced": drive_synced,
        }

    def read_or_init_channel_manifest(
        self,
        channel_id: str = KNIGHTCORE_CHANNEL_ID,
        *,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        eff_env = env if env is not None else self.drive_client._eff_env()
        ch_kind = get_channel_kind(cid, env=eff_env)
        if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
            folders = self.ensure_character_swap_channel_folders(cid)
            ch_folder_id = folders["channel_folder_id"]
            existing = self._find_named_file_in_folder(ch_folder_id, "channel.json")
            default_manifest = build_default_channel_manifest(cid, env=eff_env)
            if existing and existing.get("id"):
                try:
                    loaded = self.read_json_file(str(existing["id"]))
                    merged = copy.deepcopy(default_manifest)
                    merged.update(loaded)
                    merged["channel_kind"] = CHANNEL_KIND_CHARACTER_SWAP
                    raw_rp = merged.get("sticky_render_profile") if isinstance(merged.get("sticky_render_profile"), Mapping) else {}
                    norm_rp = resolve_render_profile(
                        profile_id=raw_rp.get("profile_id"),
                        workflow_mode=raw_rp.get("workflow_mode"),
                        strict=False,
                        channel_kind=CHANNEL_KIND_CHARACTER_SWAP,
                    )
                    merged["sticky_render_profile"] = {
                        "profile_id": norm_rp["profile_id"],
                        "workflow_mode": norm_rp["workflow_mode"],
                        "use_fl2v_turbo": norm_rp["use_fl2v_turbo"],
                        "use_realism_lora": False,
                        "realism_lora_strength": 0.0,
                        "realism_trigger_token": "",
                        "steps": norm_rp["steps"],
                        "sampler": norm_rp["sampler"],
                        "scheduler": norm_rp["scheduler"],
                    }
                    return {
                        "manifest": merged,
                        "drive_file_id": str(existing["id"]),
                        "initialized": False,
                        "upgraded": False,
                        "folders": folders,
                    }
                except FilmsDriveError:
                    pass
            saved = self.upsert_json_file(ch_folder_id, "channel.json", default_manifest)
            return {
                "manifest": default_manifest,
                "drive_file_id": saved["id"],
                "initialized": True,
                "folders": folders,
            }

        folders = self.ensure_channel_pack_folders(cid)
        ch_folder_id = folders["channel_folder_id"]
        existing = self._find_named_file_in_folder(ch_folder_id, "channel.json")

        default_manifest = build_default_channel_manifest(cid, env=eff_env)
        if existing and existing.get("id"):
            try:
                loaded = self.read_json_file(str(existing["id"]))
                if str(loaded.get("channel_kind") or "").strip().lower() == CHANNEL_KIND_CHARACTER_SWAP:
                    save_channel_preferences({"channel_kind": CHANNEL_KIND_CHARACTER_SWAP}, channel_id=cid, env=eff_env)
                    return self.read_or_init_channel_manifest(cid, env=eff_env)
                merged = copy.deepcopy(default_manifest)
                merged.update(loaded)
                merged["channel_kind"] = CHANNEL_KIND_REF2VA
                upgraded = False

                loaded_bible = loaded.get("style_bible") if isinstance(loaded.get("style_bible"), dict) else {}
                old_version = str(loaded_bible.get("version") or "").strip()

                if cid == KNIGHTCORE_CHANNEL_ID:
                    if old_version != KNIGHTCORE_STYLE_BIBLE_VERSION:
                        upgraded = True
                        merged["schema_version"] = 2
                        merged["style_bible"] = get_knightcore_style_bible()
                        merged["aesthetic_vibe"] = KNIGHTCORE_DEFAULT_AESTHETIC_VIBE
                        merged["disambiguation_rule"] = KNIGHTCORE_DEFAULT_STYLE_BIBLE["disambiguation_rule"]
                        old_title = str(loaded.get("display_title") or "")
                        old_desc = str(loaded.get("description") or "")
                        if (
                            not old_title
                            or "2000s Party / Frat Chaos" in old_title
                            or "Armored Chaos in Modern Reality" in old_title
                        ):
                            merged["display_title"] = default_manifest["display_title"]
                        if (
                            not old_desc
                            or "college house-party" in old_desc.lower()
                            or "3-6 x 5.0s clips" in old_desc.lower()
                            or "medieval armored knights" in old_desc.lower()
                        ):
                            merged["description"] = default_manifest["description"]
                        upgraded = True
                    else:
                        cur_vibe = str(merged.get("aesthetic_vibe") or "").strip()
                        if (
                            not cur_vibe
                            or "never pad scenes with secondary debris lists" in cur_vibe.lower()
                            or "real-world split-second speed" in cur_vibe.lower()
                            or "at double speed with heavy motion blur" in cur_vibe.lower()
                            or "at double speed with heavy motion blur" in str(merged.get("aesthetics_markdown") or "").lower()
                        ):
                            merged["aesthetic_vibe"] = KNIGHTCORE_DEFAULT_AESTHETIC_VIBE
                            merged["aesthetics_markdown"] = load_channel_aesthetics_markdown(KNIGHTCORE_CHANNEL_ID)
                            merged["style_bible"] = get_knightcore_style_bible()
                            merged["disambiguation_rule"] = KNIGHTCORE_DEFAULT_STYLE_BIBLE["disambiguation_rule"]
                            upgraded = True
                        if not str(merged.get("aesthetics_markdown") or "").strip():
                            merged["aesthetics_markdown"] = load_channel_aesthetics_markdown(
                                KNIGHTCORE_CHANNEL_ID, channel_manifest=merged
                            )
                            upgraded = True
                        if not merged.get("disambiguation_rule"):
                            merged["disambiguation_rule"] = KNIGHTCORE_DEFAULT_STYLE_BIBLE["disambiguation_rule"]
                        loaded_cams = loaded.get("camera_styles")
                        has_stale_cams = isinstance(loaded_cams, list) and any(
                            isinstance(c, dict) and str(c.get("id") or "") == "kc-cam-handheld-34"
                            for c in loaded_cams
                        )
                        if (
                            "camera_styles" not in loaded
                            or not isinstance(loaded_cams, list)
                            or not loaded_cams
                            or has_stale_cams
                        ):
                            merged["camera_styles"] = get_default_knightcore_camera_styles()
                            upgraded = True

                    # Distinguish uninitialized (`None` / absent) from intentionally emptied (`[]`) Seed Bank,
                    # upgrading legacy v2/v3/v4 default seeds -> v5 while preserving `[]` and custom seeds.
                    if "seed_bank" not in loaded or loaded["seed_bank"] is None:
                        merged["seed_bank"] = get_default_knightcore_seed_bank()
                        upgraded = True
                    elif isinstance(loaded["seed_bank"], list):
                        upgraded_sb, sb_changed = upgrade_legacy_seed_bank(
                            loaded["seed_bank"],
                            from_version=old_version or "1.0.0-locked",
                        )
                        merged["seed_bank"] = upgraded_sb
                        if sb_changed:
                            upgraded = True
                    else:
                        merged["seed_bank"] = get_default_knightcore_seed_bank()
                        upgraded = True
                else:
                    # Non-knightcore custom channels use the exact same 3 building blocks:
                    # aesthetics.md, camera_styles bank, and seed_bank.
                    if "seed_bank" not in loaded or loaded["seed_bank"] is None:
                        merged["seed_bank"] = copy.deepcopy(default_manifest["seed_bank"])
                    elif isinstance(loaded["seed_bank"], list):
                        merged["seed_bank"] = normalize_seed_bank(loaded["seed_bank"], allow_empty=True)
                    loaded_cams = loaded.get("camera_styles")
                    if "camera_styles" not in loaded or not isinstance(loaded_cams, list) or not loaded_cams:
                        merged["camera_styles"] = copy.deepcopy(default_manifest["camera_styles"])
                    else:
                        merged["camera_styles"] = normalize_camera_styles(loaded_cams)
                    if not isinstance(merged.get("style_bible"), dict):
                        merged["style_bible"] = copy.deepcopy(default_manifest["style_bible"])
                    if "aesthetic_vibe" not in loaded:
                        merged["aesthetic_vibe"] = str(
                            (merged.get("style_bible") or {}).get("aesthetic_vibe") or default_manifest["aesthetic_vibe"]
                        )
                    if not str(merged.get("aesthetics_markdown") or "").strip():
                        merged["aesthetics_markdown"] = load_channel_aesthetics_markdown(
                            cid, channel_manifest=merged
                        )

                # Normalize channel behavior toggles defensively
                if str(merged.get("dialogue_mode") or "").strip().lower() not in VALID_DIALOGUE_MODES:
                    merged["dialogue_mode"] = default_manifest["dialogue_mode"]
                    upgraded = True
                if str(merged.get("music_mode") or "").strip().lower() not in VALID_MUSIC_MODES:
                    merged["music_mode"] = default_manifest["music_mode"]
                    upgraded = True
                if str(merged.get("episode_mode") or "").strip().lower() not in VALID_EPISODE_MODES:
                    merged["episode_mode"] = default_manifest["episode_mode"]
                    upgraded = True

                # Normalize sticky profile defensively (enforce Turbo guard)
                raw_rp = merged.get("sticky_render_profile") if isinstance(merged.get("sticky_render_profile"), Mapping) else {}
                norm_rp = resolve_render_profile(
                    profile_id=raw_rp.get("profile_id"),
                    workflow_mode=raw_rp.get("workflow_mode"),
                    use_realism_lora=raw_rp.get("use_realism_lora"),
                    realism_lora_strength=raw_rp.get("realism_lora_strength"),
                    steps=raw_rp.get("steps"),
                    strict=False,
                    channel_kind=CHANNEL_KIND_REF2VA,
                )
                merged["sticky_render_profile"] = {
                    "profile_id": norm_rp["profile_id"],
                    "workflow_mode": norm_rp["workflow_mode"],
                    "use_realism_lora": norm_rp["use_realism_lora"],
                    "realism_lora_strength": norm_rp["realism_lora_strength"],
                    "realism_trigger_token": norm_rp.get("realism_trigger_token", ""),
                    "steps": norm_rp.get("steps", DEFAULT_BASE_STEPS),
                }
                if "default_visual_style" in merged and merged["default_visual_style"] is not None:
                    try:
                        norm_dvs = normalize_visual_style_input(merged["default_visual_style"])
                        merged["default_visual_style"] = norm_dvs if (norm_dvs and norm_dvs.get("is_stylized")) else None
                    except ValueError:
                        merged["default_visual_style"] = None
                else:
                    merged.setdefault("default_visual_style", None)
                merged.setdefault("base_steps", DEFAULT_BASE_STEPS)
                if upgraded:
                    merged["schema_version"] = 2
                    merged["updated_at"] = _utc_now_iso()
                    self.upsert_json_file(ch_folder_id, "channel.json", merged)
                return {
                    "manifest": merged,
                    "drive_file_id": str(existing["id"]),
                    "initialized": False,
                    "upgraded": upgraded,
                    "folders": folders,
                }
            except FilmsDriveError:
                pass

        saved = self.upsert_json_file(ch_folder_id, "channel.json", default_manifest)
        return {
            "manifest": default_manifest,
            "drive_file_id": saved["id"],
            "initialized": True,
            "folders": folders,
        }

    def write_channel_manifest(
        self,
        channel_id: str,
        manifest: Mapping[str, Any],
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        out = copy.deepcopy(dict(manifest))
        ch_kind = normalize_channel_kind(
            out.get("channel_kind") or get_channel_kind(cid, env=self.drive_client._eff_env()),
            channel_id=cid,
        )
        folders = (
            self.ensure_character_swap_channel_folders(cid)
            if ch_kind == CHANNEL_KIND_CHARACTER_SWAP
            else self.ensure_channel_pack_folders(cid)
        )
        ch_folder_id = folders["channel_folder_id"]
        out["channel_id"] = cid
        out["channel_kind"] = ch_kind
        out["schema_version"] = 2
        raw_rp = out.get("sticky_render_profile") if isinstance(out.get("sticky_render_profile"), Mapping) else {}
        norm_rp = resolve_render_profile(
            profile_id=raw_rp.get("profile_id"),
            workflow_mode=raw_rp.get("workflow_mode"),
            use_realism_lora=raw_rp.get("use_realism_lora"),
            realism_lora_strength=raw_rp.get("realism_lora_strength"),
            strict=True,
            channel_kind=ch_kind,
        )
        if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
            out["sticky_render_profile"] = {
                "profile_id": norm_rp["profile_id"],
                "workflow_mode": norm_rp["workflow_mode"],
                "use_fl2v_turbo": norm_rp["use_fl2v_turbo"],
                "use_realism_lora": False,
                "realism_lora_strength": 0.0,
                "realism_trigger_token": "",
                "steps": norm_rp["steps"],
                "sampler": norm_rp["sampler"],
                "scheduler": norm_rp["scheduler"],
            }
        else:
            out["sticky_render_profile"] = {
                "profile_id": norm_rp["profile_id"],
                "workflow_mode": norm_rp["workflow_mode"],
                "use_realism_lora": norm_rp["use_realism_lora"],
                "realism_lora_strength": norm_rp["realism_lora_strength"],
                "realism_trigger_token": norm_rp.get("realism_trigger_token", ""),
            }
        out["updated_at"] = _utc_now_iso()
        saved = self.upsert_json_file(ch_folder_id, "channel.json", out)
        return {"ok": True, "manifest": out, "file": saved}

    def _upload_binary_to_folder(
        self,
        *,
        folder_id: str,
        filename: str,
        data: bytes,
        mime_type: str,
        conflict_policy: str = "unique_suffix",
        fields_q: str = "id,name,size,mimeType,modifiedTime,parents,webViewLink,imageMediaMetadata(width,height)",
    ) -> Tuple[Dict[str, Any], str, Dict[str, Any]]:
        raw_bytes = bytes(data)
        with self.drive_client._upload_semaphore:
            collision = self.drive_client.resolve_upload_collision(folder_id, filename, conflict_policy)
            target_name = collision["target_name"]
            existing_id = collision["existing_file_id"]

            if len(raw_bytes) <= MULTIPART_THRESHOLD_BYTES:
                if collision["mode"] == "replace" and existing_id:
                    transport = "media_patch"
                    url = (
                        f"{self.drive_client.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=media&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    _, _, uploaded = self.drive_client._drive_request(
                        "PATCH",
                        url,
                        data=raw_bytes,
                        headers={"Content-Type": mime_type},
                        timeout=120.0,
                    )
                else:
                    transport = "multipart"
                    boundary = f"platodoom_chbin_{secrets.token_hex(12)}"
                    meta_bytes = json.dumps(
                        {"name": target_name, "parents": [folder_id], "mimeType": mime_type}
                    ).encode("utf-8")
                    body = (
                        f"--{boundary}\r\n"
                        "Content-Type: application/json; charset=UTF-8\r\n\r\n"
                    ).encode("utf-8") + meta_bytes + (
                        f"\r\n--{boundary}\r\n"
                        f"Content-Type: {mime_type}\r\n\r\n"
                    ).encode("utf-8") + raw_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
                    url = (
                        f"{self.drive_client.drive_upload_api_base}/files"
                        f"?uploadType=multipart&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    _, _, uploaded = self.drive_client._drive_request(
                        "POST",
                        url,
                        data=body,
                        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
                        timeout=120.0,
                    )
            else:
                transport = "resumable"
                if collision["mode"] == "replace" and existing_id:
                    init_method = "PATCH"
                    init_url = (
                        f"{self.drive_client.drive_upload_api_base}/files/{urllib.parse.quote(existing_id, safe='')}"
                        f"?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    init_meta = json.dumps({"name": target_name, "mimeType": mime_type}).encode("utf-8")
                else:
                    init_method = "POST"
                    init_url = (
                        f"{self.drive_client.drive_upload_api_base}/files"
                        f"?uploadType=resumable&fields={urllib.parse.quote(fields_q, safe='(),')}"
                    )
                    init_meta = json.dumps(
                        {"name": target_name, "parents": [folder_id], "mimeType": mime_type}
                    ).encode("utf-8")

                _, init_headers, _ = self.drive_client._drive_request(
                    init_method,
                    init_url,
                    data=init_meta,
                    headers={
                        "Content-Type": "application/json; charset=UTF-8",
                        "X-Upload-Content-Type": mime_type,
                        "X-Upload-Content-Length": str(len(raw_bytes)),
                    },
                    timeout=30.0,
                    expect_json=False,
                )
                session_uri = init_headers.get("location")
                if not session_uri:
                    raise FilmsDriveError(
                        "DRIVE_RESUMABLE_INIT_FAILED",
                        "Google Drive resumable upload initiation did not return a Location session URI.",
                        status_code=502,
                    )
                if session_uri.startswith("/"):
                    parsed_base = urllib.parse.urlsplit(self.drive_client.drive_upload_api_base)
                    session_uri = f"{parsed_base.scheme}://{parsed_base.netloc}{session_uri}"

                _, _, uploaded = self.drive_client._drive_request(
                    "PUT",
                    session_uri,
                    data=raw_bytes,
                    headers={
                        "Content-Type": mime_type,
                        "Content-Length": str(len(raw_bytes)),
                    },
                    timeout=240.0,
                    expect_json=True,
                )

            return uploaded, transport, collision

    def _list_folder_files(self, folder_id: str) -> List[Dict[str, Any]]:
        q = (
            f"'{_escape_drive_query_literal(folder_id)}' in parents and "
            "trashed = false and mimeType != 'application/vnd.google-apps.folder'"
        )
        items: List[Dict[str, Any]] = []
        page_token: Optional[str] = None
        for _ in range(10):
            params: Dict[str, Any] = {
                "q": q,
                "pageSize": 200,
                "orderBy": "modifiedTime desc",
                "fields": "nextPageToken,files(id,name,size,mimeType,modifiedTime,parents,webViewLink,imageMediaMetadata(width,height))",
            }
            if page_token:
                params["pageToken"] = page_token
            _, _, resp = self.drive_client._drive_request(
                "GET", f"{self.drive_client.drive_api_base}/files?{urllib.parse.urlencode(params)}"
            )
            items.extend(resp.get("files") or [])
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return items

    def upload_channel_set_image(
        self,
        channel_id: str,
        filename: str,
        data: bytes,
        conflict_policy: str = "unique_suffix",
        *,
        provenance: Any = None,
        already_stylized: Any = None,
        style_label: Any = None,
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        inspection = inspect_image_payload(data, filename)
        prov, slbl = normalize_reference_provenance(
            provenance,
            already_stylized=already_stylized,
            style_label=style_label,
        )
        folders = self.ensure_channel_pack_folders(cid)
        sets_folder_id = folders["subfolders"]["sets"]["id"]

        uploaded, transport, collision = self._upload_binary_to_folder(
            folder_id=sets_folder_id,
            filename=inspection["filename"],
            data=data,
            mime_type=inspection["mime_type"],
            conflict_policy=conflict_policy,
        )
        fid = str(uploaded.get("id") or "")
        mtime = str(uploaded.get("modifiedTime") or "")
        item = {
            "id": fid,
            "name": str(uploaded.get("name") or collision["target_name"]),
            "category": "sets",
            "kind": "set",
            "channel_id": cid,
            "media_kind": "image",
            "provenance": prov,
            "already_stylized": prov == "stylized",
            "style_label": slbl,
            "size_bytes": int(uploaded.get("size") or inspection["size_bytes"]),
            "mime_type": str(uploaded.get("mimeType") or inspection["mime_type"]),
            "modified_time": mtime,
            "width": inspection["width"],
            "height": inspection["height"],
            "short_edge_warning": inspection["short_edge_warning"],
            "advisories": list(inspection["advisories"]),
            "thumbnail_url": f"/api/files/{urllib.parse.quote(fid, safe='')}/thumbnail?v={urllib.parse.quote(mtime, safe='')}",
            "web_view_link": str(uploaded.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view"),
            "drive_rel_path": f"{folders['studio_root_name']}/channels/{cid}/sets/{uploaded.get('name') or collision['target_name']}",
            "transport": transport,
            "conflict_resolution_mode": collision["mode"],
            "collision_detected": collision["collision_detected"],
        }
        account_key = self.drive_client.auth_manager.get_signed_in_email() or "default"
        self.drive_client.thumbnail_cache.invalidate_file(fid)
        self.drive_client.thumbnail_cache.put((account_key, fid, mtime), bytes(data), inspection["mime_type"])
        return {"ok": True, "file": item, **item}

    def upload_channel_music_track(
        self,
        channel_id: str,
        filename: str,
        data: bytes,
        conflict_policy: str = "unique_suffix",
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        inspection = inspect_audio_payload(data, filename)
        folders = self.ensure_channel_pack_folders(cid)
        music_folder_id = folders["subfolders"]["music"]["id"]

        uploaded, transport, collision = self._upload_binary_to_folder(
            folder_id=music_folder_id,
            filename=inspection["filename"],
            data=data,
            mime_type=inspection["mime_type"],
            conflict_policy=conflict_policy,
            fields_q="id,name,size,mimeType,modifiedTime,parents,webViewLink",
        )
        fid = str(uploaded.get("id") or "")
        mtime = str(uploaded.get("modifiedTime") or "")
        final_name = str(uploaded.get("name") or collision["target_name"])
        item = {
            "id": fid,
            "name": final_name,
            "category": "music",
            "channel_id": cid,
            "media_kind": "audio",
            "format": inspection["format"],
            "size_bytes": int(uploaded.get("size") or inspection["size_bytes"]),
            "mime_type": str(uploaded.get("mimeType") or inspection["mime_type"]),
            "modified_time": mtime,
            "sample_rate": inspection["sample_rate"],
            "channels": inspection["channels"],
            "duration_sec": inspection.get("duration_sec"),
            "needs_48khz_stereo_norm": inspection["needs_48khz_stereo_norm"],
            "media_url": f"/api/channels/{cid}/assets/{urllib.parse.quote(fid, safe='')}/media?v={urllib.parse.quote(mtime, safe='')}",
            "web_view_link": str(uploaded.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view"),
            "drive_rel_path": f"{folders['studio_root_name']}/channels/{cid}/music/{final_name}",
            "transport": transport,
            "conflict_resolution_mode": collision["mode"],
            "collision_detected": collision["collision_detected"],
        }
        return {"ok": True, "file": item, **item}

    def get_media_bytes(
        self,
        file_id: str,
        *,
        fallback_mime: str = "audio/mpeg",
    ) -> Tuple[bytes, str]:
        fid = str(file_id or "").strip()
        if not fid:
            raise FilmsValidationError("INVALID_FILE_ID", "File ID is required.")
        url = f"{self.drive_client.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?alt=media"
        _, resp_headers, raw_data = self.drive_client._drive_request("GET", url, timeout=45.0, expect_json=False)
        ct = str(resp_headers.get("content-type") or "").split(";")[0].strip()
        if ct and ct != "application/octet-stream":
            return raw_data, ct
        if len(raw_data) >= 12 and raw_data[:4] == b"RIFF" and raw_data[8:12] == b"WAVE":
            return raw_data, "audio/wav"
        return raw_data, fallback_mime

    def delete_channel_asset(self, file_id: str) -> Dict[str, Any]:
        return self.drive_client.trash_reference_file(file_id)

    def sync_hf_token_to_drive(
        self,
        token: Optional[str],
        *,
        studio_root_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Stores or removes the user's private Hugging Face token in
        `<StudioRoot>/.secrets/hf_token.txt` on Google Drive so Colab notebooks can
        authenticate downloads at runtime with zero hardcoded keys inside any `.ipynb`.
        """
        root_name = self.get_studio_root_name(studio_root_name)
        cleaned = str(token or "").strip()
        with self.drive_client._folder_lock:
            self.drive_client.auth_manager.get_valid_access_token()
            if not cleaned:
                studio_id = self._find_folder_readonly(root_name, "root")
                secrets_id = self._find_folder_readonly(".secrets", studio_id) if studio_id else None
                existing = self._find_named_file_in_folder(secrets_id, "hf_token.txt") if secrets_id else None
                if existing and existing.get("id"):
                    self.drive_client.trash_reference_file(str(existing["id"]))
                return {
                    "ok": True,
                    "synced": True,
                    "action": "cleared",
                    "drive_rel_path": f"{root_name}/.secrets/hf_token.txt",
                }

            studio_info = self.drive_client._find_or_create_folder(root_name, "root")
            secrets_info = self.drive_client._find_or_create_folder(".secrets", studio_info["id"])
            secrets_id = secrets_info["id"]
            existing = self._find_named_file_in_folder(secrets_id, "hf_token.txt")
            raw_bytes = (cleaned + "\n").encode("utf-8")
            fields_q = "id,name,size,mimeType,modifiedTime"
            if existing and existing.get("id"):
                eid = str(existing["id"])
                url = (
                    f"{self.drive_client.drive_upload_api_base}/files/{urllib.parse.quote(eid, safe='')}"
                    f"?uploadType=media&fields={urllib.parse.quote(fields_q, safe='(),')}"
                )
                self.drive_client._drive_request(
                    "PATCH",
                    url,
                    data=raw_bytes,
                    headers={"Content-Type": "text/plain; charset=UTF-8"},
                    timeout=30.0,
                )
                action = "updated"
            else:
                boundary = f"platodoom_hfsec_{secrets.token_hex(12)}"
                meta_bytes = json.dumps(
                    {"name": "hf_token.txt", "parents": [secrets_id], "mimeType": "text/plain"}
                ).encode("utf-8")
                body = (
                    f"--{boundary}\r\n"
                    "Content-Type: application/json; charset=UTF-8\r\n\r\n"
                ).encode("utf-8") + meta_bytes + (
                    f"\r\n--{boundary}\r\n"
                    "Content-Type: text/plain; charset=UTF-8\r\n\r\n"
                ).encode("utf-8") + raw_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
                url = f"{self.drive_client.drive_upload_api_base}/files?uploadType=multipart&fields={urllib.parse.quote(fields_q, safe='(),')}"
                self.drive_client._drive_request(
                    "POST",
                    url,
                    data=body,
                    headers={"Content-Type": f"multipart/related; boundary={boundary}"},
                    timeout=30.0,
                )
                action = "created"
            return {
                "ok": True,
                "synced": True,
                "action": action,
                "drive_rel_path": f"{root_name}/.secrets/hf_token.txt",
            }

    def sync_watermark_logo_to_drive(
        self,
        *,
        studio_root_name: Optional[str] = None,
        repo_dir: Optional[Path | str] = None,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Ensures the canonical transparent `platodoom_logo.png` exists on Google Drive at
        `<StudioRoot>/.assets/platodoom_logo.png` so all Colab video notebooks can apply the
        PLATODOOM CRT watermark without embedding binary blobs inside `.ipynb` files.
        Idempotently skips upload when Drive already holds an identical-size PNG.
        """
        from platodoom.watermark import (
            WATERMARK_DRIVE_ASSET_FILENAME,
            WATERMARK_DRIVE_ASSET_SUBFOLDER,
            resolve_logo_asset_path,
        )

        root_name = self.get_studio_root_name(studio_root_name)
        eff_env = env if env is not None else self.drive_client._eff_env()
        logo_path = resolve_logo_asset_path(repo_dir=repo_dir, env=eff_env)
        raw_bytes = logo_path.read_bytes()
        expected_size = len(raw_bytes)
        rel_path = f"{root_name}/{WATERMARK_DRIVE_ASSET_SUBFOLDER}/{WATERMARK_DRIVE_ASSET_FILENAME}"

        with self.drive_client._folder_lock:
            self.drive_client.auth_manager.get_valid_access_token()
            studio_info = self.drive_client._find_or_create_folder(root_name, "root")
            assets_info = self.drive_client._find_or_create_folder(
                WATERMARK_DRIVE_ASSET_SUBFOLDER, studio_info["id"]
            )
            assets_id = assets_info["id"]
            existing = self._find_named_file_in_folder(assets_id, WATERMARK_DRIVE_ASSET_FILENAME)
            fields_q = "id,name,size,mimeType,modifiedTime"
            if existing and existing.get("id"):
                if int(existing.get("size") or 0) == expected_size:
                    return {
                        "ok": True,
                        "synced": True,
                        "action": "cached",
                        "file_id": str(existing["id"]),
                        "size_bytes": expected_size,
                        "drive_rel_path": rel_path,
                    }
                eid = str(existing["id"])
                url = (
                    f"{self.drive_client.drive_upload_api_base}/files/{urllib.parse.quote(eid, safe='')}"
                    f"?uploadType=media&fields={urllib.parse.quote(fields_q, safe='(),')}"
                )
                _, _, uploaded = self.drive_client._drive_request(
                    "PATCH",
                    url,
                    data=raw_bytes,
                    headers={"Content-Type": "image/png"},
                    timeout=30.0,
                )
                action = "updated"
                fid = str(uploaded.get("id") or eid)
            else:
                boundary = f"platodoom_wmlogo_{secrets.token_hex(12)}"
                meta_bytes = json.dumps(
                    {
                        "name": WATERMARK_DRIVE_ASSET_FILENAME,
                        "parents": [assets_id],
                        "mimeType": "image/png",
                    }
                ).encode("utf-8")
                body = (
                    f"--{boundary}\r\n"
                    "Content-Type: application/json; charset=UTF-8\r\n\r\n"
                ).encode("utf-8") + meta_bytes + (
                    f"\r\n--{boundary}\r\n"
                    "Content-Type: image/png\r\n\r\n"
                ).encode("utf-8") + raw_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
                url = f"{self.drive_client.drive_upload_api_base}/files?uploadType=multipart&fields={urllib.parse.quote(fields_q, safe='(),')}"
                _, _, uploaded = self.drive_client._drive_request(
                    "POST",
                    url,
                    data=body,
                    headers={"Content-Type": f"multipart/related; boundary={boundary}"},
                    timeout=30.0,
                )
                action = "created"
                fid = str(uploaded.get("id") or "")
            return {
                "ok": True,
                "synced": True,
                "action": action,
                "file_id": fid,
                "size_bytes": expected_size,
                "drive_rel_path": rel_path,
            }

    def list_episodes(self, channel_id: str = KNIGHTCORE_CHANNEL_ID) -> List[Dict[str, Any]]:
        cid = validate_channel_id(channel_id)
        folders = self.ensure_channel_pack_folders(cid)
        episodes_folder_id = folders["subfolders"]["episodes"]["id"]

        q = (
            f"'{_escape_drive_query_literal(episodes_folder_id)}' in parents and "
            "mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        )
        params = urllib.parse.urlencode(
            {"q": q, "orderBy": "modifiedTime desc", "pageSize": 50, "fields": "files(id,name,modifiedTime,webViewLink)"}
        )
        _, _, res = self.drive_client._drive_request("GET", f"{self.drive_client.drive_api_base}/files?{params}")
        ep_folders = res.get("files") or []

        episodes: List[Dict[str, Any]] = []
        for ef in ep_folders:
            ep_id = str(ef.get("name") or "")
            ef_id = str(ef.get("id") or "")
            children = self._list_folder_files(ef_id)
            names = {str(c.get("name") or ""): c for c in children}
            clips_present = sort_rendered_checkpoint_filenames(names.keys())
            rendered_clip_count = count_covered_clips_from_checkpoints(clips_present)
            master_name = f"master_{ep_id}.mp4"
            draft_master_name = f"draft_master_{ep_id}.mp4"
            master_file = names.get(master_name) or names.get(draft_master_name)
            wm_sibling_file = (
                names.get(f"master_{ep_id}_watermarked.mp4")
                or names.get(f"draft_master_{ep_id}_watermarked.mp4")
                or next(
                    (c for n, c in names.items() if n.endswith("_watermarked.mp4")),
                    None,
                )
            )
            manifest_file = names.get("episode.json")
            nb_file = (
                names.get("MiniMax_H3_Prompt_Lab_Turbo8.ipynb")
                or names.get("MiniMax_H3_Episode_Engine.ipynb")
                or next((c for n, c in names.items() if n.endswith(".ipynb")), None)
            )
            mf_id = str(master_file["id"]) if master_file and master_file.get("id") else None
            mf_mtime = str(master_file.get("modifiedTime") or "") if master_file else ""
            wm_id = str(wm_sibling_file["id"]) if wm_sibling_file and wm_sibling_file.get("id") else None
            wm_mtime = str(wm_sibling_file.get("modifiedTime") or "") if wm_sibling_file else ""
            episodes.append(
                {
                    "episode_id": ep_id,
                    "folder_id": ef_id,
                    "web_view_link": str(ef.get("webViewLink") or f"https://drive.google.com/drive/folders/{ef_id}"),
                    "modified_time": str(ef.get("modifiedTime") or ""),
                    "has_manifest": manifest_file is not None,
                    "manifest_file_id": str(manifest_file["id"]) if manifest_file else None,
                    "rendered_clips": clips_present,
                    "rendered_clip_count": rendered_clip_count,
                    "has_master": master_file is not None,
                    "master_file_id": mf_id,
                    "master_name": str(master_file.get("name") or "") if master_file else None,
                    "master_size_bytes": int(master_file.get("size") or 0) if master_file else 0,
                    "master_media_url": (
                        f"/api/files/{urllib.parse.quote(mf_id, safe='')}/media?v={urllib.parse.quote(mf_mtime, safe='')}"
                        if mf_id
                        else None
                    ),
                    "master_web_view_link": (
                        str(master_file.get("webViewLink") or f"https://drive.google.com/file/d/{mf_id}/view")
                        if mf_id
                        else None
                    ),
                    "has_watermarked_master": wm_id is not None,
                    "watermarked_file_id": wm_id,
                    "watermarked_name": str(wm_sibling_file.get("name") or "") if wm_sibling_file else None,
                    "watermarked_media_url": (
                        f"/api/files/{urllib.parse.quote(wm_id, safe='')}/media?v={urllib.parse.quote(wm_mtime, safe='')}"
                        if wm_id
                        else None
                    ),
                    "watermarked_web_view_link": (
                        str(wm_sibling_file.get("webViewLink") or f"https://drive.google.com/file/d/{wm_id}/view")
                        if wm_id
                        else None
                    ),
                    "notebook_file_id": str(nb_file["id"]) if nb_file and nb_file.get("id") else None,
                    "notebook_name": str(nb_file["name"]) if nb_file and nb_file.get("name") else None,
                    "colab_url": f"https://colab.research.google.com/drive/{nb_file['id']}" if nb_file and nb_file.get("id") else None,
                    "drive_rel_path": f"{folders['studio_root_name']}/channels/{cid}/episodes/{ep_id}/episode.json",
                }
            )
        return episodes

    def list_swap_jobs(
        self,
        channel_id: str = CHARACTER_SWAP_CHANNEL_ID,
    ) -> List[Dict[str, Any]]:
        """
        Lists Drive Character Swap jobs under `PLATODOOM_FILMS/channels/<channel_id>/jobs/`
        with derived status pills (`Draft / Published`, `Mask Preview Ready`, `Rendered`, `Failed`),
        streamed HTTP Range playback URLs, inline SAM mask preview URLs, parsed `run_receipt.json`,
        parsed `swap_job.json` (for Reload & Tweak / Re-Run SAM), and the channel's live notebook link.
        """
        from platodoom.character_swap import CHARACTER_SWAP_NOTEBOOK_NAME

        cid = validate_channel_id(channel_id)
        folders = self.ensure_character_swap_channel_folders(cid)
        jobs_folder_id = folders["subfolders"]["jobs"]["id"]
        ch_folder_id = folders["channel_folder_id"]

        channel_nb = self._find_named_file_in_folder(ch_folder_id, CHARACTER_SWAP_NOTEBOOK_NAME)
        channel_colab_url = (
            f"https://colab.research.google.com/drive/{channel_nb['id']}"
            if channel_nb and channel_nb.get("id")
            else None
        )

        q = (
            f"'{_escape_drive_query_literal(jobs_folder_id)}' in parents and "
            "mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        )
        params = urllib.parse.urlencode(
            {"q": q, "orderBy": "modifiedTime desc", "pageSize": 50, "fields": "files(id,name,modifiedTime,webViewLink)"}
        )
        _, _, res = self.drive_client._drive_request("GET", f"{self.drive_client.drive_api_base}/files?{params}")
        job_folders = res.get("files") or []

        jobs: List[Dict[str, Any]] = []
        for jf in job_folders:
            job_id = str(jf.get("name") or "")
            jf_id = str(jf.get("id") or "")
            if not job_id or not jf_id:
                continue
            children = self._list_folder_files(jf_id)
            names = {str(c.get("name") or ""): c for c in children}

            manifest_file = names.get("swap_job.json")
            receipt_file = names.get("run_receipt.json")
            mask_file = names.get("sam_mask_preview.png")
            video_file = names.get(f"swap_{job_id}.mp4") or next(
                (c for n, c in names.items() if n.startswith("swap_") and n.endswith(".mp4") and not n.endswith("_watermarked.mp4")),
                None,
            )
            wm_video_file = names.get(f"swap_{job_id}_watermarked.mp4") or next(
                (c for n, c in names.items() if n.endswith("_watermarked.mp4")),
                None,
            )

            job_manifest: Optional[Dict[str, Any]] = None
            if manifest_file and manifest_file.get("id"):
                try:
                    job_manifest = self.read_json_file(str(manifest_file["id"]))
                except Exception:
                    job_manifest = None

            run_receipt: Optional[Dict[str, Any]] = None
            if receipt_file and receipt_file.get("id"):
                try:
                    run_receipt = self.read_json_file(str(receipt_file["id"]))
                except Exception:
                    run_receipt = None

            has_video = bool(video_file and video_file.get("id") and int(video_file.get("size") or 0) > 0)
            has_mask = bool(mask_file and mask_file.get("id") and int(mask_file.get("size") or 0) > 0)

            receipt_status = str((run_receipt or {}).get("status") or "").strip().lower()
            receipt_err = (run_receipt or {}).get("error")
            if receipt_status == "failed" or (receipt_err and not has_video and receipt_status not in ("mask_preview_ready", "rendered")):
                status_label = "Failed"
                status_code = "failed"
            elif has_video:
                status_label = "Rendered"
                status_code = "rendered"
            elif has_mask:
                status_label = "Mask Preview Ready"
                status_code = "mask_preview_ready"
            else:
                status_label = "Draft / Published"
                status_code = "published"

            vid_id = str(video_file["id"]) if has_video else None
            vid_mtime = str(video_file.get("modifiedTime") or "") if has_video else ""
            has_wm_sibling = bool(wm_video_file and wm_video_file.get("id") and int(wm_video_file.get("size") or 0) > 0)
            wm_vid_id = str(wm_video_file["id"]) if has_wm_sibling else None
            wm_vid_mtime = str(wm_video_file.get("modifiedTime") or "") if has_wm_sibling else ""
            receipt_wm = (run_receipt or {}).get("watermark") if isinstance((run_receipt or {}).get("watermark"), Mapping) else {}
            watermark_applied = bool(receipt_wm.get("applied", False))
            mask_id = str(mask_file["id"]) if has_mask else None
            mask_mtime = str(mask_file.get("modifiedTime") or "") if has_mask else ""

            jobs.append(
                {
                    "job_id": job_id,
                    "channel_id": cid,
                    "folder_id": jf_id,
                    "web_view_link": str(jf.get("webViewLink") or f"https://drive.google.com/drive/folders/{jf_id}"),
                    "modified_time": str(jf.get("modifiedTime") or ""),
                    "status": status_code,
                    "status_label": status_label,
                    "has_manifest": manifest_file is not None,
                    "manifest_file_id": str(manifest_file["id"]) if manifest_file and manifest_file.get("id") else None,
                    "has_mask_preview": has_mask,
                    "mask_preview_file_id": mask_id,
                    "mask_preview_url": (
                        f"/api/files/{urllib.parse.quote(mask_id, safe='')}/thumbnail?v={urllib.parse.quote(mask_mtime, safe='')}"
                        if mask_id
                        else None
                    ),
                    "has_video": has_video,
                    "video_file_id": vid_id,
                    "video_name": str(video_file.get("name") or "") if has_video else None,
                    "video_size_bytes": int(video_file.get("size") or 0) if has_video else 0,
                    "video_media_url": (
                        f"/api/files/{urllib.parse.quote(vid_id, safe='')}/media?v={urllib.parse.quote(vid_mtime, safe='')}"
                        if vid_id
                        else None
                    ),
                    "video_web_view_link": (
                        str(video_file.get("webViewLink") or f"https://drive.google.com/file/d/{vid_id}/view")
                        if vid_id
                        else None
                    ),
                    "watermark_applied": watermark_applied,
                    "has_watermarked_video": has_wm_sibling,
                    "watermarked_file_id": wm_vid_id,
                    "watermarked_name": str(wm_video_file.get("name") or "") if has_wm_sibling else None,
                    "watermarked_media_url": (
                        f"/api/files/{urllib.parse.quote(wm_vid_id, safe='')}/media?v={urllib.parse.quote(wm_vid_mtime, safe='')}"
                        if wm_vid_id
                        else None
                    ),
                    "watermarked_web_view_link": (
                        str(wm_video_file.get("webViewLink") or f"https://drive.google.com/file/d/{wm_vid_id}/view")
                        if wm_vid_id
                        else None
                    ),
                    "colab_url": channel_colab_url,
                    "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
                    "drive_rel_path": f"{folders['studio_root_name']}/channels/{cid}/jobs/{job_id}/swap_job.json",
                    "job_manifest": job_manifest,
                    "run_receipt": run_receipt,
                }
            )
        return jobs

    def read_swap_job_manifest(
        self,
        channel_id: str,
        job_id: str,
    ) -> Tuple[Dict[str, Any], str, str]:
        """Reads an existing `jobs/<job_id>/swap_job.json` from Google Drive. Returns `(manifest, folder_id, folder_link)`."""
        cid = validate_channel_id(channel_id)
        jid = str(job_id or "").strip()
        if not jid:
            raise FilmsValidationError("MISSING_JOB_ID", "job_id is required.")
        folders = self.ensure_character_swap_channel_folders(cid)
        jobs_parent_id = folders["subfolders"]["jobs"]["id"]
        job_folder_id = self._find_folder_readonly(jid, jobs_parent_id)
        if not job_folder_id:
            raise FilmsError(
                "SWAP_JOB_NOT_FOUND",
                f"Character Swap job '{jid}' was not found under channels/{cid}/jobs/.",
                status_code=404,
            )
        manifest_entry = self._find_named_file_in_folder(job_folder_id, "swap_job.json")
        if not manifest_entry or not manifest_entry.get("id"):
            raise FilmsError(
                "SWAP_JOB_MANIFEST_MISSING",
                f"Job folder '{jid}' on Google Drive is missing swap_job.json.",
                status_code=404,
            )
        loaded = self.read_json_file(str(manifest_entry["id"]))
        return loaded, job_folder_id, f"https://drive.google.com/drive/folders/{job_folder_id}"

    def validate_swap_job_assets_on_drive(self, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        """
        Fail-fast Drive asset pre-flight verifying `<Video 1>` and `<Picture 1>` exist,
        are not trashed, and have size > 0 bytes on Google Drive before publishing or running Colab.
        """
        checked: Dict[str, Dict[str, Any]] = {}
        sv = manifest.get("source_video") if isinstance(manifest.get("source_video"), Mapping) else {}
        ci = manifest.get("character_image") if isinstance(manifest.get("character_image"), Mapping) else {}
        refs_to_verify = [
            (
                str(sv.get("drive_file_id") or sv.get("id") or "").strip(),
                str(sv.get("drive_rel_path") or sv.get("drive_name") or "<Video 1>"),
                "source_video",
            ),
            (
                str(ci.get("drive_file_id") or ci.get("id") or "").strip(),
                str(ci.get("drive_rel_path") or ci.get("drive_name") or "<Picture 1>"),
                "character_image",
            ),
        ]
        for fid, label_path, kind in refs_to_verify:
            if not fid:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Missing Google Drive file ID for {kind} '{label_path}'.",
                    status_code=400,
                    details={"asset_kind": kind, "asset_path": label_path},
                )
            url = f"{self.drive_client.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?fields=id,name,size,trashed,parents"
            try:
                _, _, meta = self.drive_client._drive_request("GET", url, timeout=20.0)
            except FilmsDriveError as exc:
                if exc.code == "DRIVE_NOT_FOUND" or exc.status_code == 404:
                    raise FilmsValidationError(
                        "MISSING_ASSET",
                        f"Referenced {kind} '{label_path}' (id={fid}) was not found on Google Drive.",
                        status_code=400,
                        details={"asset_kind": kind, "asset_path": label_path, "drive_file_id": fid},
                    ) from exc
                raise
            if not isinstance(meta, dict) or meta.get("trashed") is True:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Referenced {kind} '{label_path}' (id={fid}) is in Google Drive Trash.",
                    status_code=400,
                    details={"asset_kind": kind, "asset_path": label_path, "drive_file_id": fid},
                )
            size_val = int(meta.get("size") or 0)
            if size_val <= 0:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Referenced {kind} '{label_path}' (id={fid}) is empty (0 bytes) on Google Drive.",
                    status_code=400,
                    details={"asset_kind": kind, "asset_path": label_path, "drive_file_id": fid, "size_bytes": size_val},
                )
            checked[fid] = {
                "id": fid,
                "name": str(meta.get("name") or ""),
                "size_bytes": size_val,
                "kind": kind,
                "path": label_path,
            }
        return {"ok": True, "verified_count": len(checked), "assets": checked}

    def publish_swap_job_manifest(
        self,
        channel_id: str,
        manifest: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """
        Validates `swap_job.json` + live Drive assets, provisions
        `PLATODOOM_FILMS/channels/<channel_id>/jobs/<job_id>/`, and writes (or updates in-place)
        `swap_job.json` ready for the channel's live `MiniMax_H3_Character_Swap.ipynb`.
        """
        from platodoom.character_swap import validate_swap_job_manifest

        cid = validate_channel_id(channel_id)
        if get_channel_kind(cid, env=self.drive_client._eff_env()) != CHANNEL_KIND_CHARACTER_SWAP:
            raise FilmsValidationError(
                "CHANNEL_KIND_MISMATCH",
                f"Channel '{cid}' is not a Character Swap channel.",
                status_code=400,
            )
        refs_root = self.drive_client.get_configured_refs_root_name()
        normalized = validate_swap_job_manifest(manifest, channel_id=cid, refs_root_name=refs_root)
        verified_assets = self.validate_swap_job_assets_on_drive(normalized)

        folders = self.ensure_character_swap_channel_folders(cid)
        jobs_parent_id = folders["subfolders"]["jobs"]["id"]
        job_id = normalized["job_id"]
        job_folder = self.drive_client._find_or_create_folder(job_id, jobs_parent_id)
        saved = self.upsert_json_file(job_folder["id"], "swap_job.json", normalized)

        watermark_logo_synced = False
        if bool(normalized.get("watermark_enabled", True)):
            self.sync_watermark_logo_to_drive(studio_root_name=folders["studio_root_name"])
            watermark_logo_synced = True

        drive_rel_path = f"{folders['studio_root_name']}/channels/{cid}/jobs/{job_id}/swap_job.json"
        return {
            "ok": True,
            "job_id": job_id,
            "channel_id": cid,
            "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
            "job_folder_id": job_folder["id"],
            "job_folder_link": job_folder["web_view_link"],
            "manifest_file_id": saved["id"],
            "web_view_link": saved["web_view_link"],
            "drive_rel_path": drive_rel_path,
            "verified_assets_count": verified_assets["verified_count"],
            "watermark_logo_synced": watermark_logo_synced,
            "job": normalized,
        }

    def list_channel_assets(
        self,
        channel_id: str = KNIGHTCORE_CHANNEL_ID,
        *,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        eff_env = env if env is not None else self.drive_client._eff_env()
        manifest_bundle = self.read_or_init_channel_manifest(cid, env=eff_env)
        folders = manifest_bundle["folders"]
        studio_root = folders["studio_root_name"]
        manifest_obj = manifest_bundle["manifest"]
        ch_kind = normalize_channel_kind(
            manifest_obj.get("channel_kind") or get_channel_kind(cid, env=eff_env),
            channel_id=cid,
        )

        if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
            from platodoom.character_swap import (
                CHARACTER_SWAP_NOTEBOOK_NAME,
                DEFAULT_SWAP_INSTRUCTION,
                list_character_swap_render_profiles,
            )

            videos_listing = self.drive_client.list_category_references(category="videos", include_videos=True)
            videos_items = list((videos_listing.get("categories") or {}).get("videos") or [])
            refs_root = str(videos_listing.get("refs_root_name") or "PLATODOOM_FILMS_REFS")
            for v in videos_items:
                v.setdefault("drive_rel_path", f"{refs_root}/videos/{v.get('name', '')}")

            people_listing = self.drive_client.list_category_references(category="people")
            people_items = list((people_listing.get("categories") or {}).get("people") or [])
            for p in people_items:
                p.setdefault("drive_rel_path", f"{refs_root}/people/{p.get('name', '')}")

            prefs = get_channel_preferences(cid, env=eff_env)
            swap_jobs = self.list_swap_jobs(cid)
            channels_listing = self.list_channels(env=eff_env)
            channel_nb = self._find_named_file_in_folder(folders["channel_folder_id"], CHARACTER_SWAP_NOTEBOOK_NAME)
            channel_colab_url = (
                f"https://colab.research.google.com/drive/{channel_nb['id']}"
                if channel_nb and channel_nb.get("id")
                else None
            )

            return {
                "ok": True,
                "channel_id": cid,
                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                "active_channel_id": channels_listing["active_channel_id"],
                "channels": channels_listing["channels"],
                "studio_root_name": studio_root,
                "refs_root_name": refs_root,
                "channel_folder_id": folders["channel_folder_id"],
                "channel_web_link": folders["channel_web_link"],
                "channel_colab_url": channel_colab_url,
                "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
                "folders": folders,
                "channel_manifest": manifest_obj,
                "sticky_render_profile": prefs["sticky_render_profile"],
                "render_profiles": list_character_swap_render_profiles(),
                "preferences": prefs,
                "default_instruction": DEFAULT_SWAP_INSTRUCTION,
                "videos": videos_items,
                "people": people_items,
                "swap_jobs": swap_jobs,
            }

        raw_sets = self._list_folder_files(folders["subfolders"]["sets"]["id"])
        sets_list: List[Dict[str, Any]] = []
        for raw in raw_sets:
            fid = str(raw.get("id") or "")
            name = str(raw.get("name") or "")
            mtime = str(raw.get("modifiedTime") or "")
            mime = str(raw.get("mimeType") or "image/png")
            if not (mime.startswith("image/") or name.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))):
                continue
            img_meta = raw.get("imageMediaMetadata") if isinstance(raw.get("imageMediaMetadata"), dict) else {}
            sets_list.append(
                {
                    "id": fid,
                    "name": name,
                    "category": "sets",
                    "channel_id": cid,
                    "media_kind": "image",
                    "size_bytes": int(raw.get("size") or 0),
                    "mime_type": mime,
                    "modified_time": mtime,
                    "width": int(img_meta.get("width") or 0) or None,
                    "height": int(img_meta.get("height") or 0) or None,
                    "thumbnail_url": f"/api/files/{urllib.parse.quote(fid, safe='')}/thumbnail?v={urllib.parse.quote(mtime, safe='')}",
                    "web_view_link": str(raw.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view"),
                    "drive_rel_path": f"{studio_root}/channels/{cid}/sets/{name}",
                }
            )

        raw_music = self._list_folder_files(folders["subfolders"]["music"]["id"])
        music_list: List[Dict[str, Any]] = []
        for raw in raw_music:
            fid = str(raw.get("id") or "")
            name = str(raw.get("name") or "")
            mtime = str(raw.get("modifiedTime") or "")
            mime = str(raw.get("mimeType") or "")
            if not (mime.startswith("audio/") or name.lower().endswith((".mp3", ".wav"))):
                continue
            fmt = "WAV" if name.lower().endswith(".wav") or "wav" in mime.lower() else "MP3"
            music_list.append(
                {
                    "id": fid,
                    "name": name,
                    "category": "music",
                    "channel_id": cid,
                    "media_kind": "audio",
                    "format": fmt,
                    "size_bytes": int(raw.get("size") or 0),
                    "mime_type": mime or ("audio/wav" if fmt == "WAV" else "audio/mpeg"),
                    "modified_time": mtime,
                    "media_url": f"/api/channels/{cid}/assets/{urllib.parse.quote(fid, safe='')}/media?v={urllib.parse.quote(mtime, safe='')}",
                    "web_view_link": str(raw.get("webViewLink") or f"https://drive.google.com/file/d/{fid}/view"),
                    "drive_rel_path": f"{studio_root}/channels/{cid}/music/{name}",
                }
            )

        people_listing = self.drive_client.list_category_references(category="people")
        people_items = list((people_listing.get("categories") or {}).get("people") or [])
        refs_root = str(people_listing.get("refs_root_name") or "PLATODOOM_FILMS_REFS")
        for p in people_items:
            p.setdefault("drive_rel_path", f"{refs_root}/people/{p.get('name', '')}")

        assets_listing = self.drive_client.list_category_references(category="assets")
        assets_items = list((assets_listing.get("categories") or {}).get("assets") or [])
        asset_subfolders = copy.deepcopy(
            assets_listing.get("asset_subfolders")
            or {"props": [], "weapons": [], "vehicles": []}
        )

        voices_items: List[Dict[str, Any]] = []
        try:
            voices_listing = self.drive_client.list_category_references(category="voices", include_voices=True)
            voices_items = list((voices_listing.get("categories") or {}).get("voices") or [])
            for v in voices_items:
                v.setdefault("drive_rel_path", f"{refs_root}/voices/{v.get('name', '')}")
        except Exception:
            voices_items = []

        prefs = get_channel_preferences(cid, env=eff_env)
        episodes = self.list_episodes(cid)
        canonical_seed_bank = (
            copy.deepcopy(manifest_obj["seed_bank"])
            if isinstance(manifest_obj.get("seed_bank"), list)
            else copy.deepcopy(prefs["seed_bank"])
        )
        channels_listing = self.list_channels(env=eff_env)

        return {
            "ok": True,
            "channel_id": cid,
            "channel_kind": CHANNEL_KIND_REF2VA,
            "active_channel_id": channels_listing["active_channel_id"],
            "channels": channels_listing["channels"],
            "studio_root_name": studio_root,
            "refs_root_name": refs_root,
            "channel_folder_id": folders["channel_folder_id"],
            "channel_web_link": folders["channel_web_link"],
            "folders": folders,
            "channel_manifest": manifest_obj,
            "seed_bank": canonical_seed_bank,
            "sticky_render_profile": prefs["sticky_render_profile"],
            "render_profiles": list_render_profiles(),
            "preferences": prefs,
            "people": people_items,
            "assets": assets_items,
            "asset_subfolders": asset_subfolders,
            "seed_auto_asset_binding_map": copy.deepcopy(SEED_AUTO_ASSET_BINDING_MAP),
            "sets": sets_list,
            "voices": voices_items,
            "music": music_list,
            "episodes": episodes,
        }

    def validate_episode_assets_on_drive(self, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        """
        Fail-fast Drive asset pre-flight: checks every referenced `<Picture N>` person ortho,
        physical asset (`assets/{props,weapons,vehicles}`), optional set image, optional voice
        reference (`voices/`), and optional music track via Drive `files/{id}?fields=id,name,size,trashed,parents`.
        Raises `FilmsValidationError("MISSING_ASSET")` if any referenced file is missing,
        trashed, or `0` bytes.
        """
        checked: Dict[str, Dict[str, Any]] = {}
        refs_to_verify: List[Tuple[str, str, str]] = []

        assets = manifest.get("assets") if isinstance(manifest.get("assets"), Mapping) else {}
        for subj in assets.get("subjects") or []:
            if isinstance(subj, Mapping):
                refs_to_verify.append(
                    (
                        str(subj.get("drive_file_id") or subj.get("id") or "").strip(),
                        str(subj.get("drive_rel_path") or subj.get("drive_name") or subj.get("label") or "subject"),
                        "subject",
                    )
                )
        for item in assets.get("items") or []:
            if isinstance(item, Mapping):
                refs_to_verify.append(
                    (
                        str(item.get("drive_file_id") or item.get("id") or "").strip(),
                        str(item.get("drive_rel_path") or item.get("drive_name") or item.get("asset_label") or "asset"),
                        str(item.get("kind") or "prop"),
                    )
                )
        for st in assets.get("sets") or []:
            if isinstance(st, Mapping):
                refs_to_verify.append(
                    (
                        str(st.get("drive_file_id") or st.get("id") or "").strip(),
                        str(st.get("drive_rel_path") or st.get("drive_name") or st.get("set_id") or "set"),
                        "set",
                    )
                )
        for voice in assets.get("voices") or []:
            if isinstance(voice, Mapping) and (voice.get("drive_file_id") or voice.get("id") or voice.get("drive_name")):
                refs_to_verify.append(
                    (
                        str(voice.get("drive_file_id") or voice.get("id") or "").strip(),
                        str(voice.get("drive_rel_path") or voice.get("drive_name") or voice.get("voice_label") or "voice"),
                        "voice",
                    )
                )
        music = assets.get("music")
        if isinstance(music, Mapping) and (music.get("drive_file_id") or music.get("id") or music.get("drive_name")):
            refs_to_verify.append(
                (
                    str(music.get("drive_file_id") or music.get("id") or "").strip(),
                    str(music.get("drive_rel_path") or music.get("drive_name") or "music"),
                    "music",
                )
            )

        for clip in manifest.get("clips") or []:
            if not isinstance(clip, Mapping):
                continue
            for ref in clip.get("references") or []:
                if isinstance(ref, Mapping):
                    refs_to_verify.append(
                        (
                            str(ref.get("drive_file_id") or ref.get("id") or "").strip(),
                            str(ref.get("drive_rel_path") or ref.get("drive_name") or ref.get("label") or "ref"),
                            str(ref.get("kind") or "ref"),
                        )
                    )
            for vref in clip.get("voice_references") or []:
                if isinstance(vref, Mapping):
                    refs_to_verify.append(
                        (
                            str(vref.get("drive_file_id") or vref.get("id") or "").strip(),
                            str(vref.get("drive_rel_path") or vref.get("drive_name") or vref.get("voice_label") or "voice"),
                            "voice",
                        )
                    )

        if not refs_to_verify:
            raise FilmsValidationError(
                "MISSING_ASSET",
                "Episode manifest has zero referenced Drive assets. Select at least one <Picture 1..K> knight ortho in people/.",
                status_code=400,
            )

        for fid, label_path, kind in refs_to_verify:
            if not fid:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Missing Google Drive file ID for {kind} asset '{label_path}'.",
                    status_code=400,
                    details={"asset_kind": kind, "asset_path": label_path},
                )
            if fid in checked:
                continue
            url = f"{self.drive_client.drive_api_base}/files/{urllib.parse.quote(fid, safe='')}?fields=id,name,size,trashed,parents"
            try:
                _, _, meta = self.drive_client._drive_request("GET", url, timeout=20.0)
            except FilmsDriveError as exc:
                if exc.code == "DRIVE_NOT_FOUND" or exc.status_code == 404:
                    raise FilmsValidationError(
                        "MISSING_ASSET",
                        f"Referenced {kind} asset '{label_path}' (id={fid}) was not found on Google Drive.",
                        status_code=400,
                        details={"asset_kind": kind, "asset_path": label_path, "drive_file_id": fid},
                    ) from exc
                raise

            if not isinstance(meta, dict) or meta.get("trashed") is True:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Referenced {kind} asset '{label_path}' (id={fid}) is in Google Drive Trash.",
                    status_code=400,
                    details={"asset_kind": kind, "asset_path": label_path, "drive_file_id": fid},
                )
            size_val = int(meta.get("size") or 0)
            if size_val <= 0:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Referenced {kind} asset '{label_path}' (id={fid}) is empty (0 bytes) on Google Drive.",
                    status_code=400,
                    details={"asset_kind": kind, "asset_path": label_path, "drive_file_id": fid, "size_bytes": size_val},
                )
            checked[fid] = {
                "id": fid,
                "name": str(meta.get("name") or ""),
                "size_bytes": size_val,
                "kind": kind,
                "path": label_path,
            }

        return {"ok": True, "verified_count": len(checked), "assets": checked}

    def publish_episode_manifest(
        self,
        channel_id: str,
        manifest: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """
        Validates episode manifest contract & live Drive asset existence/non-empty sizes,
        provisions `PLATODOOM_FILMS/channels/<channel_id>/episodes/<episode_id>/`,
        and writes immutable `episode.json` ready for `MiniMax_H3_Episode_Engine.ipynb`.
        """
        cid = validate_channel_id(channel_id)
        normalized = validate_episode_manifest(manifest, strict_profile=True)
        normalized["channel_id"] = cid
        verified_assets = self.validate_episode_assets_on_drive(normalized)

        folders = self.ensure_channel_pack_folders(cid)
        episodes_parent_id = folders["subfolders"]["episodes"]["id"]
        ep_id = normalized["episode_id"]
        ep_folder = self.drive_client._find_or_create_folder(ep_id, episodes_parent_id)
        saved = self.upsert_json_file(ep_folder["id"], "episode.json", normalized)

        watermark_logo_synced = False
        if bool(normalized.get("watermark_enabled", True)):
            self.sync_watermark_logo_to_drive(studio_root_name=folders["studio_root_name"])
            watermark_logo_synced = True

        drive_rel_path = f"{folders['studio_root_name']}/channels/{cid}/episodes/{ep_id}/episode.json"
        return {
            "ok": True,
            "episode_id": ep_id,
            "channel_id": cid,
            "episode_folder_id": ep_folder["id"],
            "episode_folder_link": ep_folder["web_view_link"],
            "manifest_file_id": saved["id"],
            "web_view_link": saved["web_view_link"],
            "drive_rel_path": drive_rel_path,
            "verified_assets_count": verified_assets["verified_count"],
            "watermark_logo_synced": watermark_logo_synced,
            "episode": normalized,
        }


# ---------------------------------------------------------------------------
# Unified Google Cloud Storage (GCS) Channel, Episode & Swap Store (Spec 003)
# ---------------------------------------------------------------------------
def _build_episode_custom_metadata(manifest: Mapping[str, Any]) -> Dict[str, str]:
    """Build compact GCS-safe covering-index custom_metadata for episode.json (FS-034)."""
    video_spec = manifest.get("video_spec") if isinstance(manifest.get("video_spec"), Mapping) else {}
    aspect_ratio = str(manifest.get("aspect_ratio") or video_spec.get("aspect_ratio") or "").strip()[:16]
    return {
        "ep_meta_v": "1",
        "title": str(manifest.get("title") or "").strip()[:140],
        "creator": str(manifest.get("creator") or "").strip()[:80],
        "description": " ".join(str(manifest.get("description") or "").split())[:240],
        "created_at": str(manifest.get("created_at") or "").strip()[:40],
        "aspect_ratio": aspect_ratio,
    }


class ChannelGCSStore:
    """
    GCS Single Source of Truth domain store for `platodoom films` and `platodoom films swap`.

    Composes `platodoom.gcs_storage.FilmsGCSStore` lazily (zero eager cloud SDK imports at
    module load, zero Google Drive calls, zero dual-storage mirroring).
    """

    def __init__(
        self,
        gcs_store: Optional[Any] = None,
        *,
        thumbnail_cache: Optional[Any] = None,
        env: Optional[Mapping[str, str]] = None,
    ) -> None:
        self._gcs_store = gcs_store
        self.thumbnail_cache = thumbnail_cache
        self._env_override = dict(env) if env is not None else None

    def _eff_env(self) -> Dict[str, str]:
        return dict(self._env_override) if self._env_override is not None else dict(os.environ)

    def _gcs(self) -> Any:
        if self._gcs_store is not None:
            return self._gcs_store
        from platodoom.gcs_storage import FilmsGCSStore

        self._gcs_store = FilmsGCSStore(env=self._eff_env())
        return self._gcs_store

    def _encode_id(self, object_path: str) -> str:
        from platodoom.gcs_storage import encode_object_id

        return encode_object_id(object_path)

    def _decode_id(self, raw_id_or_path: str) -> str:
        from platodoom.gcs_storage import decode_object_id, parse_gcs_uri, validate_gcs_object_path

        raw = str(raw_id_or_path or "").strip()
        if not raw:
            raise FilmsValidationError("INVALID_FILE_ID", "GCS object_path or file ID is required.", status_code=400)
        if raw.startswith("gs://"):
            _, obj_path = parse_gcs_uri(raw)
            return validate_gcs_object_path(obj_path)
        if raw.startswith(("refs/", "channels/", "studio_assets/", "feeds/", "queue/", "submissions/")):
            return validate_gcs_object_path(raw)
        return decode_object_id(raw)

    def gcs_console_prefix_url(self, prefix: str) -> Optional[str]:
        gcs = self._gcs()
        bucket = getattr(gcs, "bucket", None)
        project_id = getattr(gcs, "project_id", "986841091516")
        if not bucket:
            return None
        clean_prefix = str(prefix or "").lstrip("/")
        return (
            f"https://console.cloud.google.com/storage/browser/"
            f"{urllib.parse.quote(str(bucket), safe='')}/{urllib.parse.quote(clean_prefix, safe='/')}"
            f"?project={urllib.parse.quote(str(project_id), safe='')}"
        )

    def gcs_console_object_url(self, object_path: str) -> Optional[str]:
        gcs = self._gcs()
        bucket = getattr(gcs, "bucket", None)
        project_id = getattr(gcs, "project_id", "986841091516")
        if not bucket:
            return None
        clean_obj = str(object_path or "").lstrip("/")
        return (
            f"https://console.cloud.google.com/storage/browser/_details/"
            f"{urllib.parse.quote(str(bucket), safe='')}/{urllib.parse.quote(clean_obj, safe='/')}"
            f"?project={urllib.parse.quote(str(project_id), safe='')}"
        )

    def _build_media_url(self, object_path: str, generation: Optional[str] = None) -> str:
        enc = urllib.parse.quote(self._encode_id(object_path), safe="")
        q = f"?v={urllib.parse.quote(str(generation), safe='')}" if generation else ""
        return f"/api/files/{enc}/media{q}"

    def _build_thumb_url(self, object_path: str, generation: Optional[str] = None) -> str:
        enc = urllib.parse.quote(self._encode_id(object_path), safe="")
        q = f"?v={urllib.parse.quote(str(generation), safe='')}" if generation else ""
        return f"/api/files/{enc}/thumbnail{q}"

    def _write_temp_and_upload(
        self,
        object_path: str,
        data: bytes,
        *,
        content_type: str,
        conflict_policy: str = "unique_suffix",
        custom_metadata: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        gcs = self._gcs()
        fd, tmp_name = tempfile.mkstemp(prefix="platodoom_gcs_up_", suffix=".bin")
        tmp_path = Path(tmp_name)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
            return gcs.put_file_streaming(
                object_path,
                tmp_path,
                content_type=content_type,
                conflict_policy=conflict_policy,
                custom_metadata=custom_metadata,
            )
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass

    def read_catalog(self) -> Dict[str, Any]:
        from platodoom.gcs_storage import CATALOG_OBJECT_PATH, GCSStorageError

        empty_catalog: Dict[str, Any] = {
            "schema_version": 1,
            "updated_at": _utc_now_iso(),
            "channels": {},
            "entries": [],
        }
        gcs = self._gcs()
        if not getattr(gcs, "configured", False) or not getattr(gcs, "bucket", None):
            return empty_catalog
        try:
            payload, _gen = gcs.get_json(CATALOG_OBJECT_PATH, default=empty_catalog)
            if isinstance(payload, dict):
                payload.setdefault("schema_version", 1)
                payload.setdefault("channels", {})
                payload.setdefault("entries", [])
                return payload
        except GCSStorageError as exc:
            if exc.code == "GCS_NOT_FOUND" or exc.status_code == 404:
                return empty_catalog
            raise
        return empty_catalog

    def list_channels(
        self,
        *,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Lists all available channels (`ref2va` and `character_swap`) by merging built-in
        `'knightcore'` and `'character-swap'`, `~/.platodoom/config.json`, and GCS prefixes
        under `gs://<bucket>/channels/`.
        """
        eff_env = dict(env) if env is not None else self._eff_env()
        cfg = load_user_config(env=eff_env)
        films_block = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
        local_channels = films_block.get("channels") if isinstance(films_block.get("channels"), Mapping) else {}

        channel_ids: List[str] = [KNIGHTCORE_CHANNEL_ID, CHARACTER_SWAP_CHANNEL_ID]
        for raw_cid in sorted(local_channels.keys()):
            norm_cid = str(raw_cid or "").strip().lower()
            if norm_cid and CHANNEL_ID_RE.fullmatch(norm_cid) and norm_cid not in channel_ids:
                channel_ids.append(norm_cid)

        gcs_only_channels: set[str] = set()
        gcs = self._gcs()
        if getattr(gcs, "configured", False) and getattr(gcs, "bucket", None):
            try:
                listed = gcs.list_objects("channels/", delimiter="/", max_results=200)
                for pref in listed.get("prefixes") or []:
                    # prefix format: "channels/<cid>/"
                    parts = [p for p in str(pref or "").split("/") if p]
                    if len(parts) >= 2 and parts[0] == "channels":
                        cand = parts[1].strip().lower()
                        if cand and CHANNEL_ID_RE.fullmatch(cand):
                            if cand not in channel_ids:
                                channel_ids.append(cand)
                                gcs_only_channels.add(cand)
            except Exception:
                pass

        builtin_order = [KNIGHTCORE_CHANNEL_ID, CHARACTER_SWAP_CHANNEL_ID]
        ordered_ids = builtin_order + sorted(c for c in channel_ids if c not in builtin_order)
        summaries: List[Dict[str, Any]] = []
        for cid in ordered_ids:
            if cid in gcs_only_channels and cid not in local_channels and cid not in builtin_order:
                try:
                    remote_m, _gen = gcs.get_json(f"channels/{cid}/channel.json", default=None)
                    if isinstance(remote_m, Mapping):
                        rkind = str(remote_m.get("channel_kind") or "").strip().lower()
                        if rkind in VALID_CHANNEL_KINDS:
                            cfg.setdefault("films", {}).setdefault("channels", {}).setdefault(cid, {})["channel_kind"] = rkind
                        if remote_m.get("display_title"):
                            cfg.setdefault("films", {}).setdefault("channels", {}).setdefault(cid, {})["display_title"] = str(remote_m["display_title"])
                        srp = remote_m.get("sticky_render_profile")
                        if isinstance(srp, Mapping) and srp.get("profile_id"):
                            cfg.setdefault("films", {}).setdefault("channels", {}).setdefault(cid, {})["render_profile"] = str(srp["profile_id"])
                        if remote_m.get("aspect_ratio") in VALID_ASPECT_RATIOS:
                            cfg.setdefault("films", {}).setdefault("channels", {}).setdefault(cid, {})["aspect_ratio"] = str(remote_m["aspect_ratio"])
                        if remote_m.get("default_swap_style"):
                            cfg.setdefault("films", {}).setdefault("channels", {}).setdefault(cid, {})["default_swap_style"] = str(remote_m["default_swap_style"])
                        if "default_visual_style" in remote_m:
                            cfg.setdefault("films", {}).setdefault("channels", {}).setdefault(cid, {})["default_visual_style"] = remote_m["default_visual_style"]
                        if remote_m.get("base_steps") is not None:
                            cfg.setdefault("films", {}).setdefault("channels", {}).setdefault(cid, {})["base_steps"] = remote_m["base_steps"]
                except Exception:
                    pass
            prefs = get_channel_preferences(cid, config=cfg, env=eff_env)
            ckind = prefs.get("channel_kind", CHANNEL_KIND_REF2VA)
            entry: Dict[str, Any] = {
                "channel_id": cid,
                "channel_kind": ckind,
                "display_title": prefs["display_title"],
                "render_profile": prefs["render_profile"],
            }
            if ckind == CHANNEL_KIND_CHARACTER_SWAP:
                entry["default_swap_style"] = prefs.get("default_swap_style", "true_replace")
                entry["default_sam_target"] = prefs.get("default_sam_target", "person")
                entry["default_resolution_cap"] = prefs.get("default_resolution_cap", "768")
                entry["default_prompt_refiner"] = bool(prefs.get("default_prompt_refiner", True))
            else:
                entry["aesthetic_vibe"] = prefs["aesthetic_vibe"]
                entry["default_visual_style"] = prefs.get("default_visual_style")
                entry["visual_style"] = prefs.get("visual_style")
                entry["base_steps"] = prefs.get("base_steps", DEFAULT_BASE_STEPS)
                entry["dialogue_mode"] = prefs["dialogue_mode"]
                entry["music_mode"] = prefs["music_mode"]
                entry["episode_mode"] = prefs["episode_mode"]
                entry["aspect_ratio"] = prefs.get("aspect_ratio", DEFAULT_ASPECT_RATIO)
                entry["width"] = prefs.get("width", CLIP_WIDTH)
                entry["height"] = prefs.get("height", CLIP_HEIGHT)
                entry["default_clip_count"] = prefs["default_clip_count"]
            summaries.append(entry)
        return {
            "ok": True,
            "active_channel_id": get_active_channel_id(config=cfg, env=eff_env),
            "channels": summaries,
        }

    def create_channel(
        self,
        payload: Mapping[str, Any],
        *,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        if not isinstance(payload, Mapping):
            raise FilmsValidationError("INVALID_CHANNEL_SETTINGS", "Channel creation payload must be a JSON object.", status_code=400)
        eff_env = dict(env) if env is not None else self._eff_env()
        cid = validate_channel_id(str(payload.get("channel_id") or ""))
        ch_kind = normalize_channel_kind(payload.get("channel_kind"), channel_id=cid)
        set_active = bool(payload.get("set_active", True))
        gcs = self._gcs()

        if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
            from platodoom.character_swap import (
                DEFAULT_SWAP_RENDER_PROFILE_ID,
                DEFAULT_SWAP_STYLE,
                normalize_swap_style,
                resolve_character_swap_profile,
            )

            req_rp = payload.get("render_profile") or payload.get("profile_id") or DEFAULT_SWAP_RENDER_PROFILE_ID
            resolved_rp = resolve_character_swap_profile(str(req_rp), strict=True)
            swap_style = normalize_swap_style(payload.get("default_swap_style"), default=DEFAULT_SWAP_STYLE, strict=True)
            display_title = str(payload.get("display_title") or "").strip() or (
                "character-swap — Video-to-Video Character Swap (V1.5)"
                if cid == CHARACTER_SWAP_CHANNEL_ID
                else f"{cid} — Character Swap Channel"
            )
            prefs_patch: Dict[str, Any] = {
                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                "display_title": display_title,
                "render_profile": resolved_rp["profile_id"],
                "default_swap_style": swap_style,
                "default_sam_target": str(payload.get("default_sam_target") or "person").strip() or "person",
                "default_sam_selection": str(payload.get("default_sam_selection") or "largest").strip().lower(),
                "default_sam_index": int(payload.get("default_sam_index") or 0),
                "default_sam_expansion_px": int(payload.get("default_sam_expansion_px", 64)),
                "default_resolution_cap": str(payload.get("default_resolution_cap") or "768").strip(),
                "default_prompt_refiner": bool(payload.get("default_prompt_refiner", True)),
                "set_active": set_active,
            }
            if payload.get("compiler_backend"):
                prefs_patch["compiler_backend"] = payload["compiler_backend"]
            prefs = save_channel_preferences(prefs_patch, channel_id=cid, env=eff_env)
            manifest = build_default_channel_manifest(
                cid,
                env=eff_env,
                overrides={
                    "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                    "display_title": display_title,
                    "render_profile": resolved_rp["profile_id"],
                    "default_swap_style": prefs["default_swap_style"],
                    "default_sam_target": prefs["default_sam_target"],
                    "default_sam_selection": prefs["default_sam_selection"],
                    "default_sam_index": prefs["default_sam_index"],
                    "default_sam_expansion_px": prefs["default_sam_expansion_px"],
                    "default_resolution_cap": prefs["default_resolution_cap"],
                    "default_prompt_refiner": prefs["default_prompt_refiner"],
                },
            )
            gcs_synced = False
            if getattr(gcs, "configured", False) and getattr(gcs, "bucket", None):
                self.write_channel_manifest(cid, manifest)
                gcs_synced = True
            listing = self.list_channels(env=eff_env)
            return {
                "ok": True,
                "channel_id": cid,
                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                "active_channel_id": listing["active_channel_id"],
                "channel_manifest": manifest,
                "preferences": prefs,
                "channels": listing["channels"],
                "gcs_synced": gcs_synced,
            }

        dialogue_mode = validate_dialogue_mode(
            payload["dialogue_mode"] if ("dialogue_mode" in payload and payload.get("dialogue_mode") is not None) else None,
            field_label="dialogue_mode",
            default="non_verbal_only",
        ) or "non_verbal_only"
        music_mode = str(payload.get("music_mode") or "external_bed_only").strip().lower()
        if music_mode not in VALID_MUSIC_MODES:
            raise FilmsValidationError(
                "INVALID_CHANNEL_SETTINGS",
                f"Unsupported music_mode '{music_mode}'. Valid: {', '.join(VALID_MUSIC_MODES)}.",
                status_code=400,
            )
        episode_mode = str(payload.get("episode_mode") or "custom_clip_builder").strip().lower()
        if episode_mode not in VALID_EPISODE_MODES:
            raise FilmsValidationError(
                "INVALID_CHANNEL_SETTINGS",
                f"Unsupported episode_mode '{episode_mode}'. Valid: {', '.join(VALID_EPISODE_MODES)}.",
                status_code=400,
            )
        aspect_info = resolve_aspect_ratio_dimensions(
            payload.get("aspect_ratio") if payload.get("aspect_ratio") is not None else DEFAULT_ASPECT_RATIO,
            strict=True,
        )
        display_title = str(payload.get("display_title") or "").strip() or (
            "knightcore — Candid Late-Night Physical Comedy" if cid == KNIGHTCORE_CHANNEL_ID else f"{cid} — Custom Channel"
        )
        aesthetic_vibe = (
            str(payload.get("aesthetic_vibe")).strip()
            if payload.get("aesthetic_vibe") is not None
            else (KNIGHTCORE_DEFAULT_AESTHETIC_VIBE if cid == KNIGHTCORE_CHANNEL_ID else "")
        )
        raw_sb = payload.get("seed_bank")
        seed_bank = (
            normalize_seed_bank(raw_sb, allow_empty=True)
            if raw_sb is not None
            else (get_default_knightcore_seed_bank() if cid == KNIGHTCORE_CHANNEL_ID else [])
        )
        prefs_patch = {
            "channel_kind": CHANNEL_KIND_REF2VA,
            "display_title": display_title,
            "aesthetic_vibe": aesthetic_vibe,
            "dialogue_mode": dialogue_mode,
            "music_mode": music_mode,
            "episode_mode": episode_mode,
            "aspect_ratio": aspect_info["aspect_ratio"],
            "seed_bank": seed_bank,
            "set_active": set_active,
        }
        if payload.get("default_clip_count") is not None:
            prefs_patch["default_clip_count"] = payload["default_clip_count"]
        if payload.get("render_profile") or payload.get("profile_id"):
            prefs_patch["render_profile"] = payload.get("render_profile") or payload.get("profile_id")
        if "default_visual_style" in payload or "visual_style" in payload:
            prefs_patch["default_visual_style"] = (
                payload["default_visual_style"] if "default_visual_style" in payload else payload.get("visual_style")
            )
        if payload.get("base_steps") is not None:
            prefs_patch["base_steps"] = payload["base_steps"]

        prefs = save_channel_preferences(prefs_patch, channel_id=cid, env=eff_env)
        manifest = build_default_channel_manifest(
            cid,
            env=eff_env,
            overrides={
                "channel_kind": CHANNEL_KIND_REF2VA,
                "display_title": display_title,
                "aesthetic_vibe": aesthetic_vibe,
                "default_visual_style": prefs.get("default_visual_style"),
                "base_steps": prefs.get("base_steps", DEFAULT_BASE_STEPS),
                "dialogue_mode": dialogue_mode,
                "music_mode": music_mode,
                "episode_mode": episode_mode,
                "aspect_ratio": aspect_info["aspect_ratio"],
                "seed_bank": seed_bank,
            },
        )
        gcs_synced = False
        if getattr(gcs, "configured", False) and getattr(gcs, "bucket", None):
            self.write_channel_manifest(cid, manifest)
            gcs_synced = True
        listing = self.list_channels(env=eff_env)
        return {
            "ok": True,
            "channel_id": cid,
            "channel_kind": CHANNEL_KIND_REF2VA,
            "active_channel_id": listing["active_channel_id"],
            "channel_manifest": manifest,
            "preferences": prefs,
            "channels": listing["channels"],
            "gcs_synced": gcs_synced,
        }

    def read_or_init_channel_manifest(
        self,
        channel_id: str = KNIGHTCORE_CHANNEL_ID,
        *,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        eff_env = dict(env) if env is not None else self._eff_env()
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        obj_path = f"channels/{cid}/channel.json"
        ch_kind = get_channel_kind(cid, env=eff_env)
        default_manifest = build_default_channel_manifest(cid, env=eff_env)

        loaded, generation = gcs.get_json(obj_path, default=None)
        if isinstance(loaded, dict):
            remote_kind = str(loaded.get("channel_kind") or "").strip().lower()
            if remote_kind == CHANNEL_KIND_CHARACTER_SWAP and ch_kind != CHANNEL_KIND_CHARACTER_SWAP:
                save_channel_preferences({"channel_kind": CHANNEL_KIND_CHARACTER_SWAP}, channel_id=cid, env=eff_env)
                ch_kind = CHANNEL_KIND_CHARACTER_SWAP
                default_manifest = build_default_channel_manifest(cid, env=eff_env)

            merged = copy.deepcopy(default_manifest)
            merged.update(loaded)
            merged["channel_kind"] = ch_kind
            upgraded = False

            if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
                raw_rp = merged.get("sticky_render_profile") if isinstance(merged.get("sticky_render_profile"), Mapping) else {}
                norm_rp = resolve_render_profile(
                    profile_id=raw_rp.get("profile_id"),
                    workflow_mode=raw_rp.get("workflow_mode"),
                    strict=False,
                    channel_kind=CHANNEL_KIND_CHARACTER_SWAP,
                )
                merged["sticky_render_profile"] = {
                    "profile_id": norm_rp["profile_id"],
                    "workflow_mode": norm_rp["workflow_mode"],
                    "use_fl2v_turbo": norm_rp["use_fl2v_turbo"],
                    "use_realism_lora": False,
                    "realism_lora_strength": 0.0,
                    "realism_trigger_token": "",
                    "steps": norm_rp["steps"],
                    "sampler": norm_rp["sampler"],
                    "scheduler": norm_rp["scheduler"],
                }
            else:
                if merged.get("aspect_ratio") not in VALID_ASPECT_RATIOS:
                    merged["aspect_ratio"] = default_manifest["aspect_ratio"]
                    upgraded = True
                ar_info = resolve_aspect_ratio_dimensions(merged["aspect_ratio"], strict=False)
                merged["width"] = ar_info["production_width"]
                merged["height"] = ar_info["production_height"]
                merged["draft_width"] = ar_info["draft_width"]
                merged["draft_height"] = ar_info["draft_height"]
                if (
                    int(merged.get("min_clips") or 0) != MIN_EPISODE_CLIPS
                    or merged.get("max_clips") is not None
                    or int(merged.get("seed_bank_montage_min_clips") or 0) != SEED_BANK_MONTAGE_MIN_CLIPS
                    or int(merged.get("seed_bank_montage_max_clips") or 0) != SEED_BANK_MONTAGE_MAX_CLIPS
                ):
                    merged["min_clips"] = MIN_EPISODE_CLIPS
                    merged["max_clips"] = None
                    merged["seed_bank_montage_min_clips"] = SEED_BANK_MONTAGE_MIN_CLIPS
                    merged["seed_bank_montage_max_clips"] = SEED_BANK_MONTAGE_MAX_CLIPS
                    upgraded = True
                if cid == KNIGHTCORE_CHANNEL_ID:
                    if "seed_bank" not in loaded or loaded["seed_bank"] is None:
                        merged["seed_bank"] = get_default_knightcore_seed_bank()
                        upgraded = True
                    elif isinstance(loaded["seed_bank"], list):
                        upgraded_sb, sb_changed = upgrade_legacy_seed_bank(loaded["seed_bank"], from_version=None)
                        merged["seed_bank"] = upgraded_sb
                        if sb_changed:
                            upgraded = True
                elif "seed_bank" in loaded and isinstance(loaded["seed_bank"], list):
                    merged["seed_bank"] = normalize_seed_bank(loaded["seed_bank"], allow_empty=True)
                if not isinstance(merged.get("camera_styles"), list) or not merged["camera_styles"]:
                    merged["camera_styles"] = get_default_knightcore_camera_styles()
                    upgraded = True
                else:
                    merged["camera_styles"] = normalize_camera_styles(merged["camera_styles"])
                if str(merged.get("dialogue_mode") or "").strip().lower() not in VALID_DIALOGUE_MODES:
                    merged["dialogue_mode"] = default_manifest["dialogue_mode"]
                    upgraded = True
                if str(merged.get("music_mode") or "").strip().lower() not in VALID_MUSIC_MODES:
                    merged["music_mode"] = default_manifest["music_mode"]
                    upgraded = True
                if str(merged.get("episode_mode") or "").strip().lower() not in VALID_EPISODE_MODES:
                    merged["episode_mode"] = default_manifest["episode_mode"]
                    upgraded = True
                raw_rp = merged.get("sticky_render_profile") if isinstance(merged.get("sticky_render_profile"), Mapping) else {}
                norm_rp = resolve_render_profile(
                    profile_id=raw_rp.get("profile_id"),
                    workflow_mode=raw_rp.get("workflow_mode"),
                    use_realism_lora=raw_rp.get("use_realism_lora"),
                    realism_lora_strength=raw_rp.get("realism_lora_strength"),
                    steps=raw_rp.get("steps"),
                    strict=False,
                    channel_kind=CHANNEL_KIND_REF2VA,
                )
                merged["sticky_render_profile"] = {
                    "profile_id": norm_rp["profile_id"],
                    "workflow_mode": norm_rp["workflow_mode"],
                    "use_realism_lora": norm_rp["use_realism_lora"],
                    "realism_lora_strength": norm_rp["realism_lora_strength"],
                    "realism_trigger_token": norm_rp.get("realism_trigger_token", ""),
                    "steps": norm_rp.get("steps", DEFAULT_BASE_STEPS),
                }
                if "default_visual_style" in merged and merged["default_visual_style"] is not None:
                    try:
                        norm_dvs = normalize_visual_style_input(merged["default_visual_style"])
                        merged["default_visual_style"] = norm_dvs if (norm_dvs and norm_dvs.get("is_stylized")) else None
                    except ValueError:
                        merged["default_visual_style"] = None
                else:
                    merged.setdefault("default_visual_style", None)
                merged.setdefault("base_steps", DEFAULT_BASE_STEPS)
                if upgraded:
                    merged["schema_version"] = 2
                    merged["updated_at"] = _utc_now_iso()
                    saved = gcs.put_json(obj_path, merged)
                    generation = str(saved.get("generation") or generation)

            return {
                "manifest": merged,
                "object_path": obj_path,
                "gcs_uri": f"gs://{bucket}/{obj_path}",
                "generation": str(generation),
                "initialized": False,
                "upgraded": upgraded,
            }

        saved = gcs.put_json(obj_path, default_manifest)
        return {
            "manifest": default_manifest,
            "object_path": obj_path,
            "gcs_uri": saved.get("gcs_uri") or f"gs://{bucket}/{obj_path}",
            "generation": str(saved.get("generation") or ""),
            "initialized": True,
            "upgraded": False,
        }

    def write_channel_manifest(
        self,
        channel_id: str,
        manifest: Mapping[str, Any],
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        gcs = self._gcs()
        out = copy.deepcopy(dict(manifest))
        out["channel_id"] = cid
        out["schema_version"] = int(out.get("schema_version") or 2)
        out["updated_at"] = _utc_now_iso()
        obj_path = f"channels/{cid}/channel.json"
        saved = gcs.put_json(obj_path, out)
        return {
            "ok": True,
            "channel_id": cid,
            "object_path": obj_path,
            "gcs_uri": saved.get("gcs_uri"),
            "generation": str(saved.get("generation") or ""),
            "manifest": out,
        }

    def _item_from_gcs_ref_meta(
        self,
        meta: Mapping[str, Any],
        *,
        category: str,
        asset_subfolder: Optional[str] = None,
        structured_voice_id: Optional[str] = None,
        voice_meta: Optional[Mapping[str, Any]] = None,
        voice_sidecars: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        obj_path = str(meta.get("object_path") or "")
        enc_id = str(meta.get("id") or self._encode_id(obj_path))
        name = str(meta.get("name") or Path(obj_path).name)
        gen = str(meta.get("generation") or "")
        mime = str(meta.get("mime_type") or meta.get("content_type") or "application/octet-stream")
        size_b = int(meta.get("size_bytes") or meta.get("size") or 0)
        mtime = str(meta.get("modified_time") or meta.get("updated_at") or "")
        custom_md = meta.get("metadata") if isinstance(meta.get("metadata"), Mapping) else {}

        def _opt_int(key: str) -> Optional[int]:
            v = custom_md.get(key)
            if v in (None, ""):
                return None
            try:
                iv = int(float(v))
                return iv if iv > 0 else None
            except (TypeError, ValueError):
                return None

        def _opt_float(key: str) -> Optional[float]:
            v = custom_md.get(key)
            if v in (None, ""):
                return None
            try:
                fv = float(v)
                return round(fv, 3) if fv > 0 else None
            except (TypeError, ValueError):
                return None

        media_kind = "image"
        if category == "videos":
            media_kind = "video"
        elif category in ("voices", "music"):
            media_kind = "audio"

        item: Dict[str, Any] = {
            "id": enc_id,
            "object_path": obj_path,
            "gcs_uri": str(meta.get("gcs_uri") or ""),
            "generation": gen,
            "name": name,
            "category": category,
            "media_kind": media_kind,
            "size_bytes": size_b,
            "mime_type": mime,
            "modified_time": mtime,
            "width": _opt_int("width"),
            "height": _opt_int("height"),
            "duration_sec": _opt_float("duration_sec"),
            "fps": _opt_float("fps"),
            "sample_rate": _opt_int("sample_rate"),
            "channels": _opt_int("channels"),
            "web_view_link": str(meta.get("console_url") or self.gcs_console_object_url(obj_path) or ""),
            "console_url": str(meta.get("console_url") or self.gcs_console_object_url(obj_path) or ""),
            "drive_rel_path": obj_path,
        }
        if custom_md.get("has_audio") is not None:
            item["has_audio"] = str(custom_md.get("has_audio")).strip().lower() in ("1", "true", "yes")
        if custom_md.get("aspect_ratio"):
            item["aspect_ratio"] = str(custom_md.get("aspect_ratio"))
        if media_kind in ("image", "video"):
            item["thumbnail_url"] = self._build_thumb_url(obj_path, gen)
        if media_kind in ("video", "audio"):
            item["media_url"] = self._build_media_url(obj_path, gen)
        if category == "assets" and asset_subfolder:
            item["asset_subfolder"] = asset_subfolder
            item["kind"] = ASSET_SUBFOLDER_TO_KIND.get(asset_subfolder, "prop")
            item["asset_label"] = clean_asset_label({"name": name}, fallback_kind=item["kind"])
            prov, slbl = normalize_reference_provenance(
                custom_md.get("provenance"),
                already_stylized=custom_md.get("already_stylized"),
                style_label=custom_md.get("style_label"),
            )
            item["provenance"] = prov
            item["already_stylized"] = prov == "stylized"
            item["style_label"] = slbl
        elif category == "people":
            item["kind"] = "person"
            prov, slbl = normalize_reference_provenance(
                custom_md.get("provenance"),
                already_stylized=custom_md.get("already_stylized"),
                style_label=custom_md.get("style_label"),
            )
            item["provenance"] = prov
            item["already_stylized"] = prov == "stylized"
            item["style_label"] = slbl
        elif category in ("sets", "scenes"):
            item["kind"] = "set"
            prov, slbl = normalize_reference_provenance(
                custom_md.get("provenance"),
                already_stylized=custom_md.get("already_stylized"),
                style_label=custom_md.get("style_label"),
            )
            item["provenance"] = prov
            item["already_stylized"] = prov == "stylized"
            item["style_label"] = slbl
        elif category == "styles":
            item["kind"] = "style"
        elif category == "voices":
            item["kind"] = "voice"
            item["format"] = str(custom_md.get("format") or Path(name).suffix.lstrip(".").upper() or "AUDIO")
            if structured_voice_id:
                vmeta = voice_meta if isinstance(voice_meta, Mapping) else {}
                vside = voice_sidecars if isinstance(voice_sidecars, Mapping) else {}
                disp = str(vmeta.get("display_name") or custom_md.get("display_name") or "").strip()
                humanized = _humanize_voice_slug(structured_voice_id) or structured_voice_id
                eff_label = disp or humanized
                item["structured"] = True
                item["voice_id"] = structured_voice_id
                item["display_name"] = disp or eff_label
                item["voice_label"] = eff_label
                item["origin"] = str(vmeta.get("origin") or custom_md.get("origin") or "").strip() or None
                item["language"] = str(vmeta.get("language") or custom_md.get("language") or "").strip() or None
                item["ref_text"] = str(vmeta.get("ref_text") or "")
                item["design_instruct"] = str(vmeta.get("design_instruct") or "")

                meta_has_lora = vmeta.get("has_lora") if "has_lora" in vmeta else None
                side_has_lora = bool(vside.get("has_lora"))
                has_lora = bool(meta_has_lora) if isinstance(meta_has_lora, bool) else side_has_lora
                lora_pfx = str(vmeta.get("lora_gcs_prefix") or vside.get("lora_gcs_prefix") or "").strip() or None
                if has_lora and not lora_pfx:
                    lora_pfx = f"refs/voices/{structured_voice_id}/lora/"
                item["has_lora"] = has_lora
                item["lora_gcs_prefix"] = lora_pfx if has_lora else None

                q_size = vmeta.get("qwen_prompt_model_size")
                if not q_size:
                    q_size = vside.get("qwen_prompt_model_size")
                item["qwen_prompt_model_size"] = str(q_size).strip() if q_size else None

                raw_char_ref = vmeta.get("default_character_ref")
                item["default_character_ref"] = str(raw_char_ref).strip() if raw_char_ref else None
                item["cleanup_applied"] = bool(vmeta.get("cleanup_applied", False))
                item["pitch_shift_semitones"] = vmeta.get("pitch_shift_semitones")
                item["rvc_model_gcs_path"] = vmeta.get("rvc_model_gcs_path")
                item["meta_object_path"] = vside.get("meta_object_path")
                item["raw_upload_object_path"] = vside.get("raw_upload_object_path")
                item["qwen_prompt_object_path"] = vside.get("qwen_prompt_object_path")

                raw_dur = vmeta.get("duration_sec")
                if not isinstance(raw_dur, bool) and isinstance(raw_dur, (int, float)) and float(raw_dur) > 0:
                    item["duration_sec"] = round(float(raw_dur), 6)
                raw_sr = vmeta.get("sample_rate")
                if not isinstance(raw_sr, bool) and isinstance(raw_sr, (int, float)) and int(raw_sr) > 0:
                    item["sample_rate"] = int(raw_sr)
                if vmeta.get("created_at"):
                    item["created_at"] = str(vmeta["created_at"])
                if vmeta.get("updated_at"):
                    item["updated_at"] = str(vmeta["updated_at"])
                from platodoom.voice_studio import evaluate_voice_reference_hygiene

                item["voice_ref_advisories"] = evaluate_voice_reference_hygiene(
                    vmeta,
                    voice_id=structured_voice_id,
                    rvc_model_gcs_path=item.get("rvc_model_gcs_path"),
                )
            else:
                item["structured"] = False
                item["voice_label"] = clean_voice_label({"name": name, "object_path": obj_path})
                item["voice_ref_advisories"] = []
        elif category == "videos":
            item["kind"] = "video"
            if custom_md.get("default_target_description"):
                item["default_target_description"] = str(custom_md.get("default_target_description")).strip()
        return item

    def list_reference_files(
        self,
        *,
        category: Optional[str] = None,
        include_videos: bool = False,
        include_voices: bool = False,
        include_asset_subfolders: bool = True,
    ) -> Dict[str, Any]:
        """
        Lists shared `gs://<bucket>/refs/` objects in a single GCS prefix listing call
        with zero `head_object()` calls. Supports both legacy flat `refs/voices/*.<ext>`
        and FS-041 structured `refs/voices/<voice_id>/master_ref.wav` folders without
        leaking sidecars (`voice_meta.json`, `raw_upload.*`, `qwen_prompt_*.pt`, `lora/*`).
        """
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        cat_filter = str(category or "").strip().lower() or None
        prefix = f"refs/{cat_filter}/" if cat_filter in ("people", "scenes", "assets", "styles", "videos", "voices") else "refs/"
        listed = gcs.list_objects(prefix, max_results=1000)

        categories: Dict[str, List[Dict[str, Any]]] = {
            "people": [],
            "scenes": [],
            "assets": [],
            "styles": [],
        }
        if include_videos or cat_filter == "videos":
            categories["videos"] = []
        if include_voices or cat_filter == "voices":
            categories["voices"] = []
        asset_subfolders: Dict[str, List[Dict[str, Any]]] = {sub: [] for sub in VALID_ASSET_SUBFOLDERS}

        structured_voices: Dict[str, Dict[str, Any]] = {}

        for meta in listed.get("items") or []:
            obj_path = str(meta.get("object_path") or "")
            if not obj_path or obj_path.endswith("/"):
                continue
            parts = obj_path.split("/")
            if len(parts) < 3 or parts[0] != "refs":
                continue
            cat = parts[1].lower()
            if cat not in categories:
                continue
            if cat == "assets":
                if len(parts) >= 4 and parts[2].lower() in VALID_ASSET_SUBFOLDERS:
                    sub = parts[2].lower()
                    item = self._item_from_gcs_ref_meta(meta, category="assets", asset_subfolder=sub)
                    categories["assets"].append(item)
                    asset_subfolders[sub].append(item)
                else:
                    item = self._item_from_gcs_ref_meta(meta, category="assets", asset_subfolder="props")
                    categories["assets"].append(item)
                    asset_subfolders["props"].append(item)
            elif cat == "voices":
                if len(parts) == 3:
                    fname = parts[2]
                    if fname.startswith(".") or Path(fname).suffix.lower() not in _EXTENDED_VOICE_AUDIO_EXTS:
                        continue
                    item = self._item_from_gcs_ref_meta(meta, category="voices")
                    categories["voices"].append(item)
                else:
                    vid = parts[2]
                    if not vid or vid.startswith("."):
                        continue
                    bucket_entry = structured_voices.setdefault(
                        vid,
                        {
                            "master_meta": None,
                            "meta_object_path": None,
                            "raw_upload_object_path": None,
                            "qwen_prompt_1b7_path": None,
                            "qwen_prompt_0b6_path": None,
                            "has_lora_weights": False,
                            "has_lora_config": False,
                        },
                    )
                    if len(parts) == 4:
                        leaf_l = parts[3].lower()
                        if leaf_l == "master_ref.wav":
                            bucket_entry["master_meta"] = meta
                        elif leaf_l == "voice_meta.json":
                            bucket_entry["meta_object_path"] = obj_path
                        elif leaf_l.startswith("raw_upload."):
                            bucket_entry["raw_upload_object_path"] = obj_path
                        elif leaf_l == "qwen_prompt_1b7.pt":
                            bucket_entry["qwen_prompt_1b7_path"] = obj_path
                        elif leaf_l == "qwen_prompt_0b6.pt":
                            bucket_entry["qwen_prompt_0b6_path"] = obj_path
                    elif len(parts) == 5 and parts[3].lower() == "lora":
                        leaf_l = parts[4].lower()
                        if leaf_l == "lora_weights.safetensors":
                            bucket_entry["has_lora_weights"] = True
                        elif leaf_l == "lora_config.json":
                            bucket_entry["has_lora_config"] = True
            else:
                item = self._item_from_gcs_ref_meta(meta, category=cat)
                categories[cat].append(item)

        if "voices" in categories and structured_voices:
            valid_structured = {
                vid: rec for vid, rec in structured_voices.items() if rec.get("master_meta") is not None
            }
            meta_targets: List[Tuple[str, str]] = [
                (vid, str(rec["meta_object_path"]))
                for vid, rec in valid_structured.items()
                if rec.get("meta_object_path")
            ]
            hydrated_metas: Dict[str, Optional[Dict[str, Any]]] = {}
            if meta_targets:
                def _fetch_voice_meta(pair: Tuple[str, str]) -> Tuple[str, Optional[Dict[str, Any]]]:
                    v_id, m_path = pair
                    try:
                        doc, _ = gcs.get_json(m_path, default=None)
                        return v_id, (doc if isinstance(doc, dict) else None)
                    except Exception:
                        return v_id, None

                workers = max(1, min(8, len(meta_targets)))
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    for v_id, doc in pool.map(_fetch_voice_meta, meta_targets):
                        hydrated_metas[v_id] = doc

            for vid, rec in valid_structured.items():
                has_lora = bool(rec.get("has_lora_weights") and rec.get("has_lora_config"))
                q_path = rec.get("qwen_prompt_1b7_path") or rec.get("qwen_prompt_0b6_path")
                q_size = "1b7" if rec.get("qwen_prompt_1b7_path") else ("0b6" if rec.get("qwen_prompt_0b6_path") else None)
                sidecars = {
                    "meta_object_path": rec.get("meta_object_path"),
                    "raw_upload_object_path": rec.get("raw_upload_object_path"),
                    "qwen_prompt_object_path": q_path,
                    "qwen_prompt_model_size": q_size,
                    "has_lora": has_lora,
                    "lora_gcs_prefix": f"refs/voices/{vid}/lora/" if has_lora else None,
                }
                item = self._item_from_gcs_ref_meta(
                    rec["master_meta"],
                    category="voices",
                    structured_voice_id=vid,
                    voice_meta=hydrated_metas.get(vid),
                    voice_sidecars=sidecars,
                )
                categories["voices"].append(item)

        for key in categories:
            categories[key].sort(key=lambda x: str(x.get("modified_time") or ""), reverse=True)
        for sub in asset_subfolders:
            asset_subfolders[sub].sort(key=lambda x: str(x.get("modified_time") or ""), reverse=True)

        counts: Dict[str, int] = {k: len(v) for k, v in categories.items()}
        counts["total"] = sum(counts.values())
        refs_console_url = self.gcs_console_prefix_url("refs/")

        return {
            "ok": True,
            "bucket": bucket,
            "project_id": getattr(gcs, "project_id", "986841091516"),
            "storage_backend": "gcs",
            "refs_prefix": "refs/",
            "gcs_console_url": refs_console_url,
            "root_web_link": refs_console_url,
            "counts": counts,
            "categories": categories,
            "asset_subfolders": asset_subfolders if include_asset_subfolders else {},
        }

    def upload_channel_set_image(
        self,
        channel_id: str,
        filename: str,
        data: bytes,
        conflict_policy: str = "unique_suffix",
        *,
        provenance: Any = None,
        already_stylized: Any = None,
        style_label: Any = None,
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        inspection = inspect_image_payload(data, filename)
        prov, slbl = normalize_reference_provenance(
            provenance,
            already_stylized=already_stylized,
            style_label=style_label,
        )
        target_path = f"channels/{cid}/sets/{inspection['filename']}"
        custom_md = {
            "width": str(inspection["width"]),
            "height": str(inspection["height"]),
            "category": "sets",
            "channel_id": cid,
            "provenance": prov,
        }
        if slbl:
            custom_md["style_label"] = slbl
        uploaded = self._write_temp_and_upload(
            target_path,
            data,
            content_type=inspection["mime_type"],
            conflict_policy=conflict_policy,
            custom_metadata=custom_md,
        )
        obj_path = str(uploaded.get("object_path") or target_path)
        enc_id = str(uploaded.get("id") or self._encode_id(obj_path))
        gen = str(uploaded.get("generation") or "")
        final_name = str(uploaded.get("name") or Path(obj_path).name)
        item = {
            "id": enc_id,
            "object_path": obj_path,
            "gcs_uri": str(uploaded.get("gcs_uri") or ""),
            "generation": gen,
            "name": final_name,
            "category": "sets",
            "kind": "set",
            "channel_id": cid,
            "media_kind": "image",
            "provenance": prov,
            "already_stylized": prov == "stylized",
            "style_label": slbl,
            "size_bytes": int(uploaded.get("size_bytes") or inspection["size_bytes"]),
            "mime_type": str(uploaded.get("mime_type") or inspection["mime_type"]),
            "modified_time": str(uploaded.get("modified_time") or _utc_now_iso()),
            "width": inspection["width"],
            "height": inspection["height"],
            "short_edge_warning": inspection["short_edge_warning"],
            "advisories": list(inspection["advisories"]),
            "thumbnail_url": self._build_thumb_url(obj_path, gen),
            "web_view_link": str(uploaded.get("console_url") or self.gcs_console_object_url(obj_path) or ""),
            "drive_rel_path": obj_path,
            "conflict_resolution_mode": str(uploaded.get("mode") or conflict_policy),
            "collision_detected": str(uploaded.get("mode") or "") == "unique_suffix" and final_name != inspection["filename"],
        }
        if self.thumbnail_cache is not None:
            bucket = str(getattr(self._gcs(), "bucket", "") or "")
            self.thumbnail_cache.invalidate_file(obj_path)
            self.thumbnail_cache.invalidate_file(enc_id)
            self.thumbnail_cache.put((bucket, obj_path, gen), bytes(data), inspection["mime_type"])
        return {"ok": True, "file": item, **item}

    def upload_channel_music_track(
        self,
        channel_id: str,
        filename: str,
        data: bytes,
        conflict_policy: str = "unique_suffix",
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        inspection = inspect_audio_payload(data, filename)
        target_path = f"channels/{cid}/music/{inspection['filename']}"
        custom_md = {
            "format": str(inspection["format"]),
            "sample_rate": str(inspection.get("sample_rate") or ""),
            "channels": str(inspection.get("channels") or ""),
            "duration_sec": str(inspection.get("duration_sec") or ""),
            "category": "music",
            "channel_id": cid,
        }
        uploaded = self._write_temp_and_upload(
            target_path,
            data,
            content_type=inspection["mime_type"],
            conflict_policy=conflict_policy,
            custom_metadata=custom_md,
        )
        obj_path = str(uploaded.get("object_path") or target_path)
        enc_id = str(uploaded.get("id") or self._encode_id(obj_path))
        gen = str(uploaded.get("generation") or "")
        final_name = str(uploaded.get("name") or Path(obj_path).name)
        item = {
            "id": enc_id,
            "object_path": obj_path,
            "gcs_uri": str(uploaded.get("gcs_uri") or ""),
            "generation": gen,
            "name": final_name,
            "category": "music",
            "channel_id": cid,
            "media_kind": "audio",
            "format": inspection["format"],
            "size_bytes": int(uploaded.get("size_bytes") or inspection["size_bytes"]),
            "mime_type": str(uploaded.get("mime_type") or inspection["mime_type"]),
            "modified_time": str(uploaded.get("modified_time") or _utc_now_iso()),
            "sample_rate": inspection["sample_rate"],
            "channels": inspection["channels"],
            "duration_sec": inspection.get("duration_sec"),
            "needs_48khz_stereo_norm": inspection["needs_48khz_stereo_norm"],
            "media_url": self._build_media_url(obj_path, gen),
            "web_view_link": str(uploaded.get("console_url") or self.gcs_console_object_url(obj_path) or ""),
            "drive_rel_path": obj_path,
            "conflict_resolution_mode": str(uploaded.get("mode") or conflict_policy),
            "collision_detected": str(uploaded.get("mode") or "") == "unique_suffix" and final_name != inspection["filename"],
        }
        return {"ok": True, "file": item, **item}

    def get_media_bytes(
        self,
        object_path_or_id: str,
        *,
        fallback_mime: str = "audio/mpeg",
    ) -> Tuple[bytes, str]:
        obj_path = self._decode_id(object_path_or_id)
        raw_data, meta = self._gcs().get_bytes(obj_path)
        ct = str(meta.get("content_type") or meta.get("mime_type") or "").split(";")[0].strip()
        if ct and ct != "application/octet-stream":
            return raw_data, ct
        if len(raw_data) >= 12 and raw_data[:4] == b"RIFF" and raw_data[8:12] == b"WAVE":
            return raw_data, "audio/wav"
        return raw_data, fallback_mime

    def delete_channel_asset(self, object_path_or_id: str) -> Dict[str, Any]:
        obj_path = self._decode_id(object_path_or_id)
        deleted = self._gcs().delete_object(obj_path, ignore_missing=True)
        if self.thumbnail_cache is not None:
            self.thumbnail_cache.invalidate_file(obj_path)
            self.thumbnail_cache.invalidate_file(self._encode_id(obj_path))
        return {"ok": True, "deleted": bool(deleted), "object_path": obj_path, "id": self._encode_id(obj_path)}

    def sync_watermark_logo_to_gcs(
        self,
        *,
        repo_dir: Optional[Path | str] = None,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        """Idempotently ensures `gs://<bucket>/studio_assets/platodoom_logo.png` is uploaded."""
        from platodoom.gcs_storage import STUDIO_LOGO_OBJECT_PATH
        from platodoom.watermark import resolve_logo_asset_path

        eff_env = dict(env) if env is not None else self._eff_env()
        logo_path = resolve_logo_asset_path(repo_dir=repo_dir, env=eff_env)
        raw_bytes = logo_path.read_bytes()
        expected_size = len(raw_bytes)
        gcs = self._gcs()
        existing = gcs.head_object(STUDIO_LOGO_OBJECT_PATH)
        if existing and int(existing.get("size_bytes") or existing.get("size") or 0) == expected_size:
            return {
                "ok": True,
                "synced": True,
                "action": "cached",
                "object_path": STUDIO_LOGO_OBJECT_PATH,
                "gcs_uri": existing.get("gcs_uri"),
                "size_bytes": expected_size,
            }
        saved = gcs.put_bytes(
            STUDIO_LOGO_OBJECT_PATH,
            raw_bytes,
            content_type="image/png",
            conflict_policy="replace",
        )
        return {
            "ok": True,
            "synced": True,
            "action": "updated" if existing else "created",
            "object_path": STUDIO_LOGO_OBJECT_PATH,
            "gcs_uri": saved.get("gcs_uri"),
            "size_bytes": expected_size,
        }

    def list_episodes(self, channel_id: str = KNIGHTCORE_CHANNEL_ID) -> List[Dict[str, Any]]:
        from concurrent.futures import ThreadPoolExecutor

        cid = validate_channel_id(channel_id)
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        prefix = f"channels/{cid}/episodes/"

        def _read_catalog_safe() -> Dict[str, Dict[str, Any]]:
            out: Dict[str, Dict[str, Any]] = {}
            try:
                catalog = self.read_catalog()
                for entry in catalog.get("entries") or []:
                    if isinstance(entry, Mapping) and str(entry.get("channel_id") or "") == cid:
                        vid = str(entry.get("video_id") or "")
                        if vid:
                            out[vid] = dict(entry)
            except Exception:
                pass
            return out

        with ThreadPoolExecutor(max_workers=2) as base_pool:
            list_fut = base_pool.submit(gcs.list_objects, prefix, max_results=1000)
            cat_fut = base_pool.submit(_read_catalog_safe)
            listed = list_fut.result()
            catalog_by_vid = cat_fut.result()

        grouped: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for meta in listed.get("items") or []:
            obj_path = str(meta.get("object_path") or "")
            if not obj_path.startswith(prefix):
                continue
            rel = obj_path[len(prefix):]
            parts = rel.split("/", 1)
            if len(parts) != 2 or not parts[0] or not parts[1]:
                continue
            ep_id, fname = parts[0], parts[1]
            if "/" in fname:
                continue
            grouped.setdefault(ep_id, {})[fname] = dict(meta)

        # Bounded parallel JSON-only fallback fetch for episodes missing catalog hydration
        # and covering custom_metadata (ep_meta_v == "1"). Zero binary media downloads.
        fetch_targets: List[Tuple[str, str, str]] = []
        for ep_id, names in grouped.items():
            if ep_id in catalog_by_vid:
                continue
            video_meta_file = names.get("video_meta.json")
            manifest_meta = names.get("episode.json")
            if video_meta_file is not None:
                vm_path = str(video_meta_file.get("object_path") or "")
                if vm_path:
                    fetch_targets.append((ep_id, "video_meta", vm_path))
            elif manifest_meta is not None:
                raw_custom = manifest_meta.get("metadata")
                manifest_custom = raw_custom if isinstance(raw_custom, Mapping) else {}
                if str(manifest_custom.get("ep_meta_v") or "") != "1":
                    man_path = str(manifest_meta.get("object_path") or "")
                    if man_path:
                        fetch_targets.append((ep_id, "manifest", man_path))

        fetched_vm: Dict[str, Dict[str, Any]] = {}
        fetched_manifest: Dict[str, Dict[str, Any]] = {}

        def _fetch_json_safe(obj_path: str) -> Optional[Dict[str, Any]]:
            try:
                loaded_doc, _ = gcs.get_json(obj_path, default=None)
                if isinstance(loaded_doc, Mapping):
                    return dict(loaded_doc)
            except Exception:
                return None
            return None

        if fetch_targets:
            with ThreadPoolExecutor(max_workers=min(8, len(fetch_targets))) as json_pool:
                futs = [
                    (ep_id, kind, json_pool.submit(_fetch_json_safe, obj_path))
                    for ep_id, kind, obj_path in fetch_targets
                ]
                for ep_id, kind, fut in futs:
                    doc = fut.result()
                    if doc is not None:
                        if kind == "video_meta":
                            fetched_vm[ep_id] = doc
                        else:
                            fetched_manifest[ep_id] = doc

        # Secondary edge guard: if video_meta.json fetch returned None/corrupt and episode.json
        # lacks covering custom_metadata, fall back to reading episode.json (FS-034 §4.6).
        secondary_targets: List[Tuple[str, str]] = []
        for ep_id, kind, _ in fetch_targets:
            if kind != "video_meta" or ep_id in fetched_vm:
                continue
            manifest_meta = grouped.get(ep_id, {}).get("episode.json")
            if manifest_meta is None:
                continue
            raw_custom = manifest_meta.get("metadata")
            manifest_custom = raw_custom if isinstance(raw_custom, Mapping) else {}
            if str(manifest_custom.get("ep_meta_v") or "") != "1":
                man_path = str(manifest_meta.get("object_path") or "")
                if man_path:
                    secondary_targets.append((ep_id, man_path))

        if secondary_targets:
            with ThreadPoolExecutor(max_workers=min(8, len(secondary_targets))) as sec_pool:
                sec_futs = [
                    (ep_id, sec_pool.submit(_fetch_json_safe, man_path))
                    for ep_id, man_path in secondary_targets
                ]
                for ep_id, fut in sec_futs:
                    doc = fut.result()
                    if doc is not None:
                        fetched_manifest[ep_id] = doc

        episodes: List[Dict[str, Any]] = []
        for ep_id, names in grouped.items():
            clips_present = sort_rendered_checkpoint_filenames(names.keys())
            rendered_clip_count = count_covered_clips_from_checkpoints(clips_present)
            master_meta = names.get(f"master_{ep_id}.mp4") or names.get(f"draft_master_{ep_id}.mp4")
            wm_meta = (
                names.get(f"master_{ep_id}_watermarked.mp4")
                or names.get(f"draft_master_{ep_id}_watermarked.mp4")
                or next((m for n, m in names.items() if n.endswith("_watermarked.mp4")), None)
            )
            web_meta = names.get(f"web_{ep_id}.mp4")
            poster_meta = names.get(f"poster_{ep_id}.jpg")
            manifest_meta = names.get("episode.json")
            nb_meta = (
                names.get("MiniMax_H3_Prompt_Lab_Turbo8.ipynb")
                or names.get("MiniMax_H3_Episode_Engine.ipynb")
                or next((m for n, m in names.items() if n.endswith(".ipynb")), None)
            )

            cat_entry = catalog_by_vid.get(ep_id)
            video_meta: Optional[Dict[str, Any]] = dict(cat_entry) if cat_entry is not None else fetched_vm.get(ep_id)
            manifest_doc = fetched_manifest.get(ep_id)
            raw_manifest_custom = manifest_meta.get("metadata") if manifest_meta else None
            manifest_custom: Dict[str, Any] = dict(raw_manifest_custom) if isinstance(raw_manifest_custom, Mapping) else {}
            meta_src: Mapping[str, Any] = (
                video_meta
                if isinstance(video_meta, Mapping)
                else (manifest_doc if isinstance(manifest_doc, Mapping) else manifest_custom)
            )

            mtimes = [str(m.get("modified_time") or m.get("updated_at") or "") for m in names.values()]
            latest_mtime = max(mtimes) if mtimes else ""
            created_candidates = [
                str(m.get("created_at") or "").strip()
                for m in names.values()
                if str(m.get("created_at") or "").strip()
            ]
            earliest_obj_created = min(created_candidates) if created_candidates else ""
            created_at = (
                str((video_meta or {}).get("created_at") or "").strip()
                or str((manifest_doc or {}).get("created_at") or "").strip()
                or str(manifest_custom.get("created_at") or "").strip()
                or str((manifest_meta or {}).get("created_at") or "").strip()
                or earliest_obj_created
                or latest_mtime
            )

            manifest_vspec = (manifest_doc or {}).get("video_spec") if isinstance((manifest_doc or {}).get("video_spec"), Mapping) else {}
            aspect_ratio = (
                str((video_meta or {}).get("aspect_ratio") or "").strip()
                or str((manifest_doc or {}).get("aspect_ratio") or "").strip()
                or str(manifest_vspec.get("aspect_ratio") or "").strip()
                or str(manifest_custom.get("aspect_ratio") or "").strip()
            )

            def _path_and_gen(m: Optional[Mapping[str, Any]]) -> Tuple[Optional[str], str]:
                if not m:
                    return None, ""
                return str(m.get("object_path") or "") or None, str(m.get("generation") or "")

            m_path, m_gen = _path_and_gen(master_meta)
            wm_path, wm_gen = _path_and_gen(wm_meta)
            web_path, web_gen = _path_and_gen(web_meta)
            poster_path, poster_gen = _path_and_gen(poster_meta)
            ep_prefix = f"channels/{cid}/episodes/{ep_id}/"

            master_media_url = self._build_media_url(m_path, m_gen) if m_path else None
            watermarked_media_url = self._build_media_url(wm_path, wm_gen) if wm_path else None
            web_video_url = self._build_media_url(web_path, web_gen) if web_path else None
            preview_video_url = web_video_url or watermarked_media_url or master_media_url
            is_rendered = bool(preview_video_url)

            episodes.append(
                {
                    "episode_id": ep_id,
                    "video_id": ep_id,
                    "channel_id": cid,
                    "video_kind": "scene",
                    "object_prefix": ep_prefix,
                    "gcs_uri": f"gs://{bucket}/{ep_prefix}episode.json",
                    "web_view_link": self.gcs_console_prefix_url(ep_prefix),
                    "gcs_console_url": self.gcs_console_prefix_url(ep_prefix),
                    "created_at": created_at,
                    "modified_time": latest_mtime,
                    "has_manifest": manifest_meta is not None,
                    "manifest_object_path": manifest_meta["object_path"] if manifest_meta else None,
                    "rendered_clips": clips_present,
                    "rendered_clip_count": rendered_clip_count,
                    "has_master": master_meta is not None,
                    "master_file_id": self._encode_id(m_path) if m_path else None,
                    "master_object_path": m_path,
                    "master_gcs_uri": f"gs://{bucket}/{m_path}" if m_path else None,
                    "master_name": str(master_meta.get("name") or Path(m_path).name) if (master_meta and m_path) else None,
                    "master_size_bytes": int(master_meta.get("size_bytes") or master_meta.get("size") or 0) if master_meta else 0,
                    "master_media_url": master_media_url,
                    "master_web_view_link": self.gcs_console_object_url(m_path) if m_path else None,
                    "has_watermarked_master": wm_path is not None,
                    "watermarked_file_id": self._encode_id(wm_path) if wm_path else None,
                    "watermarked_object_path": wm_path,
                    "watermarked_name": str(wm_meta.get("name") or Path(wm_path).name) if (wm_meta and wm_path) else None,
                    "watermarked_media_url": watermarked_media_url,
                    "watermarked_web_view_link": self.gcs_console_object_url(wm_path) if wm_path else None,
                    "has_web_video": web_path is not None,
                    "web_video_object_path": web_path,
                    "web_video_url": web_video_url,
                    "preview_video_url": preview_video_url,
                    "is_rendered": is_rendered,
                    "has_poster": poster_path is not None,
                    "poster_object_path": poster_path,
                    "poster_url": self._build_thumb_url(poster_path, poster_gen) if poster_path else None,
                    "video_meta": video_meta,
                    "hidden": bool((video_meta or {}).get("hidden", False)),
                    "tags": list((video_meta or {}).get("tags") or []),
                    "creator": str((meta_src or {}).get("creator") or "").strip(),
                    "title": str((meta_src or {}).get("title") or "").strip(),
                    "description": str((meta_src or {}).get("description") or "").strip(),
                    "aspect_ratio": aspect_ratio,
                    "watermarked": bool((video_meta or {}).get("watermarked", wm_path is not None)),
                    "notebook_name": str(nb_meta.get("name") or "") if nb_meta else None,
                    "notebook_object_path": str(nb_meta.get("object_path") or "") if nb_meta else None,
                    "notebook_download_url": (
                        f"/api/channels/{urllib.parse.quote(cid, safe='')}/notebooks/{urllib.parse.quote(ep_id, safe='')}/{urllib.parse.quote(str(nb_meta['name']), safe='')}"
                        if nb_meta and nb_meta.get("name")
                        else None
                    ),
                    "colab_url": None,
                    "drive_rel_path": f"{ep_prefix}episode.json",
                }
            )

        # Hydrate catalog-indexed platodoomsocial/<YYYY-MM-DD>/<episode_id> scene entries for this channel
        for vid, cat_entry in catalog_by_vid.items():
            if vid in grouped:
                continue
            if str(cat_entry.get("video_kind") or "scene").strip().lower() != "scene":
                continue
            raw_prefix = str(cat_entry.get("gcs_prefix") or "").strip().strip("/")
            if not raw_prefix:
                meta_p = str(cat_entry.get("meta_path") or "").strip()
                if "/" in meta_p:
                    raw_prefix = meta_p.rsplit("/", 1)[0].strip("/")
            if not raw_prefix.startswith("platodoomsocial/"):
                continue
            ep_prefix = f"{raw_prefix}/"
            m_path = str(cat_entry.get("master_video_path") or "").strip() or None
            wm_path = str(cat_entry.get("watermarked_video_path") or "").strip() or None
            web_path = str(cat_entry.get("web_video_path") or "").strip() or None
            poster_path = str(cat_entry.get("poster_path") or "").strip() or None
            master_media_url = self._build_media_url(m_path, "") if m_path else None
            watermarked_media_url = self._build_media_url(wm_path, "") if wm_path else None
            web_video_url = self._build_media_url(web_path, "") if web_path else None
            preview_video_url = web_video_url or watermarked_media_url or master_media_url
            created_at = str(cat_entry.get("created_at") or "").strip()
            modified_time = str(cat_entry.get("updated_at") or created_at).strip()
            episodes.append(
                {
                    "episode_id": vid,
                    "video_id": vid,
                    "channel_id": cid,
                    "video_kind": "scene",
                    "source": str(cat_entry.get("source") or "platodoomsocial"),
                    "object_prefix": ep_prefix,
                    "gcs_prefix": raw_prefix,
                    "meta_path": str(cat_entry.get("meta_path") or f"{ep_prefix}video_meta.json"),
                    "gcs_uri": f"gs://{bucket}/{ep_prefix}episode.json",
                    "web_view_link": self.gcs_console_prefix_url(ep_prefix),
                    "gcs_console_url": self.gcs_console_prefix_url(ep_prefix),
                    "created_at": created_at,
                    "modified_time": modified_time,
                    "has_manifest": True,
                    "manifest_object_path": f"{ep_prefix}episode.json",
                    "rendered_clips": [],
                    "rendered_clip_count": 1,
                    "has_master": bool(m_path),
                    "master_file_id": self._encode_id(m_path) if m_path else None,
                    "master_object_path": m_path,
                    "master_gcs_uri": f"gs://{bucket}/{m_path}" if m_path else None,
                    "master_name": Path(m_path).name if m_path else None,
                    "master_size_bytes": 0,
                    "master_media_url": master_media_url,
                    "master_web_view_link": self.gcs_console_object_url(m_path) if m_path else None,
                    "has_watermarked_master": bool(wm_path),
                    "watermarked_file_id": self._encode_id(wm_path) if wm_path else None,
                    "watermarked_object_path": wm_path,
                    "watermarked_name": Path(wm_path).name if wm_path else None,
                    "watermarked_media_url": watermarked_media_url,
                    "watermarked_web_view_link": self.gcs_console_object_url(wm_path) if wm_path else None,
                    "has_web_video": bool(web_path),
                    "web_video_object_path": web_path,
                    "web_video_url": web_video_url,
                    "preview_video_url": preview_video_url,
                    "is_rendered": bool(preview_video_url),
                    "has_poster": bool(poster_path),
                    "poster_object_path": poster_path,
                    "poster_url": self._build_thumb_url(poster_path, "") if poster_path else None,
                    "video_meta": dict(cat_entry),
                    "hidden": bool(cat_entry.get("hidden", False)),
                    "tags": list(cat_entry.get("tags") or []),
                    "creator": str(cat_entry.get("creator") or "").strip(),
                    "title": str(cat_entry.get("title") or "").strip(),
                    "description": str(cat_entry.get("description") or "").strip(),
                    "aspect_ratio": str(cat_entry.get("aspect_ratio") or "9:16").strip(),
                    "watermarked": bool(cat_entry.get("watermarked", wm_path is not None)),
                    "notebook_name": None,
                    "notebook_object_path": None,
                    "notebook_download_url": None,
                    "colab_url": None,
                    "drive_rel_path": f"{ep_prefix}episode.json",
                }
            )
        episodes.sort(key=lambda e: str(e.get("modified_time") or ""), reverse=True)
        return episodes

    def read_episode_manifest(self, channel_id: str, episode_id: str) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        ep_id = _sanitize_episode_id(episode_id)
        obj_path = f"channels/{cid}/episodes/{ep_id}/episode.json"
        loaded, _ = self._gcs().get_json(obj_path)
        return loaded

    def _collect_object_path_from_ref(self, ref: Mapping[str, Any], default_prefix: str) -> Tuple[str, str]:
        obj_path = str(ref.get("object_path") or "").strip()
        if not obj_path:
            gcs_uri = str(ref.get("gcs_uri") or "").strip()
            if gcs_uri.startswith("gs://") and "/" in gcs_uri[5:]:
                obj_path = gcs_uri[5:].split("/", 1)[1].strip()
        if not obj_path:
            raw_id = str(ref.get("id") or ref.get("drive_file_id") or "").strip()
            decoded = urllib.parse.unquote(raw_id)
            if decoded.startswith(
                ("refs/", "channels/", "studio_assets/", "feeds/", "platodoomsocial/", "voice_studio/")
            ):
                obj_path = decoded
        name = str(ref.get("name") or ref.get("drive_name") or "").strip()
        if not obj_path and default_prefix.rstrip("/") == "refs/voices":
            raw_voice_id = str(ref.get("voice_id") or "").strip()
            if raw_voice_id and _STRUCTURED_VOICE_ID_RE.fullmatch(raw_voice_id) and (
                ref.get("structured") is True
                or name.lower() == "master_ref.wav"
                or (not name and not _GENERIC_VOICE_SLOT_ID_RE.fullmatch(raw_voice_id))
            ):
                name = name or "master_ref.wav"
                obj_path = f"refs/voices/{raw_voice_id}/master_ref.wav"
        if not obj_path and name:
            obj_path = f"{default_prefix.rstrip('/')}/{name}"
        label = str(ref.get("label") or ref.get("display_name") or ref.get("voice_label") or name or obj_path or "asset")
        return obj_path, label

    def validate_episode_assets_on_gcs(self, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        """Fail-fast GCS `head_object` pre-flight for every referenced visual, voice, and music object."""
        gcs = self._gcs()
        cid = validate_channel_id(str(manifest.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
        refs_to_verify: List[Tuple[str, str, str]] = []

        assets = manifest.get("assets") if isinstance(manifest.get("assets"), Mapping) else {}
        for subj in assets.get("subjects") or []:
            if isinstance(subj, Mapping):
                p, lbl = self._collect_object_path_from_ref(subj, "refs/people")
                refs_to_verify.append((p, lbl, "subject"))
        for item in assets.get("items") or []:
            if isinstance(item, Mapping):
                sub = str(item.get("asset_subfolder") or KIND_TO_ASSET_SUBFOLDER.get(str(item.get("kind") or ""), "props"))
                p, lbl = self._collect_object_path_from_ref(item, f"refs/assets/{sub}")
                refs_to_verify.append((p, lbl, str(item.get("kind") or "prop")))
        for st in assets.get("sets") or []:
            if isinstance(st, Mapping):
                st_cat = str(st.get("category") or "").strip().lower()
                def_set_pref = "refs/scenes" if st_cat == "scenes" else f"channels/{cid}/sets"
                p, lbl = self._collect_object_path_from_ref(st, def_set_pref)
                refs_to_verify.append((p, lbl, "set"))
        for sty in assets.get("styles") or []:
            if isinstance(sty, Mapping):
                p, lbl = self._collect_object_path_from_ref(sty, "refs/styles")
                refs_to_verify.append((p, lbl, "style"))
        for voice in assets.get("voices") or []:
            if isinstance(voice, Mapping):
                p, lbl = self._collect_object_path_from_ref(voice, "refs/voices")
                if p:
                    refs_to_verify.append((p, lbl, "voice"))
        music = assets.get("music")
        if isinstance(music, Mapping):
            p, lbl = self._collect_object_path_from_ref(music, f"channels/{cid}/music")
            if p:
                refs_to_verify.append((p, lbl, "music"))

        for clip in manifest.get("clips") or []:
            if not isinstance(clip, Mapping):
                continue
            for ref in clip.get("references") or []:
                if isinstance(ref, Mapping):
                    rk = _norm_ref_kind(ref)
                    if rk == "person":
                        def_pref = "refs/people"
                    elif rk in ("prop", "weapon", "vehicle"):
                        sub = str(ref.get("asset_subfolder") or KIND_TO_ASSET_SUBFOLDER.get(rk, "props"))
                        def_pref = f"refs/assets/{sub}"
                    elif rk == "style":
                        def_pref = "refs/styles"
                    else:
                        ref_cat = str(ref.get("category") or "").strip().lower()
                        def_pref = "refs/scenes" if ref_cat == "scenes" else f"channels/{cid}/sets"
                    p, lbl = self._collect_object_path_from_ref(ref, def_pref)
                    refs_to_verify.append((p, lbl, rk))
            for vref in clip.get("voice_references") or []:
                if isinstance(vref, Mapping):
                    p, lbl = self._collect_object_path_from_ref(vref, "refs/voices")
                    refs_to_verify.append((p, lbl, "voice"))
            dt = clip.get("dialogue_track")
            if is_dialogue_track_locked(dt):
                c_idx_lbl = clip.get("clip_index")
                master_p = str(dt.get("assembled_master_48k_gcs_path") or "").strip()
                guide_p = str(dt.get("assembled_guide_32k_gcs_path") or "").strip()
                refs_to_verify.append((master_p, f"Clip {c_idx_lbl} assembled master_48k.wav", "dialogue_master_48k"))
                refs_to_verify.append((guide_p, f"Clip {c_idx_lbl} assembled guide_32k.wav", "dialogue_guide_32k"))
                for ln in dt.get("lines") or []:
                    if isinstance(ln, Mapping):
                        lp = str(ln.get("audio_gcs_path") or "").strip()
                        lid = str(ln.get("line_id") or "")
                        refs_to_verify.append((lp, f"Clip {c_idx_lbl} dialogue line '{lid}'", "dialogue_line"))

        if not refs_to_verify:
            raise FilmsValidationError(
                "MISSING_ASSET",
                "Episode manifest has zero referenced GCS assets. Select at least one visual reference.",
                status_code=400,
            )

        checked: Dict[str, Dict[str, Any]] = {}
        # FS-046 EC-06 fail-fast Voice Studio `master_ref.wav` (+ optional RVC model) verification
        from platodoom.voice_studio import verify_voice_studio_reference_on_gcs

        verified_voice_results: Dict[Tuple[str, Optional[str]], Dict[str, Any]] = {}
        collected_voice_advisories: List[Dict[str, Any]] = []
        for clip in manifest.get("clips") or []:
            if not isinstance(clip, Mapping):
                continue
            c_idx_val = clip.get("clip_index")
            c_idx_int = int(c_idx_val) if isinstance(c_idx_val, int) else None
            c_vmode = str(clip.get("voice_mode") or "").strip().lower()
            vs = clip.get("voice_swap") if isinstance(clip.get("voice_swap"), Mapping) else None
            if c_vmode == "voice_swap" or vs is not None:
                v_key = str((vs or {}).get("voice_id") or (vs or {}).get("master_ref_gcs_path") or "").strip()
                rvc_p = str((vs or {}).get("rvc_model_gcs_path") or "").strip() or None
                dedup_k = (v_key, rvc_p)
                if dedup_k not in verified_voice_results:
                    v_res = verify_voice_studio_reference_on_gcs(
                        gcs,
                        v_key,
                        rvc_model_gcs_path=rvc_p,
                        clip_index=c_idx_int,
                    )
                    verified_voice_results[dedup_k] = v_res
                    mp = str(v_res["master_ref_gcs_path"])
                    checked[mp] = {
                        "object_path": mp,
                        "gcs_uri": v_res.get("gcs_uri"),
                        "generation": v_res.get("generation"),
                        "size_bytes": v_res.get("size_bytes"),
                        "kind": "voice_studio_master_ref",
                    }
                cached_v_res = verified_voice_results[dedup_k]
                for adv in cached_v_res.get("voice_ref_advisories") or []:
                    if isinstance(adv, Mapping):
                        adv_clone = dict(adv)
                        adv_clone["clip_index"] = c_idx_int
                        collected_voice_advisories.append(adv_clone)
            dt_v = clip.get("dialogue_track")
            if is_dialogue_track_locked(dt_v):
                for ln in dt_v.get("lines") or []:
                    if not isinstance(ln, Mapping):
                        continue
                    ln_vid = str(ln.get("voice_id") or "").strip()
                    if not ln_vid:
                        continue
                    dedup_k = (ln_vid, None)
                    if dedup_k not in verified_voice_results:
                        v_res = verify_voice_studio_reference_on_gcs(
                            gcs,
                            ln_vid,
                            clip_index=c_idx_int,
                        )
                        verified_voice_results[dedup_k] = v_res
                        mp = str(v_res["master_ref_gcs_path"])
                        checked[mp] = {
                            "object_path": mp,
                            "gcs_uri": v_res.get("gcs_uri"),
                            "generation": v_res.get("generation"),
                            "size_bytes": v_res.get("size_bytes"),
                            "kind": "voice_studio_master_ref",
                        }

        for obj_path, lbl, kind in refs_to_verify:
            is_dialogue_kind = kind in ("dialogue_master_48k", "dialogue_guide_32k", "dialogue_line")
            err_code = "DIALOGUE_AUDIO_MISSING" if is_dialogue_kind else "MISSING_ASSET"
            if not obj_path:
                raise FilmsValidationError(
                    err_code,
                    f"Missing GCS object_path for {kind} asset '{lbl}'.",
                    status_code=400,
                    details={"asset_kind": kind, "asset_label": lbl},
                )
            if obj_path in checked:
                continue
            meta = gcs.head_object(obj_path)
            if meta is None:
                raise FilmsValidationError(
                    err_code,
                    f"Referenced {kind} asset '{obj_path}' was not found in GCS bucket '{gcs.bucket}'.",
                    status_code=400,
                    details={"asset_kind": kind, "object_path": obj_path},
                )
            size_val = int(meta.get("size_bytes") or meta.get("size") or 0)
            if size_val <= 0:
                raise FilmsValidationError(
                    err_code,
                    f"Referenced {kind} asset '{obj_path}' is empty (0 bytes) in GCS.",
                    status_code=400,
                    details={"asset_kind": kind, "object_path": obj_path, "size_bytes": size_val},
                )
            checked[obj_path] = {
                "object_path": obj_path,
                "gcs_uri": meta.get("gcs_uri"),
                "generation": meta.get("generation"),
                "size_bytes": size_val,
                "kind": kind,
            }
        return {
            "ok": True,
            "verified_count": len(checked),
            "assets": checked,
            "voice_ref_advisories": collected_voice_advisories,
        }

    def publish_episode_manifest(
        self,
        channel_id: str,
        manifest: Mapping[str, Any],
        *,
        gcs_output_prefix: Optional[str] = None,
    ) -> Dict[str, Any]:
        from platodoom.gcs_storage import validate_gcs_object_path

        cid = validate_channel_id(channel_id)
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        normalized = validate_episode_manifest(
            manifest,
            strict_profile=True,
            gcs_bucket=bucket,
            reject_stale_clips=True,
        )
        normalized["channel_id"] = cid
        normalized["gcs_bucket"] = bucket
        raw_source = str(manifest.get("source") or "").strip()
        if raw_source:
            normalized["source"] = raw_source

        ep_id = normalized["episode_id"]
        clean_output_prefix = str(gcs_output_prefix or manifest.get("gcs_output_prefix") or "").strip().strip("/")
        has_custom_prefix = bool(clean_output_prefix)
        if clean_output_prefix:
            obj_path = validate_gcs_object_path(f"{clean_output_prefix}/episode.json")
            normalized["gcs_output_prefix"] = clean_output_prefix
            ep_prefix = f"{clean_output_prefix}/"
        else:
            obj_path = f"channels/{cid}/episodes/{ep_id}/episode.json"
            ep_prefix = f"channels/{cid}/episodes/{ep_id}/"
            clean_output_prefix = ep_prefix.rstrip("/")

        if any(
            is_dialogue_track_locked(c.get("dialogue_track"))
            for c in (normalized.get("clips") or [])
            if isinstance(c, Mapping)
        ):
            from platodoom.dialogue_assembler import ensure_episode_dialogue_tracks_assembled

            normalized = ensure_episode_dialogue_tracks_assembled(
                gcs,
                normalized,
                gcs_output_prefix=clean_output_prefix,
            )
            normalized = validate_episode_manifest(
                normalized,
                strict_profile=True,
                gcs_bucket=bucket,
                require_assembled_dialogue=True,
                reject_stale_clips=True,
            )
            normalized["channel_id"] = cid
            normalized["gcs_bucket"] = bucket
            if raw_source:
                normalized["source"] = raw_source
            if has_custom_prefix:
                normalized["gcs_output_prefix"] = clean_output_prefix

        verified_assets = self.validate_episode_assets_on_gcs(normalized)

        saved = gcs.put_json(
            obj_path,
            normalized,
            custom_metadata=_build_episode_custom_metadata(normalized),
        )

        watermark_logo_synced = False
        if bool(normalized.get("watermark_enabled", True)):
            self.sync_watermark_logo_to_gcs()
            watermark_logo_synced = True

        return {
            "ok": True,
            "episode_id": ep_id,
            "channel_id": cid,
            "bucket": bucket,
            "object_path": obj_path,
            "gcs_output_prefix": clean_output_prefix,
            "gcs_uri": saved.get("gcs_uri") or f"gs://{bucket}/{obj_path}",
            "generation": str(saved.get("generation") or ""),
            "episode_folder_link": self.gcs_console_prefix_url(ep_prefix),
            "web_view_link": self.gcs_console_object_url(obj_path),
            "drive_rel_path": obj_path,
            "verified_assets_count": verified_assets["verified_count"],
            "voice_ref_advisories": list(verified_assets.get("voice_ref_advisories") or []),
            "watermark_logo_synced": watermark_logo_synced,
            "episode": normalized,
        }

    def list_swap_jobs(
        self,
        channel_id: str = CHARACTER_SWAP_CHANNEL_ID,
    ) -> List[Dict[str, Any]]:
        from platodoom.character_swap import CHARACTER_SWAP_NOTEBOOK_NAME

        cid = validate_channel_id(channel_id)
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        prefix = f"channels/{cid}/jobs/"
        listed = gcs.list_objects(prefix, max_results=1000)

        catalog_by_vid: Dict[str, Dict[str, Any]] = {}
        try:
            catalog = self.read_catalog()
            for entry in catalog.get("entries") or []:
                if isinstance(entry, Mapping) and str(entry.get("channel_id") or "") == cid:
                    vid = str(entry.get("video_id") or "")
                    if vid:
                        catalog_by_vid[vid] = dict(entry)
        except Exception:
            pass

        grouped: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for meta in listed.get("items") or []:
            obj_path = str(meta.get("object_path") or "")
            if not obj_path.startswith(prefix):
                continue
            rel = obj_path[len(prefix):]
            parts = rel.split("/", 1)
            if len(parts) != 2 or not parts[0] or not parts[1]:
                continue
            job_id, fname = parts[0], parts[1]
            if "/" in fname:
                continue
            grouped.setdefault(job_id, {})[fname] = dict(meta)

        jobs: List[Dict[str, Any]] = []
        for job_id, names in grouped.items():
            manifest_meta = names.get("swap_job.json")
            receipt_meta = names.get("run_receipt.json")
            mask_mp4_meta = names.get(f"sam_mask_preview_{job_id}.mp4") or next(
                (m for n, m in names.items() if n.startswith("sam_mask_preview") and n.endswith(".mp4")),
                None,
            )
            mask_png_meta = names.get("sam_mask_preview.png") or names.get(f"sam_mask_preview_{job_id}.png")
            mask_meta = mask_mp4_meta or mask_png_meta
            mask_is_video = mask_mp4_meta is not None
            video_meta_obj = names.get(f"swap_{job_id}.mp4") or next(
                (m for n, m in names.items() if n.startswith("swap_") and n.endswith(".mp4") and not n.endswith("_watermarked.mp4")),
                None,
            )
            wm_meta = names.get(f"swap_{job_id}_watermarked.mp4") or next(
                (m for n, m in names.items() if n.endswith("_watermarked.mp4")),
                None,
            )
            web_meta = names.get(f"web_{job_id}.mp4")
            poster_meta = names.get(f"poster_{job_id}.jpg")
            vmeta_file = names.get("video_meta.json")

            job_manifest: Optional[Dict[str, Any]] = None
            if manifest_meta:
                try:
                    loaded_jm, _ = gcs.get_json(manifest_meta["object_path"], default=None)
                    if isinstance(loaded_jm, dict):
                        job_manifest = loaded_jm
                except Exception:
                    job_manifest = None

            run_receipt: Optional[Dict[str, Any]] = None
            if receipt_meta:
                try:
                    loaded_rr, _ = gcs.get_json(receipt_meta["object_path"], default=None)
                    if isinstance(loaded_rr, dict):
                        run_receipt = loaded_rr
                except Exception:
                    run_receipt = None

            video_meta: Optional[Dict[str, Any]] = None
            cat_entry = catalog_by_vid.get(job_id)
            if vmeta_file and cat_entry is None:
                try:
                    loaded_vm, _ = gcs.get_json(vmeta_file["object_path"], default=None)
                    if isinstance(loaded_vm, dict):
                        video_meta = loaded_vm
                except Exception:
                    video_meta = None
            elif cat_entry is not None:
                video_meta = dict(cat_entry)

            has_video = bool(video_meta_obj and int(video_meta_obj.get("size_bytes") or video_meta_obj.get("size") or 0) > 0)
            has_mask = bool(mask_meta and int(mask_meta.get("size_bytes") or mask_meta.get("size") or 0) > 0)
            has_wm_sibling = bool(wm_meta and int(wm_meta.get("size_bytes") or wm_meta.get("size") or 0) > 0)

            receipt_status = str((run_receipt or {}).get("status") or "").strip().lower()
            receipt_err = (run_receipt or {}).get("error")
            if receipt_status == "failed" or (receipt_err and not has_video and receipt_status not in ("mask_preview_ready", "rendered")):
                status_label = "Failed"
                status_code = "failed"
            elif has_video:
                status_label = "Rendered"
                status_code = "rendered"
            elif has_mask:
                status_label = "Mask Preview Ready"
                status_code = "mask_preview_ready"
            else:
                status_label = "Draft / Published"
                status_code = "published"

            mtimes = [str(m.get("modified_time") or m.get("updated_at") or "") for m in names.values()]
            latest_mtime = max(mtimes) if mtimes else ""
            job_prefix = f"channels/{cid}/jobs/{job_id}/"

            v_path = str(video_meta_obj["object_path"]) if (has_video and video_meta_obj) else None
            v_gen = str(video_meta_obj.get("generation") or "") if (has_video and video_meta_obj) else ""
            wm_path = str(wm_meta["object_path"]) if (has_wm_sibling and wm_meta) else None
            wm_gen = str(wm_meta.get("generation") or "") if (has_wm_sibling and wm_meta) else ""
            mask_path = str(mask_meta["object_path"]) if (has_mask and mask_meta) else None
            mask_gen = str(mask_meta.get("generation") or "") if (has_mask and mask_meta) else ""
            web_path = str(web_meta["object_path"]) if web_meta else None
            web_gen = str(web_meta.get("generation") or "") if web_meta else ""
            poster_path = str(poster_meta["object_path"]) if poster_meta else None
            poster_gen = str(poster_meta.get("generation") or "") if poster_meta else ""

            receipt_wm = (run_receipt or {}).get("watermark") if isinstance((run_receipt or {}).get("watermark"), Mapping) else {}
            watermark_applied = bool(receipt_wm.get("applied", False) or (video_meta or {}).get("watermarked", False))
            meta_src: Mapping[str, Any] = (
                video_meta
                if isinstance(video_meta, Mapping)
                else (job_manifest if isinstance(job_manifest, Mapping) else {})
            )

            jobs.append(
                {
                    "job_id": job_id,
                    "video_id": job_id,
                    "channel_id": cid,
                    "video_kind": "swap",
                    "object_prefix": job_prefix,
                    "gcs_uri": f"gs://{bucket}/{job_prefix}swap_job.json",
                    "web_view_link": self.gcs_console_prefix_url(job_prefix),
                    "gcs_console_url": self.gcs_console_prefix_url(job_prefix),
                    "modified_time": latest_mtime,
                    "status": status_code,
                    "status_label": status_label,
                    "has_manifest": manifest_meta is not None,
                    "manifest_object_path": manifest_meta["object_path"] if manifest_meta else None,
                    "has_mask_preview": has_mask,
                    "mask_preview_is_video": mask_is_video,
                    "mask_preview_object_path": mask_path,
                    "mask_preview_url": (
                        (self._build_media_url(mask_path, mask_gen) if mask_is_video else self._build_thumb_url(mask_path, mask_gen))
                        if mask_path
                        else None
                    ),
                    "mask_preview_media_url": self._build_media_url(mask_path, mask_gen) if (mask_path and mask_is_video) else None,
                    "has_video": has_video,
                    "video_file_id": self._encode_id(v_path) if v_path else None,
                    "video_object_path": v_path,
                    "video_gcs_uri": f"gs://{bucket}/{v_path}" if v_path else None,
                    "video_name": str(video_meta_obj.get("name") or Path(v_path).name) if (has_video and v_path and video_meta_obj) else None,
                    "video_size_bytes": int(video_meta_obj.get("size_bytes") or video_meta_obj.get("size") or 0) if (has_video and video_meta_obj) else 0,
                    "video_media_url": self._build_media_url(v_path, v_gen) if v_path else None,
                    "video_web_view_link": self.gcs_console_object_url(v_path) if v_path else None,
                    "watermark_applied": watermark_applied,
                    "has_watermarked_video": has_wm_sibling,
                    "watermarked_file_id": self._encode_id(wm_path) if wm_path else None,
                    "watermarked_object_path": wm_path,
                    "watermarked_name": str(wm_meta.get("name") or Path(wm_path).name) if (has_wm_sibling and wm_path and wm_meta) else None,
                    "watermarked_media_url": self._build_media_url(wm_path, wm_gen) if wm_path else None,
                    "watermarked_web_view_link": self.gcs_console_object_url(wm_path) if wm_path else None,
                    "has_web_video": web_path is not None,
                    "web_video_object_path": web_path,
                    "web_video_url": self._build_media_url(web_path, web_gen) if web_path else None,
                    "has_poster": poster_path is not None,
                    "poster_object_path": poster_path,
                    "poster_url": self._build_thumb_url(poster_path, poster_gen) if poster_path else None,
                    "video_meta": video_meta,
                    "hidden": bool((video_meta or {}).get("hidden", False)),
                    "tags": list((video_meta or {}).get("tags") or []),
                    "creator": str(meta_src.get("creator") or ""),
                    "title": str(meta_src.get("title") or ""),
                    "description": str(meta_src.get("description") or ""),
                    "colab_url": None,
                    "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
                    "notebook_download_url": f"/api/channels/{urllib.parse.quote(cid, safe='')}/notebooks/{urllib.parse.quote(job_id, safe='')}/{urllib.parse.quote(CHARACTER_SWAP_NOTEBOOK_NAME, safe='')}",
                    "drive_rel_path": f"{job_prefix}swap_job.json",
                    "job_manifest": job_manifest,
                    "run_receipt": run_receipt,
                }
            )

        # Hydrate catalog-indexed platodoomsocial/<YYYY-MM-DD>/<episode_id> swap entries for this channel
        for vid, cat_entry in catalog_by_vid.items():
            if vid in grouped:
                continue
            if str(cat_entry.get("video_kind") or "scene").strip().lower() != "swap":
                continue
            raw_prefix = str(cat_entry.get("gcs_prefix") or "").strip().strip("/")
            if not raw_prefix:
                meta_p = str(cat_entry.get("meta_path") or "").strip()
                if "/" in meta_p:
                    raw_prefix = meta_p.rsplit("/", 1)[0].strip("/")
            if not raw_prefix.startswith("platodoomsocial/"):
                continue
            job_prefix = f"{raw_prefix}/"
            v_path = str(cat_entry.get("master_video_path") or "").strip() or None
            wm_path = str(cat_entry.get("watermarked_video_path") or "").strip() or None
            web_path = str(cat_entry.get("web_video_path") or "").strip() or None
            poster_path = str(cat_entry.get("poster_path") or "").strip() or None
            web_video_url = self._build_media_url(web_path, "") if web_path else None
            video_media_url = self._build_media_url(v_path, "") if v_path else None
            watermarked_media_url = self._build_media_url(wm_path, "") if wm_path else None
            preview_video_url = web_video_url or watermarked_media_url or video_media_url
            modified_time = str(cat_entry.get("updated_at") or cat_entry.get("created_at") or "").strip()
            jobs.append(
                {
                    "job_id": vid,
                    "video_id": vid,
                    "channel_id": cid,
                    "video_kind": "swap",
                    "source": str(cat_entry.get("source") or "platodoomsocial"),
                    "object_prefix": job_prefix,
                    "gcs_prefix": raw_prefix,
                    "meta_path": str(cat_entry.get("meta_path") or f"{job_prefix}video_meta.json"),
                    "gcs_uri": f"gs://{bucket}/{job_prefix}swap_job.json",
                    "web_view_link": self.gcs_console_prefix_url(job_prefix),
                    "gcs_console_url": self.gcs_console_prefix_url(job_prefix),
                    "modified_time": modified_time,
                    "status": "rendered",
                    "status_label": "Rendered",
                    "has_manifest": True,
                    "manifest_object_path": f"{job_prefix}swap_job.json",
                    "has_mask_preview": False,
                    "mask_preview_is_video": False,
                    "mask_preview_object_path": None,
                    "mask_preview_url": None,
                    "mask_preview_media_url": None,
                    "has_video": bool(v_path or web_path),
                    "video_file_id": self._encode_id(v_path) if v_path else None,
                    "video_object_path": v_path,
                    "video_gcs_uri": f"gs://{bucket}/{v_path}" if v_path else None,
                    "video_name": Path(v_path).name if v_path else None,
                    "video_size_bytes": 0,
                    "video_media_url": video_media_url,
                    "video_web_view_link": self.gcs_console_object_url(v_path) if v_path else None,
                    "watermark_applied": bool(cat_entry.get("watermarked", wm_path is not None)),
                    "has_watermarked_video": bool(wm_path),
                    "watermarked_file_id": self._encode_id(wm_path) if wm_path else None,
                    "watermarked_object_path": wm_path,
                    "watermarked_name": Path(wm_path).name if wm_path else None,
                    "watermarked_media_url": watermarked_media_url,
                    "watermarked_web_view_link": self.gcs_console_object_url(wm_path) if wm_path else None,
                    "has_web_video": bool(web_path),
                    "web_video_object_path": web_path,
                    "web_video_url": web_video_url,
                    "preview_video_url": preview_video_url,
                    "is_rendered": bool(preview_video_url),
                    "has_poster": bool(poster_path),
                    "poster_object_path": poster_path,
                    "poster_url": self._build_thumb_url(poster_path, "") if poster_path else None,
                    "video_meta": dict(cat_entry),
                    "hidden": bool(cat_entry.get("hidden", False)),
                    "tags": list(cat_entry.get("tags") or []),
                    "creator": str(cat_entry.get("creator") or "").strip(),
                    "title": str(cat_entry.get("title") or "").strip(),
                    "description": str(cat_entry.get("description") or "").strip(),
                    "aspect_ratio": str(cat_entry.get("aspect_ratio") or "9:16").strip(),
                    "colab_url": None,
                    "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
                    "notebook_download_url": None,
                    "drive_rel_path": f"{job_prefix}swap_job.json",
                    "job_manifest": None,
                    "run_receipt": None,
                }
            )
        jobs.sort(key=lambda j: str(j.get("modified_time") or ""), reverse=True)
        return jobs

    def read_swap_job_manifest(
        self,
        channel_id: str,
        job_id: str,
    ) -> Tuple[Dict[str, Any], str, str]:
        from platodoom.gcs_storage import GCSStorageError

        cid = validate_channel_id(channel_id)
        jid = str(job_id or "").strip()
        if not jid:
            raise FilmsValidationError("MISSING_JOB_ID", "job_id is required.")
        obj_path = f"channels/{cid}/jobs/{jid}/swap_job.json"
        job_prefix = f"channels/{cid}/jobs/{jid}/"
        try:
            loaded, _ = self._gcs().get_json(obj_path)
        except GCSStorageError as exc:
            if exc.code == "GCS_NOT_FOUND" or exc.status_code == 404:
                raise FilmsError(
                    "SWAP_JOB_NOT_FOUND",
                    f"Character Swap job '{jid}' was not found under channels/{cid}/jobs/.",
                    status_code=404,
                ) from exc
            raise
        return loaded, job_prefix, (self.gcs_console_prefix_url(job_prefix) or "")

    def validate_swap_job_assets_on_gcs(self, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        gcs = self._gcs()
        sv = manifest.get("source_video") if isinstance(manifest.get("source_video"), Mapping) else {}
        ci = manifest.get("character_image") if isinstance(manifest.get("character_image"), Mapping) else {}
        v_path, v_lbl = self._collect_object_path_from_ref(sv, "refs/videos")
        c_path, c_lbl = self._collect_object_path_from_ref(ci, "refs/people")

        checked: Dict[str, Dict[str, Any]] = {}
        for obj_path, lbl, kind in ((v_path, v_lbl, "source_video"), (c_path, c_lbl, "character_image")):
            if not obj_path:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Missing GCS object_path for {kind} '{lbl}'.",
                    status_code=400,
                    details={"asset_kind": kind, "asset_label": lbl},
                )
            meta = gcs.head_object(obj_path)
            if meta is None:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Referenced {kind} '{obj_path}' was not found in GCS bucket '{gcs.bucket}'.",
                    status_code=400,
                    details={"asset_kind": kind, "object_path": obj_path},
                )
            size_val = int(meta.get("size_bytes") or meta.get("size") or 0)
            if size_val <= 0:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Referenced {kind} '{obj_path}' is empty (0 bytes) in GCS.",
                    status_code=400,
                    details={"asset_kind": kind, "object_path": obj_path, "size_bytes": size_val},
                )
            checked[obj_path] = {
                "object_path": obj_path,
                "gcs_uri": meta.get("gcs_uri"),
                "generation": meta.get("generation"),
                "size_bytes": size_val,
                "kind": kind,
            }
        return {"ok": True, "verified_count": len(checked), "assets": checked}

    def publish_swap_job_manifest(
        self,
        channel_id: str,
        manifest: Mapping[str, Any],
        *,
        gcs_output_prefix: Optional[str] = None,
    ) -> Dict[str, Any]:
        from platodoom.character_swap import validate_swap_job_manifest
        from platodoom.gcs_storage import validate_gcs_object_path

        cid = validate_channel_id(channel_id)
        if get_channel_kind(cid, env=self._eff_env()) != CHANNEL_KIND_CHARACTER_SWAP:
            raise FilmsValidationError(
                "CHANNEL_KIND_MISMATCH",
                f"Channel '{cid}' is not a Character Swap channel.",
                status_code=400,
            )
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        normalized = validate_swap_job_manifest(manifest, channel_id=cid, gcs_bucket=bucket)
        raw_source = str(manifest.get("source") or "").strip()
        if raw_source:
            normalized["source"] = raw_source

        job_id = normalized["job_id"]
        clean_output_prefix = str(gcs_output_prefix or manifest.get("gcs_output_prefix") or "").strip().strip("/")
        if clean_output_prefix:
            obj_path = validate_gcs_object_path(f"{clean_output_prefix}/swap_job.json")
            normalized["gcs_output_prefix"] = clean_output_prefix
            job_prefix = f"{clean_output_prefix}/"
        else:
            obj_path = f"channels/{cid}/jobs/{job_id}/swap_job.json"
            job_prefix = f"channels/{cid}/jobs/{job_id}/"
            clean_output_prefix = job_prefix.rstrip("/")

        verified_assets = self.validate_swap_job_assets_on_gcs(normalized)
        saved = gcs.put_json(obj_path, normalized)

        watermark_logo_synced = False
        if bool(normalized.get("watermark_enabled", True)):
            self.sync_watermark_logo_to_gcs()
            watermark_logo_synced = True

        return {
            "ok": True,
            "job_id": job_id,
            "channel_id": cid,
            "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
            "bucket": bucket,
            "object_path": obj_path,
            "gcs_output_prefix": clean_output_prefix,
            "gcs_uri": saved.get("gcs_uri") or f"gs://{bucket}/{obj_path}",
            "generation": str(saved.get("generation") or ""),
            "job_folder_link": self.gcs_console_prefix_url(job_prefix),
            "web_view_link": self.gcs_console_object_url(obj_path),
            "drive_rel_path": obj_path,
            "verified_assets_count": verified_assets["verified_count"],
            "watermark_logo_synced": watermark_logo_synced,
            "job": normalized,
        }

    def list_channel_sets_and_music(
        self,
        channel_id: str = KNIGHTCORE_CHANNEL_ID,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Lean O(1) listing of channel-scoped `sets/` and `music/` prefixes only, without
        loading episodes, channel manifests, or shared `refs/`.
        """
        from concurrent.futures import ThreadPoolExecutor

        cid = validate_channel_id(channel_id)
        gcs = self._gcs()
        sets_prefix = f"channels/{cid}/sets/"
        music_prefix = f"channels/{cid}/music/"

        with ThreadPoolExecutor(max_workers=2) as pool:
            sets_fut = pool.submit(gcs.list_objects, sets_prefix, max_results=500)
            music_fut = pool.submit(gcs.list_objects, music_prefix, max_results=500)
            raw_sets = sets_fut.result().get("items") or []
            raw_music = music_fut.result().get("items") or []

        sets_list: List[Dict[str, Any]] = []
        for meta in raw_sets:
            obj_path = str(meta.get("object_path") or "")
            name = str(meta.get("name") or Path(obj_path).name)
            mime = str(meta.get("mime_type") or meta.get("content_type") or "image/png")
            if not (mime.startswith("image/") or name.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))):
                continue
            item = self._item_from_gcs_ref_meta(meta, category="sets")
            item["channel_id"] = cid
            item["kind"] = "set"
            sets_list.append(item)
        sets_list.sort(key=lambda x: str(x.get("modified_time") or ""), reverse=True)

        music_list: List[Dict[str, Any]] = []
        for meta in raw_music:
            obj_path = str(meta.get("object_path") or "")
            name = str(meta.get("name") or Path(obj_path).name)
            mime = str(meta.get("mime_type") or meta.get("content_type") or "")
            if not (mime.startswith("audio/") or name.lower().endswith((".mp3", ".wav"))):
                continue
            item = self._item_from_gcs_ref_meta(meta, category="music")
            item["channel_id"] = cid
            item["format"] = "WAV" if name.lower().endswith(".wav") or "wav" in mime.lower() else "MP3"
            music_list.append(item)
        music_list.sort(key=lambda x: str(x.get("modified_time") or ""), reverse=True)

        return {"sets": sets_list, "music": music_list}

    def list_channel_assets(
        self,
        channel_id: str = KNIGHTCORE_CHANNEL_ID,
        *,
        env: Optional[Mapping[str, str]] = None,
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        eff_env = dict(env) if env is not None else self._eff_env()
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        manifest_bundle = self.read_or_init_channel_manifest(cid, env=eff_env)
        manifest_obj = manifest_bundle["manifest"]
        ch_kind = normalize_channel_kind(
            manifest_obj.get("channel_kind") or get_channel_kind(cid, env=eff_env),
            channel_id=cid,
        )
        ch_prefix = f"channels/{cid}/"
        ch_console = self.gcs_console_prefix_url(ch_prefix)

        if ch_kind == CHANNEL_KIND_CHARACTER_SWAP:
            from platodoom.character_swap import (
                CHARACTER_SWAP_NOTEBOOK_NAME,
                DEFAULT_SWAP_INSTRUCTION,
                list_character_swap_render_profiles,
            )

            refs = self.list_reference_files(include_videos=True, include_voices=False, include_asset_subfolders=False)
            videos_items = list((refs.get("categories") or {}).get("videos") or [])
            people_items = list((refs.get("categories") or {}).get("people") or [])
            prefs = get_channel_preferences(cid, env=eff_env)
            swap_jobs = self.list_swap_jobs(cid)
            channels_listing = self.list_channels(env=eff_env)

            return {
                "ok": True,
                "storage_backend": "gcs",
                "gcs_bucket": bucket,
                "gcs_project_id": getattr(gcs, "project_id", "986841091516"),
                "channel_id": cid,
                "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
                "active_channel_id": channels_listing["active_channel_id"],
                "channels": channels_listing["channels"],
                "channel_web_link": ch_console,
                "channel_colab_url": None,
                "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
                "channel_manifest": manifest_obj,
                "sticky_render_profile": prefs["sticky_render_profile"],
                "render_profiles": list_character_swap_render_profiles(),
                "preferences": prefs,
                "default_instruction": DEFAULT_SWAP_INSTRUCTION,
                "videos": videos_items,
                "people": people_items,
                "swap_jobs": swap_jobs,
            }

        # Parallel O(1) prefix listing for sets + music under channels/<cid>/
        sets_and_music = self.list_channel_sets_and_music(cid)
        music_list = sets_and_music["music"]

        refs = self.list_reference_files(include_videos=False, include_voices=True, include_asset_subfolders=True)
        people_items = list((refs.get("categories") or {}).get("people") or [])
        scenes_items = list((refs.get("categories") or {}).get("scenes") or [])
        assets_items = list((refs.get("categories") or {}).get("assets") or [])
        styles_items = list((refs.get("categories") or {}).get("styles") or [])
        asset_subfolders = copy.deepcopy(refs.get("asset_subfolders") or {"props": [], "weapons": [], "vehicles": []})
        voices_items = list((refs.get("categories") or {}).get("voices") or [])
        sets_list = merge_channel_sets_and_shared_scenes(sets_and_music["sets"], scenes_items)

        prefs = get_channel_preferences(cid, env=eff_env)
        episodes = self.list_episodes(cid)
        canonical_seed_bank = (
            copy.deepcopy(manifest_obj["seed_bank"])
            if isinstance(manifest_obj.get("seed_bank"), list)
            else copy.deepcopy(prefs["seed_bank"])
        )
        channels_listing = self.list_channels(env=eff_env)

        return {
            "ok": True,
            "storage_backend": "gcs",
            "gcs_bucket": bucket,
            "gcs_project_id": getattr(gcs, "project_id", "986841091516"),
            "channel_id": cid,
            "channel_kind": CHANNEL_KIND_REF2VA,
            "active_channel_id": channels_listing["active_channel_id"],
            "channels": channels_listing["channels"],
            "channel_web_link": ch_console,
            "channel_manifest": manifest_obj,
            "seed_bank": canonical_seed_bank,
            "sticky_render_profile": prefs["sticky_render_profile"],
            "render_profiles": list_render_profiles(),
            "visual_style_presets": list_visual_style_presets(),
            "preferences": prefs,
            "aspect_ratio": prefs.get("aspect_ratio", DEFAULT_ASPECT_RATIO),
            "people": people_items,
            "assets": assets_items,
            "styles": styles_items,
            "asset_subfolders": asset_subfolders,
            "seed_auto_asset_binding_map": copy.deepcopy(SEED_AUTO_ASSET_BINDING_MAP),
            "sets": sets_list,
            "voices": voices_items,
            "music": music_list,
            "episodes": episodes,
        }


def merge_channel_sets_and_shared_scenes(
    channel_sets: Sequence[Mapping[str, Any]],
    shared_scenes: Sequence[Mapping[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Unifies channel-scoped `channels/<cid>/sets/` items and shared `refs/scenes/` items
    into a single deduplicated Sets pool (`kind="set"`), preserving each item's exact
    GCS `object_path` and `category` (`"sets"` vs `"scenes"`).
    """
    merged: List[Dict[str, Any]] = []
    seen_keys: set[str] = set()
    for scope, source_list in (("channel_set", channel_sets or ()), ("shared_scene", shared_scenes or ())):
        for raw in source_list:
            if not isinstance(raw, Mapping):
                continue
            item = copy.deepcopy(dict(raw))
            obj_path = str(item.get("object_path") or item.get("drive_rel_path") or "").strip()
            dedupe_key = obj_path.lower() or str(item.get("id") or item.get("name") or "").strip().lower()
            if dedupe_key and dedupe_key in seen_keys:
                continue
            if dedupe_key:
                seen_keys.add(dedupe_key)
            item["kind"] = "set"
            if scope == "shared_scene" or obj_path.startswith("refs/scenes/"):
                item["category"] = "scenes"
                item["source_scope"] = "shared_scene"
            else:
                item.setdefault("category", "sets")
                item["source_scope"] = "channel_set"
            merged.append(item)
    merged.sort(key=lambda x: str(x.get("modified_time") or ""), reverse=True)
    return merged


ChannelStore = ChannelGCSStore
