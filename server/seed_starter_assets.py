#!/usr/bin/env python3
"""
server/seed_starter_assets.py — Curated Starter Reference Character (`refs/people/`) &
`<= 15.0s` Starter Reference Video (`refs/videos/`) GCS Seeder for Spec 005 (§4.3.1).

Ensures first-time visitors on the `{Public TikTok-Style Website}` have ready-to-use:
  - Full-color `1024x1024` `#FFFFFF` RGB PNG frontal-orthographic starter characters in `refs/people/`
    (validated against `inspect_image_payload` and single-subject full-color topology).
  - Playable H.264 + AAC `.mp4` starter performance clips (`4.0s <= 15.0s`) in `refs/videos/`
    across both `9:16` (`768x1344`) and `16:9` (`1280x720`) aspect ratios, verified via
    `inspect_video_file_with_ffprobe` and annotated with `default_target_description`.
  - Default `knightcore` (`ref2va`) and `character-swap` channel manifests + starter set image,
    plus bucket CORS (`GET,HEAD,OPTIONS`) and public-read IAM (`allUsers` `objectViewer`).
"""

from __future__ import annotations

import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Mapping, Optional, Tuple

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from platodoom.character_swap import inspect_video_file_with_ffprobe  # noqa: E402
from platodoom.films import inspect_image_payload  # noqa: E402
from platodoom.gcs_storage import (  # noqa: E402
    FilmsGCSStore,
    GCSStorageError,
    resolve_gcs_runtime_config,
)
from platodoom.web_api import build_public_gcs_url  # noqa: E402

STARTER_CHARACTER_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "filename": "starter_knight_paladin.png",
        "label": "Crimson Paladin",
        "cape_rgb": (142, 24, 38),
        "tunic_rgb": (48, 72, 132),
        "armor_rgb": (146, 158, 166),
        "skin_rgb": (224, 178, 146),
        "hair_rgb": (52, 36, 28),
        "boot_rgb": (58, 42, 34),
        "accent_rgb": (214, 168, 62),
    },
    {
        "filename": "starter_cyber_oracle.png",
        "label": "Temple Oracle",
        "cape_rgb": (28, 96, 114),
        "tunic_rgb": (54, 128, 108),
        "armor_rgb": (168, 178, 184),
        "skin_rgb": (196, 144, 112),
        "hair_rgb": (26, 30, 38),
        "boot_rgb": (40, 48, 56),
        "accent_rgb": (123, 216, 230),
    },
)

STARTER_VIDEO_SPECS: Tuple[Dict[str, Any], ...] = (
    {
        "filename": "starter_stage_solo_9x16.mp4",
        "width": 768,
        "height": 1344,
        "duration_sec": 4.0,
        "fps": 24,
        "bg_hex": "0x102028",
        "actor_hex": "0xc92832",
        "secondary_hex": "0x2658b8",
        "default_target_description": "the central performer standing in the foreground",
    },
    {
        "filename": "starter_temple_duel_16x9.mp4",
        "width": 1280,
        "height": 720,
        "duration_sec": 4.0,
        "fps": 24,
        "bg_hex": "0x16242b",
        "actor_hex": "0xd9483b",
        "secondary_hex": "0x4b7f52",
        "default_target_description": "the character standing on the left side of the frame",
    },
)

STARTER_SET_FILENAME: str = "starter_moonlit_ruins_set.png"


def synthesize_starter_character_png(spec: Mapping[str, Any]) -> bytes:
    """
    Renders a deterministic, contiguous single-character `1024x1024` `#FFFFFF` 24-bit RGB PNG
    frontal silhouette/portrait passing both `inspect_image_payload` and `person_ortho.audit_single_view`.
    """
    from PIL import Image, ImageDraw

    canvas_size = 1024
    im = Image.new("RGB", (canvas_size, canvas_size), (255, 255, 255))
    draw = ImageDraw.Draw(im)

    cape = tuple(spec["cape_rgb"])
    tunic = tuple(spec["tunic_rgb"])
    armor = tuple(spec["armor_rgb"])
    skin = tuple(spec["skin_rgb"])
    hair = tuple(spec["hair_rgb"])
    boot = tuple(spec["boot_rgb"])
    accent = tuple(spec["accent_rgb"])

    cx = canvas_size // 2  # 512

    # Continuous cape backdrop connecting shoulders through torso/hips so foreground is 1 connected component
    draw.polygon(
        [(cx - 135, 250), (cx + 135, 250), (cx + 168, 760), (cx - 168, 760)],
        fill=cape,
    )
    # Legs & boots (overlapping torso/cape continuously, well inside top/bottom margins [108..918])
    draw.rectangle([cx - 82, 560, cx - 22, 835], fill=armor)
    draw.rectangle([cx + 22, 560, cx + 82, 835], fill=armor)
    draw.rounded_rectangle([cx - 92, 815, cx - 16, 912], radius=14, fill=boot)
    draw.rounded_rectangle([cx + 16, 815, cx + 92, 912], radius=14, fill=boot)

    # Arms & gauntlets/hands (connected directly to shoulder pauldrons)
    draw.polygon([(cx - 138, 255), (cx - 92, 255), (cx - 156, 565), (cx - 196, 555)], fill=tunic)
    draw.polygon([(cx + 92, 255), (cx + 138, 255), (cx + 196, 555), (cx + 156, 565)], fill=tunic)
    draw.ellipse([cx - 202, 540, cx - 150, 592], fill=skin)
    draw.ellipse([cx + 150, 540, cx + 202, 592], fill=skin)

    # Torso & belt
    draw.rounded_rectangle([cx - 102, 248, cx + 102, 600], radius=24, fill=tunic)
    draw.polygon([(cx - 84, 268), (cx + 84, 268), (cx + 62, 470), (cx - 62, 470)], fill=armor)
    draw.rectangle([cx - 104, 505, cx + 104, 542], fill=accent)
    draw.ellipse([cx - 22, 320, cx + 22, 364], fill=accent)

    # Shoulder pauldrons
    draw.pieslice([cx - 158, 232, cx - 64, 312], start=180, end=360, fill=armor)
    draw.pieslice([cx + 64, 232, cx + 158, 312], start=180, end=360, fill=armor)

    # Neck & Head (overlapping torso y=248 so 0 detached islands)
    draw.rectangle([cx - 28, 206, cx + 28, 264], fill=skin)
    draw.ellipse([cx - 68, 108, cx + 68, 232], fill=hair)
    draw.ellipse([cx - 56, 126, cx + 56, 232], fill=skin)
    # Crown/visor accent & facial features
    draw.rectangle([cx - 54, 126, cx + 54, 144], fill=accent)
    draw.ellipse([cx - 28, 164, cx - 12, 178], fill=(32, 38, 46))
    draw.ellipse([cx + 12, 164, cx + 28, 178], fill=(32, 38, 46))
    draw.rounded_rectangle([cx - 16, 202, cx + 16, 210], radius=3, fill=(168, 86, 82))

    buf = BytesIO()
    im.save(buf, format="PNG", compress_level=6)
    png_bytes = buf.getvalue()
    inspect_image_payload(png_bytes, str(spec["filename"]))
    return png_bytes


def synthesize_starter_set_png() -> bytes:
    """Renders a `1344x768` moonlit Greco-Roman ruin starter set PNG for `knightcore`."""
    from PIL import Image, ImageDraw

    w, h = 1344, 768
    im = Image.new("RGB", (w, h), (15, 28, 34))
    draw = ImageDraw.Draw(im)

    # Nocturnal mist horizon bands
    for band in range(12):
        y0 = int((h * band) / 12)
        y1 = int((h * (band + 1)) / 12)
        r = min(255, 12 + band * 3)
        g = min(255, 24 + band * 5)
        b = min(255, 32 + band * 6)
        draw.rectangle([0, y0, w, y1], fill=(r, g, b))

    # Moon disc
    draw.ellipse([w // 2 - 90, 70, w // 2 + 90, 250], fill=(182, 224, 232))

    # Stone courtyard floor
    draw.rectangle([0, 540, w, h], fill=(42, 52, 54))
    # Fluted columns left & right
    for x in (140, 290, w - 350, w - 200):
        draw.rectangle([x, 120, x + 64, 560], fill=(96, 110, 108))
        draw.rectangle([x - 12, 540, x + 76, 572], fill=(122, 136, 132))
        draw.rectangle([x - 10, 104, x + 74, 126], fill=(122, 136, 132))
    # Graffiti crimson & cobalt accents on ruin plinth
    draw.line([(135, 420), (195, 395), (165, 450)], fill=(201, 40, 50), width=7)
    draw.line([(w - 205, 410), (w - 145, 435)], fill=(38, 88, 184), width=7)

    buf = BytesIO()
    im.save(buf, format="PNG", compress_level=6)
    png_bytes = buf.getvalue()
    inspect_image_payload(png_bytes, STARTER_SET_FILENAME)
    return png_bytes


def synthesize_starter_video_mp4(
    spec: Mapping[str, Any],
    out_path: Path,
    *,
    enforce_cap: bool = True,
) -> Dict[str, Any]:
    """
    Synthesizes a real H.264 (`yuv420p`, `+faststart`) + AAC `.mp4` clip strictly `<= 15.0s`
    using `ffmpeg` lavfi filters and verifies it via `inspect_video_file_with_ffprobe`.
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg binary is required on PATH to synthesize starter videos.")

    width = int(spec["width"])
    height = int(spec["height"])
    dur = float(spec["duration_sec"])
    fps = int(spec.get("fps") or 24)
    bg_hex = str(spec.get("bg_hex") or "0x102028")
    actor_hex = str(spec.get("actor_hex") or "0xc92832")
    sec_hex = str(spec.get("secondary_hex") or "0x2658b8")

    # Moving figure box so motion + non-black luma poster frames are guaranteed
    box_w = max(96, width // 6)
    box_h = max(220, int(height * 0.48))
    box_y = max(40, (height - box_h) // 2)
    vf_expr = (
        f"drawbox=x='(iw-{box_w})/3 + 40*sin(2*PI*t/{dur:.1f})':y={box_y}:w={box_w}:h={box_h}:color={actor_hex}@0.95:t=fill,"
        f"drawbox=x='2*(iw-{box_w})/3':y={box_y + 24}:w={box_w}:h={box_h - 24}:color={sec_hex}@0.85:t=fill,"
        "format=yuv420p"
    )

    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c={bg_hex}:s={width}x{height}:r={fps}:d={dur:.2f}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=220:sample_rate=44100:duration={dur:.2f}",
        "-vf",
        vf_expr,
        "-af",
        "volume=0.06",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, timeout=30.0)
    probed = inspect_video_file_with_ffprobe(out_path, filename=str(spec["filename"]), extract_thumbnail=False)
    if enforce_cap and float(probed["duration_sec"]) > 15.0:
        raise RuntimeError(f"Starter video exceeded 15.0s cap: {probed['duration_sec']}s")
    return probed


def seed_starter_gcs_assets(
    gcs: FilmsGCSStore,
    *,
    force: bool = False,
    dry_run: bool = False,
    ensure_public_read: bool = True,
) -> Dict[str, Any]:
    """
    Idempotently seeds starter reference characters (`refs/people/`), starter `<= 15.0s`
    videos (`refs/videos/`), and default channel manifests into `{GCS Single Source of Truth}`.
    """
    from platodoom.channels import CHARACTER_SWAP_CHANNEL_ID, KNIGHTCORE_CHANNEL_ID, ChannelGCSStore

    bucket = gcs.bucket or "dry-run-bucket"
    if not dry_run:
        bucket = gcs.require_bucket()

    backbone_res: Dict[str, Any] = {}
    if not dry_run:
        try:
            backbone_res = gcs.initialize_bucket_backbone(
                configure_cors=True,
                ensure_public_read=False,
            )
            if ensure_public_read:
                try:
                    iam_res = gcs.ensure_public_read_iam()
                    backbone_res["public_read_configured"] = bool(iam_res.get("configured"))
                    backbone_res["public_read_iam"] = iam_res
                except GCSStorageError as iam_exc:
                    backbone_res["public_read_configured"] = False
                    backbone_res["public_read_warning"] = iam_exc.message
        except Exception as exc:
            raise RuntimeError(f"Failed initializing GCS bucket '{bucket}': {exc}") from exc

        ch_store = ChannelGCSStore(gcs_store=gcs)
        ch_store.read_or_init_channel_manifest(KNIGHTCORE_CHANNEL_ID)
        ch_store.read_or_init_channel_manifest(CHARACTER_SWAP_CHANNEL_ID)

    tmp_dir = Path(tempfile.mkdtemp(prefix="platodoom_starter_seed_"))
    try:
        try:
            os.chmod(str(tmp_dir), 0o700)
        except OSError:
            pass

        people_results: List[Dict[str, Any]] = []
        for char_spec in STARTER_CHARACTER_SPECS:
            fname = str(char_spec["filename"])
            obj_path = f"refs/people/{fname}"
            png_bytes = synthesize_starter_character_png(char_spec)
            if dry_run:
                people_results.append(
                    {
                        "object_path": obj_path,
                        "name": fname,
                        "size_bytes": len(png_bytes),
                        "mode": "dry_run",
                    }
                )
                continue

            existing = None if force else gcs.head_object(obj_path)
            if existing is not None:
                people_results.append(
                    {
                        "object_path": obj_path,
                        "name": fname,
                        "size_bytes": int(existing.get("size") or len(png_bytes)),
                        "public_url": build_public_gcs_url(bucket, obj_path),
                        "mode": "existing",
                    }
                )
                continue

            local_png = tmp_dir / fname
            local_png.write_bytes(png_bytes)
            uploaded = gcs.put_file_streaming(
                obj_path,
                local_png,
                content_type="image/png",
                conflict_policy="replace",
                custom_metadata={
                    "category": "people",
                    "width": "1024",
                    "height": "1024",
                    "ortho_normalized": "true",
                    "source": "starter",
                },
            )
            people_results.append(
                {
                    "object_path": obj_path,
                    "name": fname,
                    "size_bytes": int(uploaded.get("size_bytes") or len(png_bytes)),
                    "public_url": build_public_gcs_url(bucket, obj_path),
                    "mode": "seeded",
                }
            )

        # Seed starter set in channels/knightcore/sets/
        set_obj_path = f"channels/knightcore/sets/{STARTER_SET_FILENAME}"
        set_bytes = synthesize_starter_set_png()
        set_results: List[Dict[str, Any]] = []
        if dry_run:
            set_results.append({"object_path": set_obj_path, "size_bytes": len(set_bytes), "mode": "dry_run"})
        else:
            existing_set = None if force else gcs.head_object(set_obj_path)
            if existing_set is not None:
                set_results.append(
                    {
                        "object_path": set_obj_path,
                        "public_url": build_public_gcs_url(bucket, set_obj_path),
                        "mode": "existing",
                    }
                )
            else:
                local_set = tmp_dir / STARTER_SET_FILENAME
                local_set.write_bytes(set_bytes)
                gcs.put_file_streaming(
                    set_obj_path,
                    local_set,
                    content_type="image/png",
                    conflict_policy="replace",
                    custom_metadata={
                        "category": "sets",
                        "channel_id": "knightcore",
                        "width": "1344",
                        "height": "768",
                        "source": "starter",
                    },
                )
                set_results.append(
                    {
                        "object_path": set_obj_path,
                        "public_url": build_public_gcs_url(bucket, set_obj_path),
                        "mode": "seeded",
                    }
                )

        video_results: List[Dict[str, Any]] = []
        for vid_spec in STARTER_VIDEO_SPECS:
            vname = str(vid_spec["filename"])
            v_obj_path = f"refs/videos/{vname}"
            local_mp4 = tmp_dir / vname
            probed = synthesize_starter_video_mp4(vid_spec, local_mp4)
            target_desc = str(vid_spec["default_target_description"])

            if dry_run:
                video_results.append(
                    {
                        "object_path": v_obj_path,
                        "name": vname,
                        "duration_sec": probed["duration_sec"],
                        "aspect_ratio": probed["aspect_ratio"],
                        "default_target_description": target_desc,
                        "mode": "dry_run",
                    }
                )
                continue

            existing_vid = None if force else gcs.head_object(v_obj_path)
            if existing_vid is not None:
                video_results.append(
                    {
                        "object_path": v_obj_path,
                        "name": vname,
                        "duration_sec": probed["duration_sec"],
                        "aspect_ratio": probed["aspect_ratio"],
                        "default_target_description": target_desc,
                        "public_url": build_public_gcs_url(bucket, v_obj_path),
                        "mode": "existing",
                    }
                )
                continue

            uploaded_vid = gcs.put_file_streaming(
                v_obj_path,
                local_mp4,
                content_type="video/mp4",
                conflict_policy="replace",
                custom_metadata={
                    "category": "videos",
                    "width": str(probed["width"]),
                    "height": str(probed["height"]),
                    "duration_sec": f"{float(probed['duration_sec']):.3f}",
                    "fps": f"{float(probed['fps']):.3f}",
                    "aspect_ratio": str(probed["aspect_ratio"]),
                    "has_audio": "true" if probed["has_audio"] else "false",
                    "default_target_description": target_desc,
                    "source": "starter",
                },
            )
            video_results.append(
                {
                    "object_path": v_obj_path,
                    "name": vname,
                    "size_bytes": int(uploaded_vid.get("size_bytes") or probed["size_bytes"]),
                    "duration_sec": probed["duration_sec"],
                    "aspect_ratio": probed["aspect_ratio"],
                    "default_target_description": target_desc,
                    "public_url": build_public_gcs_url(bucket, v_obj_path),
                    "mode": "seeded",
                }
            )

        return {
            "ok": True,
            "dry_run": dry_run,
            "bucket": bucket,
            "backbone": backbone_res,
            "people": people_results,
            "sets": set_results,
            "videos": video_results,
        }
    finally:
        shutil.rmtree(str(tmp_dir), ignore_errors=True)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Seed starter reference characters and <=15.0s starter videos into shared GCS."
    )
    parser.add_argument("--bucket", type=str, default=None, help="Target GCS bucket name")
    parser.add_argument("--force", action="store_true", help="Overwrite existing starter objects")
    parser.add_argument("--dry-run", action="store_true", help="Synthesize and validate starter assets locally without uploading")
    parser.add_argument("--no-public-iam", action="store_true", help="Skip allUsers objectViewer IAM binding")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
    args = parser.parse_args(argv)

    gcs_cfg = resolve_gcs_runtime_config()
    eff_bucket = args.bucket or gcs_cfg.get("bucket")
    gcs = FilmsGCSStore(
        bucket=eff_bucket,
        project_id=str(gcs_cfg.get("project_id") or "986841091516"),
        credentials_path=gcs_cfg.get("credentials_path"),
    )
    res = seed_starter_gcs_assets(
        gcs,
        force=bool(args.force),
        dry_run=bool(args.dry_run),
        ensure_public_read=not bool(args.no_public_iam),
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(
            f"[seed_starter_assets] bucket={res['bucket']} dry_run={res['dry_run']} "
            f"people={len(res['people'])} sets={len(res['sets'])} videos={len(res['videos'])}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
