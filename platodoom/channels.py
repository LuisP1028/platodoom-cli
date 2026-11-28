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
import os
from pathlib import Path
import re
import secrets
import struct
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union
import urllib.parse

from platodoom.config import load_user_config, save_user_config
from platodoom.films import (
    FilmsDriveClient,
    FilmsDriveError,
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
CHANNEL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")
SUPPORTED_CHANNEL_IDS: Tuple[str, ...] = (KNIGHTCORE_CHANNEL_ID,)
DEFAULT_STUDIO_ROOT_NAME: str = "PLATODOOM_FILMS"

MAX_AUDIO_UPLOAD_BYTES: int = 50 * 1024 * 1024  # 50 MiB
MAX_AUDIO_UPLOAD_BODY_BYTES: int = MAX_AUDIO_UPLOAD_BYTES + (2 * 1024 * 1024)

MIN_EPISODE_CLIPS: int = 3
MAX_EPISODE_CLIPS: int = 8
DEFAULT_EPISODE_CLIPS: int = 6

CLIP_DURATION_SEC: float = 5.0
CLIP_NUM_FRAMES: int = 124
VALID_CLIP_NUM_FRAMES: Tuple[int, ...] = (56, 73, 90, 107, 124)
FAST_MONTAGE_NUM_FRAMES: Tuple[int, ...] = (107, 124)
CLIP_FPS: int = 24
CLIP_WIDTH: int = 1344
CLIP_HEIGHT: int = 768
MAX_REFS_PER_CLIP: int = 9
MAX_SPOKEN_WORDS_PER_CLIP: int = 0

MIN_TARGET_KNIGHT_COUNT: int = 1
MAX_TARGET_KNIGHT_COUNT: int = 3
DEFAULT_TARGET_KNIGHT_COUNT: int = 2
KNIGHTCORE_STYLE_BIBLE_VERSION: str = "5.0.0-aesthetic-profile"

VALID_DIALOGUE_MODES: Tuple[str, ...] = ("non_verbal_only", "dialogue_allowed")
VALID_MUSIC_MODES: Tuple[str, ...] = ("external_bed_only", "native_music_allowed")
VALID_EPISODE_MODES: Tuple[str, ...] = ("multi_scenario_montage", "continuous_narrative")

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

DEFAULT_RENDER_PROFILE_ID: str = "final_20step_realism"
DEFAULT_COMPILER_BACKEND: str = "agy-local"
VALID_COMPILER_BACKENDS: Tuple[str, ...] = ("agy-local", "qwen3.8-27b")

PIKA_FLEX_SIGMAS: str = "1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0"

RENDER_PROFILE_REGISTRY: Dict[str, Dict[str, Any]] = {
    "final_20step_realism": {
        "profile_id": "final_20step_realism",
        "display_label": "20-step Un-Distilled + Realism LoRA @ 1.0",
        "short_label": "20-step Un-Distilled",
        "workflow_mode": "final_20step",
        "use_realism_lora": True,
        "realism_lora_strength": 1.0,
        "realism_trigger_token": "r34l1sm",
        "steps": 20,
        "sampler": "res_multistep",
        "scheduler": "beta",
        "custom_sigmas": None,
        "eta_a100_bf16": "~8-9 min/clip",
        "is_default": True,
    },
    "pika_flex_6step_realism": {
        "profile_id": "pika_flex_6step_realism",
        "display_label": "Pika Flex (6-step) + Realism LoRA @ 0.60",
        "short_label": "Pika Flex (6-step)",
        "workflow_mode": "draft_pika_flex",
        "use_realism_lora": True,
        "realism_lora_strength": 0.60,
        "realism_trigger_token": "r34l1sm",
        "steps": 6,
        "sampler": "lcm",
        "scheduler": "simple",
        "custom_sigmas": PIKA_FLEX_SIGMAS,
        "eta_a100_bf16": "~3.2-3.5 min/clip",
        "is_default": False,
    },
    "turbo_4step": {
        "profile_id": "turbo_4step",
        "display_label": "4-step Turbo (Realism Disabled)",
        "short_label": "4-step Turbo",
        "workflow_mode": "draft_turbo_4step",
        "use_realism_lora": False,
        "realism_lora_strength": 0.0,
        "realism_trigger_token": "",
        "steps": 4,
        "sampler": "res_multistep",
        "scheduler": "simple",
        "custom_sigmas": None,
        "eta_a100_bf16": "~2.0 min/clip",
        "is_default": False,
    },
}

_RENDER_PROFILE_ALIASES: Dict[str, str] = {
    "final_20step_realism": "final_20step_realism",
    "final_20step": "final_20step_realism",
    "hero": "final_20step_realism",
    "pika_flex_6step_realism": "pika_flex_6step_realism",
    "draft_pika_flex_realism": "pika_flex_6step_realism",
    "draft_pika_flex": "pika_flex_6step_realism",
    "pika_flex": "pika_flex_6step_realism",
    "turbo_4step": "turbo_4step",
    "draft_turbo_4step": "turbo_4step",
    "turbo": "turbo_4step",
}

_WORKFLOW_MODE_TO_PROFILE_ID: Dict[str, str] = {
    "final_20step": "final_20step_realism",
    "draft_pika_flex": "pika_flex_6step_realism",
    "draft_turbo_4step": "turbo_4step",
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
    "- **Motion & Physics:** Rapid, snappy actor movements at double speed with heavy motion blur, abrupt physical momentum, and ragdoll physics during forceful contact.\n"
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
    Loads the channel's `aesthetics.md` markdown document:
      1. Explicit `aesthetics_markdown` in `channel_manifest` if populated.
      2. Repo-local `channels/<channel_id>/aesthetics.md` file if present.
      3. `channel_manifest["aesthetic_vibe"]` / `style_bible["aesthetic_vibe"]`.
      4. `KNIGHTCORE_DEFAULT_AESTHETIC_VIBE` for `knightcore`.
    """
    cid = validate_channel_id(channel_id)
    if isinstance(channel_manifest, Mapping):
        md_val = str(channel_manifest.get("aesthetics_markdown") or "").strip()
        if md_val:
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
    return ""

KNIGHTCORE_DEFAULT_STYLE_BIBLE: Dict[str, Any] = {
    "version": KNIGHTCORE_STYLE_BIBLE_VERSION,
    "aesthetic_vibe": KNIGHTCORE_DEFAULT_AESTHETIC_VIBE,
    "disambiguation_rule": (
        "Preserve <Picture 1..K> appearance faithfully inside gritty, lived-in modern locations (dim basements, "
        "neon dive bars, 2am diners, convenience stores, night parking lots, backyards, bowling alleys). "
        "Treat <Picture 1..K> as exact visual ground truth without inventing armor not in the photo (and without "
        "stripping masks/armor that ARE in the photo); use varied, kinetic, candid camera angles and real-world "
        "physical velocity/reactions — never flat side-profile stage diagrams, slow-motion floating projectiles, "
        "floor camera-drops, or fantasy castle / Renaissance faire settings."
    ),
    "era_and_medium": (
        "Raw 2000s / late-night underground found-footage chaos in 16:9 landscape (1344x768): "
        "gritty handheld MiniDV camcorder with harsh practical/direct flash, off-axis bystander smartphone, "
        "fixed high-angle corner security CCTV (zero fake REC/date HUD), or kinetic low-angle wide tracking "
        "matched naturally and varied across clips."
    ),
    "aspect_ratio": "16:9",
    "resolution": "1344x768",
    "dialogue_mode": "non_verbal_only",
    "music_mode": "external_bed_only",
    "episode_mode": "multi_scenario_montage",
    "camera_playbook": [
        {
            "id": "handheld_camcorder",
            "label": "Gritty 2000s Handheld Camcorder (3/4 Diagonal / OTS)",
            "lens": "wide 24-28mm MiniDV camcorder lens with raw organic motion blur and imperfect focus",
            "framing": "tight 3/4 diagonal or over-the-shoulder candid angle positioned in the room with depth (NEVER a flat 90-degree side-profile stage diagram)",
            "lighting": "dim single hanging tungsten bulb, neon bar spill, or harsh direct on-camera flash with deep background shadow falloff",
            "motion": "raw handheld breathing and natural operator recoil/jolt on impact without dropping to the floor",
            "ontology": [
                "ada-filmontology:Montage/FoundFootage=home video",
                "awesome-visual-realism:04-camera-motion#9-handheld-shaky",
            ],
        },
        {
            "id": "bystander_smartphone",
            "label": "Off-Axis Bystander Smartphone Witness",
            "lens": "wide smartphone lens with authentic daylight glare or gritty night noise",
            "framing": "candid low-angle or 3/4 diagonal witness framing with foreground depth and dynamic subject motion",
            "lighting": "harsh afternoon sun, gritty practical lamps, or dim night ambience matched to location (never flat sterile studio lighting)",
            "motion": "reactive handheld tracking, stepping back or jolting naturally as chaos erupts",
            "ontology": [
                "ada-filmontology:Montage/FoundFootage=witness",
                "awesome-visual-realism:04-camera-motion#9-handheld-shaky",
            ],
        },
        {
            "id": "corner_security_cctv",
            "label": "Fixed High-Angle Corner Security CCTV (Zero HUD)",
            "lens": "wide corner security lens looking diagonally downward across the room",
            "framing": "elevated high-angle corner mount overlooking booth, aisle, or parking lane (zero fake REC/date HUD)",
            "lighting": "dim 2am buzzing overhead fluorescent tubes against dark night windows or 2200K sodium-vapor streetlamps",
            "motion": "fixed wall/ceiling mount capturing violent physical trajectories and flying debris across the floor",
            "ontology": [
                "ada-filmontology:Montage/FoundFootage=surveillance",
                "video-notation-schema:shot_parameters.camera_angle=high_angle",
            ],
        },
        {
            "id": "action_cam",
            "label": "Kinetic Low-Angle Wide Tracking",
            "lens": "low wide-angle handheld/action lens with crisp motion blur and physical proximity",
            "framing": "low-angle kinetic tracking pan running alongside moving vehicles, leaps, or heavy impacts",
            "lighting": "raw outdoor sunlight, night floodlights, or harsh practical fire/muzzle illumination",
            "motion": "fast kinetic pan/follow matching real-world speed, weight, and sudden shockwave recoil",
            "ontology": [
                "video-notation-schema:shot_parameters.camera_motion=tracking",
                "ai-shortfilm-prompts:genre-camera-sop#2-action",
            ],
        },
    ],
    "camera_grammar": {
        "primary_cameras": [
            "Tight 3/4 diagonal or over-the-shoulder 2000s handheld camcorder with harsh practical/flash falloff and real recoil",
            "Off-axis low-angle bystander smartphone witness tracking and reacting naturally to the blast/impact",
            "Fixed high-angle corner security CCTV looking diagonally down over dim 2am rooms (zero fake HUD/REC text)",
            "Kinetic low-angle wide tracking shot panning at full speed with vehicles, stunts, and violent impacts",
        ],
        "depth_of_field": "natural candid focus with real motion blur on fast impacts and raw foreground/background depth",
        "angles": ["three_quarter_diagonal", "over_the_shoulder", "high_angle", "low_angle", "point_of_view"],
        "motion": (
            "varied kinetic handheld, tracking, or elevated corner-CCTV framing with authentic recoil and weight — "
            "NEVER repetitive flat eye-level left-to-right side-profile stage shots, and never drop the camera onto the floor"
        ),
    },
    "lighting_color": {
        "direct_flash_mode": (
            "dim gritty interior lit by a single hanging tungsten bulb or neon spill plus harsh direct on-camera "
            "camcorder flash with deep shadow falloff, specular hotspots, and raw flash exposure jump on blasts"
        ),
        "bystander_practical_mode": (
            "authentic gritty location lighting matched to time of day: dim 2am diner/store fluorescents against "
            "black night windows, amber sodium-vapor parking lots, or raw sunlit outdoor contrast with crisp shadows — "
            "zero sterile flat sitcom lighting and zero studio softbox fill"
        ),
        "color_design": (
            "raw high-contrast candid footage with gritty real-world grain, imperfect highlights, natural motion blur, "
            "and zero glossy Hollywood teal-and-orange cinema LUT"
        ),
    },
    "audio_grammar": {
        "music_bed_role": (
            "Continuous 48kHz stereo external music bed (channels/<id>/music/, -13 dB ducked, 0.15s "
            "cut crossfade, 1.2s tail fade) when music_mode == 'external_bed_only' (non_diegetic_music: N/A)"
        ),
        "diegetic_sfx_directive": (
            "Raw, heavy diegetic ambience and physical Foley sounds matched strictly to visible "
            "motion and impact (dim room hum, clattering chips, thunderous split-second rocket blast, roaring "
            "flamethrower combustion, shattering ceramic plates and syrup bottles, violent water deluge, tires "
            "ripping grass) without any canned boilerplate disclaimer sentence."
        ),
        "dialogue_rule": (
            "Channel-scoped: default 'non_verbal_only' (0 spoken words, zero <d> tags); custom channels "
            "may opt into 'dialogue_allowed' for spoken <d>[Language] ...</d> cues."
        ),
    },
    "montage_pacing": {
        "default_mode": "multi_scenario_montage",
        "clip_count_range": [MIN_EPISODE_CLIPS, MAX_EPISODE_CLIPS],
        "default_clip_count": DEFAULT_EPISODE_CLIPS,
        "frame_ladder_24fps": list(VALID_CLIP_NUM_FRAMES),
        "primary_fast_cut_frames": list(FAST_MONTAGE_NUM_FRAMES),
        "extended_punchline_frames": [90, 107, 124],
        "rhythm": (
            "Flexible multi-scenario montage (or continuous_narrative per channel toggle) using native "
            "17k+5 frame counts (56, 73, 90, 107, 124) @ 24fps matched cleanly to the physical action."
        ),
        "recommended_refs_per_clip": [1, 4],
        "max_refs_per_clip": MAX_REFS_PER_CLIP,
        "zero_cross_clip_carryover": True,
    },
    "anti_patterns": [
        "repetitive flat eye-level left-to-right side-profile stage shots ('camera-left ... camera-right ... stays steadily centered')",
        "slow-motion floating projectiles or staged physics demos (rockets, explosions, and hits must happen at brutal real-world speed)",
        "frozen wax-mannequin posture caused by repeating 'deadpan' and stripping natural human weight, recoil, and flinching",
        "sterile, brightly and evenly lit sitcom/stock-video lighting that destroys gritty late-night found-footage atmosphere",
        "dropping or knocking the camera onto the floor so the primary payoff leaves frame",
        "forcing medieval steel armor overrides when <Picture 1..K> does not depict armor",
        "synthetic VHS tracking bars, fake REC HUD overlays, fake CCTV date-stamps, subtitles, or watermarks",
        "glossy Hollywood teal-and-orange LUT or sterile studio softbox lighting",
        "replacing everyday modern environments with fantasy castles, medieval villages, or Renaissance faires",
        "vertical 9:16 framing (strictly 16:9 landscape 1344x768)",
    ],
    "craft_lookup_citations": [
        "video-notation-schema:shot_parameters.camera_angle=high_angle|low_angle|over_the_shoulder",
        "video-notation-schema:shot_parameters.camera_motion=handheld|pan|tracking",
        "ada-filmontology:ImageComposition/LightContrast=high",
        "ada-filmontology:Montage/FoundFootage=home video|witness|surveillance",
        "ada-filmontology:Acoustics/DominantAcousticLevel=sounds",
        "ada-filmontology:Acoustics/SoundGestureDynamics=explosive|swell",
        "awesome-visual-realism:01-physical-realism#layer-4-contact-physics",
        "awesome-visual-realism:01-physical-realism#layer-7-lighting-physics",
        "awesome-visual-realism:04-camera-motion#9-handheld-shaky",
        "ai-shortfilm-prompts:genre-camera-sop#2-action",
        "movielabs-omc:NarrativeAudio",
    ],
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

SEED_AUTO_ASSET_BINDING_MAP: Dict[str, Dict[str, Any]] = {
    "kc-seed-01-poker-rpg": {
        "subfolder": "weapons",
        "kind": "weapon",
        "default_label": "rpg launcher",
        "keywords": ("rpg", "rocket_launcher", "rocket", "bazooka", "launcher"),
    },
    "kc-seed-03-pool-flamethrower-grill": {
        "subfolder": "weapons",
        "kind": "weapon",
        "default_label": "flamethrower",
        "keywords": ("flamethrower", "flame_thrower", "torch"),
    },
    "kc-seed-04-backyard-trebuchet-keg": {
        "subfolder": "props",
        "kind": "prop",
        "default_label": "wooden catapult",
        "keywords": ("catapult", "trebuchet", "keg"),
    },
    "kc-seed-06-bowling-battering-ram": {
        "subfolder": "props",
        "kind": "prop",
        "default_label": "bowling ball",
        "keywords": ("bowling_ball", "bowling"),
    },
    "kc-seed-07-parking-lot-bat-splinter": {
        "subfolder": "weapons",
        "kind": "weapon",
        "default_label": "wooden baseball bat",
        "keywords": ("baseball_bat", "wooden_bat", "bat"),
    },
    "kc-seed-09-corner-store-bottle-smash": {
        "subfolder": "props",
        "kind": "prop",
        "default_label": "slushie machine",
        "keywords": ("slushie", "slush"),
    },
    "kc-seed-10-linebacker-houseparty-bounce": {
        "subfolder": "props",
        "kind": "prop",
        "default_label": "folding table",
        "keywords": ("folding_table", "table"),
    },
    "kc-seed-11-culdesac-dirtbike-joust": {
        "subfolder": "vehicles",
        "kind": "vehicle",
        "default_label": "shopping cart",
        "keywords": ("shopping_cart", "cart"),
    },
    "kc-seed-12-garage-roof-table-drop": {
        "subfolder": "props",
        "kind": "prop",
        "default_label": "folding table",
        "keywords": ("folding_table", "table"),
    },
    "kc-seed-13-parking-lot-cart-joust": {
        "subfolder": "vehicles",
        "kind": "vehicle",
        "default_label": "shopping cart",
        "keywords": ("shopping_cart", "cart"),
    },
    "kc-seed-14-golf-cart-pool-ramp": {
        "subfolder": "vehicles",
        "kind": "vehicle",
        "default_label": "golf cart",
        "keywords": ("golf_cart", "golfcart", "buggy"),
    },
    "kc-seed-15-drive-thru-coupon-mace": {
        "subfolder": "weapons",
        "kind": "weapon",
        "default_label": "air cannon",
        "keywords": ("air_cannon", "cannon", "launcher"),
    },
    "kc-seed-17-slushie-broadsword-brawl": {
        "subfolder": "props",
        "kind": "prop",
        "default_label": "chip rack",
        "keywords": ("chip_rack", "rack"),
    },
    "kc-seed-18-parking-spot-flail-showdown": {
        "subfolder": "vehicles",
        "kind": "vehicle",
        "default_label": "shopping cart",
        "keywords": ("shopping_cart", "cart"),
    },
}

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
_DIALOGUE_TAG_RE = re.compile(r"<\s*/?\s*d\b[^>]*>", flags=re.IGNORECASE)
_SHOT_MARKER_RE = re.compile(r"\[Shot\s+(\d+)\]", flags=re.IGNORECASE)
_CANNED_SOUNDSCAPE_RE = re.compile(
    r"\s*" + re.escape(CANNED_SOUNDSCAPE_SPEECH_SUFFIX) + r"\s*",
    flags=re.IGNORECASE,
)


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
    summary: str = "",
    render_profile: Optional[Mapping[str, Any]] = None,
    music_mode: str = "external_bed_only",
    non_diegetic_music: str = "N/A",
) -> str:
    """
    Lightweight automatic 6-section MiniMax-H3 `Ref2VA` prompt assembler.
    Binds `person`, `weapon`, `prop`, `vehicle`, and `set` references (`1 <= K <= 9`) cleanly
    with exact lowercase headers, zero word-count or shot-count caps, zero canned speech-ban
    suffixes, and strict Turbo `r34l1sm` hygiene.
    """
    refs_list = [dict(r) for r in (references or []) if isinstance(r, Mapping)]
    if not (1 <= len(refs_list) <= MAX_REFS_PER_CLIP):
        raise FilmsValidationError(
            "CLIP_LIMIT_EXCEEDED",
            f"Ref2VA formatting requires 1..{MAX_REFS_PER_CLIP} references; got {len(refs_list)}.",
            status_code=400,
        )

    if isinstance(render_profile, Mapping):
        wf = str(render_profile.get("workflow_mode") or "").strip().lower()
        use_realism = False if wf == "draft_turbo_4step" else bool(render_profile.get("use_realism_lora", True))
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

    def _to_subject_tokens(text_in: str) -> str:
        t = str(text_in or "").strip()
        if not t:
            return ""
        # Normalize `<Picture i>` -> `<Subject i>` inside visual narrative & summary for idiomatic Ref2VA
        t = _PICTURE_TOKEN_RE.sub(lambda m: f"<Subject {int(m.group(1))}>", t)
        t = _ANGLE_SUBJECT_RE.sub(lambda m: f"<Subject {int(m.group(1))}>", t)
        t = _BARE_SUBJECT_RE.sub(lambda m: f"<Subject {int(m.group(1))}>", t)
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
        return t

    desc_body = _to_subject_tokens(detailed_description)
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
    summary_clean = re.sub(r"^\s*\[reference\s+generation\]\s*", "", summary_clean, flags=re.IGNORECASE).strip()
    summary_clean = re.sub(r"\br34l1sm\b[\.,:\s]*", "", summary_clean, flags=re.IGNORECASE).strip()
    if not summary_clean:
        # Derive a crisp summary directly from detailed_description (without [Shot 1] prefix)
        plain_desc = re.sub(r"^\s*\[Shot\s+\d+\]\s*", "", desc_body, flags=re.IGNORECASE).strip()
        first_sentence = re.split(r"(?<=[.!?])\s+", plain_desc, maxsplit=1)[0].strip()
        summary_clean = first_sentence or plain_desc

    # Ensure every attached reference slot 1..K is cited in summary or detailed_description (0 ghost refs)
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

    summary_prefix = "[reference generation] r34l1sm " if use_realism else "[reference generation] "
    summary_line = f"{summary_prefix}{summary_clean}".strip()

    subj_def_lines: List[str] = []
    retention_lines: List[str] = []
    for idx, ref in enumerate(refs_list, start=1):
        slot = int(ref.get("picture_slot") or idx)
        kind = _norm_kind(ref)
        if kind == "person":
            subj_def_lines.append(
                f"<Subject {slot}> is the person in <Picture {slot}>, maintaining their exact face, build, and outfit."
            )
            retention_lines.append(
                f"<Subject {slot}> (appears in {shot_list_str}): fully_preserved - exact appearance, face, and clothing from <Picture {slot}> are retained."
            )
        elif kind in ("weapon", "prop", "vehicle"):
            albl = clean_asset_label(ref, fallback_kind=kind)
            subj_def_lines.append(
                f"<Subject {slot}> is the {kind} ({albl}) in <Picture {slot}>, maintaining its exact shape, materials, and proportions."
            )
            retention_lines.append(
                f"<Subject {slot}> (appears in {shot_list_str}): fully_preserved - exact {kind} shape, materials, and proportions from <Picture {slot}> are retained."
            )
        else:  # set
            subj_def_lines.append(
                f"<Subject {slot}> is the location environment in <Picture {slot}>."
            )
            retention_lines.append(
                f"<Subject {slot}> (appears in {shot_list_str}): partially_preserved - key spatial layout, lighting, and environment details from <Picture {slot}> are retained."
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
    render_profile: Optional[Mapping[str, Any]] = None,
    dialogue_mode: str = "non_verbal_only",
) -> Dict[str, str]:
    """
    Technical-only MiniMax-H3 `Ref2VA` prompt validator (zero arbitrary word/sentence/shot caps):
      1. Exact 6 lowercase headers in order and non-empty (`INVALID_REF2VA_SCHEMA`).
      2. `1 <= len(references) <= 9` and 100% `<Picture 1..K>` / `<Subject 1..K>` bijection
         with zero out-of-range slots (`INVALID_PICTURE_SLOT`) and zero ghost references
         (`GHOST_REFERENCE_IMAGE`).
      3. Physical `weapon` / `prop` / `vehicle` entities MUST NOT be defined as `"location environment"`
         (`INVALID_REF2VA_SCHEMA`).
      4. 4-step Turbo / Realism-off guard forbidding `r34l1sm` (`FORBIDDEN_PROFILE_COMBO`).
      5. Channel-scoped `dialogue_mode`: forbids `<d>` tags when `"non_verbal_only"`
         (`SPOKEN_WORDS_EXCEEDED`), permits them when `"dialogue_allowed"`.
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

    # 1. Check all `<Picture i>` and `<Subject i>` indices anywhere in the prompt are within 1..K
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

    # 2. Verify every slot 1..K is bound in `subject_definitions:` and cited in scene body (0 ghost refs)
    subj_def_body = sections["subject_definitions"]
    subj_def_lines = [ln.strip() for ln in subj_def_body.splitlines() if ln.strip()]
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

    # 3. 4-Step Turbo / Realism-off guard
    if isinstance(render_profile, Mapping):
        wf = str(render_profile.get("workflow_mode") or "").strip().lower()
        use_lora = render_profile.get("use_realism_lora")
        if wf == "draft_turbo_4step" or use_lora is False:
            if re.search(r"\br34l1sm\b", prompt, flags=re.IGNORECASE):
                raise FilmsValidationError(
                    "FORBIDDEN_PROFILE_COMBO",
                    "Realism trigger token `r34l1sm` is forbidden when `draft_turbo_4step` or `use_realism_lora=False` is active.",
                    status_code=400,
                    details={"workflow_mode": wf, "use_realism_lora": use_lora},
                )

    # 4. Channel-scoped dialogue guard
    dm = str(dialogue_mode or "non_verbal_only").strip().lower()
    if dm == "non_verbal_only" and _DIALOGUE_TAG_RE.search(prompt):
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


def list_render_profiles() -> List[Dict[str, Any]]:
    """Returns the 3 canonical render profiles in deterministic operator order."""
    return [
        copy.deepcopy(RENDER_PROFILE_REGISTRY["final_20step_realism"]),
        copy.deepcopy(RENDER_PROFILE_REGISTRY["pika_flex_6step_realism"]),
        copy.deepcopy(RENDER_PROFILE_REGISTRY["turbo_4step"]),
    ]


# ---------------------------------------------------------------------------
# Sticky Render Profile Normalization & Hard Safety Invariant
# ---------------------------------------------------------------------------
def resolve_render_profile(
    profile_id: Optional[str] = None,
    *,
    workflow_mode: Optional[str] = None,
    use_realism_lora: Optional[bool] = None,
    realism_lora_strength: Optional[float] = None,
    strict: bool = True,
) -> Dict[str, Any]:
    """
    Normalizes render profile selection and enforces the hard 4-step Turbo safety guard:
      - `draft_turbo_4step` + `use_realism_lora=True` MUST raise `FORBIDDEN_PROFILE_COMBO`
        when `strict=True`, or coerce `use_realism_lora=False, realism_lora_strength=0.0`
        when `strict=False` (UI profile switching coercion).
    """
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
        elif RENDER_PROFILE_REGISTRY[resolved_id]["workflow_mode"] != norm_wf:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                f"render_profile '{resolved_id}' does not match workflow_mode '{norm_wf}'.",
                status_code=400,
            )

    if resolved_id is None:
        resolved_id = DEFAULT_RENDER_PROFILE_ID

    base = copy.deepcopy(RENDER_PROFILE_REGISTRY[resolved_id])
    eff_wf = base["workflow_mode"]

    if eff_wf == "draft_turbo_4step":
        if strict and use_realism_lora is True:
            raise FilmsValidationError(
                "FORBIDDEN_PROFILE_COMBO",
                "FORBIDDEN COMBINATION: 4-step Turbo (`draft_turbo_4step`) cannot be combined with "
                "Realism LoRA (`use_realism_lora=True`). Disable Realism LoRA or switch to "
                "`final_20step_realism` / `pika_flex_6step_realism`.",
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
                "FORBIDDEN COMBINATION: 4-step Turbo requires `realism_lora_strength == 0.0` with Realism LoRA disabled.",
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

    # Non-turbo profiles (final_20step or draft_pika_flex)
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

    raw_profile = raw_ch.get("render_profile") or DEFAULT_RENDER_PROFILE_ID
    try:
        resolved_profile = resolve_render_profile(str(raw_profile), strict=False)
    except FilmsValidationError:
        resolved_profile = resolve_render_profile(DEFAULT_RENDER_PROFILE_ID, strict=False)

    backend = str(raw_ch.get("compiler_backend") or DEFAULT_COMPILER_BACKEND).strip().lower()
    if backend not in VALID_COMPILER_BACKENDS:
        backend = DEFAULT_COMPILER_BACKEND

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

    return {
        "channel_id": cid,
        "display_title": display_title,
        "aesthetic_vibe": aesthetic_vibe,
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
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

    if "display_title" in patch and patch.get("display_title") is not None:
        title_str = str(patch["display_title"]).strip()
        if title_str:
            current_ch["display_title"] = title_str

    if "aesthetic_vibe" in patch:
        vibe_val = patch.get("aesthetic_vibe")
        current_ch["aesthetic_vibe"] = None if vibe_val is None else str(vibe_val).strip()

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

    if (
        "render_profile" in patch
        or "profile_id" in patch
        or "workflow_mode" in patch
        or "use_realism_lora" in patch
    ):
        req_profile = patch.get("render_profile") or patch.get("profile_id")
        req_wf = patch.get("workflow_mode")
        req_lora = patch.get("use_realism_lora")
        req_strength = patch.get("realism_lora_strength")
        strict_flag = bool(patch.get("strict", True))
        resolved = resolve_render_profile(
            profile_id=str(req_profile) if req_profile is not None else None,
            workflow_mode=str(req_wf) if req_wf is not None else None,
            use_realism_lora=bool(req_lora) if req_lora is not None else None,
            realism_lora_strength=float(req_strength) if req_strength is not None else None,
            strict=strict_flag,
        )
        current_ch["render_profile"] = resolved["profile_id"]

    if "compiler_backend" in patch and patch.get("compiler_backend") is not None:
        backend = str(patch["compiler_backend"]).strip().lower()
        if backend not in VALID_COMPILER_BACKENDS:
            raise FilmsValidationError(
                "INVALID_COMPILER_BACKEND",
                f"Unsupported compiler_backend '{backend}'. Choose one of: {', '.join(VALID_COMPILER_BACKENDS)}.",
                status_code=400,
            )
        current_ch["compiler_backend"] = backend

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

    if "seed_bank" in patch:
        sb = patch.get("seed_bank")
        if sb is None:
            current_ch["seed_bank"] = None
        else:
            current_ch["seed_bank"] = normalize_seed_bank(sb, allow_empty=True)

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
    """Reads persistent sticky render profile from `~/.platodoom/config.json`, defaulting to 20-step + Realism @ 0.65."""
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
    resolved = resolve_render_profile(
        profile_id=profile_id,
        workflow_mode=workflow_mode,
        use_realism_lora=use_realism_lora,
        realism_lora_strength=realism_lora_strength,
        strict=strict,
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
    sticky = prefs["sticky_render_profile"]

    display_title = str(ov.get("display_title") or "").strip() or prefs["display_title"]
    aesthetic_vibe = (
        str(ov.get("aesthetic_vibe")).strip()
        if "aesthetic_vibe" in ov and ov.get("aesthetic_vibe") is not None
        else prefs["aesthetic_vibe"]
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

    if cid == KNIGHTCORE_CHANNEL_ID:
        style_bible = get_knightcore_style_bible()
        style_bible["aesthetic_vibe"] = aesthetic_vibe or KNIGHTCORE_DEFAULT_AESTHETIC_VIBE
        style_bible["dialogue_mode"] = dialogue_mode
        style_bible["music_mode"] = music_mode
        style_bible["episode_mode"] = episode_mode
        description = str(ov.get("description") or "").strip() or (
            "Candid 2000s / late-night found-footage physical comedy in everyday modern settings "
            "using native 6-section MiniMax-H3 Ref2VA prompting."
        )
        disamb = style_bible["disambiguation_rule"]
    else:
        style_bible = {
            "version": KNIGHTCORE_STYLE_BIBLE_VERSION,
            "aesthetic_vibe": aesthetic_vibe,
            "disambiguation_rule": aesthetic_vibe or f"Preserve <Picture 1..K> identity faithfully for channel '{cid}'.",
            "aspect_ratio": "16:9",
            "resolution": "1344x768",
            "dialogue_mode": dialogue_mode,
            "music_mode": music_mode,
            "episode_mode": episode_mode,
            "montage_pacing": {
                "default_mode": episode_mode,
                "clip_count_range": [MIN_EPISODE_CLIPS, MAX_EPISODE_CLIPS],
                "default_clip_count": prefs["default_clip_count"],
                "frame_ladder_24fps": list(VALID_CLIP_NUM_FRAMES),
                "zero_cross_clip_carryover": True,
            },
        }
        description = str(ov.get("description") or "").strip() or (
            aesthetic_vibe[:220] if aesthetic_vibe else f"Custom MiniMax-H3 Ref2VA channel '{cid}'."
        )
        disamb = style_bible["disambiguation_rule"]

    if "seed_bank" in ov and ov.get("seed_bank") is not None:
        seed_bank = normalize_seed_bank(ov["seed_bank"], allow_empty=True)
    else:
        seed_bank = copy.deepcopy(prefs["seed_bank"])

    if "camera_styles" in ov and ov.get("camera_styles") is not None:
        camera_styles = normalize_camera_styles(ov["camera_styles"])
    elif cid == KNIGHTCORE_CHANNEL_ID:
        camera_styles = get_default_knightcore_camera_styles()
    else:
        camera_styles = []

    return {
        "schema_version": 2,
        "channel_id": cid,
        "display_title": display_title,
        "description": description,
        "aesthetic_vibe": style_bible["aesthetic_vibe"],
        "aesthetics_markdown": load_channel_aesthetics_markdown(cid) if cid == KNIGHTCORE_CHANNEL_ID else style_bible["aesthetic_vibe"],
        "disambiguation_rule": disamb,
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "default_clip_count": int(ov.get("default_clip_count") or prefs["default_clip_count"]),
        "min_clips": MIN_EPISODE_CLIPS,
        "max_clips": MAX_EPISODE_CLIPS,
        "clip_duration_sec": CLIP_DURATION_SEC,
        "clip_num_frames": CLIP_NUM_FRAMES,
        "fps": CLIP_FPS,
        "width": CLIP_WIDTH,
        "height": CLIP_HEIGHT,
        "sticky_render_profile": {
            "profile_id": sticky["profile_id"],
            "workflow_mode": sticky["workflow_mode"],
            "use_realism_lora": sticky["use_realism_lora"],
            "realism_lora_strength": sticky["realism_lora_strength"],
            "realism_trigger_token": sticky.get("realism_trigger_token", ""),
        },
        "style_bible": style_bible,
        "camera_styles": camera_styles,
        "seed_bank": seed_bank,
        "music_mix_defaults": get_knightcore_music_mix_defaults(),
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
}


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


def inspect_audio_payload(
    data: bytes,
    filename: str = "music.mp3",
    *,
    max_bytes: int = MAX_AUDIO_UPLOAD_BYTES,
) -> Dict[str, Any]:
    """
    Pure-stdlib magic-byte & header validator for `knightcore` music tracks (`.mp3` and `.wav`).
    Rejects empty payloads, payloads > 50 MiB, non-audio files, and extension/magic mismatches
    with `FilmsValidationError("INVALID_AUDIO_FORMAT", status_code=400)`.
    """
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            "Audio file is empty (0 bytes). Upload a valid .mp3 or .wav track.",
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
    if ext_lower and ext_lower not in (".mp3", ".wav"):
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            f"Unsupported audio extension '{ext_lower}'. Only .mp3 and .wav tracks are accepted.",
            status_code=400,
        )

    if size_bytes >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        parsed = _parse_wav_payload(raw)
    elif raw[:3] == b"ID3" or (size_bytes >= 4 and raw[0] == 0xFF and (raw[1] & 0xE0) == 0xE0):
        parsed = _parse_mp3_payload(raw)
    else:
        raise FilmsValidationError(
            "INVALID_AUDIO_FORMAT",
            f"File '{clean_initial}' failed .mp3 (ID3/MPEG sync) and .wav (RIFF/WAVE) magic-byte verification.",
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

    final_name = f"{stem}{ext_lower or parsed['canonical_ext']}"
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
) -> Dict[str, Any]:
    """
    Validates and returns a normalized deep copy of `episode.json` enforcing technical contracts:
      - Valid `channel_id` slug (`CHANNEL_ID_RE`), `3 <= clip_count <= 8`, contiguous `clip_index == 1..N`
      - Every clip: `num_frames` in `(56, 73, 90, 107, 124)`, `fps == 24`, `1344x768`, non-empty `prompt`
      - `1 <= len(references) <= 9` per clip across `person`, `weapon`, `prop`, `vehicle`, and `set`
      - Channel-scoped `dialogue_mode`: `"non_verbal_only"` enforces 0 spoken words & zero `<d>` tags;
        `"dialogue_allowed"` permits spoken dialogue and `<d>...</d>` tags
      - 6-section `Ref2VA` prompts pass technical-only `validate_ref2va_prompt`; legacy flat prompts
        pass `normalize_clip_picture_tokens` + `validate_picture_tokens`
      - Render profile passes `resolve_render_profile(..., strict=strict_profile)` (forbidding 4-step Turbo + Realism)
    """
    if not isinstance(manifest, Mapping):
        raise FilmsValidationError("INVALID_EPISODE_MANIFEST", "Episode manifest must be a JSON object.")

    cid = validate_channel_id(str(manifest.get("channel_id") or KNIGHTCORE_CHANNEL_ID))
    episode_id = _sanitize_episode_id(manifest.get("episode_id"))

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

    raw_video_spec = manifest.get("video_spec") if isinstance(manifest.get("video_spec"), Mapping) else {}
    width = int(raw_video_spec.get("width", CLIP_WIDTH))
    height = int(raw_video_spec.get("height", CLIP_HEIGHT))
    fps = int(raw_video_spec.get("fps", CLIP_FPS))
    num_frames = int(raw_video_spec.get("num_frames", CLIP_NUM_FRAMES))
    clip_duration = float(raw_video_spec.get("clip_duration_sec", CLIP_DURATION_SEC))
    video_crf = float(raw_video_spec.get("video_crf", 14.0))
    export_profile = str(raw_video_spec.get("export_profile") or "mp4_hq").strip()

    if width <= 0 or height <= 0 or width % 32 != 0 or height % 32 != 0:
        raise FilmsValidationError(
            "INVALID_VIDEO_SPEC",
            f"Video dimensions ({width}x{height}) must be positive multiples of 32.",
            status_code=400,
        )
    if width != CLIP_WIDTH or height != CLIP_HEIGHT:
        raise FilmsValidationError(
            "INVALID_VIDEO_SPEC",
            f"Channel '{cid}' requires {CLIP_WIDTH}x{CLIP_HEIGHT}; got {width}x{height}.",
            status_code=400,
        )
    if fps != CLIP_FPS or num_frames not in VALID_CLIP_NUM_FRAMES:
        raise FilmsValidationError(
            "INVALID_VIDEO_SPEC",
            f"Episode clips must use {VALID_CLIP_NUM_FRAMES} frames @ {CLIP_FPS} fps; got {num_frames}f @ {fps}fps.",
            status_code=400,
        )
    if not (0.0 <= video_crf <= 51.0):
        raise FilmsValidationError("INVALID_VIDEO_SPEC", f"video_crf must be within [0.0, 51.0]; got {video_crf}.")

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

        spoken_dialogue = str(raw_clip.get("spoken_dialogue") or "").strip()
        computed_words = count_spoken_words(spoken_dialogue)
        declared_words = raw_clip.get("spoken_word_count")
        effective_words = max(
            computed_words,
            int(declared_words) if isinstance(declared_words, int) and not spoken_dialogue else computed_words,
        )
        if dialogue_mode == "non_verbal_only":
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

        raw_refs = raw_clip.get("references")
        if not isinstance(raw_refs, list) or len(raw_refs) < 1:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Clip {expected_idx} must include at least 1 reference image (1..{MAX_REFS_PER_CLIP}).",
                status_code=400,
            )
        if len(raw_refs) > MAX_REFS_PER_CLIP:
            raise FilmsValidationError(
                "CLIP_LIMIT_EXCEEDED",
                f"Clip {expected_idx} has {len(raw_refs)} references, exceeding MiniMax-H3's ceiling of {MAX_REFS_PER_CLIP}.",
                status_code=400,
            )

        norm_refs: List[Dict[str, Any]] = []
        person_ord = 0
        item_ord = 0
        set_ord = 0
        for slot_idx, ref in enumerate(raw_refs, start=1):
            if not isinstance(ref, Mapping):
                raise FilmsValidationError("INVALID_EPISODE_MANIFEST", f"Clip {expected_idx} reference #{slot_idx} must be an object.")
            fid = str(ref.get("drive_file_id") or ref.get("id") or "").strip()
            fname = str(ref.get("drive_name") or ref.get("name") or "").strip()
            if not fid and not fname:
                raise FilmsValidationError(
                    "MISSING_ASSET",
                    f"Clip {expected_idx} reference #{slot_idx} is missing drive_file_id and drive_name.",
                    status_code=400,
                )
            raw_kind = str(ref.get("kind") or "").strip().lower()
            raw_cat = str(ref.get("category") or "").strip().lower()
            raw_sub = str(ref.get("asset_subfolder") or "").strip().lower()

            if raw_kind in ("weapon", "prop", "vehicle") or raw_cat == "assets" or raw_sub in VALID_ASSET_SUBFOLDERS:
                subfolder = raw_sub if raw_sub in VALID_ASSET_SUBFOLDERS else KIND_TO_ASSET_SUBFOLDER.get(raw_kind, "props")
                kind = raw_kind if raw_kind in ("weapon", "prop", "vehicle") else ASSET_SUBFOLDER_TO_KIND.get(subfolder, "prop")
                category = "assets"
                item_ord += 1
                albl = clean_asset_label(ref, fallback_kind=kind)
                default_rel = f"PLATODOOM_FILMS_REFS/assets/{subfolder}/{fname}"
                ref_entry: Dict[str, Any] = {
                    "picture_slot": slot_idx,
                    "kind": kind,
                    "label": str(ref.get("label") or albl),
                    "asset_label": albl,
                    "asset_subfolder": subfolder,
                    "item_id": str(ref.get("item_id") or f"item_{item_ord}"),
                    "drive_file_id": fid,
                    "drive_name": fname,
                    "category": category,
                    "drive_rel_path": str(ref.get("drive_rel_path") or default_rel),
                }
            elif raw_kind == "person" or raw_cat == "people":
                kind = "person"
                category = "people"
                person_ord += 1
                ref_entry = {
                    "picture_slot": slot_idx,
                    "kind": kind,
                    "label": str(ref.get("label") or f"Subject {person_ord}"),
                    "drive_file_id": fid,
                    "drive_name": fname,
                    "category": category,
                    "drive_rel_path": str(ref.get("drive_rel_path") or f"PLATODOOM_FILMS_REFS/people/{fname}"),
                }
            else:
                kind = "set"
                category = "sets"
                set_ord += 1
                ref_entry = {
                    "picture_slot": slot_idx,
                    "kind": kind,
                    "label": str(ref.get("label") or f"Set {set_ord}"),
                    "set_id": str(ref.get("set_id") or f"set_{set_ord}"),
                    "drive_file_id": fid,
                    "drive_name": fname,
                    "category": category,
                    "drive_rel_path": str(ref.get("drive_rel_path") or f"{DEFAULT_STUDIO_ROOT_NAME}/channels/{cid}/sets/{fname}"),
                }
            norm_refs.append(ref_entry)

        prompt_text = normalize_clip_picture_tokens(prompt_text, norm_refs)
        if is_ref2va_prompt(prompt_text):
            validate_ref2va_prompt(
                prompt_text,
                norm_refs,
                render_profile=resolved_rp,
                dialogue_mode=dialogue_mode,
            )
        else:
            validate_picture_tokens(prompt_text, len(norm_refs))
            if (resolved_rp["workflow_mode"] == "draft_turbo_4step" or not resolved_rp["use_realism_lora"]) and re.search(
                r"\br34l1sm\b", prompt_text, flags=re.IGNORECASE
            ):
                raise FilmsValidationError(
                    "FORBIDDEN_PROFILE_COMBO",
                    "Realism trigger token `r34l1sm` is forbidden when `draft_turbo_4step` or `use_realism_lora=False` is active.",
                    status_code=400,
                )
            if dialogue_mode == "non_verbal_only" and _DIALOGUE_TAG_RE.search(prompt_text):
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
            "craft_lookup_terms": [str(t).strip() for t in (raw_clip.get("craft_lookup_terms") or []) if str(t).strip()],
            "duration_sec": round(c_dur, 2),
            "num_frames": c_frames,
            "fps": CLIP_FPS,
            "seed": seed_val,
            "prompt": prompt_text,
            "spoken_dialogue": spoken_dialogue,
            "spoken_word_count": effective_words,
            "references": norm_refs,
        }
        if raw_clip.get("camera_style_id"):
            clip_out["camera_style_id"] = str(raw_clip.get("camera_style_id"))
        if raw_clip.get("camera_style_label"):
            clip_out["camera_style_label"] = str(raw_clip.get("camera_style_label"))
        normalized_clips.append(clip_out)

    raw_assets = manifest.get("assets") if isinstance(manifest.get("assets"), Mapping) else {}
    assets_out: Dict[str, Any] = {
        "subjects": copy.deepcopy(list(raw_assets.get("subjects") or [])),
        "items": copy.deepcopy(list(raw_assets.get("items") or [])),
        "sets": copy.deepcopy(list(raw_assets.get("sets") or [])),
        "music": copy.deepcopy(raw_assets.get("music")) if isinstance(raw_assets.get("music"), Mapping) else None,
    }
    has_person_ref = any(
        isinstance(s, Mapping) and (s.get("drive_file_id") or s.get("id") or s.get("drive_name") or s.get("name"))
        for s in (assets_out.get("subjects") or [])
    ) or any(
        r.get("kind") == "person" or r.get("category") == "people"
        for clip in normalized_clips
        for r in (clip.get("references") or [])
    )
    has_item_ref = any(
        isinstance(it, Mapping) and (it.get("drive_file_id") or it.get("id") or it.get("drive_name") or it.get("name"))
        for it in (assets_out.get("items") or [])
    ) or any(
        r.get("kind") in ("weapon", "prop", "vehicle") or r.get("category") == "assets"
        for clip in normalized_clips
        for r in (clip.get("references") or [])
    )
    if not has_person_ref and not (cid != KNIGHTCORE_CHANNEL_ID and has_item_ref):
        raise FilmsValidationError(
            "MISSING_ASSET",
            "Episode manifest must include at least one subject reference from people/ (<Picture 1..K>).",
            status_code=400,
        )
    if assets_out["music"] is not None:
        mix_defaults = get_knightcore_music_mix_defaults()
        user_mix = assets_out["music"].get("mix_config")
        merged_mix = dict(mix_defaults)
        if isinstance(user_mix, Mapping):
            merged_mix.update(user_mix)
        # Keep cut crossfade strictly inside Spec 881 [0.10, 0.20] band
        xfade = float(merged_mix.get("cut_audio_crossfade_sec", merged_mix.get("cut_crossfade_sec", 0.15)))
        xfade = max(0.10, min(0.20, xfade))
        merged_mix["cut_audio_crossfade_sec"] = round(xfade, 3)
        merged_mix["cut_crossfade_sec"] = round(xfade, 3)
        assets_out["music"]["mix_config"] = merged_mix

    raw_tel = manifest.get("compiler_telemetry") if isinstance(manifest.get("compiler_telemetry"), Mapping) else {}
    telemetry_out = {
        "level2_enabled": bool(raw_tel.get("level2_enabled", True)),
        "backend": str(raw_tel.get("backend") or DEFAULT_COMPILER_BACKEND),
        "craft_lookup_terms": [str(t).strip() for t in (raw_tel.get("craft_lookup_terms") or []) if str(t).strip()],
        "latency_ms": float(raw_tel.get("latency_ms", 0.0) or 0.0),
        "reroll_history": copy.deepcopy(list(raw_tel.get("reroll_history") or [])),
    }

    return {
        "schema_version": 2,
        "episode_id": episode_id,
        "channel_id": cid,
        "dialogue_mode": dialogue_mode,
        "music_mode": music_mode,
        "episode_mode": episode_mode,
        "created_at": str(manifest.get("created_at") or _utc_now_iso()),
        "premise": str(manifest.get("premise") or "").strip(),
        "clip_count": clip_count,
        "zero_cross_clip_carryover": True,
        "video_spec": {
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
            "use_realism_lora": resolved_rp["use_realism_lora"],
            "realism_lora_strength": resolved_rp["realism_lora_strength"],
            "realism_trigger_token": resolved_rp.get("realism_trigger_token", ""),
            "steps": resolved_rp["steps"],
            "sampler": resolved_rp["sampler"],
            "scheduler": resolved_rp["scheduler"],
            "custom_sigmas": resolved_rp.get("custom_sigmas"),
        },
        "assets": assets_out,
        "clips": normalized_clips,
        "compiler_telemetry": telemetry_out,
    }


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
        Lists all available channels by merging `~/.platodoom/config.json` (`films.channels`),
        default `'knightcore'`, and (when Drive-authenticated) valid child folders under
        `<StudioRoot>/channels/` matching `CHANNEL_ID_RE`.
        """
        eff_env = dict(env) if env is not None else dict(self.drive_client._eff_env())
        cfg = load_user_config(env=eff_env)
        films_block = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
        local_channels = films_block.get("channels") if isinstance(films_block.get("channels"), Mapping) else {}

        channel_ids: List[str] = [KNIGHTCORE_CHANNEL_ID]
        for raw_cid in sorted(local_channels.keys()):
            norm_cid = str(raw_cid or "").strip().lower()
            if norm_cid and CHANNEL_ID_RE.fullmatch(norm_cid) and norm_cid not in channel_ids:
                channel_ids.append(norm_cid)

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
                        if fname and CHANNEL_ID_RE.fullmatch(fname) and fname not in channel_ids:
                            channel_ids.append(fname)
            except Exception:
                pass

        # Keep `knightcore` first, followed by alphabetical custom channels
        ordered_ids = [KNIGHTCORE_CHANNEL_ID] + sorted(c for c in channel_ids if c != KNIGHTCORE_CHANNEL_ID)
        summaries: List[Dict[str, Any]] = []
        for cid in ordered_ids:
            prefs = get_channel_preferences(cid, config=cfg, env=eff_env)
            summaries.append(
                {
                    "channel_id": cid,
                    "display_title": prefs["display_title"],
                    "aesthetic_vibe": prefs["aesthetic_vibe"],
                    "dialogue_mode": prefs["dialogue_mode"],
                    "music_mode": prefs["music_mode"],
                    "episode_mode": prefs["episode_mode"],
                    "default_clip_count": prefs["default_clip_count"],
                    "render_profile": prefs["render_profile"],
                }
            )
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
        Creates a new channel under `~/.platodoom/config.json` and (when Drive-authenticated)
        `PLATODOOM_FILMS/channels/<channel_id>/channel.json`. Validates slug strictly via `CHANNEL_ID_RE`.
        """
        if not isinstance(payload, Mapping):
            raise FilmsValidationError("INVALID_CHANNEL_SETTINGS", "Channel creation payload must be a JSON object.", status_code=400)
        eff_env = dict(env) if env is not None else dict(self.drive_client._eff_env())
        cid = validate_channel_id(str(payload.get("channel_id") or ""))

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
        set_active = bool(payload.get("set_active", True))

        prefs_patch: Dict[str, Any] = {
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
        folders = self.ensure_channel_pack_folders(cid)
        ch_folder_id = folders["channel_folder_id"]
        existing = self._find_named_file_in_folder(ch_folder_id, "channel.json")

        default_manifest = build_default_channel_manifest(cid, env=eff_env)
        if existing and existing.get("id"):
            try:
                loaded = self.read_json_file(str(existing["id"]))
                merged = copy.deepcopy(default_manifest)
                merged.update(loaded)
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
                    # Non-knightcore custom channels preserve custom aesthetic_vibe, toggles, and seed_bank
                    if "seed_bank" not in loaded or loaded["seed_bank"] is None:
                        merged["seed_bank"] = copy.deepcopy(default_manifest["seed_bank"])
                    elif isinstance(loaded["seed_bank"], list):
                        merged["seed_bank"] = normalize_seed_bank(loaded["seed_bank"], allow_empty=True)
                    if not isinstance(merged.get("style_bible"), dict):
                        merged["style_bible"] = copy.deepcopy(default_manifest["style_bible"])
                    if "aesthetic_vibe" not in loaded:
                        merged["aesthetic_vibe"] = str(
                            (merged.get("style_bible") or {}).get("aesthetic_vibe") or default_manifest["aesthetic_vibe"]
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
                    strict=False,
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
        folders = self.ensure_channel_pack_folders(cid)
        ch_folder_id = folders["channel_folder_id"]
        out = copy.deepcopy(dict(manifest))
        out["channel_id"] = cid
        out["schema_version"] = 2
        raw_rp = out.get("sticky_render_profile") if isinstance(out.get("sticky_render_profile"), Mapping) else {}
        norm_rp = resolve_render_profile(
            profile_id=raw_rp.get("profile_id"),
            workflow_mode=raw_rp.get("workflow_mode"),
            use_realism_lora=raw_rp.get("use_realism_lora"),
            realism_lora_strength=raw_rp.get("realism_lora_strength"),
            strict=True,
        )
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
            clips_present = sorted(n for n in names if re.fullmatch(r"clip_\d{2}\.mp4", n))
            master_name = f"master_{ep_id}.mp4"
            master_file = names.get(master_name)
            manifest_file = names.get("episode.json")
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
                    "master_file_id": str(master_file["id"]) if master_file else None,
                    "drive_rel_path": f"{folders['studio_root_name']}/channels/{cid}/episodes/{ep_id}/episode.json",
                }
            )
        return episodes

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

        prefs = get_channel_preferences(cid, env=eff_env)
        episodes = self.list_episodes(cid)
        manifest_obj = manifest_bundle["manifest"]
        canonical_seed_bank = (
            copy.deepcopy(manifest_obj["seed_bank"])
            if isinstance(manifest_obj.get("seed_bank"), list)
            else copy.deepcopy(prefs["seed_bank"])
        )
        channels_listing = self.list_channels(env=eff_env)

        return {
            "ok": True,
            "channel_id": cid,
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
            "music": music_list,
            "episodes": episodes,
        }

    def validate_episode_assets_on_drive(self, manifest: Mapping[str, Any]) -> Dict[str, Any]:
        """
        Fail-fast Drive asset pre-flight: checks every referenced `<Picture N>` person ortho,
        physical asset (`assets/{props,weapons,vehicles}`), optional set image, and optional music
        track via Drive `files/{id}?fields=id,name,size,trashed,parents`.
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
            "episode": normalized,
        }
