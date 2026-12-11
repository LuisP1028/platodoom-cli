"""
platodoom/channels.py — Channel Pack Domain Store, Sticky Render Profile Registry,
Audio Validation, Locked `knightcore` Visual Bible, and Google Drive Episode Store.

Pure Python standard-library runtime composing `platodoom.films.FilmsDriveClient`
without mutating Spec 877's 4-folder `ensure_reference_folders()` invariant.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import random
import re
import secrets
import shutil
import struct
import subprocess
import tempfile
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union
import urllib.parse

from platodoom.config import atomic_write_json, load_user_config, resolve_platodoom_home, save_user_config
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
MAX_EPISODE_CLIPS: int = 24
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
VALID_CLIP_NUM_FRAMES: Tuple[int, ...] = (56, 73, 90, 107, 124)
FAST_MONTAGE_NUM_FRAMES: Tuple[int, ...] = (107, 124)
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

MIN_TARGET_KNIGHT_COUNT: int = 1
MAX_TARGET_KNIGHT_COUNT: int = MAX_REFS_PER_CLIP
DEFAULT_TARGET_KNIGHT_COUNT: int = 2
KNIGHTCORE_STYLE_BIBLE_VERSION: str = "6.0.0-theatrics-styles"
MAX_ROLLING_HISTORY_ENTRIES: int = 30
MAX_ROLLING_HISTORY_INJECTED: int = 10
MAX_ROLLING_HISTORY_BYTES: int = 256 * 1024
VALID_STYLE_RETENTION_MARKERS: Tuple[str, ...] = ("fully_preserved", "partially_preserved")
VALID_LOCATION_CATEGORIES: Tuple[str, ...] = ("hangouts", "formal", "historical_wild", "urban_nostalgic", "custom")
VALID_ACTION_SOURCES: Tuple[str, ...] = ("writer", "seed_bank", "custom")
VALID_LOCATION_SOURCES: Tuple[str, ...] = ("writer", "location_bank", "set_ref", "custom")
_logger = logging.getLogger("platodoom.channels")

VALID_DIALOGUE_MODES: Tuple[str, ...] = ("non_verbal_only", "dialogue_allowed")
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

DEFAULT_RENDER_PROFILE_ID: str = "realism_30step"
DEFAULT_COMPILER_BACKEND: str = "agy-local"
VALID_COMPILER_BACKENDS: Tuple[str, ...] = ("agy-local", "qwen3.8-27b", "gemini")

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
        "sampler": "res_multistep",
        "scheduler": "beta",
        "custom_sigmas": None,
        "eta_a100_bf16": "~8-9 min/clip",
        "is_default": True,
    },
    "base_30step": {
        "profile_id": "base_30step",
        "display_label": "30-Step Base MiniMax-H3 (No LoRA / Stylized)",
        "short_label": "30-Step Base (No LoRA)",
        "workflow_mode": "final_30step_base",
        "backing_notebook": "notebooks/MiniMax_H3_Episode_Engine.ipynb",
        "notebook_name": "MiniMax_H3_Episode_Engine.ipynb",
        "lora_repo": "",
        "lora_filename": "",
        "use_realism_lora": False,
        "realism_lora_strength": 0.0,
        "realism_trigger_token": "",
        "steps": 30,
        "sampler": "res_multistep",
        "scheduler": "beta",
        "custom_sigmas": None,
        "eta_a100_bf16": "~8-9 min/clip",
        "is_default": False,
    },
    "turbo_8step": {
        "profile_id": "turbo_8step",
        "display_label": "8-Step Turbo v1.1 LoRA (Fast Draft)",
        "short_label": "8-Step Turbo LoRA",
        "workflow_mode": "draft_turbo_8step",
        "backing_notebook": "notebooks/MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "notebook_name": "MiniMax_H3_Prompt_Lab_Turbo8.ipynb",
        "lora_repo": "lightx2v/Minimax-h3-Turbo",
        "lora_filename": "minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors",
        "use_realism_lora": False,
        "realism_lora_strength": 0.0,
        "realism_trigger_token": "",
        "steps": 8,
        "sampler": "euler",
        "scheduler": "simple",
        "shift_video": 6.0,
        "shift_audio": 3.0,
        "custom_sigmas": None,
        "eta_a100_bf16": "~45s/clip",
        "is_default": False,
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
    "final_30step_base": "base_30step",
    "base": "base_30step",
    "30step_base": "base_30step",
    "no_lora": "base_30step",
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
    "final_30step_base": "base_30step",
    "final_30step": "realism_30step",
    "final_20step": "realism_30step",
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

KNIGHTCORE_DEFAULT_THEATRICS: str = (
    "# Knightcore Theatrics\n\n"
    "- **Core Vibe:** \"Two friends joshin' around\" — deadpan everyday mischief, gremlin energy, and casual cartoonish escalation in the spirit of early YouTube, Adult Swim, and Looney Tunes skits (never tough-guy action-movie stunts or parking-lot stranger brawls).\n"
    "- **Character Dynamics:** Either solo `<Subject 1>` deeply committed to absurd gremlin errands or mischief, or `<Subject 1>` and `<Subject 2>` messing with each other on equal footing as chaotic peers and frenemies.\n"
    "- **Pacing & Payoff:** Crisp 1–2 beat visual arcs readable in 5–7 seconds with zero spoken dialogue required — mundane recognizable setup -> sudden absurd escalation, panicked flight, or deadpan instant return to normal.\n"
    "- **Motion & Physics:** Rapid, snappy actor movements with ragdoll physics during forceful contact.\n"
    "- **Sound:** Raw environmental ambience and punchy diegetic physical sound."
)

KNIGHTCORE_DEFAULT_AESTHETIC_VIBE: str = KNIGHTCORE_DEFAULT_THEATRICS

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


def load_channel_theatrics_markdown(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Union[str, Path]] = None,
) -> str:
    """
    Loads any channel's `theatrics.md` markdown document with clean legacy `aesthetics.md` fallback:
      1. Explicit `theatrics_markdown` in `channel_manifest` if populated.
      2. Repo-local `channels/<channel_id>/theatrics.md` file if present.
      3. Explicit legacy `aesthetics_markdown` in `channel_manifest` if populated.
      4. Repo-local legacy `channels/<channel_id>/aesthetics.md` file if present.
      5. `channel_manifest["aesthetic_vibe"]` / `style_bible["aesthetic_vibe"]`.
      6. Default channel theatrics markdown.
    """
    cid = validate_channel_id(channel_id)
    if isinstance(channel_manifest, Mapping):
        th_val = str(channel_manifest.get("theatrics_markdown") or "").strip()
        if th_val:
            return th_val
    base_dir = Path(repo_dir) if repo_dir is not None else Path(__file__).resolve().parent.parent
    local_theatrics = base_dir / "channels" / cid / "theatrics.md"
    if local_theatrics.is_file():
        try:
            text = local_theatrics.read_text(encoding="utf-8").strip()
            if text:
                return text
        except OSError:
            pass
    if isinstance(channel_manifest, Mapping):
        md_val = str(channel_manifest.get("aesthetics_markdown") or "").strip()
        if md_val and "at double speed with heavy motion blur" not in md_val.lower():
            return md_val
    local_legacy = base_dir / "channels" / cid / "aesthetics.md"
    if local_legacy.is_file():
        try:
            text = local_legacy.read_text(encoding="utf-8").strip()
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
        return KNIGHTCORE_DEFAULT_THEATRICS
    return (
        f"# {cid} Theatrics\n\n"
        "- **Core Vibe:** Grounded physical character bits with clear setup and comedic payoff.\n"
        "- **Motion & Physics:** Continuous physical movement with natural momentum and clear action readability.\n"
        "- **Sound:** Diegetic environmental ambience and physical impact sound matched to visible action."
    )


def load_channel_aesthetics_markdown(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    channel_manifest: Optional[Mapping[str, Any]] = None,
    repo_dir: Optional[Union[str, Path]] = None,
) -> str:
    """Backward-compatible alias for `load_channel_theatrics_markdown`."""
    return load_channel_theatrics_markdown(
        channel_id,
        channel_manifest=channel_manifest,
        repo_dir=repo_dir,
    )


KNIGHTCORE_DEFAULT_STYLE_BIBLE: Dict[str, Any] = {
    "version": KNIGHTCORE_STYLE_BIBLE_VERSION,
    "aesthetic_vibe": KNIGHTCORE_DEFAULT_THEATRICS,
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
# `knightcore` v6 Golden Action Seed Bank (10 Location-Open Comedic Premises)
# ---------------------------------------------------------------------------
KNIGHTCORE_DEFAULT_SEED_BANK: List[Dict[str, Any]] = [
    {
        "id": "kc-seed-01-poker-rpg",
        "title": "Poker Table Rocket Launcher",
        "tag": "flagship",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Two friends playing poker at a table -> Subject 1 pulls an RPG from under the table "
            "and shoots a rocket missile across the table at Subject 2."
        ),
    },
    {
        "id": "kc-seed-02-gokart-pizza",
        "title": "Go-Kart Pizza Delivery",
        "tag": "gremlin",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Subject 1 drives a go-kart maniacally, holding a stack of pizza boxes in one hand "
            "and steering with the other."
        ),
    },
    {
        "id": "kc-seed-03-spraypaint-getaway",
        "title": "Spraypaint Getaway",
        "tag": "gremlin",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Subject 1 is spraypainting a wall and is caught by Subject 2; Subject 1 frantically "
            "runs away."
        ),
    },
    {
        "id": "kc-seed-04-dumpster-snack",
        "title": "Dumpster Gremlin Snack",
        "tag": "gremlin",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Subject 1 peeks their head out of a dumpster, looks around, and jumps out of the "
            "dumpster with a food item in hand, walking away eating it."
        ),
    },
    {
        "id": "kc-seed-05-hostile-stock-takeover",
        "title": "Hostile Stock Takeover",
        "tag": "escalation",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Subject 1 is trading stocks on a computer; Subject 2 walks in, slams a chair on "
            "Subject 1, and begins trading on the same computer."
        ),
    },
    {
        "id": "kc-seed-06-traffic-cone-heist",
        "title": "Traffic Cone Heist",
        "tag": "gremlin",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Subject 1 is frantically trying to stuff a bright orange traffic cone into a tiny "
            "backpack; Subject 2 walks up and points accusingly, and Subject 1 bolts away at full "
            "sprint still clutching the cone."
        ),
    },
    {
        "id": "kc-seed-07-lawnmower-laptop",
        "title": "Lawnmower Laptop Commute",
        "tag": "gremlin",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Subject 1 speeds past maniacally on a riding lawnmower, steering wildly with one hand "
            "while casually typing on an open laptop balanced in the other."
        ),
    },
    {
        "id": "kc-seed-08-vending-machine-gremlin",
        "title": "Vending Machine Gremlin",
        "tag": "gremlin",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Subject 1 looks around nervously, violently shakes a vending machine until snacks pour "
            "out the bottom, scoops an armful off the ground, and scurries away hunched over."
        ),
    },
    {
        "id": "kc-seed-09-tuba-ambush",
        "title": "Tuba Ambush",
        "tag": "escalation",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Subject 1 is peacefully sitting and reading a newspaper; Subject 2 creeps up directly "
            "behind them with a giant brass tuba and blasts it right at the back of Subject 1's "
            "head, sending Subject 1 leaping out of their seat as the paper flies everywhere."
        ),
    },
    {
        "id": "kc-seed-10-leaf-blower-sabotage",
        "title": "Leaf Blower Sabotage",
        "tag": "escalation",
        "enabled": True,
        "pinned_assets": [],
        "text": (
            "Subject 1 is carefully balancing a tall tower of paper cups on a table; Subject 2 "
            "casually walks up with a leaf blower, blasts the entire tower flying into the air, "
            "lowers the blower, and calmly walks away."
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
_LEGACY_V5_TEXT_BY_ID: Dict[str, str] = {
    "kc-seed-01-poker-rpg": "Two friends playing poker in a basement -> Subject 1 pulls an RPG from under the table and shoots a rocket missile across the table at Subject 2.",
    "kc-seed-02-bar-fist-break": "Dive bar confrontation -> a patron swings a punch at Subject 1, who grabs him and throws him sliding across a bar table.",
    "kc-seed-03-pool-flamethrower-grill": "Backyard cookout -> Subject 1 lights a small charcoal grill by firing a stream of fire from a flamethrower straight into it.",
    "kc-seed-04-backyard-trebuchet-keg": "Suburban backyard -> Subject 1 and Subject 2 release a wooden catapult that launches a beer keg flying through a backyard shed wall.",
    "kc-seed-05-waffle-house-booth-flip": "2am diner booth -> Subject 1 grabs the edge of the diner table with both hands and flips the whole table upside down.",
    "kc-seed-06-bowling-battering-ram": "Bowling alley -> Subject 1 swings a bowling ball whose thumb-hole sticks, pulling Subject 1 sliding down the lane into the pins.",
    "kc-seed-07-parking-lot-bat-splinter": "Night parking lot -> a stranger swings a wooden baseball bat against Subject 1's raised arm, and the bat snaps in half on impact.",
    "kc-seed-08-strip-mall-taser-ragdoll": "Strip-mall parking lot -> a sprinting security guard tries to shoulder-tackle Subject 1 and bounces backward onto the pavement.",
    "kc-seed-09-corner-store-bottle-smash": "2am convenience store -> Subject 1 shoves a lunging troublemaker sideways into a counter slushie machine, knocking it over.",
    "kc-seed-10-linebacker-houseparty-bounce": "House party living room -> a charging party guest bounces off Subject 1 and falls backward onto a folding table, breaking it in half.",
    "kc-seed-11-culdesac-dirtbike-joust": "Suburban cul-de-sac -> Subject 1 sprints pushing Subject 2 inside a shopping cart off the curb straight into a tall hedge.",
    "kc-seed-12-garage-roof-table-drop": "Suburban driveway -> Subject 1 jumps off a low garage roof straight onto a folding table below, smashing it flat.",
    "kc-seed-13-parking-lot-cart-joust": "Supermarket parking lot -> Subject 1 pushes Subject 2 in a shopping cart at full sprint straight through a stack of soda cases.",
    "kc-seed-14-golf-cart-pool-ramp": "Suburban backyard -> Subject 1 drives a golf cart up a wooden ramp and launches it airborne straight into an above-ground swimming pool.",
    "kc-seed-15-drive-thru-coupon-mace": "Fast-food drive-thru lane -> leaning out the car window, Subject 1 fires a pressurized air cannon straight through the drive-thru window.",
    "kc-seed-16-nightclub-wand-bouncer-brawl": "Nightclub entrance -> a lunging bouncer gets shoved sideways by Subject 1 into a row of velvet-rope stanchions, knocking them down.",
    "kc-seed-17-slushie-broadsword-brawl": "Convenience store aisle -> Subject 1 and Subject 2 yank opposite ends of a snack bag and pull a metal chip rack down between them.",
    "kc-seed-18-parking-spot-flail-showdown": "Strip-mall parking lot -> guarding an open parking space, Subject 1 heaves a shopping cart into a line of traffic cones.",
}
_V6_DEFAULT_SEED_IDS: frozenset[str] = frozenset(s["id"] for s in KNIGHTCORE_DEFAULT_SEED_BANK)
_V5_DEFAULT_SEED_IDS: frozenset[str] = frozenset(_LEGACY_V5_TEXT_BY_ID.keys())
_V3_DEFAULT_SEED_IDS: frozenset[str] = _V6_DEFAULT_SEED_IDS
_V6_DEFAULT_TEXT_BY_ID: Dict[str, str] = {s["id"]: s["text"] for s in KNIGHTCORE_DEFAULT_SEED_BANK}
_LEGACY_V1_TO_V5_DEFAULT_SEED_IDS: frozenset[str] = _LEGACY_V2_DEFAULT_SEED_IDS | _V5_DEFAULT_SEED_IDS
_LEGACY_ONLY_DEFAULT_SEED_IDS: frozenset[str] = _LEGACY_V1_TO_V5_DEFAULT_SEED_IDS - _V6_DEFAULT_SEED_IDS
_LEGACY_V2_ONLY_SEED_IDS: frozenset[str] = _LEGACY_ONLY_DEFAULT_SEED_IDS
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
    "playing poker in a basement ->",
)

# ---------------------------------------------------------------------------
# `knightcore` Golden Location Bank (16 Pure Single-Identity Locations)
# ---------------------------------------------------------------------------
KNIGHTCORE_DEFAULT_LOCATIONS: List[Dict[str, Any]] = [
    {
        "id": "kc-loc-01-wood-basement",
        "label": "Wood-Paneled Basement Hangout",
        "category": "hangouts",
        "enabled": True,
        "text": "Cluttered wood-paneled basement with a worn couch, folding table, tangled cords, and a harsh overhead ceiling light.",
    },
    {
        "id": "kc-loc-02-messy-home-office",
        "label": "Messy Home Office",
        "category": "hangouts",
        "enabled": True,
        "text": "Cramped bedroom office packed with a glowing computer desk, swivel chairs, cluttered shelves, and posters taped to the wall.",
    },
    {
        "id": "kc-loc-03-cafe",
        "label": "Neighborhood Cafe",
        "category": "hangouts",
        "enabled": True,
        "text": "A quiet neighborhood cafe with small tables, counter, and window light.",
    },
    {
        "id": "kc-loc-04-late-night-diner",
        "label": "Late-Night Diner",
        "category": "hangouts",
        "enabled": True,
        "text": "A diner late at night with vinyl booths, counter stools, and overhead fluorescent light.",
    },
    {
        "id": "kc-loc-05-wooden-courtroom",
        "label": "Formal Wooden Courtroom",
        "category": "formal",
        "enabled": True,
        "text": "A formal wooden courtroom with a judge's bench, wooden railings, and spectators watching.",
    },
    {
        "id": "kc-loc-06-upscale-restaurant",
        "label": "Fancy Upscale Restaurant",
        "category": "formal",
        "enabled": True,
        "text": "A fancy upscale restaurant with white tablecloths, crystal glassware, and chandeliers.",
    },
    {
        "id": "kc-loc-07-art-museum",
        "label": "Quiet Art Museum Gallery",
        "category": "formal",
        "enabled": True,
        "text": "A quiet art museum gallery with polished floors, framed paintings, and velvet ropes.",
    },
    {
        "id": "kc-loc-08-corporate-boardroom",
        "label": "Glass Corporate Boardroom",
        "category": "formal",
        "enabled": True,
        "text": "A glass-walled corporate boardroom with a long conference table overlooking a city skyline.",
    },
    {
        "id": "kc-loc-09-stone-castle",
        "label": "Old Stone Castle",
        "category": "historical_wild",
        "enabled": True,
        "text": "Inside an old stone castle hall with rough masonry walls, stone arches, and iron sconces.",
    },
    {
        "id": "kc-loc-10-pirate-ship",
        "label": "Pirate Ship Deck",
        "category": "historical_wild",
        "enabled": True,
        "text": "The wooden deck of a pirate ship out at sea with rigging, coiled ropes, and open water.",
    },
    {
        "id": "kc-loc-11-submarine-control",
        "label": "Submarine Control Room",
        "category": "historical_wild",
        "enabled": True,
        "text": "Inside a cramped submarine control room covered in gauges, valves, and overhead pipes.",
    },
    {
        "id": "kc-loc-12-mountaintop-temple",
        "label": "Mountaintop Stone Temple",
        "category": "historical_wild",
        "enabled": True,
        "text": "A misty stone temple courtyard on a mountaintop with weathered stone steps and open sky.",
    },
    {
        "id": "kc-loc-13-snowy-forest",
        "label": "Snowy Pine Forest Clearing",
        "category": "historical_wild",
        "enabled": True,
        "text": "A snowy pine forest clearing at twilight surrounded by tall snow-dusted evergreens.",
    },
    {
        "id": "kc-loc-14-nyc-subway",
        "label": "Packed NYC Subway Car",
        "category": "urban_nostalgic",
        "enabled": True,
        "text": "A New York City subway car packed with standing commuters holding metal poles.",
    },
    {
        "id": "kc-loc-15-times-square",
        "label": "Times Square Crosswalk",
        "category": "urban_nostalgic",
        "enabled": True,
        "text": "A blinding neon Times Square crosswalk packed with pedestrians at night.",
    },
    {
        "id": "kc-loc-16-90s-arcade",
        "label": "1990s Indoor Arcade",
        "category": "urban_nostalgic",
        "enabled": True,
        "text": "A glowing 1990s indoor arcade packed with humming CRT cabinets and patterned carpet.",
    },
]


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
        elif decoded.startswith(("refs/", "channels/", "studio_assets/", "feeds/", "queue/", "submissions/")):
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
    """Returns a deep copy of the `knightcore` 6.0.0-theatrics-styles guide."""
    return copy.deepcopy(KNIGHTCORE_DEFAULT_STYLE_BIBLE)


def get_knightcore_music_mix_defaults() -> Dict[str, Any]:
    """Returns a deep copy of the `knightcore` continuous music-bed mixing defaults."""
    return copy.deepcopy(KNIGHTCORE_MUSIC_MIX_DEFAULTS)


def get_default_knightcore_seed_bank() -> List[Dict[str, Any]]:
    """Returns a deep copy of the 10 `knightcore` v6 Golden Action Seeds."""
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


def _is_legacy_v1_to_v5_seed_entry(item: Mapping[str, Any]) -> bool:
    sid = str(item.get("id") or "").strip()
    text = str(item.get("text") or "").strip()
    if sid in _LEGACY_V5_TEXT_BY_ID and text == _LEGACY_V5_TEXT_BY_ID[sid]:
        return True
    if sid == "kc-seed-01-poker-rpg" and "in a basement" in text.lower():
        return True
    if sid in _LEGACY_ONLY_DEFAULT_SEED_IDS and (_has_legacy_seed_marker(text) or len(text) < 25):
        return True
    if sid in _V6_DEFAULT_SEED_IDS and text != _V6_DEFAULT_TEXT_BY_ID[sid] and _has_legacy_seed_marker(text):
        return True
    return False


def upgrade_legacy_seed_bank(
    raw_seeds: Any,
    *,
    from_version: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], bool]:
    """
    Upgrades persisted v1–v5 `knightcore` Seed Banks cleanly to v6 (`6.0.0-theatrics-styles`):
      - Preserves intentionally emptied `[]` verbatim (`([], False)`).
      - Detects legacy v1–v5 default IDs and legacy texts (including legacy `kc-seed-01-poker-rpg`
        with `"in a basement"` and removed v5 seeds) even when `from_version` is omitted.
      - Replaces legacy default seeds with the 10 v6 Golden Action Seeds while preserving:
        1. User-customized text/title on a default ID if it is not a known legacy text/marker.
        2. Surviving `enabled` boolean flags and `pinned_assets` lists on matching default IDs.
        3. All user-authored custom seeds (`id` outside legacy/v6 default ID sets, or user-customized
           entries on removed legacy IDs).
    """
    if raw_seeds is None or not isinstance(raw_seeds, (list, tuple)):
        return get_default_knightcore_seed_bank(), True
    if len(raw_seeds) == 0:
        return [], False
    try:
        normalized = normalize_seed_bank(raw_seeds, allow_empty=True)
    except FilmsValidationError:
        return get_default_knightcore_seed_bank(), True

    has_legacy_entry = any(_is_legacy_v1_to_v5_seed_entry(s) for s in normalized)
    has_legacy_only_id = any(s["id"] in _LEGACY_ONLY_DEFAULT_SEED_IDS for s in normalized)
    has_any_default_id = any(
        s["id"] in _LEGACY_V1_TO_V5_DEFAULT_SEED_IDS or s["id"] in _V6_DEFAULT_SEED_IDS
        for s in normalized
    )

    if from_version == KNIGHTCORE_STYLE_BIBLE_VERSION:
        if not has_legacy_entry and not has_legacy_only_id:
            return normalized, False
    elif from_version is None:
        if not has_legacy_entry:
            return normalized, False
    else:
        if not has_any_default_id:
            return normalized, False
        if not has_legacy_entry and not has_legacy_only_id:
            present_v6_ids = {s["id"] for s in normalized if s["id"] in _V6_DEFAULT_SEED_IDS}
            if present_v6_ids == _V6_DEFAULT_SEED_IDS:
                return normalized, False

    existing_by_id: Dict[str, Dict[str, Any]] = {s["id"]: s for s in normalized}
    custom_seeds: List[Dict[str, Any]] = []
    for s in normalized:
        sid = s["id"]
        if sid in _V6_DEFAULT_SEED_IDS:
            continue
        if sid in _LEGACY_ONLY_DEFAULT_SEED_IDS:
            # Preserve removed default ID ONLY if user actively customized its text away from v5/legacy markers
            text = str(s.get("text") or "").strip()
            v5_orig = _LEGACY_V5_TEXT_BY_ID.get(sid)
            if text and text != v5_orig and not _has_legacy_seed_marker(text) and len(text) >= 25:
                custom_seeds.append(copy.deepcopy(s))
            continue
        custom_seeds.append(copy.deepcopy(s))

    v6_defaults = get_default_knightcore_seed_bank()
    for item in v6_defaults:
        prev = existing_by_id.get(item["id"])
        if prev is not None:
            item["enabled"] = bool(prev.get("enabled", True))
            item["pinned_assets"] = _normalize_pinned_assets(prev.get("pinned_assets"))
            prev_text = str(prev.get("text") or "").strip()
            if (
                prev_text
                and prev_text != item["text"]
                and not _is_legacy_v1_to_v5_seed_entry(prev)
                and not _has_legacy_seed_marker(prev_text)
                and len(prev_text) >= 25
            ):
                item["text"] = prev_text
                if str(prev.get("title") or "").strip():
                    item["title"] = str(prev["title"]).strip()
    result = [*v6_defaults, *custom_seeds]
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


def _draw_random_from_pool(
    enabled_items: Sequence[Mapping[str, Any]],
    *,
    last_id: Optional[str] = None,
    avoid_ids: Sequence[str] = (),
    rng: Optional[Any] = None,
) -> Dict[str, Any]:
    """Draws 1 item from pre-validated `enabled_items`, avoiding `last_id` and `avoid_ids` when possible."""
    avoid_set = {str(x).strip() for x in (avoid_ids or ()) if str(x).strip()}
    last_str = str(last_id or "").strip()
    if last_str:
        avoid_set.add(last_str)
    preferred = [item for item in enabled_items if str(item.get("id") or "") not in avoid_set]
    if preferred:
        candidates = preferred
    elif last_str and len(enabled_items) >= 2:
        non_last = [item for item in enabled_items if str(item.get("id") or "") != last_str]
        candidates = non_last or list(enabled_items)
    else:
        candidates = list(enabled_items)
    chosen = rng.choice(candidates) if rng is not None else secrets.choice(candidates)
    return copy.deepcopy(dict(chosen))


def _draw_distinct_from_pool(
    enabled_items: Sequence[Mapping[str, Any]],
    count: int,
    *,
    avoid_ids: Sequence[str] = (),
    rng: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Draws `count` items from pre-validated `enabled_items`, minimizing repeats and avoiding adjacent duplicates."""
    target_n = max(0, int(count))
    if not enabled_items or target_n <= 0:
        return []
    avoid_set = {str(x).strip() for x in (avoid_ids or ()) if str(x).strip()}
    preferred = [copy.deepcopy(dict(item)) for item in enabled_items if str(item.get("id") or "") not in avoid_set]
    pool = list(preferred) if len(preferred) >= target_n else [copy.deepcopy(dict(item)) for item in enabled_items]
    selected: List[Dict[str, Any]] = []
    while len(selected) < target_n:
        if not pool:
            pool = [copy.deepcopy(dict(item)) for item in enabled_items]
        candidates = pool
        if len(enabled_items) >= 2 and selected:
            prev_id = selected[-1].get("id")
            non_adjacent = [item for item in pool if item.get("id") != prev_id]
            if non_adjacent:
                candidates = non_adjacent
            else:
                pool = [copy.deepcopy(dict(item)) for item in enabled_items]
                non_adjacent = [item for item in pool if item.get("id") != prev_id]
                if non_adjacent:
                    candidates = non_adjacent
        pick = rng.choice(candidates) if rng is not None else secrets.choice(candidates)
        selected.append(copy.deepcopy(dict(pick)))
        pool = [item for item in pool if item.get("id") != pick.get("id")]
    return selected


# ---------------------------------------------------------------------------
# Per-Channel Golden Location Bank (`locations`)
# ---------------------------------------------------------------------------
def get_default_knightcore_locations() -> List[Dict[str, Any]]:
    """Returns a deep copy of the 16 pure single-identity `knightcore` starter locations."""
    return copy.deepcopy(KNIGHTCORE_DEFAULT_LOCATIONS)


def normalize_locations(
    raw_locations: Any,
    *,
    allow_empty: bool = True,
) -> List[Dict[str, Any]]:
    """Validates and normalizes a channel's Golden Location Bank (`{id, label, category, enabled, text}`)."""
    if not isinstance(raw_locations, (list, tuple)):
        raise FilmsValidationError(
            "INVALID_LOCATION",
            "locations must be a list of location objects.",
            status_code=400,
        )
    out: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(raw_locations):
        if not isinstance(item, Mapping):
            raise FilmsValidationError(
                "INVALID_LOCATION",
                f"Location entry #{idx + 1} must be a JSON object.",
                status_code=400,
            )
        text = str(item.get("text") or "").strip()
        if not text:
            raise FilmsValidationError(
                "INVALID_LOCATION",
                f"Location entry #{idx + 1} requires non-empty `text`.",
                status_code=400,
            )
        raw_id = str(item.get("id") or "").strip()
        lid = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_id).strip("-") if raw_id else ""
        if not lid or lid in seen_ids:
            lid = f"loc_{secrets.token_hex(4)}"
            while lid in seen_ids:
                lid = f"loc_{secrets.token_hex(4)}"
        seen_ids.add(lid)

        label = str(item.get("label") or item.get("title") or "").strip()
        if not label:
            label = text[:48].rstrip(" -.,;:") + ("..." if len(text) > 48 else "")
        category = str(item.get("category") or "custom").strip().lower() or "custom"
        enabled = bool(item.get("enabled", True))
        out.append(
            {
                "id": lid,
                "label": label,
                "category": category,
                "enabled": enabled,
                "text": text,
            }
        )

    if not allow_empty and len(out) == 0:
        raise FilmsValidationError(
            "EMPTY_LOCATION_BANK",
            "Location Bank cannot be empty.",
            status_code=400,
        )
    return out


def apply_locations_action(
    locations: Sequence[Mapping[str, Any]],
    action: str,
    payload: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Pure local CRUD over a channel's Golden Location Bank (`< 1 ms`, 0 LLM/network calls).
    Actions: `add`, `update`, `toggle`, `delete`, `reset_defaults`, `replace`.
    """
    act = str(action or "").strip().lower()
    data = payload if isinstance(payload, Mapping) else {}
    current = normalize_locations(list(locations or []), allow_empty=True)

    if act == "reset_defaults":
        return get_default_knightcore_locations()

    if act == "replace":
        raw_list = data.get("locations") if "locations" in data else data.get("location_bank")
        return normalize_locations(raw_list, allow_empty=True)

    if act == "add":
        text = str(data.get("text") or "").strip()
        if not text:
            raise FilmsValidationError(
                "INVALID_LOCATION",
                "Adding a location requires non-empty `text`.",
                status_code=400,
            )
        existing_ids = {loc["id"] for loc in current}
        raw_id = str(data.get("id") or "").strip()
        lid = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_id).strip("-") if raw_id else ""
        if not lid or lid in existing_ids:
            lid = f"loc_{secrets.token_hex(4)}"
            while lid in existing_ids:
                lid = f"loc_{secrets.token_hex(4)}"
        label = str(data.get("label") or data.get("title") or "").strip()
        if not label:
            label = text[:48].rstrip(" -.,;:") + ("..." if len(text) > 48 else "")
        category = str(data.get("category") or "custom").strip().lower() or "custom"
        enabled = bool(data.get("enabled", True))
        new_entry = {
            "id": lid,
            "label": label,
            "category": category,
            "enabled": enabled,
            "text": text,
        }
        return [new_entry, *current]

    if act in ("update", "toggle", "delete"):
        target_id = str(data.get("id") or "").strip()
        if not target_id:
            raise FilmsValidationError(
                "INVALID_LOCATION",
                f"Location action '{act}' requires a location `id`.",
                status_code=400,
            )
        target_idx = next((i for i, loc in enumerate(current) if loc["id"] == target_id), None)
        if target_idx is None:
            raise FilmsValidationError(
                "LOCATION_NOT_FOUND",
                f"Location '{target_id}' was not found in the Location Bank.",
                status_code=404,
                details={"location_id": target_id},
            )
        if act == "delete":
            return [loc for i, loc in enumerate(current) if i != target_idx]
        target = copy.deepcopy(current[target_idx])
        if act == "toggle":
            if "enabled" in data and data.get("enabled") is not None:
                target["enabled"] = bool(data["enabled"])
            else:
                target["enabled"] = not bool(target["enabled"])
        else:  # update
            if "text" in data:
                new_text = str(data.get("text") or "").strip()
                if not new_text:
                    raise FilmsValidationError(
                        "INVALID_LOCATION",
                        "Updated location `text` cannot be empty.",
                        status_code=400,
                    )
                target["text"] = new_text
            if ("label" in data and data.get("label") is not None) or ("title" in data and data.get("title") is not None):
                new_label = str(data.get("label") if data.get("label") is not None else data.get("title") or "").strip()
                if new_label:
                    target["label"] = new_label
            if "category" in data and data.get("category") is not None:
                new_cat = str(data.get("category") or "").strip().lower()
                if new_cat:
                    target["category"] = new_cat
            if "enabled" in data and data.get("enabled") is not None:
                target["enabled"] = bool(data["enabled"])
        current[target_idx] = target
        return current

    raise FilmsValidationError(
        "INVALID_LOCATION",
        f"Unsupported location action '{action}'. Use add, update, toggle, delete, reset_defaults, or replace.",
        status_code=400,
    )


def draw_random_location(
    locations: Sequence[Mapping[str, Any]],
    *,
    last_location_id: Optional[str] = None,
    avoid_location_ids: Sequence[str] = (),
    rng: Optional[Any] = None,
) -> Dict[str, Any]:
    """Draws 1 enabled location locally in memory (`< 10 ms`), avoiding recent IDs when possible."""
    enabled = [
        copy.deepcopy(dict(loc))
        for loc in (locations or [])
        if isinstance(loc, Mapping) and bool(loc.get("enabled", True)) and str(loc.get("text") or "").strip()
    ]
    if not enabled:
        raise FilmsValidationError(
            "EMPTY_LOCATION_BANK",
            "Location Bank has 0 enabled locations. Enable or add a location first.",
            status_code=400,
            details={"enabled_count": 0},
        )
    chosen = _draw_random_from_pool(
        enabled,
        last_id=last_location_id,
        avoid_ids=avoid_location_ids,
        rng=rng,
    )
    return {
        "location": chosen,
        "enabled_count": len(enabled),
    }


def draw_distinct_locations(
    locations: Sequence[Mapping[str, Any]],
    count: int,
    *,
    avoid_location_ids: Sequence[str] = (),
    rng: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Draws `count` distinct enabled locations locally in memory (`< 10 ms`, 0 LLM tokens)."""
    enabled = [
        copy.deepcopy(dict(loc))
        for loc in (locations or [])
        if isinstance(loc, Mapping) and bool(loc.get("enabled", True)) and str(loc.get("text") or "").strip()
    ]
    if not enabled:
        raise FilmsValidationError(
            "EMPTY_LOCATION_BANK",
            "Location Bank has 0 enabled locations. Enable or add locations first.",
            status_code=400,
            details={"enabled_count": 0},
        )
    return _draw_distinct_from_pool(
        enabled,
        count,
        avoid_ids=avoid_location_ids,
        rng=rng,
    )


# ---------------------------------------------------------------------------
# Visual Stylization Bank (`styles/*.md`) & Stage 0 Style/Profile Resolution
# ---------------------------------------------------------------------------
_BUILTIN_STYLE_ORDER: Tuple[str, ...] = ("photorealistic", "ps2", "claymation")
BUILTIN_STYLE_IDS: frozenset[str] = frozenset(_BUILTIN_STYLE_ORDER)


def _parse_style_markdown(raw_text: str, *, fallback_id: str = "") -> Dict[str, Any]:
    text = str(raw_text or "").strip()
    if not text.startswith("---"):
        raise FilmsValidationError(
            "INVALID_STYLE",
            f"Style file '{fallback_id}' must start with YAML-like frontmatter ('---').",
            status_code=400,
        )
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise FilmsValidationError(
            "INVALID_STYLE",
            f"Style file '{fallback_id}' has unterminated frontmatter.",
            status_code=400,
        )
    frontmatter_raw = parts[1]
    body_raw = " ".join(parts[2].strip().split()).strip()
    meta: Dict[str, str] = {}
    for line in frontmatter_raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        k, v = stripped.split(":", 1)
        meta[k.strip().lower()] = v.strip()

    sid = str(meta.get("id") or fallback_id).strip().lower()
    label = str(meta.get("label") or sid).strip()
    raw_enabled = str(meta.get("enabled") or "true").strip().lower()
    enabled = raw_enabled not in ("false", "0", "no", "off")
    raw_profiles = str(meta.get("compatible_render_profiles") or "").strip().strip("[]")
    profiles = [p.strip().strip("\"'") for p in raw_profiles.split(",") if p.strip().strip("\"'")]
    marker = str(meta.get("person_retention_marker") or "partially_preserved").strip().lower()
    return normalize_styles_bank(
        [
            {
                "id": sid,
                "label": label,
                "enabled": enabled,
                "style_opening": body_raw,
                "compatible_render_profiles": profiles,
                "person_retention_marker": marker,
                "builtin": True,
            }
        ],
        allow_empty=False,
    )[0]


def load_default_styles_bank(
    *,
    repo_dir: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """Loads shared default visual styles from `styles/*.md` in deterministic order (`< 10 ms`)."""
    base_dir = Path(repo_dir) if repo_dir is not None else Path(__file__).resolve().parent.parent
    styles_dir = base_dir / "styles"
    if not styles_dir.is_dir():
        return []
    parsed_by_id: Dict[str, Dict[str, Any]] = {}
    for md_path in sorted(styles_dir.glob("*.md")):
        raw = md_path.read_text(encoding="utf-8")
        parsed = _parse_style_markdown(raw, fallback_id=md_path.stem.lower())
        parsed_by_id[parsed["id"]] = parsed

    ordered: List[Dict[str, Any]] = []
    for bid in _BUILTIN_STYLE_ORDER:
        if bid in parsed_by_id:
            ordered.append(parsed_by_id.pop(bid))
    for extra_id in sorted(parsed_by_id.keys()):
        ordered.append(parsed_by_id[extra_id])
    return ordered


def _normalize_compatible_profiles(raw_profiles: Any) -> List[str]:
    if isinstance(raw_profiles, str):
        items = [p.strip() for p in raw_profiles.strip("[]").split(",") if p.strip()]
    elif isinstance(raw_profiles, (list, tuple)):
        items = [str(p or "").strip() for p in raw_profiles if str(p or "").strip()]
    elif raw_profiles is None:
        items = ["base_30step", "turbo_8step"]
    else:
        raise FilmsValidationError(
            "INVALID_STYLE",
            "compatible_render_profiles must be a list of valid Ref2VA render profile IDs.",
            status_code=400,
        )
    out: List[str] = []
    for raw_p in items:
        norm = _RENDER_PROFILE_ALIASES.get(raw_p.lower())
        if norm is None or norm not in RENDER_PROFILE_REGISTRY:
            raise FilmsValidationError(
                "INVALID_STYLE",
                f"Unknown render profile '{raw_p}' in style compatible_render_profiles.",
                status_code=400,
            )
        if norm not in out:
            out.append(norm)
    if not out:
        raise FilmsValidationError(
            "INVALID_STYLE",
            "Style requires at least one compatible render profile.",
            status_code=400,
        )
    return out


def normalize_styles_bank(
    raw_styles: Any,
    *,
    allow_empty: bool = True,
) -> List[Dict[str, Any]]:
    """Validates and normalizes a list of visual styles (`id, label, enabled, style_opening, compatible_render_profiles, person_retention_marker, builtin`)."""
    if not isinstance(raw_styles, (list, tuple)):
        raise FilmsValidationError(
            "INVALID_STYLE",
            "styles must be a list of style objects.",
            status_code=400,
        )
    out: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(raw_styles):
        if not isinstance(item, Mapping):
            raise FilmsValidationError(
                "INVALID_STYLE",
                f"Style entry #{idx + 1} must be a JSON object.",
                status_code=400,
            )
        opening = " ".join(str(item.get("style_opening") or item.get("text") or "").split()).strip()
        if not opening:
            raise FilmsValidationError(
                "INVALID_STYLE",
                f"Style entry #{idx + 1} requires non-empty `style_opening`.",
                status_code=400,
            )
        raw_id = str(item.get("id") or "").strip().lower()
        sid = re.sub(r"[^a-z0-9_-]+", "_", raw_id).strip("_-") if raw_id else ""
        if not sid or sid in seen_ids:
            sid = f"style_{secrets.token_hex(4)}"
            while sid in seen_ids:
                sid = f"style_{secrets.token_hex(4)}"
        seen_ids.add(sid)

        label = str(item.get("label") or item.get("title") or sid).strip()
        if not label:
            raise FilmsValidationError(
                "INVALID_STYLE",
                f"Style '{sid}' requires a non-empty `label`.",
                status_code=400,
            )
        enabled = bool(item.get("enabled", True))
        compat_profiles = _normalize_compatible_profiles(item.get("compatible_render_profiles"))
        marker = str(item.get("person_retention_marker") or "partially_preserved").strip().lower()
        if marker not in VALID_STYLE_RETENTION_MARKERS:
            raise FilmsValidationError(
                "INVALID_STYLE",
                f"Style '{sid}' has invalid person_retention_marker '{marker}'. Choose 'fully_preserved' or 'partially_preserved'.",
                status_code=400,
            )
        builtin = bool(item.get("builtin", sid in BUILTIN_STYLE_IDS))
        out.append(
            {
                "id": sid,
                "label": label,
                "enabled": enabled,
                "style_opening": opening,
                "compatible_render_profiles": compat_profiles,
                "person_retention_marker": marker,
                "builtin": builtin,
            }
        )
    if not allow_empty and len(out) == 0:
        raise FilmsValidationError(
            "EMPTY_STYLE_BANK",
            "Style Bank cannot be empty.",
            status_code=400,
        )
    return out


def resolve_channel_styles(
    channel_state: Optional[Mapping[str, Any]] = None,
    *,
    repo_dir: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """
    Loads default styles from `styles/*.md` and applies per-channel enable/disable toggles
    and custom style additions/overrides from `channel_state['styles']`.
    """
    defaults = load_default_styles_bank(repo_dir=repo_dir)
    if not isinstance(channel_state, Mapping) or "styles" not in channel_state:
        return defaults
    raw_styles = channel_state.get("styles")
    if raw_styles is None:
        return defaults

    if isinstance(raw_styles, Mapping):
        merged = copy.deepcopy(defaults)
        by_id = {s["id"]: s for s in merged}
        for raw_key, override in raw_styles.items():
            sid = str(raw_key or "").strip().lower()
            if not sid:
                continue
            if sid in by_id:
                if isinstance(override, bool):
                    by_id[sid]["enabled"] = override
                elif isinstance(override, Mapping):
                    if "enabled" in override and override.get("enabled") is not None:
                        by_id[sid]["enabled"] = bool(override["enabled"])
                    if override.get("label"):
                        by_id[sid]["label"] = str(override["label"]).strip()
                    if override.get("style_opening"):
                        by_id[sid]["style_opening"] = " ".join(str(override["style_opening"]).split()).strip()
            elif isinstance(override, Mapping) and str(override.get("style_opening") or "").strip():
                custom = normalize_styles_bank([{**dict(override), "id": sid, "builtin": False}], allow_empty=False)[0]
                merged.append(custom)
        return merged

    if isinstance(raw_styles, (list, tuple)):
        if len(raw_styles) == 0:
            return []
        saved_norm = normalize_styles_bank(raw_styles, allow_empty=True)
        saved_by_id = {s["id"]: s for s in saved_norm}
        merged_list: List[Dict[str, Any]] = []
        seen: set[str] = set()
        for d in defaults:
            sid = d["id"]
            seen.add(sid)
            ov = saved_by_id.get(sid)
            if ov is not None:
                entry = copy.deepcopy(d)
                entry["enabled"] = bool(ov.get("enabled", True))
                merged_list.append(entry)
            else:
                merged_list.append(copy.deepcopy(d))
        for s in saved_norm:
            if s["id"] not in seen:
                custom_entry = copy.deepcopy(s)
                custom_entry["builtin"] = False
                merged_list.append(custom_entry)
                seen.add(s["id"])
        return merged_list

    return defaults


def apply_styles_action(
    styles_bank: Sequence[Mapping[str, Any]],
    action: str,
    payload: Optional[Mapping[str, Any]] = None,
    *,
    repo_dir: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """
    Pure local CRUD over a channel's Visual Stylization Bank (`< 1 ms`).
    Actions: `toggle`, `add`, `update`, `delete` (non-builtin only), `reset_defaults`, `replace`.
    """
    act = str(action or "").strip().lower()
    data = payload if isinstance(payload, Mapping) else {}
    current = normalize_styles_bank(list(styles_bank or []), allow_empty=True)

    if act == "reset_defaults":
        return load_default_styles_bank(repo_dir=repo_dir)

    if act == "replace":
        raw_list = data.get("styles") if "styles" in data else data.get("styles_bank")
        return normalize_styles_bank(raw_list, allow_empty=True)

    if act == "add":
        opening = " ".join(str(data.get("style_opening") or data.get("text") or "").split()).strip()
        if not opening:
            raise FilmsValidationError(
                "INVALID_STYLE",
                "Adding a style requires non-empty `style_opening`.",
                status_code=400,
            )
        label = str(data.get("label") or data.get("title") or "").strip()
        if not label:
            raise FilmsValidationError(
                "INVALID_STYLE",
                "Adding a style requires non-empty `label`.",
                status_code=400,
            )
        existing_ids = {s["id"] for s in current}
        raw_id = str(data.get("id") or label).strip().lower()
        sid = re.sub(r"[^a-z0-9_-]+", "_", raw_id).strip("_-")
        if not sid or sid in existing_ids:
            sid = f"style_{secrets.token_hex(4)}"
            while sid in existing_ids:
                sid = f"style_{secrets.token_hex(4)}"
        new_entry = normalize_styles_bank(
            [
                {
                    "id": sid,
                    "label": label,
                    "enabled": bool(data.get("enabled", True)),
                    "style_opening": opening,
                    "compatible_render_profiles": data.get("compatible_render_profiles"),
                    "person_retention_marker": data.get("person_retention_marker") or "partially_preserved",
                    "builtin": False,
                }
            ],
            allow_empty=False,
        )[0]
        return [*current, new_entry]

    if act in ("toggle", "update", "delete"):
        target_id = str(data.get("id") or "").strip().lower()
        if not target_id:
            raise FilmsValidationError(
                "INVALID_STYLE",
                f"Style action '{act}' requires a style `id`.",
                status_code=400,
            )
        target_idx = next((i for i, s in enumerate(current) if s["id"] == target_id), None)
        if target_idx is None:
            raise FilmsValidationError(
                "STYLE_NOT_FOUND",
                f"Style '{target_id}' was not found in the Style Bank.",
                status_code=404,
                details={"style_id": target_id},
            )
        target = copy.deepcopy(current[target_idx])
        if act == "delete":
            if bool(target.get("builtin")) or target_id in BUILTIN_STYLE_IDS:
                raise FilmsValidationError(
                    "BUILTIN_STYLE_PROTECTED",
                    f"Built-in starter style '{target_id}' cannot be deleted; disable it instead.",
                    status_code=400,
                    details={"style_id": target_id},
                )
            return [s for i, s in enumerate(current) if i != target_idx]
        if act == "toggle":
            if "enabled" in data and data.get("enabled") is not None:
                target["enabled"] = bool(data["enabled"])
            else:
                target["enabled"] = not bool(target["enabled"])
        else:  # update
            if "label" in data and data.get("label") is not None:
                new_lbl = str(data.get("label") or "").strip()
                if not new_lbl:
                    raise FilmsValidationError("INVALID_STYLE", "Updated style `label` cannot be empty.", status_code=400)
                target["label"] = new_lbl
            if "style_opening" in data or "text" in data:
                new_open = " ".join(str(data.get("style_opening") if "style_opening" in data else data.get("text") or "").split()).strip()
                if not new_open:
                    raise FilmsValidationError("INVALID_STYLE", "Updated style `style_opening` cannot be empty.", status_code=400)
                target["style_opening"] = new_open
            if "compatible_render_profiles" in data and data.get("compatible_render_profiles") is not None:
                target["compatible_render_profiles"] = _normalize_compatible_profiles(data.get("compatible_render_profiles"))
            if "person_retention_marker" in data and data.get("person_retention_marker") is not None:
                marker = str(data.get("person_retention_marker") or "").strip().lower()
                if marker not in VALID_STYLE_RETENTION_MARKERS:
                    raise FilmsValidationError(
                        "INVALID_STYLE",
                        f"Invalid person_retention_marker '{marker}'.",
                        status_code=400,
                    )
                target["person_retention_marker"] = marker
            if "enabled" in data and data.get("enabled") is not None:
                target["enabled"] = bool(data["enabled"])
        current[target_idx] = target
        return current

    raise FilmsValidationError(
        "INVALID_STYLE",
        f"Unsupported style action '{action}'. Use toggle, add, update, delete, reset_defaults, or replace.",
        status_code=400,
    )


def resolve_stage0_style_and_render_profile(
    styles_bank: Sequence[Mapping[str, Any]],
    *,
    requested_profile_id: Optional[str] = None,
    auto_profile: bool = False,
    requested_style_id: Optional[str] = None,
    clip_count: int = 1,
    same_style_per_episode: bool = False,
    avoid_style_ids: Sequence[str] = (),
    prefer_realism_for_photorealistic: bool = True,
    rng: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Stage 0 deterministic compatibility resolution between `styles/` and `render_profile`:
      - Fails fast with `400 EMPTY_STYLE_BANK` if 0 enabled styles exist.
      - Locked profile (`realism_30step` / `base_30step` / `turbo_8step`): restricts pool to compatible
        enabled styles and fails fast with `400 INCOMPATIBLE_STYLE_AND_RENDER_PROFILE` if 0 compatible
        enabled styles exist or if `requested_style_id` is incompatible.
      - Automatic profile (`auto_profile=True` or `requested_profile_id == "auto"`): draws enabled
        style(s) first and resolves episode `render_profile` to `realism_30step` iff every drawn clip
        style allows `realism_30step` (and `prefer_realism_for_photorealistic=True`), else `base_30step`.
    """
    normalized = normalize_styles_bank(list(styles_bank or []), allow_empty=True)
    enabled_styles = [s for s in normalized if bool(s.get("enabled", True))]
    if not enabled_styles:
        raise FilmsValidationError(
            "EMPTY_STYLE_BANK",
            "Style Bank has 0 enabled styles. Enable at least one style before compiling.",
            status_code=400,
            details={"enabled_count": 0},
        )

    eff_clip_count = max(1, int(clip_count or 1))
    raw_rp = str(requested_profile_id or "").strip()
    is_auto = bool(auto_profile) or raw_rp.lower() == "auto"
    req_sid = str(requested_style_id or "").strip().lower()
    by_id = {s["id"]: s for s in normalized}

    if not is_auto:
        locked_rp = resolve_render_profile(
            profile_id=raw_rp or DEFAULT_RENDER_PROFILE_ID,
            strict=True,
            channel_kind=CHANNEL_KIND_REF2VA,
        )
        locked_pid = locked_rp["profile_id"]
        compat_enabled = [s for s in enabled_styles if locked_pid in s["compatible_render_profiles"]]
        if not compat_enabled:
            raise FilmsValidationError(
                "INCOMPATIBLE_STYLE_AND_RENDER_PROFILE",
                f"Locked render profile '{locked_pid}' has 0 compatible enabled styles.",
                status_code=400,
                details={"render_profile": locked_pid, "enabled_styles": [s["id"] for s in enabled_styles]},
            )
        if req_sid:
            chosen = by_id.get(req_sid)
            if chosen is None:
                raise FilmsValidationError(
                    "STYLE_NOT_FOUND",
                    f"Requested style '{requested_style_id}' was not found.",
                    status_code=404,
                    details={"style_id": req_sid},
                )
            if not chosen["enabled"]:
                raise FilmsValidationError(
                    "INCOMPATIBLE_STYLE_AND_RENDER_PROFILE",
                    f"Requested style '{chosen['id']}' is disabled.",
                    status_code=400,
                    details={"style_id": chosen["id"], "render_profile": locked_pid},
                )
            if locked_pid not in chosen["compatible_render_profiles"]:
                raise FilmsValidationError(
                    "INCOMPATIBLE_STYLE_AND_RENDER_PROFILE",
                    f"Style '{chosen['id']}' cannot be rendered with locked profile '{locked_pid}'.",
                    status_code=400,
                    details={
                        "style_id": chosen["id"],
                        "render_profile": locked_pid,
                        "compatible_render_profiles": list(chosen["compatible_render_profiles"]),
                    },
                )
            clip_styles = [copy.deepcopy(chosen) for _ in range(eff_clip_count)]
        elif same_style_per_episode:
            picked = _draw_distinct_from_pool(compat_enabled, 1, avoid_ids=avoid_style_ids, rng=rng)[0]
            clip_styles = [copy.deepcopy(picked) for _ in range(eff_clip_count)]
        else:
            clip_styles = _draw_distinct_from_pool(
                compat_enabled,
                eff_clip_count,
                avoid_ids=avoid_style_ids,
                rng=rng,
            )
        return {
            "clip_styles": clip_styles,
            "render_profile": locked_rp,
            "auto_resolved_profile": False,
        }

    # Automatic / unconstrained profile resolution
    if req_sid:
        chosen = by_id.get(req_sid)
        if chosen is None:
            raise FilmsValidationError(
                "STYLE_NOT_FOUND",
                f"Requested style '{requested_style_id}' was not found.",
                status_code=404,
                details={"style_id": req_sid},
            )
        if not chosen["enabled"]:
            raise FilmsValidationError(
                "INVALID_STYLE",
                f"Requested style '{chosen['id']}' is disabled.",
                status_code=400,
                details={"style_id": chosen["id"]},
            )
        clip_styles = [copy.deepcopy(chosen) for _ in range(eff_clip_count)]
    elif same_style_per_episode:
        picked = _draw_distinct_from_pool(enabled_styles, 1, avoid_ids=avoid_style_ids, rng=rng)[0]
        clip_styles = [copy.deepcopy(picked) for _ in range(eff_clip_count)]
    else:
        clip_styles = _draw_distinct_from_pool(
            enabled_styles,
            eff_clip_count,
            avoid_ids=avoid_style_ids,
            rng=rng,
        )

    all_support_realism = all("realism_30step" in s["compatible_render_profiles"] for s in clip_styles)
    all_support_base = all("base_30step" in s["compatible_render_profiles"] for s in clip_styles)
    all_support_turbo = all("turbo_8step" in s["compatible_render_profiles"] for s in clip_styles)

    if all_support_realism and prefer_realism_for_photorealistic:
        resolved_pid = "realism_30step"
    elif all_support_base:
        resolved_pid = "base_30step"
    elif all_support_realism:
        resolved_pid = "realism_30step"
    elif all_support_turbo:
        resolved_pid = "turbo_8step"
    else:
        raise FilmsValidationError(
            "INCOMPATIBLE_STYLE_AND_RENDER_PROFILE",
            "Drawn clip styles share no common compatible render profile.",
            status_code=400,
            details={"style_ids": [s["id"] for s in clip_styles]},
        )

    resolved_rp = resolve_render_profile(
        profile_id=resolved_pid,
        strict=True,
        channel_kind=CHANNEL_KIND_REF2VA,
    )
    return {
        "clip_styles": clip_styles,
        "render_profile": resolved_rp,
        "auto_resolved_profile": True,
    }


# ---------------------------------------------------------------------------
# Bounded Per-Channel Rolling Anti-Repeat History (`0o600` Atomic Store)
# ---------------------------------------------------------------------------
def resolve_channel_history_path(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Path:
    cid = validate_channel_id(channel_id)
    home_dir = resolve_platodoom_home(env=dict(env) if env is not None else None)
    return home_dir / "channel_history" / f"{cid}.json"


def _normalize_history_entries(raw_entries: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw_entries, (list, tuple)):
        return []
    cleaned: List[Dict[str, Any]] = []
    for item in raw_entries:
        if isinstance(item, Mapping):
            entry = copy.deepcopy(dict(item))
            if entry:
                cleaned.append(entry)
    return cleaned[-MAX_ROLLING_HISTORY_ENTRIES:]


def load_channel_rolling_history(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    env: Optional[Mapping[str, str]] = None,
    strict_corrupt: bool = False,
) -> Dict[str, Any]:
    """
    Loads bounded rolling anti-repeat history from `<PLATODOOM_HOME>/channel_history/<cid>.json`.
    Missing file initializes cleanly as empty lists. Corrupted JSON logs a warning and returns
    empty lists with `corrupt_warning` (or raises `CORRUPT_CHANNEL_HISTORY` when `strict_corrupt=True`).
    """
    cid = validate_channel_id(channel_id)
    hist_path = resolve_channel_history_path(cid, env=env)
    if not hist_path.exists():
        return {
            "channel_id": cid,
            "recent_actions": [],
            "recent_locations": [],
            "corrupt_warning": None,
        }
    try:
        raw_text = hist_path.read_text(encoding="utf-8")
        loaded = json.loads(raw_text)
        if not isinstance(loaded, Mapping):
            raise ValueError("Channel history JSON root must be an object.")
    except (OSError, ValueError, TypeError) as exc:
        msg = f"Corrupt rolling history at '{hist_path}': {exc}"
        _logger.warning(msg)
        if strict_corrupt:
            raise FilmsValidationError(
                "CORRUPT_CHANNEL_HISTORY",
                msg,
                status_code=500,
                details={"channel_id": cid, "path": str(hist_path)},
            ) from exc
        return {
            "channel_id": cid,
            "recent_actions": [],
            "recent_locations": [],
            "corrupt_warning": msg,
        }

    return {
        "channel_id": cid,
        "recent_actions": _normalize_history_entries(loaded.get("recent_actions")),
        "recent_locations": _normalize_history_entries(loaded.get("recent_locations")),
        "corrupt_warning": None,
    }


def append_channel_rolling_history(
    channel_id: str = KNIGHTCORE_CHANNEL_ID,
    *,
    action_entries: Sequence[Mapping[str, Any]] = (),
    location_entries: Sequence[Mapping[str, Any]] = (),
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Atomically appends new action/location summaries to `<PLATODOOM_HOME>/channel_history/<cid>.json`
    (`0o600`), enforcing `<= 30` entries per list and `<= 256 KiB` total file footprint via
    oldest-entry trimming.
    """
    cid = validate_channel_id(channel_id)
    hist_path = resolve_channel_history_path(cid, env=env)
    current = load_channel_rolling_history(cid, env=env, strict_corrupt=False)

    actions = list(current["recent_actions"])
    for item in (action_entries or ()):
        if isinstance(item, Mapping) and item:
            entry = copy.deepcopy(dict(item))
            entry.setdefault("timestamp", _utc_now_iso())
            actions.append(entry)
    actions = actions[-MAX_ROLLING_HISTORY_ENTRIES:]

    locations = list(current["recent_locations"])
    for item in (location_entries or ()):
        if isinstance(item, Mapping) and item:
            entry = copy.deepcopy(dict(item))
            entry.setdefault("timestamp", _utc_now_iso())
            locations.append(entry)
    locations = locations[-MAX_ROLLING_HISTORY_ENTRIES:]

    payload: Dict[str, Any] = {
        "channel_id": cid,
        "updated_at": _utc_now_iso(),
        "recent_actions": actions,
        "recent_locations": locations,
    }

    def _serialized_size(doc: Mapping[str, Any]) -> int:
        return len((json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))

    while _serialized_size(payload) > MAX_ROLLING_HISTORY_BYTES:
        if len(actions) > 1 or len(locations) > 1:
            if len(actions) >= len(locations) and actions:
                actions.pop(0)
            elif locations:
                locations.pop(0)
            payload["recent_actions"] = actions
            payload["recent_locations"] = locations
        else:
            # Truncate oversized string values inside the final remaining entry if needed
            for lst in (actions, locations):
                for entry in lst:
                    for k, v in list(entry.items()):
                        if isinstance(v, str) and len(v) > 512:
                            entry[k] = v[:512]
            if _serialized_size(payload) > MAX_ROLLING_HISTORY_BYTES:
                if actions:
                    actions.pop(0)
                elif locations:
                    locations.pop(0)
                else:
                    break

    atomic_write_json(hist_path, payload, mode=0o600)
    return {
        "channel_id": cid,
        "recent_actions": actions,
        "recent_locations": locations,
        "corrupt_warning": current.get("corrupt_warning"),
        "updated_at": payload["updated_at"],
    }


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
    return _draw_distinct_from_pool(
        enabled,
        count,
        avoid_ids=avoid_style_ids,
        rng=rng,
    )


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
_SPEAKER_ID_RE = re.compile(r"\(\s*S(\d+)\s*\)", flags=re.IGNORECASE)
_DIALOGUE_TAG_RE = re.compile(r"<\s*/?\s*d\b[^>]*>", flags=re.IGNORECASE)
_SHOT_MARKER_RE = re.compile(r"\[Shot\s+(\d+)\]", flags=re.IGNORECASE)
_SUMMARY_TASK_PREFIX_RE = re.compile(r"^\s*\[[^\]]*reference\s+generation[^\]]*\]\s*", flags=re.IGNORECASE)
_CANNED_SOUNDSCAPE_RE = re.compile(
    r"\s*" + re.escape(CANNED_SOUNDSCAPE_SPEECH_SUFFIX) + r"\s*",
    flags=re.IGNORECASE,
)


def normalize_voice_language(raw_lang: Any) -> str:
    val = str(raw_lang or "").strip()
    if not val:
        return "English"
    low = val.lower()
    for canon in SUPPORTED_VOICE_LANGUAGES:
        if canon.lower() == low:
            return canon
    return val[:32]


def clean_voice_label(ref: Mapping[str, Any], *, fallback: str = "voice") -> str:
    """Derives a clean human-readable voice reference label (e.g. 'duke raspy')."""
    explicit = str(ref.get("voice_label") or "").strip()
    if explicit:
        return explicit
    raw_label = str(ref.get("label") or "").strip()
    if raw_label and not re.fullmatch(r"(?:voice|audio)\s*\d+", raw_label, flags=re.IGNORECASE):
        return raw_label
    fname = os.path.basename(str(ref.get("drive_name") or ref.get("name") or "")).strip()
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

    person_slots_by_fid: Dict[str, int] = {}
    person_slots: List[int] = []
    valid_visual_slots: set[int] = set()
    for idx, ref in enumerate(visual_references or [], start=1):
        if not isinstance(ref, Mapping):
            continue
        slot = int(ref.get("picture_slot") or idx)
        valid_visual_slots.add(slot)
        rk = str(ref.get("kind") or "").strip().lower()
        rc = str(ref.get("category") or "").strip().lower()
        if rk == "person" or rc == "people":
            person_slots.append(slot)
            for key_cand in (ref.get("object_path"), ref.get("id"), ref.get("drive_file_id")):
                rfid = str(key_cand or "").strip()
                if rfid:
                    person_slots_by_fid[rfid] = slot

    used_person_slots: set[int] = set()
    total_dur = 0.0
    out: List[Dict[str, Any]] = []
    for slot_idx, v in enumerate(voice_list, start=1):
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
                    if not valid_visual_slots or cand_slot in valid_visual_slots:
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
    style_opening: str = "",
    person_retention_marker: str = "fully_preserved",
) -> str:
    """
    Lightweight automatic 6-section MiniMax-H3 `Ref2VA` prompt assembler.
    Binds visual `person`, `weapon`, `prop`, `vehicle`, and `set` references (`1 <= K <= 9`)
    plus optional standalone voice references (`0 <= M <= 3`, `K + M <= 12`) cleanly with
    exact lowercase headers, MiniMax-H3 official `<Audio 1..M>` + `(S1..SM)` syntax, zero
    word-count or shot-count caps, zero canned speech-ban suffixes, optional `style_opening`
    before `[Shot 1]`, configurable `person_retention_marker`, and strict `r34l1sm` hygiene.
    """
    eff_marker = str(person_retention_marker or "fully_preserved").strip().lower()
    if eff_marker not in VALID_STYLE_RETENTION_MARKERS:
        raise FilmsValidationError(
            "INVALID_STYLE",
            f"Unsupported person_retention_marker {person_retention_marker!r}. Must be 'fully_preserved' or 'partially_preserved'.",
            status_code=400,
        )

    refs_list = [dict(r) for r in (references or []) if isinstance(r, Mapping)]
    if not (1 <= len(refs_list) <= MAX_REFS_PER_CLIP):
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Ref2VA formatting requires 1..{MAX_REFS_PER_CLIP} references; got {len(refs_list)}.",
            status_code=400,
        )
    voices_list = normalize_voice_references(voice_references, visual_references=refs_list) if voice_references else []
    has_voices = len(voices_list) > 0

    if isinstance(render_profile, Mapping):
        wf = str(render_profile.get("workflow_mode") or "").strip().lower()
        use_realism = (
            False
            if wf in ("draft_turbo_8step", "draft_turbo_4step", "final_30step_base")
            else bool(render_profile.get("use_realism_lora", True))
        )
    else:
        use_realism = True

    def _norm_kind(ref: Mapping[str, Any]) -> str:
        raw_k = str(ref.get("kind") or "").strip().lower()
        if raw_k in ("person", "weapon", "prop", "vehicle", "set"):
            return raw_k
        cat = str(ref.get("category") or "").strip().lower()
        sub = str(ref.get("asset_subfolder") or "").strip().lower()
        if cat == "people":
            return "person"
        if cat == "assets" or sub in ASSET_SUBFOLDER_TO_KIND:
            return ASSET_SUBFOLDER_TO_KIND.get(sub, "prop")
        return "set"

    max_slot = len(refs_list)
    max_audio_slot = len(voices_list)

    def _clamp_or_format_subject_slot(match: re.Match[str]) -> str:
        n = int(match.group(1))
        if 1 <= n <= max_slot:
            return f"<Subject {n}>"
        return "the other person"

    def _clamp_or_format_audio_slot(match: re.Match[str]) -> str:
        n = int(match.group(1))
        if 1 <= n <= max_audio_slot:
            return f"<Audio {n}>"
        return ""

    def _to_subject_tokens(text_in: str) -> str:
        t = str(text_in or "").strip()
        if not t:
            return ""
        # Normalize `<Picture i>` / `<Subject i>` / `Subject i` -> `<Subject i>` (or plain text if i > max_slot)
        t = _PICTURE_TOKEN_RE.sub(_clamp_or_format_subject_slot, t)
        t = _ANGLE_SUBJECT_RE.sub(_clamp_or_format_subject_slot, t)
        t = _BARE_SUBJECT_RE.sub(_clamp_or_format_subject_slot, t)
        # Normalize `<Audio j>` spacing and strip out-of-range audio tokens
        if max_audio_slot > 0:
            t = _AUDIO_TOKEN_RE.sub(_clamp_or_format_audio_slot, t)
        # Resolve any `<set_m>` or `<item_m>` to their assigned slots
        set_slots = [
            int(r.get("picture_slot") or idx)
            for idx, r in enumerate(refs_list, start=1)
            if _norm_kind(r) == "set"
        ]
        item_slots = [
            int(r.get("picture_slot") or idx)
            for idx, r in enumerate(refs_list, start=1)
            if _norm_kind(r) in ("weapon", "prop", "vehicle")
        ]
        if set_slots:
            def _sub_set(m: re.Match[str]) -> str:
                n = int(m.group(1))
                slot = set_slots[n - 1] if 1 <= n <= len(set_slots) else set_slots[0]
                return f"<Subject {slot}>"
            t = _ANGLE_SET_RE.sub(_sub_set, t)
            t = _BARE_SET_UNDERSCORE_RE.sub(_sub_set, t)
        if item_slots:
            def _sub_item(m: re.Match[str]) -> str:
                n = int(m.group(1))
                slot = item_slots[n - 1] if 1 <= n <= len(item_slots) else item_slots[0]
                return f"<Subject {slot}>"
            t = _ANGLE_ITEM_RE.sub(_sub_item, t)
            t = _BARE_ITEM_UNDERSCORE_RE.sub(_sub_item, t)
        return re.sub(r"[ \t]{2,}", " ", t).strip()

    desc_body = _to_subject_tokens(detailed_description)
    # Deterministically ensure every `<d>...</d>` block ends with terminal punctuation
    def _ensure_dialogue_terminal_punct(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        if not inner:
            return match.group(0)
        if not re.search(r'[.!?…\u3002\uff1f\uff01]["\'\u201d\u2019]*$', inner):
            inner = re.sub(r'(["\'\u201d\u2019]+)$', r'.\1', inner) if re.search(r'["\'\u201d\u2019]+$', inner) else (inner + ".")
        return f"<d>{inner}</d>"

    desc_body = re.sub(r"<\s*d\b[^>]*>(.*?)<\s*/\s*d\s*>", _ensure_dialogue_terminal_punct, desc_body, flags=re.IGNORECASE | re.DOTALL)
    # Strip leading legacy `r34l1sm.` prefix from detailed_description (trigger belongs in summary:)
    desc_body = re.sub(r"^\s*r34l1sm\b[\.,:\s]*", "", desc_body, flags=re.IGNORECASE).strip()
    if not use_realism:
        desc_body = re.sub(r"\br34l1sm\b[\.,:\s]*", "", desc_body, flags=re.IGNORECASE).strip()
    if not desc_body:
        desc_body = "Candid handheld view capturing the physical action in frame."
    if not _SHOT_MARKER_RE.search(desc_body):
        desc_body = f"[Shot 1] {desc_body}"

    # Detect all [Shot k] markers present in detailed_description for retention_analysis
    shot_nums = sorted({int(m.group(1)) for m in _SHOT_MARKER_RE.finditer(desc_body)}) or [1]
    shot_list_str = ", ".join(f"[Shot {n}]" for n in shot_nums)

    summary_clean = _to_subject_tokens(summary)
    summary_clean = _SUMMARY_TASK_PREFIX_RE.sub("", summary_clean).strip()
    summary_clean = re.sub(r"\br34l1sm\b[\.,:\s]*", "", summary_clean, flags=re.IGNORECASE).strip()
    if not summary_clean:
        # Derive a crisp summary directly from detailed_description starting at [Shot 1] (before/excluding style_opening)
        shot_m = _SHOT_MARKER_RE.search(desc_body)
        shot_tail = desc_body[shot_m.start():] if shot_m is not None else desc_body
        plain_desc = re.sub(r"^\s*\[Shot\s+\d+\]\s*", "", shot_tail, flags=re.IGNORECASE).strip()
        first_sentence = re.split(r"(?<=[.!?])\s+", plain_desc, maxsplit=1)[0].strip()
        summary_clean = first_sentence or plain_desc

    clean_style_opening = " ".join(str(style_opening or "").split()).strip()
    if not use_realism and clean_style_opening:
        clean_style_opening = re.sub(r"\br34l1sm\b[\.,:\s]*", "", clean_style_opening, flags=re.IGNORECASE).strip()
    if clean_style_opening:
        shot_match = _SHOT_MARKER_RE.search(desc_body)
        if shot_match is not None:
            before_shot = desc_body[:shot_match.start()].strip()
            from_shot = desc_body[shot_match.start():].lstrip()
            if clean_style_opening.lower() not in before_shot.lower():
                if before_shot:
                    desc_body = f"{before_shot} {clean_style_opening} {from_shot}".strip()
                else:
                    desc_body = f"{clean_style_opening} {from_shot}".strip()
        elif not desc_body.lower().startswith(clean_style_opening.lower()):
            desc_body = f"{clean_style_opening} {desc_body}".strip()

    # Ensure every attached visual reference slot 1..K is cited in summary or detailed_description (0 ghost refs)
    combined_scene_text = f"{summary_clean}\n{desc_body}"
    for idx, ref in enumerate(refs_list, start=1):
        slot = int(ref.get("picture_slot") or idx)
        pat = re.compile(rf"<\s*(?:Subject|Picture)\s+{slot}\s*>", flags=re.IGNORECASE)
        if not pat.search(combined_scene_text):
            kind = _norm_kind(ref)
            if kind == "set":
                suffix = f" Set inside <Subject {slot}>."
            elif kind in ("weapon", "prop", "vehicle"):
                albl = clean_asset_label(ref, fallback_kind=kind)
                suffix = f" Featuring <Subject {slot}> ({albl}) in the action."
            else:
                suffix = f" With <Subject {slot}> in frame."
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

    task_prefix = "[reference generation + audio reference]" if has_voices else "[reference generation]"
    summary_prefix = f"{task_prefix} r34l1sm " if use_realism else f"{task_prefix} "
    summary_line = f"{summary_prefix}{summary_clean}".strip()

    subj_def_lines: List[str] = []
    retention_lines: List[str] = []
    for idx, ref in enumerate(refs_list, start=1):
        slot = int(ref.get("picture_slot") or idx)
        kind = _norm_kind(ref)
        if kind == "person":
            subj_def_lines.append(f"<Subject {slot}> is the person in <Picture {slot}>.")
            retention_lines.append(f"<Subject {slot}> (appears in {shot_list_str}): {eff_marker}.")
        elif kind in ("weapon", "prop", "vehicle"):
            albl = clean_asset_label(ref, fallback_kind=kind)
            subj_def_lines.append(f"<Subject {slot}> is the {kind} ({albl}) in <Picture {slot}>.")
            retention_lines.append(f"<Subject {slot}> (appears in {shot_list_str}): fully_preserved.")
        else:  # set
            subj_def_lines.append(f"<Subject {slot}> is the environment in <Picture {slot}>.")
            retention_lines.append(f"<Subject {slot}> (appears in {shot_list_str}): partially_preserved.")

    for v in voices_list:
        aslot = int(v["audio_slot"])
        spk = str(v["speaker_id"])
        lang = str(v.get("language") or "English")
        if v.get("target_role") == "subject" and v.get("target_subject_slot"):
            tslot = int(v["target_subject_slot"])
            subj_def_lines.append(
                f"<Audio {aslot}> is the voice-timbre reference for <Subject {tslot}> ({spk}), containing a spoken {lang} vocal layer."
            )
            retention_lines.append(
                f"<Audio {aslot}>: reference - its vocal timbre and delivery guide the spoken dialogue of <Subject {tslot}> without copying the original signal."
            )
        else:
            subj_def_lines.append(
                f"<Audio {aslot}> is the voice-timbre reference for the off-screen narrator ({spk}), containing a spoken {lang} vocal layer."
            )
            retention_lines.append(
                f"<Audio {aslot}>: reference - its vocal timbre and delivery guide the off-screen narration without copying the original signal."
            )

    sound_clean = strip_canned_soundscape_suffix(overall_soundscape)
    if not use_realism:
        sound_clean = re.sub(r"\br34l1sm\b[\.,:\s]*", "", sound_clean, flags=re.IGNORECASE).strip()
    if not sound_clean:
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


def validate_ref2va_prompt(
    prompt: str,
    references: Sequence[Mapping[str, Any]],
    *,
    voice_references: Sequence[Mapping[str, Any]] = (),
    render_profile: Optional[Mapping[str, Any]] = None,
    dialogue_mode: str = "non_verbal_only",
) -> Dict[str, str]:
    """
    Technical-only MiniMax-H3 `Ref2VA` prompt validator (zero arbitrary word/sentence/shot caps):
      1. Exact 6 lowercase headers in order and non-empty (`INVALID_REF2VA_SCHEMA`).
      2. `1 <= len(references) <= 9` and 100% `<Picture 1..K>` / `<Subject 1..K>` bijection
         with zero out-of-range slots (`INVALID_PICTURE_SLOT`) and zero ghost references
         (`GHOST_REFERENCE_IMAGE`).
      3. `0 <= len(voice_references) <= 3` and `len(references) + len(voice_references) <= 12`:
         100% `<Audio 1..M>` bijection across `subject_definitions:`, `retention_analysis:`
         (`reference` marker, never `fully_copy`, never `(Sx)`), `summary:` (`audio reference`
         task tag), and scene body (`INVALID_AUDIO_SLOT`, `GHOST_VOICE_REFERENCE`, `INVALID_REF2VA_SCHEMA`).
      4. Physical `weapon` / `prop` / `vehicle` entities MUST NOT be defined as `"location environment"`
         (`INVALID_REF2VA_SCHEMA`).
      5. 8-step Turbo / Realism-off guard forbidding `r34l1sm` (`FORBIDDEN_PROFILE_COMBO`).
      6. Channel-scoped `dialogue_mode`: forbids `<d>` tags when `"non_verbal_only"` and zero voices;
         permits them when `"dialogue_allowed"` or when voice references are attached.
    """
    sections = parse_ref2va_sections(prompt)
    refs_list = [r for r in (references or []) if isinstance(r, Mapping)]
    ref_count = len(refs_list)
    if not (1 <= ref_count <= MAX_REFS_PER_CLIP):
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Ref2VA prompt requires 1..{MAX_REFS_PER_CLIP} references; got {ref_count}.",
            status_code=400,
        )
    voices_list = normalize_voice_references(voice_references, visual_references=refs_list) if voice_references else []
    voice_count = len(voices_list)

    # 1. Check all `<Picture i>`, `<Subject i>`, and `<Audio j>` indices anywhere in the prompt are within bounds
    for m in _PICTURE_TOKEN_RE.finditer(prompt):
        slot = int(m.group(1))
        if slot < 1 or slot > ref_count:
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"Ref2VA prompt references <Picture {slot}>, outside valid reference slot range 1..{ref_count}.",
                status_code=400,
                details={"slot": slot, "ref_count": ref_count},
            )
    for m in _ANGLE_SUBJECT_RE.finditer(prompt):
        slot = int(m.group(1))
        if slot < 1 or slot > ref_count:
            raise FilmsValidationError(
                "INVALID_PICTURE_SLOT",
                f"Ref2VA prompt references <Subject {slot}>, outside valid reference slot range 1..{ref_count}.",
                status_code=400,
                details={"slot": slot, "ref_count": ref_count},
            )
    for m in _AUDIO_TOKEN_RE.finditer(prompt):
        aslot = int(m.group(1))
        if voice_count == 0 or aslot < 1 or aslot > voice_count:
            raise FilmsValidationError(
                "INVALID_AUDIO_SLOT",
                f"Ref2VA prompt references <Audio {aslot}>, outside valid voice reference slot range 1..{voice_count}.",
                status_code=400,
                details={"audio_slot": aslot, "voice_count": voice_count},
            )

    # 2. Verify every visual slot 1..K is bound in `subject_definitions:` and cited in scene body (0 ghost refs)
    subj_def_body = sections["subject_definitions"]
    subj_def_lines = [ln.strip() for ln in subj_def_body.splitlines() if ln.strip()]
    ret_body = sections["retention_analysis"]
    ret_lines = [ln.strip() for ln in ret_body.splitlines() if ln.strip()]
    scene_body = sections["summary"] + "\n" + sections["detailed_description"]

    for idx, ref in enumerate(refs_list, start=1):
        slot = int(ref.get("picture_slot") or idx)
        sub_re = re.compile(rf"<\s*Subject\s+{slot}\s*>", flags=re.IGNORECASE)
        pic_re = re.compile(rf"<\s*Picture\s+{slot}\s*>", flags=re.IGNORECASE)
        matched_def_lines = [ln for ln in subj_def_lines if sub_re.search(ln) and pic_re.search(ln)]
        if not matched_def_lines:
            raise FilmsValidationError(
                "GHOST_REFERENCE_IMAGE",
                f"Attached reference slot {slot} (<Picture {slot}>) is not bound to <Subject {slot}> in subject_definitions:.",
                status_code=400,
                details={"slot": slot, "ref_count": ref_count},
            )

        kind = str(ref.get("kind") or "").strip().lower()
        if kind in ("weapon", "prop", "vehicle"):
            for dline in matched_def_lines:
                if "location environment" in dline.lower():
                    raise FilmsValidationError(
                        "INVALID_REF2VA_SCHEMA",
                        f"Physical {kind} reference at slot {slot} must not be defined as 'location environment' in subject_definitions:.",
                        status_code=400,
                        details={"slot": slot, "kind": kind},
                    )

        if not (sub_re.search(scene_body) or pic_re.search(scene_body)):
            raise FilmsValidationError(
                "GHOST_REFERENCE_IMAGE",
                f"Attached reference slot {slot} (<Subject {slot}> / <Picture {slot}>) is never cited in summary: or detailed_description:.",
                status_code=400,
                details={"slot": slot, "ref_count": ref_count},
            )

    # 3. Verify every attached voice reference `<Audio 1..M>` bijection & official MiniMax-H3 syntax
    if voice_count > 0:
        if not re.search(r"\[[^\]]*audio\s+reference[^\]]*\]", sections["summary"], flags=re.IGNORECASE):
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                "summary: must include '[reference generation + audio reference]' when voice references are attached.",
                status_code=400,
            )
        if _SPEAKER_ID_RE.search(ret_body):
            raise FilmsValidationError(
                "INVALID_REF2VA_SCHEMA",
                "retention_analysis: must not contain speaker IDs such as (S1) per MiniMax-H3 Ref2VA syntax.",
                status_code=400,
            )
        for v in voices_list:
            aslot = int(v["audio_slot"])
            aud_re = re.compile(rf"<\s*Audio\s+{aslot}\s*>", flags=re.IGNORECASE)
            matched_aud_defs = [ln for ln in subj_def_lines if aud_re.search(ln)]
            if not matched_aud_defs:
                raise FilmsValidationError(
                    "GHOST_VOICE_REFERENCE",
                    f"Attached voice reference <Audio {aslot}> is not defined in subject_definitions:.",
                    status_code=400,
                    details={"audio_slot": aslot, "voice_count": voice_count},
                )
            matched_aud_rets = [ln for ln in ret_lines if aud_re.search(ln)]
            if not matched_aud_rets:
                raise FilmsValidationError(
                    "GHOST_VOICE_REFERENCE",
                    f"Attached voice reference <Audio {aslot}> is missing from retention_analysis:.",
                    status_code=400,
                    details={"audio_slot": aslot, "voice_count": voice_count},
                )
            if any("fully_copy" in ln.lower() for ln in matched_aud_rets):
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"Voice-timbre reference <Audio {aslot}> must use 'reference' (never 'fully_copy') in retention_analysis: to avoid raw audio bleed.",
                    status_code=400,
                    details={"audio_slot": aslot},
                )
            if not any(re.search(r"\breference\b", ln, flags=re.IGNORECASE) for ln in matched_aud_rets):
                raise FilmsValidationError(
                    "INVALID_REF2VA_SCHEMA",
                    f"Voice reference <Audio {aslot}> in retention_analysis: must specify the 'reference' relationship marker.",
                    status_code=400,
                    details={"audio_slot": aslot},
                )
            if not aud_re.search(scene_body):
                raise FilmsValidationError(
                    "GHOST_VOICE_REFERENCE",
                    f"Attached voice reference <Audio {aslot}> is never cited in summary: or detailed_description:.",
                    status_code=400,
                    details={"audio_slot": aslot, "voice_count": voice_count},
                )

    # 4. 8-Step Turbo / Realism-off guard
    if isinstance(render_profile, Mapping):
        wf = str(render_profile.get("workflow_mode") or "").strip().lower()
        use_lora = render_profile.get("use_realism_lora")
        if wf in ("draft_turbo_8step", "draft_turbo_4step") or use_lora is False:
            if re.search(r"\br34l1sm\b", prompt, flags=re.IGNORECASE):
                raise FilmsValidationError(
                    "FORBIDDEN_PROFILE_COMBO",
                    "Realism trigger token `r34l1sm` is forbidden when `turbo_8step` or `use_realism_lora=False` is active.",
                    status_code=400,
                    details={"workflow_mode": wf, "use_realism_lora": use_lora},
                )

    # 5. Channel-scoped dialogue guard (voice references auto-allow spoken dialogue)
    dm = str(dialogue_mode or "non_verbal_only").strip().lower()
    if dm == "non_verbal_only" and voice_count == 0 and _DIALOGUE_TAG_RE.search(prompt):
        raise FilmsValidationError(
            "SPOKEN_WORDS_EXCEEDED",
            "Spoken dialogue tags `<d>...</d>` are forbidden when channel dialogue_mode is 'non_verbal_only'.",
            status_code=400,
            details={"dialogue_mode": dm},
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
        raw_kind = str(ref.get("kind") or "").strip().lower()
        cat = str(ref.get("category") or "").strip().lower()
        if raw_kind in ("person", "weapon", "prop", "vehicle", "set"):
            kind = raw_kind
        elif cat == "people":
            kind = "person"
        elif cat == "assets":
            kind = ASSET_SUBFOLDER_TO_KIND.get(str(ref.get("asset_subfolder") or "").strip().lower(), "prop")
        else:
            kind = "set"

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
        else:
            set_ordinal += 1
            if not matched_set and set_ordinal not in set_num_to_slot:
                set_num_to_slot[set_ordinal] = slot

    if is_ref2va_prompt(text):
        def _replace_set_ref2va(match: re.Match[str]) -> str:
            num = int(match.group(1))
            slot = set_num_to_slot.get(num)
            if slot is None:
                raise FilmsValidationError(
                    "INVALID_PICTURE_SLOT",
                    f"Prompt references unassigned set placeholder '{match.group(0)}' (available sets: {sorted(set_num_to_slot.keys())}).",
                    status_code=400,
                    details={"placeholder": match.group(0), "available_sets": sorted(set_num_to_slot.keys())},
                )
            return f"<Subject {slot}>"

        def _replace_item_ref2va(match: re.Match[str]) -> str:
            num = int(match.group(1))
            slot = item_num_to_slot.get(num)
            if slot is None:
                raise FilmsValidationError(
                    "INVALID_PICTURE_SLOT",
                    f"Prompt references unassigned item placeholder '{match.group(0)}' (available items: {sorted(item_num_to_slot.keys())}).",
                    status_code=400,
                    details={"placeholder": match.group(0), "available_items": sorted(item_num_to_slot.keys())},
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
    """Returns canonical render profiles in deterministic operator order for `ref2va` or `character_swap`."""
    if channel_kind is not None and str(channel_kind).strip():
        if normalize_channel_kind(channel_kind) == CHANNEL_KIND_CHARACTER_SWAP:
            from platodoom.character_swap import list_character_swap_render_profiles

            return list_character_swap_render_profiles()
    return [
        copy.deepcopy(RENDER_PROFILE_REGISTRY["realism_30step"]),
        copy.deepcopy(RENDER_PROFILE_REGISTRY["base_30step"]),
        copy.deepcopy(RENDER_PROFILE_REGISTRY["turbo_8step"]),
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


def resolve_render_profile(
    profile_id: Optional[str] = None,
    *,
    workflow_mode: Optional[str] = None,
    use_realism_lora: Optional[bool] = None,
    realism_lora_strength: Optional[float] = None,
    strict: bool = True,
    channel_kind: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Normalizes render profile selection and enforces channel-kind isolation + hard Turbo safety guard:
      - If `channel_kind == "character_swap"`: delegates strictly to `resolve_character_swap_profile`
        (rejecting Ref2VA profiles, Realism LoRA, V1 stacking, and wrong Turbo pairings).
      - If `channel_kind == "ref2va"` (or omitted): rejects Character Swap profiles (`FORBIDDEN_PROFILE_COMBO`)
        and enforces `draft_turbo_8step` + `use_realism_lora=True` guard.
    """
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
                "Choose 'realism_30step', 'base_30step', or 'turbo_8step'.",
                status_code=400,
                details={"requested_profile": str(raw_check), "channel_kind": CHANNEL_KIND_REF2VA},
            )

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

    if eff_wf in ("draft_turbo_8step", "draft_turbo_4step", "final_30step_base"):
        if strict and use_realism_lora is True:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                f"FORBIDDEN COMBINATION: '{resolved_id}' (`{eff_wf}`) cannot be combined with "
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
                f"FORBIDDEN COMBINATION: '{resolved_id}' requires `realism_lora_strength == 0.0` with Realism LoRA disabled.",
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

    # Non-turbo profile (realism_30step)
    if use_realism_lora is not None:
        base["use_realism_lora"] = bool(use_realism_lora)
    if not base["use_realism_lora"]:
        base["realism_lora_strength"] = 0.0
        base["realism_trigger_token"] = ""
    else:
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
    return base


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


def set_active_channel_id(
    channel_id: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """Validates and atomically persists `films.active_channel_id` in `~/.platodoom/config.json`."""
    cid = validate_channel_id(channel_id)
    eff_env = dict(env) if env is not None else None
    cfg = load_user_config(env=eff_env)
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

    raw_profile = raw_ch.get("render_profile") or DEFAULT_RENDER_PROFILE_ID
    try:
        resolved_profile = resolve_render_profile(str(raw_profile), strict=False, channel_kind=CHANNEL_KIND_REF2VA)
    except FilmsValidationError:
        resolved_profile = resolve_render_profile(DEFAULT_RENDER_PROFILE_ID, strict=False, channel_kind=CHANNEL_KIND_REF2VA)

    try:
        clip_count = int(raw_ch.get("default_clip_count") or DEFAULT_EPISODE_CLIPS)
    except (TypeError, ValueError):
        clip_count = DEFAULT_EPISODE_CLIPS
    clip_count = max(MIN_EPISODE_CLIPS, min(MAX_EPISODE_CLIPS, clip_count))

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
    raw_theatrics = raw_ch.get("theatrics_markdown")
    if raw_theatrics is not None and str(raw_theatrics).strip():
        theatrics_markdown = str(raw_theatrics).strip()
    elif raw_vibe is not None and str(raw_vibe).strip():
        theatrics_markdown = str(raw_vibe).strip()
    else:
        theatrics_markdown = load_channel_theatrics_markdown(cid)

    if raw_vibe is None:
        aesthetic_vibe = theatrics_markdown if cid == KNIGHTCORE_CHANNEL_ID else ""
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

    action_source = str(raw_ch.get("action_source") or "writer").strip().lower()
    if action_source not in ("writer", "seed_bank"):
        action_source = "writer"

    location_source = str(raw_ch.get("location_source") or "writer").strip().lower()
    if location_source not in ("writer", "location_bank"):
        location_source = "writer"

    raw_last_seed = raw_ch.get("last_random_seed_id")
    last_random_seed_id = str(raw_last_seed).strip() if raw_last_seed is not None and str(raw_last_seed).strip() else None

    raw_last_loc = raw_ch.get("last_random_location_id")
    last_random_location_id = str(raw_last_loc).strip() if raw_last_loc is not None and str(raw_last_loc).strip() else None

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

    raw_locations = raw_ch.get("locations")
    if raw_locations is None:
        resolved_locations = get_default_knightcore_locations() if cid == KNIGHTCORE_CHANNEL_ID else []
    elif isinstance(raw_locations, list):
        resolved_locations = normalize_locations(raw_locations, allow_empty=True)
    else:
        resolved_locations = get_default_knightcore_locations() if cid == KNIGHTCORE_CHANNEL_ID else []

    resolved_styles = resolve_channel_styles({"styles": raw_ch.get("styles")})

    watermark_enabled = bool(raw_ch.get("watermark_enabled", True))
    aspect_info = resolve_aspect_ratio_dimensions(
        raw_ch.get("aspect_ratio") or DEFAULT_ASPECT_RATIO,
        render_profile=resolved_profile,
        strict=False,
    )

    return {
        "channel_id": cid,
        "channel_kind": CHANNEL_KIND_REF2VA,
        "display_title": display_title,
        "aesthetic_vibe": aesthetic_vibe,
        "theatrics_markdown": theatrics_markdown,
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "action_source": action_source,
        "location_source": location_source,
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
        "last_random_location_id": last_random_location_id,
        "seed_bank": resolved_seed_bank,
        "locations": resolved_locations,
        "styles": resolved_styles,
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
    films_block = dict(cfg.get("films")) if isinstance(cfg.get("films"), Mapping) else {}
    channels_block = dict(films_block.get("channels")) if isinstance(films_block.get("channels"), Mapping) else {}
    current_ch = dict(channels_block.get(cid)) if isinstance(channels_block.get(cid), Mapping) else {}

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
            resolved = resolve_render_profile(
                profile_id=str(req_profile) if req_profile is not None else None,
                workflow_mode=str(req_wf) if req_wf is not None else None,
                use_realism_lora=bool(req_lora) if req_lora is not None else None,
                realism_lora_strength=float(req_strength) if req_strength is not None else None,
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

        if "theatrics_markdown" in patch:
            th_val = patch.get("theatrics_markdown")
            current_ch["theatrics_markdown"] = None if th_val is None else str(th_val).strip()
            if th_val is not None:
                current_ch["aesthetic_vibe"] = str(th_val).strip()

        if "action_source" in patch and patch.get("action_source") is not None:
            asrc = str(patch["action_source"]).strip().lower()
            if asrc not in ("writer", "seed_bank"):
                raise FilmsValidationError(
                    "INVALID_CHANNEL_SETTINGS",
                    f"Unsupported action_source '{asrc}'. Valid: writer, seed_bank.",
                    status_code=400,
                )
            current_ch["action_source"] = asrc

        if "location_source" in patch and patch.get("location_source") is not None:
            lsrc = str(patch["location_source"]).strip().lower()
            if lsrc not in ("writer", "location_bank"):
                raise FilmsValidationError(
                    "INVALID_CHANNEL_SETTINGS",
                    f"Unsupported location_source '{lsrc}'. Valid: writer, location_bank.",
                    status_code=400,
                )
            current_ch["location_source"] = lsrc

        if "dialogue_mode" in patch and patch.get("dialogue_mode") is not None:
            dm = str(patch["dialogue_mode"]).strip().lower()
            if dm not in VALID_DIALOGUE_MODES:
                raise FilmsValidationError(
                    "INVALID_CHANNEL_SETTINGS",
                    f"Unsupported dialogue_mode '{dm}'. Valid: {', '.join(VALID_DIALOGUE_MODES)}.",
                    status_code=400,
                )
            current_ch["dialogue_mode"] = dm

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
            try:
                cc = int(patch["default_clip_count"])
            except (TypeError, ValueError) as exc:
                raise FilmsValidationError(
                    "CLIP_LIMIT_EXCEEDED",
                    f"default_clip_count must be an integer between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}.",
                ) from exc
            if cc < MIN_EPISODE_CLIPS or cc > MAX_EPISODE_CLIPS:
                raise FilmsValidationError(
                    "CLIP_LIMIT_EXCEEDED",
                    f"default_clip_count must be between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}; got {cc}.",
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

        if "last_random_location_id" in patch:
            lval = patch.get("last_random_location_id")
            current_ch["last_random_location_id"] = str(lval).strip() if lval is not None and str(lval).strip() else None

        if "seed_bank" in patch:
            sb = patch.get("seed_bank")
            if sb is None:
                current_ch["seed_bank"] = None
            else:
                current_ch["seed_bank"] = normalize_seed_bank(sb, allow_empty=True)

        if "locations" in patch:
            locs = patch.get("locations")
            if locs is None:
                current_ch["locations"] = None
            else:
                current_ch["locations"] = normalize_locations(locs, allow_empty=True)

        if "styles" in patch:
            st = patch.get("styles")
            if st is None:
                current_ch["styles"] = None
            elif isinstance(st, Mapping):
                current_ch["styles"] = resolve_channel_styles({"styles": st})
            else:
                current_ch["styles"] = normalize_styles_bank(st, allow_empty=True)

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
    theatrics_ov = ov.get("theatrics_markdown")
    aesthetic_vibe = (
        str(theatrics_ov).strip()
        if "theatrics_markdown" in ov and theatrics_ov is not None
        else (
            str(ov.get("aesthetic_vibe")).strip()
            if "aesthetic_vibe" in ov and ov.get("aesthetic_vibe") is not None
            else (prefs.get("theatrics_markdown") or prefs["aesthetic_vibe"])
        )
    )
    dialogue_mode = str(ov.get("dialogue_mode") or prefs["dialogue_mode"] or "non_verbal_only").strip().lower()
    if dialogue_mode not in VALID_DIALOGUE_MODES:
        raise FilmsValidationError(
            "INVALID_CHANNEL_SETTINGS",
            f"Unsupported dialogue_mode '{dialogue_mode}'. Valid: {', '.join(VALID_DIALOGUE_MODES)}.",
            status_code=400,
        )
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
    action_source = str(ov.get("action_source") or prefs.get("action_source") or "writer").strip().lower()
    if action_source not in ("writer", "seed_bank"):
        action_source = "writer"
    location_source = str(ov.get("location_source") or prefs.get("location_source") or "writer").strip().lower()
    if location_source not in ("writer", "location_bank"):
        location_source = "writer"

    aspect_info = resolve_aspect_ratio_dimensions(
        ov.get("aspect_ratio") if ov.get("aspect_ratio") is not None else prefs.get("aspect_ratio", DEFAULT_ASPECT_RATIO),
        render_profile=sticky,
        strict=True,
    )
    resolved_theatrics_md = (
        aesthetic_vibe
        if aesthetic_vibe
        else load_channel_theatrics_markdown(cid)
    )
    style_bible = {
        "version": KNIGHTCORE_STYLE_BIBLE_VERSION,
        "aesthetic_vibe": resolved_theatrics_md,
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
        "Candid late-night gremlin mischief & physical comedy in pure iconic settings "
        "using native 6-section MiniMax-H3 Ref2VA prompting."
        if cid == KNIGHTCORE_CHANNEL_ID
        else (resolved_theatrics_md[:220] if resolved_theatrics_md else f"Custom MiniMax-H3 Ref2VA channel '{cid}'.")
    )
    disamb = style_bible["disambiguation_rule"]

    if "seed_bank" in ov and ov.get("seed_bank") is not None:
        seed_bank = normalize_seed_bank(ov["seed_bank"], allow_empty=True)
    else:
        seed_bank = copy.deepcopy(prefs["seed_bank"])

    if "locations" in ov and ov.get("locations") is not None:
        locations = normalize_locations(ov["locations"], allow_empty=True)
    else:
        locations = copy.deepcopy(prefs["locations"])

    if "styles" in ov and ov.get("styles") is not None:
        styles = resolve_channel_styles({"styles": ov["styles"]})
    else:
        styles = copy.deepcopy(prefs["styles"])

    if "camera_styles" in ov and ov.get("camera_styles") is not None:
        camera_styles = normalize_camera_styles(ov["camera_styles"])
    else:
        camera_styles = get_default_knightcore_camera_styles()

    from platodoom.watermark import normalize_watermark_config

    wm_cfg = normalize_watermark_config(
        ov.get("watermark_enabled") if ov.get("watermark_enabled") is not None else prefs.get("watermark_enabled", True)
    )

    return {
        "schema_version": 2,
        "channel_id": cid,
        "channel_kind": CHANNEL_KIND_REF2VA,
        "display_title": display_title,
        "description": description,
        "aesthetic_vibe": style_bible["aesthetic_vibe"],
        "aesthetics_markdown": resolved_theatrics_md,
        "theatrics_markdown": resolved_theatrics_md,
        "disambiguation_rule": disamb,
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "action_source": action_source,
        "location_source": location_source,
        "default_clip_count": int(ov.get("default_clip_count") or prefs["default_clip_count"]),
        "min_clips": MIN_EPISODE_CLIPS,
        "max_clips": MAX_EPISODE_CLIPS,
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
        },
        "style_bible": style_bible,
        "styles": styles,
        "camera_styles": camera_styles,
        "seed_bank": seed_bank,
        "locations": locations,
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
) -> Dict[str, Any]:
    """
    Validates a MiniMax-H3 Voice Reference audio file (`.wav`, `.mp3`, `.m4a`, `.flac`, `.ogg`,
    `<= 25 MiB`) and strictly enforces MiniMax-H3's `2–15s` voice sample window.
    """
    info = inspect_audio_payload(
        data,
        filename=filename,
        max_bytes=max_bytes,
        allow_extended_formats=True,
    )
    dur = info.get("duration_sec")
    if dur is None or dur <= 0:
        raise FilmsValidationError(
            "INVALID_VOICE_DURATION",
            (
                f"Could not determine duration of voice sample '{info['filename']}'. "
                f"Upload a clean 2–15s .wav, .mp3, .m4a, .flac, or .ogg recording (install ffmpeg/ffprobe for compressed formats)."
            ),
            status_code=400,
        )
    if dur < (MIN_VOICE_DURATION_SEC - VOICE_DURATION_TOLERANCE_SEC) or dur > (
        MAX_VOICE_DURATION_SEC + VOICE_DURATION_TOLERANCE_SEC
    ):
        raise FilmsValidationError(
            "INVALID_VOICE_DURATION",
            (
                f"Voice sample '{info['filename']}' is {dur:.2f}s. "
                f"MiniMax-H3 requires voice references between {MIN_VOICE_DURATION_SEC:.0f} and {MAX_VOICE_DURATION_SEC:.0f} seconds."
            ),
            status_code=400,
            details={"duration_sec": dur, "min_sec": MIN_VOICE_DURATION_SEC, "max_sec": MAX_VOICE_DURATION_SEC},
        )
    return info


# ---------------------------------------------------------------------------
# Dialogue Word Counter & Episode Manifest Validation
# ---------------------------------------------------------------------------
_STAGE_CUE_BRACKET_RE = re.compile(r"\[[^\]]*\]|\([^)]*\)")
_SPOKEN_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*")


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


def validate_episode_manifest(
    manifest: Mapping[str, Any],
    *,
    strict_profile: bool = True,
    gcs_bucket: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validates and returns a normalized deep copy of `episode.json` enforcing technical contracts:
      - Valid `channel_id` slug (`CHANNEL_ID_RE`), `1 <= clip_count <= 24`, contiguous `clip_index == 1..N`
      - Valid `aspect_ratio` (`"9:16"` default -> `768x1344` / `544x960`; `"16:9"` -> `1344x768` / `960x544`),
        32-pixel alignment, preserving pre-existing `16:9` episodes without forced mutation
      - Every clip: `num_frames` in `(56, 73, 90, 107, 124)`, `fps == 24`, non-empty `prompt`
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

    dialogue_mode = str(manifest.get("dialogue_mode") or "non_verbal_only").strip().lower()
    if dialogue_mode not in VALID_DIALOGUE_MODES:
        raise FilmsValidationError(
            "INVALID_CHANNEL_SETTINGS",
            f"Unsupported episode dialogue_mode '{dialogue_mode}'. Valid: {', '.join(VALID_DIALOGUE_MODES)}.",
            status_code=400,
        )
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
    try:
        clip_count = int(clip_count_raw)
    except (TypeError, ValueError) as exc:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"clip_count must be an integer between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}.",
        ) from exc

    if clip_count < MIN_EPISODE_CLIPS or clip_count > MAX_EPISODE_CLIPS:
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Episode clip_count must be between {MIN_EPISODE_CLIPS} and {MAX_EPISODE_CLIPS}; got {clip_count}.",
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
            strict=strict_profile,
        )
    elif isinstance(raw_rp, str) and raw_rp.strip():
        resolved_rp = resolve_render_profile(raw_rp.strip(), strict=strict_profile)
    else:
        resolved_rp = resolve_render_profile(DEFAULT_RENDER_PROFILE_ID, strict=strict_profile)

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
    num_frames = int(raw_video_spec.get("num_frames", CLIP_NUM_FRAMES))
    clip_duration = float(raw_video_spec.get("clip_duration_sec", clip_duration_for_frames(num_frames)))
    video_crf = float(raw_video_spec.get("video_crf", 14.0))
    export_profile = str(raw_video_spec.get("export_profile") or "mp4_hq").strip()

    if fps != CLIP_FPS or num_frames not in VALID_CLIP_NUM_FRAMES:
        raise FilmsValidationError(
            "INVALID_VIDEO_SPEC",
            f"Episode clips must use {VALID_CLIP_NUM_FRAMES} frames @ {CLIP_FPS} fps; got {num_frames}f @ {fps}fps.",
            status_code=400,
        )
    if not (0.0 <= video_crf <= 51.0):
        raise FilmsValidationError("INVALID_VIDEO_SPEC", f"video_crf must be within [0.0, 51.0]; got {video_crf}.")

    raw_assets = manifest.get("assets") if isinstance(manifest.get("assets"), Mapping) else {}
    has_any_voice_refs = bool(raw_assets.get("voices")) or any(
        isinstance(c, Mapping) and bool(c.get("voice_references"))
        for c in raw_clips
    )
    if has_any_voice_refs and dialogue_mode == "non_verbal_only":
        dialogue_mode = "dialogue_allowed"

    normalized_clips: List[Dict[str, Any]] = []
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
        c_frames = int(raw_clip.get("num_frames", num_frames))
        c_fps = int(raw_clip.get("fps", CLIP_FPS))
        expected_c_dur = clip_duration_for_frames(c_frames)
        c_dur = float(raw_clip.get("duration_sec", expected_c_dur))
        if c_frames not in VALID_CLIP_NUM_FRAMES or c_fps != CLIP_FPS or abs(c_dur - expected_c_dur) > 0.35:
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

        validate_clip_reference_caps(raw_refs, raw_voice_refs or ())

        norm_refs: List[Dict[str, Any]] = []
        person_ord = 0
        item_ord = 0
        set_ord = 0
        for slot_idx, ref in enumerate(raw_refs, start=1):
            if not isinstance(ref, Mapping):
                raise FilmsValidationError("INVALID_EPISODE_MANIFEST", f"Clip {expected_idx} reference #{slot_idx} must be an object.")
            raw_kind = str(ref.get("kind") or "").strip().lower()
            raw_cat = str(ref.get("category") or "").strip().lower()
            raw_sub = str(ref.get("asset_subfolder") or "").strip().lower()

            if raw_kind in ("weapon", "prop", "vehicle") or raw_cat == "assets" or raw_sub in VALID_ASSET_SUBFOLDERS:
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
                ref_entry: Dict[str, Any] = {
                    "picture_slot": slot_idx,
                    "kind": kind,
                    "label": str(ref.get("label") or albl),
                    "asset_label": albl,
                    "asset_subfolder": subfolder,
                    "item_id": str(ref.get("item_id") or f"item_{item_ord}"),
                    "category": category,
                    **coords,
                }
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
                ref_entry = {
                    "picture_slot": slot_idx,
                    "kind": kind,
                    "label": str(ref.get("label") or f"Subject {person_ord}"),
                    "category": category,
                    **coords,
                }
            else:
                kind = "set"
                category = "sets"
                set_ord += 1
                coords = _extract_canonical_ref_coords(
                    ref,
                    default_gcs_prefix=f"channels/{cid}/sets",
                    default_drive_rel_prefix=f"{DEFAULT_STUDIO_ROOT_NAME}/channels/{cid}/sets",
                    gcs_bucket=eff_bucket,
                )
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
            norm_refs.append(ref_entry)

        norm_voice_refs = (
            normalize_voice_references(raw_voice_refs or [], visual_references=norm_refs)
            if raw_voice_refs
            else []
        )
        if eff_bucket:
            for vr in norm_voice_refs:
                if vr.get("object_path") and not vr.get("gcs_uri"):
                    vr["gcs_uri"] = f"gs://{eff_bucket}/{vr['object_path']}"

        spoken_dialogue = str(raw_clip.get("spoken_dialogue") or "").strip()
        computed_words = count_spoken_words(spoken_dialogue)
        declared_words = raw_clip.get("spoken_word_count")
        effective_words = max(
            computed_words,
            int(declared_words) if isinstance(declared_words, int) and not spoken_dialogue else computed_words,
        )
        if dialogue_mode == "non_verbal_only" and not norm_voice_refs:
            if effective_words > MAX_SPOKEN_WORDS_PER_CLIP or _DIALOGUE_TAG_RE.search(prompt_text):
                raise FilmsValidationError(
                    "SPOKEN_WORDS_EXCEEDED",
                    f"Clip {expected_idx} contains spoken dialogue ({effective_words} words or <d> tag), forbidden when dialogue_mode='non_verbal_only'.",
                    status_code=400,
                    details={
                        "clip_index": expected_idx,
                        "spoken_word_count": effective_words,
                        "max_words": MAX_SPOKEN_WORDS_PER_CLIP,
                        "dialogue_mode": dialogue_mode,
                    },
                )

        prompt_text = normalize_clip_picture_tokens(prompt_text, norm_refs)
        if is_ref2va_prompt(prompt_text):
            validate_ref2va_prompt(
                prompt_text,
                norm_refs,
                voice_references=norm_voice_refs,
                render_profile=resolved_rp,
                dialogue_mode=dialogue_mode,
            )
        else:
            validate_picture_tokens(prompt_text, len(norm_refs))
            if (resolved_rp["workflow_mode"] in ("draft_turbo_8step", "draft_turbo_4step") or not resolved_rp["use_realism_lora"]) and re.search(
                r"\br34l1sm\b", prompt_text, flags=re.IGNORECASE
            ):
                raise FilmsValidationError(
                    "FORBIDDEN_PROFILE_COMBO",
                    "Realism trigger token `r34l1sm` is forbidden when `turbo_8step` or `use_realism_lora=False` is active.",
                    status_code=400,
                )
            if dialogue_mode == "non_verbal_only" and not norm_voice_refs and _DIALOGUE_TAG_RE.search(prompt_text):
                raise FilmsValidationError(
                    "SPOKEN_WORDS_EXCEEDED",
                    "Spoken dialogue tags `<d>...</d>` are forbidden when channel dialogue_mode is 'non_verbal_only'.",
                    status_code=400,
                )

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
            "seed": seed_val,
            "prompt": prompt_text,
            "spoken_dialogue": spoken_dialogue,
            "spoken_word_count": effective_words,
            "references": norm_refs,
            "voice_references": norm_voice_refs,
        }
        if raw_clip.get("situation"):
            clip_out["situation"] = str(raw_clip.get("situation"))
        if raw_clip.get("camera_style_id"):
            clip_out["camera_style_id"] = str(raw_clip.get("camera_style_id"))
        if raw_clip.get("camera_style_label"):
            clip_out["camera_style_label"] = str(raw_clip.get("camera_style_label"))
        for str_key in (
            "style_id",
            "style_label",
            "style_opening",
            "person_retention_marker",
            "action_source",
            "action_tag",
            "location_source",
            "location_tag",
            "resolved_render_profile",
            "writer_backend",
        ):
            if raw_clip.get(str_key) is not None and str(raw_clip.get(str_key)).strip():
                clip_out[str_key] = str(raw_clip[str_key]).strip()
        for opt_id_key in ("source_seed_id", "source_location_id"):
            if opt_id_key in raw_clip:
                val = raw_clip.get(opt_id_key)
                clip_out[opt_id_key] = str(val).strip() if val is not None and str(val).strip() else None
        if "location_locked_by_set_ref" in raw_clip and raw_clip.get("location_locked_by_set_ref") is not None:
            clip_out["location_locked_by_set_ref"] = bool(raw_clip["location_locked_by_set_ref"])
        for lat_key in ("action_writer_latency_ms", "location_writer_latency_ms"):
            if raw_clip.get(lat_key) is not None:
                try:
                    clip_out[lat_key] = float(raw_clip[lat_key])
                except (TypeError, ValueError):
                    pass
        normalized_clips.append(clip_out)

    assets_out: Dict[str, Any] = {
        "subjects": copy.deepcopy(list(raw_assets.get("subjects") or [])),
        "items": copy.deepcopy(list(raw_assets.get("items") or [])),
        "sets": copy.deepcopy(list(raw_assets.get("sets") or [])),
        "voices": copy.deepcopy(list(raw_assets.get("voices") or [])),
        "music": copy.deepcopy(raw_assets.get("music")) if isinstance(raw_assets.get("music"), Mapping) else None,
    }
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
    telemetry_out: Dict[str, Any] = {
        "level2_enabled": bool(raw_tel.get("level2_enabled", True)),
        "backend": str(raw_tel.get("backend") or DEFAULT_COMPILER_BACKEND),
        "latency_ms": float(raw_tel.get("latency_ms", 0.0) or 0.0),
        "reroll_history": copy.deepcopy(list(raw_tel.get("reroll_history") or [])),
    }
    if raw_tel.get("writer_backend") is not None and str(raw_tel.get("writer_backend")).strip():
        telemetry_out["writer_backend"] = str(raw_tel["writer_backend"]).strip()
    if raw_tel.get("resolved_render_profile") is not None and str(raw_tel.get("resolved_render_profile")).strip():
        telemetry_out["resolved_render_profile"] = str(raw_tel["resolved_render_profile"]).strip()
    for lat_key in ("action_writer_latency_ms", "location_writer_latency_ms"):
        if raw_tel.get(lat_key) is not None:
            try:
                telemetry_out[lat_key] = float(raw_tel[lat_key])
            except (TypeError, ValueError):
                pass
    if isinstance(raw_tel.get("style_ids"), (list, tuple)):
        telemetry_out["style_ids"] = [str(s).strip() for s in raw_tel["style_ids"] if str(s).strip()]
    if "history_corrupt_warning" in raw_tel:
        warn = raw_tel.get("history_corrupt_warning")
        telemetry_out["history_corrupt_warning"] = str(warn) if warn is not None else None
    if raw_tel.get("writer_retries") is not None:
        try:
            telemetry_out["writer_retries"] = int(raw_tel["writer_retries"])
        except (TypeError, ValueError):
            pass

    from platodoom.watermark import extract_watermark_enabled, normalize_watermark_config

    raw_pp = manifest.get("post_processing") if isinstance(manifest.get("post_processing"), Mapping) else {}
    wm_raw = raw_pp.get("watermark") if "watermark" in raw_pp else manifest.get("watermark_enabled")
    wm_cfg = normalize_watermark_config(
        wm_raw,
        default_enabled=extract_watermark_enabled(manifest, default_enabled=True),
    )

    out_ep: Dict[str, Any] = {
        "schema_version": 2,
        "episode_id": episode_id,
        "channel_id": cid,
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "aspect_ratio": aspect_ratio,
        "created_at": str(manifest.get("created_at") or _utc_now_iso()),
        "premise": str(manifest.get("premise") or "").strip(),
        "clip_count": clip_count,
        "zero_cross_clip_carryover": True,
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
        "render_profile": {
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
            "custom_sigmas": resolved_rp.get("custom_sigmas"),
        },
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

        dialogue_mode = str(payload.get("dialogue_mode") or "non_verbal_only").strip().lower()
        if dialogue_mode not in VALID_DIALOGUE_MODES:
            raise FilmsValidationError(
                "INVALID_CHANNEL_SETTINGS",
                f"Unsupported dialogue_mode '{dialogue_mode}'. Valid: {', '.join(VALID_DIALOGUE_MODES)}.",
                status_code=400,
            )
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
        theatrics_val = (
            str(payload.get("theatrics_markdown")).strip()
            if payload.get("theatrics_markdown") is not None
            else (
                str(payload.get("aesthetic_vibe")).strip()
                if payload.get("aesthetic_vibe") is not None
                else (load_channel_theatrics_markdown(KNIGHTCORE_CHANNEL_ID) if cid == KNIGHTCORE_CHANNEL_ID else "")
            )
        )
        raw_sb = payload.get("seed_bank")
        seed_bank = (
            normalize_seed_bank(raw_sb, allow_empty=True)
            if raw_sb is not None
            else (get_default_knightcore_seed_bank() if cid == KNIGHTCORE_CHANNEL_ID else [])
        )
        raw_locs = payload.get("locations")
        locations_bank = (
            normalize_locations(raw_locs, allow_empty=True)
            if raw_locs is not None
            else (get_default_knightcore_locations() if cid == KNIGHTCORE_CHANNEL_ID else [])
        )
        styles_bank = (
            resolve_channel_styles({"styles": payload.get("styles")})
            if payload.get("styles") is not None
            else resolve_channel_styles()
        )

        prefs_patch = {
            "channel_kind": CHANNEL_KIND_REF2VA,
            "display_title": display_title,
            "aesthetic_vibe": theatrics_val,
            "theatrics_markdown": theatrics_val,
            "dialogue_mode": dialogue_mode,
            "music_mode": music_mode,
            "episode_mode": episode_mode,
            "seed_bank": seed_bank,
            "locations": locations_bank,
            "styles": styles_bank,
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
                "aesthetic_vibe": theatrics_val,
                "theatrics_markdown": theatrics_val,
                "dialogue_mode": dialogue_mode,
                "music_mode": music_mode,
                "episode_mode": episode_mode,
                "seed_bank": seed_bank,
                "locations": locations_bank,
                "styles": styles_bank,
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
                        knightcore_th = load_channel_theatrics_markdown(KNIGHTCORE_CHANNEL_ID)
                        merged["theatrics_markdown"] = knightcore_th
                        merged["aesthetics_markdown"] = knightcore_th
                        merged["aesthetic_vibe"] = knightcore_th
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
                    else:
                        cur_vibe = str(merged.get("theatrics_markdown") or merged.get("aesthetic_vibe") or "").strip()
                        if (
                            not cur_vibe
                            or "never pad scenes with secondary debris lists" in cur_vibe.lower()
                            or "real-world split-second speed" in cur_vibe.lower()
                            or "at double speed with heavy motion blur" in cur_vibe.lower()
                            or "at double speed with heavy motion blur" in str(merged.get("aesthetics_markdown") or "").lower()
                        ):
                            knightcore_th = load_channel_theatrics_markdown(KNIGHTCORE_CHANNEL_ID)
                            merged["aesthetic_vibe"] = knightcore_th
                            merged["aesthetics_markdown"] = knightcore_th
                            merged["theatrics_markdown"] = knightcore_th
                            merged["style_bible"] = get_knightcore_style_bible()
                            merged["disambiguation_rule"] = KNIGHTCORE_DEFAULT_STYLE_BIBLE["disambiguation_rule"]
                            upgraded = True
                        if not str(merged.get("theatrics_markdown") or "").strip():
                            th_val = load_channel_theatrics_markdown(KNIGHTCORE_CHANNEL_ID, channel_manifest=merged)
                            merged["theatrics_markdown"] = th_val
                            merged["aesthetics_markdown"] = th_val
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
                    # upgrading legacy v1–v5 default seeds -> v6 while preserving `[]` and custom seeds.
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

                    if "locations" not in loaded or loaded["locations"] is None:
                        merged["locations"] = get_default_knightcore_locations()
                        upgraded = True
                    elif isinstance(loaded["locations"], list):
                        merged["locations"] = normalize_locations(loaded["locations"], allow_empty=True)
                    else:
                        merged["locations"] = get_default_knightcore_locations()
                        upgraded = True

                    merged["styles"] = resolve_channel_styles(loaded)
                    if "styles" not in loaded or loaded["styles"] is None:
                        upgraded = True
                else:
                    # Non-knightcore custom channels use the exact same building blocks:
                    # theatrics.md (with aesthetics.md fallback), styles, camera_styles, seed_bank, locations.
                    if "seed_bank" not in loaded or loaded["seed_bank"] is None:
                        merged["seed_bank"] = copy.deepcopy(default_manifest["seed_bank"])
                    elif isinstance(loaded["seed_bank"], list):
                        merged["seed_bank"] = normalize_seed_bank(loaded["seed_bank"], allow_empty=True)
                    if "locations" not in loaded or loaded["locations"] is None:
                        merged["locations"] = copy.deepcopy(default_manifest["locations"])
                    elif isinstance(loaded["locations"], list):
                        merged["locations"] = normalize_locations(loaded["locations"], allow_empty=True)
                    merged["styles"] = resolve_channel_styles(loaded)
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
                    if not str(merged.get("theatrics_markdown") or "").strip():
                        th_val = load_channel_theatrics_markdown(cid, channel_manifest=merged)
                        merged["theatrics_markdown"] = th_val
                        merged["aesthetics_markdown"] = th_val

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
                    strict=False,
                    channel_kind=CHANNEL_KIND_REF2VA,
                )
                merged["sticky_render_profile"] = {
                    "profile_id": norm_rp["profile_id"],
                    "workflow_mode": norm_rp["workflow_mode"],
                    "use_realism_lora": norm_rp["use_realism_lora"],
                    "realism_lora_strength": norm_rp["realism_lora_strength"],
                    "realism_trigger_token": norm_rp.get("realism_trigger_token", ""),
                }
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
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        inspection = inspect_image_payload(data, filename)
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
            "channel_id": cid,
            "media_kind": "image",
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
            clips_present = sorted(n for n in names if re.fullmatch(r"(?:draft_)?clip_\d{2}\.mp4", n))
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
                    "rendered_clip_count": len(clips_present),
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
        canonical_locations = (
            copy.deepcopy(manifest_obj["locations"])
            if isinstance(manifest_obj.get("locations"), list)
            else copy.deepcopy(prefs["locations"])
        )
        canonical_styles = resolve_channel_styles(manifest_obj)
        canonical_theatrics = load_channel_theatrics_markdown(cid, channel_manifest=manifest_obj)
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
            "locations": canonical_locations,
            "styles": canonical_styles,
            "theatrics_markdown": canonical_theatrics,
            "sticky_render_profile": prefs["sticky_render_profile"],
            "render_profiles": list_render_profiles(channel_kind=CHANNEL_KIND_REF2VA),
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

        dialogue_mode = str(payload.get("dialogue_mode") or "non_verbal_only").strip().lower()
        if dialogue_mode not in VALID_DIALOGUE_MODES:
            raise FilmsValidationError(
                "INVALID_CHANNEL_SETTINGS",
                f"Unsupported dialogue_mode '{dialogue_mode}'. Valid: {', '.join(VALID_DIALOGUE_MODES)}.",
                status_code=400,
            )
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
        theatrics_val = (
            str(payload.get("theatrics_markdown")).strip()
            if payload.get("theatrics_markdown") is not None
            else (
                str(payload.get("aesthetic_vibe")).strip()
                if payload.get("aesthetic_vibe") is not None
                else (load_channel_theatrics_markdown(KNIGHTCORE_CHANNEL_ID) if cid == KNIGHTCORE_CHANNEL_ID else "")
            )
        )
        raw_sb = payload.get("seed_bank")
        seed_bank = (
            normalize_seed_bank(raw_sb, allow_empty=True)
            if raw_sb is not None
            else (get_default_knightcore_seed_bank() if cid == KNIGHTCORE_CHANNEL_ID else [])
        )
        raw_locs = payload.get("locations")
        locations_bank = (
            normalize_locations(raw_locs, allow_empty=True)
            if raw_locs is not None
            else (get_default_knightcore_locations() if cid == KNIGHTCORE_CHANNEL_ID else [])
        )
        styles_bank = (
            resolve_channel_styles({"styles": payload.get("styles")})
            if payload.get("styles") is not None
            else resolve_channel_styles()
        )
        prefs_patch = {
            "channel_kind": CHANNEL_KIND_REF2VA,
            "display_title": display_title,
            "aesthetic_vibe": theatrics_val,
            "theatrics_markdown": theatrics_val,
            "dialogue_mode": dialogue_mode,
            "music_mode": music_mode,
            "episode_mode": episode_mode,
            "aspect_ratio": aspect_info["aspect_ratio"],
            "seed_bank": seed_bank,
            "locations": locations_bank,
            "styles": styles_bank,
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
                "aesthetic_vibe": theatrics_val,
                "theatrics_markdown": theatrics_val,
                "dialogue_mode": dialogue_mode,
                "music_mode": music_mode,
                "episode_mode": episode_mode,
                "aspect_ratio": aspect_info["aspect_ratio"],
                "seed_bank": seed_bank,
                "locations": locations_bank,
                "styles": styles_bank,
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
                if int(merged.get("min_clips") or 0) != MIN_EPISODE_CLIPS or int(merged.get("max_clips") or 0) != MAX_EPISODE_CLIPS:
                    merged["min_clips"] = MIN_EPISODE_CLIPS
                    merged["max_clips"] = MAX_EPISODE_CLIPS
                    upgraded = True
                loaded_bible = loaded.get("style_bible") if isinstance(loaded.get("style_bible"), dict) else {}
                old_version = str(loaded_bible.get("version") or "").strip()
                if cid == KNIGHTCORE_CHANNEL_ID:
                    if old_version != KNIGHTCORE_STYLE_BIBLE_VERSION:
                        upgraded = True
                        merged["schema_version"] = 2
                        merged["style_bible"] = get_knightcore_style_bible()
                        knightcore_th = load_channel_theatrics_markdown(KNIGHTCORE_CHANNEL_ID)
                        merged["theatrics_markdown"] = knightcore_th
                        merged["aesthetics_markdown"] = knightcore_th
                        merged["aesthetic_vibe"] = knightcore_th
                        merged["disambiguation_rule"] = KNIGHTCORE_DEFAULT_STYLE_BIBLE["disambiguation_rule"]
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
                    if "locations" not in loaded or loaded["locations"] is None:
                        merged["locations"] = get_default_knightcore_locations()
                        upgraded = True
                    elif isinstance(loaded["locations"], list):
                        merged["locations"] = normalize_locations(loaded["locations"], allow_empty=True)
                    merged["styles"] = resolve_channel_styles(loaded)
                    if "styles" not in loaded or loaded["styles"] is None:
                        upgraded = True
                else:
                    if "seed_bank" in loaded and isinstance(loaded["seed_bank"], list):
                        merged["seed_bank"] = normalize_seed_bank(loaded["seed_bank"], allow_empty=True)
                    if "locations" in loaded and isinstance(loaded["locations"], list):
                        merged["locations"] = normalize_locations(loaded["locations"], allow_empty=True)
                    merged["styles"] = resolve_channel_styles(loaded)
                    if not str(merged.get("theatrics_markdown") or "").strip():
                        th_val = load_channel_theatrics_markdown(cid, channel_manifest=merged)
                        merged["theatrics_markdown"] = th_val
                        merged["aesthetics_markdown"] = th_val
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
                    strict=False,
                    channel_kind=CHANNEL_KIND_REF2VA,
                )
                merged["sticky_render_profile"] = {
                    "profile_id": norm_rp["profile_id"],
                    "workflow_mode": norm_rp["workflow_mode"],
                    "use_realism_lora": norm_rp["use_realism_lora"],
                    "realism_lora_strength": norm_rp["realism_lora_strength"],
                    "realism_trigger_token": norm_rp.get("realism_trigger_token", ""),
                }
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
        elif category == "people":
            item["kind"] = "person"
        elif category == "voices":
            item["kind"] = "voice"
            item["voice_label"] = clean_voice_label({"name": name})
            item["format"] = str(custom_md.get("format") or Path(name).suffix.lstrip(".").upper() or "AUDIO")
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
        Lists shared `gs://<bucket>/refs/` objects in a single GCS prefix listing call.
        """
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        cat_filter = str(category or "").strip().lower() or None
        prefix = f"refs/{cat_filter}/" if cat_filter in ("people", "scenes", "assets", "videos", "voices") else "refs/"
        listed = gcs.list_objects(prefix, max_results=1000)

        categories: Dict[str, List[Dict[str, Any]]] = {
            "people": [],
            "scenes": [],
            "assets": [],
        }
        if include_videos or cat_filter == "videos":
            categories["videos"] = []
        if include_voices or cat_filter == "voices":
            categories["voices"] = []
        asset_subfolders: Dict[str, List[Dict[str, Any]]] = {sub: [] for sub in VALID_ASSET_SUBFOLDERS}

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
            else:
                item = self._item_from_gcs_ref_meta(meta, category=cat)
                categories[cat].append(item)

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
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        inspection = inspect_image_payload(data, filename)
        target_path = f"channels/{cid}/sets/{inspection['filename']}"
        uploaded = self._write_temp_and_upload(
            target_path,
            data,
            content_type=inspection["mime_type"],
            conflict_policy=conflict_policy,
            custom_metadata={
                "width": str(inspection["width"]),
                "height": str(inspection["height"]),
                "category": "sets",
                "channel_id": cid,
            },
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
            "channel_id": cid,
            "media_kind": "image",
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
        cid = validate_channel_id(channel_id)
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        prefix = f"channels/{cid}/episodes/"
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
            ep_id, fname = parts[0], parts[1]
            if "/" in fname:
                continue
            grouped.setdefault(ep_id, {})[fname] = dict(meta)

        episodes: List[Dict[str, Any]] = []
        for ep_id, names in grouped.items():
            clips_present = sorted(n for n in names if re.fullmatch(r"(?:draft_)?clip_\d{2}\.mp4", n))
            master_meta = names.get(f"master_{ep_id}.mp4") or names.get(f"draft_master_{ep_id}.mp4")
            wm_meta = (
                names.get(f"master_{ep_id}_watermarked.mp4")
                or names.get(f"draft_master_{ep_id}_watermarked.mp4")
                or next((m for n, m in names.items() if n.endswith("_watermarked.mp4")), None)
            )
            web_meta = names.get(f"web_{ep_id}.mp4")
            poster_meta = names.get(f"poster_{ep_id}.jpg")
            manifest_meta = names.get("episode.json")
            video_meta_file = names.get("video_meta.json")
            nb_meta = (
                names.get("MiniMax_H3_Prompt_Lab_Turbo8.ipynb")
                or names.get("MiniMax_H3_Episode_Engine.ipynb")
                or next((m for n, m in names.items() if n.endswith(".ipynb")), None)
            )

            video_meta: Optional[Dict[str, Any]] = None
            cat_entry = catalog_by_vid.get(ep_id)
            if video_meta_file and cat_entry is None:
                try:
                    loaded_vm, _ = gcs.get_json(video_meta_file["object_path"], default=None)
                    if isinstance(loaded_vm, dict):
                        video_meta = loaded_vm
                except Exception:
                    video_meta = None
            elif cat_entry is not None:
                video_meta = dict(cat_entry)

            mtimes = [str(m.get("modified_time") or m.get("updated_at") or "") for m in names.values()]
            latest_mtime = max(mtimes) if mtimes else ""

            def _path_and_gen(m: Optional[Mapping[str, Any]]) -> Tuple[Optional[str], str]:
                if not m:
                    return None, ""
                return str(m.get("object_path") or "") or None, str(m.get("generation") or "")

            m_path, m_gen = _path_and_gen(master_meta)
            wm_path, wm_gen = _path_and_gen(wm_meta)
            web_path, web_gen = _path_and_gen(web_meta)
            poster_path, poster_gen = _path_and_gen(poster_meta)
            ep_prefix = f"channels/{cid}/episodes/{ep_id}/"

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
                    "modified_time": latest_mtime,
                    "has_manifest": manifest_meta is not None,
                    "manifest_object_path": manifest_meta["object_path"] if manifest_meta else None,
                    "rendered_clips": clips_present,
                    "rendered_clip_count": len(clips_present),
                    "has_master": master_meta is not None,
                    "master_file_id": self._encode_id(m_path) if m_path else None,
                    "master_object_path": m_path,
                    "master_gcs_uri": f"gs://{bucket}/{m_path}" if m_path else None,
                    "master_name": str(master_meta.get("name") or Path(m_path).name) if (master_meta and m_path) else None,
                    "master_size_bytes": int(master_meta.get("size_bytes") or master_meta.get("size") or 0) if master_meta else 0,
                    "master_media_url": self._build_media_url(m_path, m_gen) if m_path else None,
                    "master_web_view_link": self.gcs_console_object_url(m_path) if m_path else None,
                    "has_watermarked_master": wm_path is not None,
                    "watermarked_file_id": self._encode_id(wm_path) if wm_path else None,
                    "watermarked_object_path": wm_path,
                    "watermarked_name": str(wm_meta.get("name") or Path(wm_path).name) if (wm_meta and wm_path) else None,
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
                    "title": str((video_meta or {}).get("title") or ""),
                    "aspect_ratio": str((video_meta or {}).get("aspect_ratio") or ""),
                    "watermarked": bool((video_meta or {}).get("watermarked", wm_path is not None)),
                    "notebook_name": str(nb_meta.get("name") or "") if nb_meta else None,
                    "notebook_object_path": str(nb_meta.get("object_path") or "") if nb_meta else None,
                    "notebook_download_url": (
                        f"/api/channels/{urllib.parse.quote(cid, safe='')}/notebooks/{urllib.parse.quote(ep_id, safe='')}/{urllib.parse.quote(str(nb_meta['name']), safe='')}"
                        if nb_meta and nb_meta.get("name")
                        else None
                    ),
                    "colab_url": "https://colab.research.google.com/#create=true",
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
            if decoded.startswith(("refs/", "channels/", "studio_assets/", "feeds/")):
                obj_path = decoded
        name = str(ref.get("name") or ref.get("drive_name") or "").strip()
        if not obj_path and name:
            obj_path = f"{default_prefix.rstrip('/')}/{name}"
        label = str(ref.get("label") or name or obj_path or "asset")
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
                p, lbl = self._collect_object_path_from_ref(st, f"channels/{cid}/sets")
                refs_to_verify.append((p, lbl, "set"))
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
                    rk = str(ref.get("kind") or "person")
                    if rk == "person":
                        def_pref = "refs/people"
                    elif rk in ("prop", "weapon", "vehicle"):
                        sub = str(ref.get("asset_subfolder") or KIND_TO_ASSET_SUBFOLDER.get(rk, "props"))
                        def_pref = f"refs/assets/{sub}"
                    else:
                        def_pref = f"channels/{cid}/sets"
                    p, lbl = self._collect_object_path_from_ref(ref, def_pref)
                    refs_to_verify.append((p, lbl, rk))
            for vref in clip.get("voice_references") or []:
                if isinstance(vref, Mapping):
                    p, lbl = self._collect_object_path_from_ref(vref, "refs/voices")
                    refs_to_verify.append((p, lbl, "voice"))

        if not refs_to_verify:
            raise FilmsValidationError(
                "MISSING_ASSET",
                "Episode manifest has zero referenced GCS assets. Select at least one visual reference.",
                status_code=400,
            )

        checked: Dict[str, Dict[str, Any]] = {}
        for obj_path, lbl, kind in refs_to_verify:
            if not obj_path:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Missing GCS object_path for {kind} asset '{lbl}'.",
                    status_code=400,
                    details={"asset_kind": kind, "asset_label": lbl},
                )
            if obj_path in checked:
                continue
            meta = gcs.head_object(obj_path)
            if meta is None:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Referenced {kind} asset '{obj_path}' was not found in GCS bucket '{gcs.bucket}'.",
                    status_code=400,
                    details={"asset_kind": kind, "object_path": obj_path},
                )
            size_val = int(meta.get("size_bytes") or meta.get("size") or 0)
            if size_val <= 0:
                raise FilmsValidationError(
                    "MISSING_ASSET",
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
        return {"ok": True, "verified_count": len(checked), "assets": checked}

    def publish_episode_manifest(
        self,
        channel_id: str,
        manifest: Mapping[str, Any],
    ) -> Dict[str, Any]:
        cid = validate_channel_id(channel_id)
        gcs = self._gcs()
        bucket = gcs.require_bucket()
        normalized = validate_episode_manifest(manifest, strict_profile=True, gcs_bucket=bucket)
        normalized["channel_id"] = cid
        normalized["gcs_bucket"] = bucket
        verified_assets = self.validate_episode_assets_on_gcs(normalized)

        ep_id = normalized["episode_id"]
        obj_path = f"channels/{cid}/episodes/{ep_id}/episode.json"
        saved = gcs.put_json(obj_path, normalized)

        watermark_logo_synced = False
        if bool(normalized.get("watermark_enabled", True)):
            self.sync_watermark_logo_to_gcs()
            watermark_logo_synced = True

        ep_prefix = f"channels/{cid}/episodes/{ep_id}/"
        return {
            "ok": True,
            "episode_id": ep_id,
            "channel_id": cid,
            "bucket": bucket,
            "object_path": obj_path,
            "gcs_uri": saved.get("gcs_uri") or f"gs://{bucket}/{obj_path}",
            "generation": str(saved.get("generation") or ""),
            "episode_folder_link": self.gcs_console_prefix_url(ep_prefix),
            "web_view_link": self.gcs_console_object_url(obj_path),
            "drive_rel_path": obj_path,
            "verified_assets_count": verified_assets["verified_count"],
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
                    "colab_url": "https://colab.research.google.com/#create=true",
                    "notebook_name": CHARACTER_SWAP_NOTEBOOK_NAME,
                    "notebook_download_url": f"/api/channels/{urllib.parse.quote(cid, safe='')}/notebooks/{urllib.parse.quote(job_id, safe='')}/{urllib.parse.quote(CHARACTER_SWAP_NOTEBOOK_NAME, safe='')}",
                    "drive_rel_path": f"{job_prefix}swap_job.json",
                    "job_manifest": job_manifest,
                    "run_receipt": run_receipt,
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
    ) -> Dict[str, Any]:
        from platodoom.character_swap import validate_swap_job_manifest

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
        verified_assets = self.validate_swap_job_assets_on_gcs(normalized)

        job_id = normalized["job_id"]
        obj_path = f"channels/{cid}/jobs/{job_id}/swap_job.json"
        saved = gcs.put_json(obj_path, normalized)

        watermark_logo_synced = False
        if bool(normalized.get("watermark_enabled", True)):
            self.sync_watermark_logo_to_gcs()
            watermark_logo_synced = True

        job_prefix = f"channels/{cid}/jobs/{job_id}/"
        return {
            "ok": True,
            "job_id": job_id,
            "channel_id": cid,
            "channel_kind": CHANNEL_KIND_CHARACTER_SWAP,
            "bucket": bucket,
            "object_path": obj_path,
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
                "channel_colab_url": "https://colab.research.google.com/#create=true",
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
        sets_list = sets_and_music["sets"]
        music_list = sets_and_music["music"]

        refs = self.list_reference_files(include_videos=False, include_voices=True, include_asset_subfolders=True)
        people_items = list((refs.get("categories") or {}).get("people") or [])
        assets_items = list((refs.get("categories") or {}).get("assets") or [])
        asset_subfolders = copy.deepcopy(refs.get("asset_subfolders") or {"props": [], "weapons": [], "vehicles": []})
        voices_items = list((refs.get("categories") or {}).get("voices") or [])

        prefs = get_channel_preferences(cid, env=eff_env)
        episodes = self.list_episodes(cid)
        canonical_seed_bank = (
            copy.deepcopy(manifest_obj["seed_bank"])
            if isinstance(manifest_obj.get("seed_bank"), list)
            else copy.deepcopy(prefs["seed_bank"])
        )
        canonical_locations = (
            copy.deepcopy(manifest_obj["locations"])
            if isinstance(manifest_obj.get("locations"), list)
            else copy.deepcopy(prefs["locations"])
        )
        canonical_styles = resolve_channel_styles(manifest_obj)
        canonical_theatrics = load_channel_theatrics_markdown(cid, channel_manifest=manifest_obj)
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
            "locations": canonical_locations,
            "styles": canonical_styles,
            "theatrics_markdown": canonical_theatrics,
            "sticky_render_profile": prefs["sticky_render_profile"],
            "render_profiles": list_render_profiles(channel_kind=CHANNEL_KIND_REF2VA),
            "preferences": prefs,
            "aspect_ratio": prefs.get("aspect_ratio", DEFAULT_ASPECT_RATIO),
            "people": people_items,
            "assets": assets_items,
            "asset_subfolders": asset_subfolders,
            "seed_auto_asset_binding_map": copy.deepcopy(SEED_AUTO_ASSET_BINDING_MAP),
            "sets": sets_list,
            "voices": voices_items,
            "music": music_list,
            "episodes": episodes,
        }


ChannelStore = ChannelGCSStore
