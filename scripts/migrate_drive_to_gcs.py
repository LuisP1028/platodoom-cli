"""
Idempotent, Read-Only Google Drive -> Google Cloud Storage (GCS) Migrator,
Manifest URI Rewriter, and Web-Delivery Catalog Backfiller for PLATODOOM // FILMS.

Guarantees:
- Strictly non-destructive: wraps Drive transport with a hard GET-only guard so zero
  Google Drive files or folders are ever created, modified, trashed, or deleted.
- Idempotent resume: compares Drive `(size, md5Checksum)` against GCS `(size, md5_hash)`
  before downloading, skipping already-transferred objects with zero egress.
- Bounded `<= 16 MiB` streaming buffer via `0o600` temp files.
- Rewrites `channel.json`, `episode.json`, and `swap_job.json` asset references to canonical
  GCS URIs ONLY after referenced objects are verified in GCS, recording any missing/trashed
  Drive files in `unresolvable_references` (never fabricating broken `gs://` links).
"""

from __future__ import annotations

import argparse
import base64
import copy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple
import urllib.parse
import urllib.request

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from platodoom.config import (
    DEFAULT_GCP_PROJECT_ID,
    atomic_write_json,
    resolve_platodoom_config,
    resolve_platodoom_home,
)
from platodoom.gcs_storage import (
    CATALOG_OBJECT_PATH,
    STUDIO_LOGO_OBJECT_PATH,
    FilmsGCSStore,
    GCSStorageError,
    build_gcs_uri,
    encode_object_id,
    package_rendered_video_for_web,
    validate_gcs_object_path,
)

DRIVE_FOLDER_MIME = "application/vnd.google-apps.folder"
DRIVE_GOOGLE_APP_PREFIX = "application/vnd.google-apps."
STREAM_BUFFER_BYTES = 256 * 1024


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _escape_drive_q(val: str) -> str:
    return str(val or "").replace("\\", "\\\\").replace("'", "\\'")


def _md5_hex_to_b64(md5_hex: Optional[str]) -> Optional[str]:
    cleaned = str(md5_hex or "").strip().lower()
    if len(cleaned) != 32:
        return None
    try:
        return base64.b64encode(bytes.fromhex(cleaned)).decode("ascii")
    except ValueError:
        return None


def _sanitize_object_segment(name: str) -> str:
    cleaned = str(name or "").replace("\x00", "").replace("\\", "_").replace("/", "_").strip()
    if not cleaned or cleaned in (".", ".."):
        return "unnamed_asset"
    return cleaned


class _ReadOnlyDriveAdapter:
    """
    Strictly read-only wrapper over `FilmsDriveClient` enforcing `method == "GET"` on every
    Google Drive API v3 call so source Drive state can never be mutated.
    """

    def __init__(self, drive_client: Any) -> None:
        self._client = drive_client
        self.api_base: str = str(getattr(drive_client, "drive_api_base", "https://www.googleapis.com/drive/v3")).rstrip("/")

    def get_json(self, url: str, *, timeout: float = 30.0) -> Dict[str, Any]:
        _, _, data = self._client._drive_request("GET", url, timeout=timeout, expect_json=True)
        return data if isinstance(data, dict) else {}

    def find_folder(self, name: str, parent_id: str = "root") -> Optional[Dict[str, Any]]:
        q = (
            f"name = '{_escape_drive_q(name)}' and "
            f"mimeType = '{DRIVE_FOLDER_MIME}' and "
            f"'{_escape_drive_q(parent_id)}' in parents and "
            "trashed = false"
        )
        params = urllib.parse.urlencode(
            {"q": q, "fields": "files(id,name,mimeType)", "pageSize": 10}
        )
        res = self.get_json(f"{self.api_base}/files?{params}")
        files = res.get("files") if isinstance(res.get("files"), list) else []
        return dict(files[0]) if files else None

    def list_children(self, parent_id: str) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        page_token: Optional[str] = None
        while True:
            q = f"'{_escape_drive_q(parent_id)}' in parents and trashed = false"
            query: Dict[str, Any] = {
                "q": q,
                "fields": "nextPageToken,files(id,name,mimeType,size,md5Checksum,modifiedTime,trashed)",
                "pageSize": 500,
            }
            if page_token:
                query["pageToken"] = page_token
            res = self.get_json(f"{self.api_base}/files?{urllib.parse.urlencode(query)}")
            for f in res.get("files") or []:
                if isinstance(f, Mapping) and not f.get("trashed"):
                    out.append(dict(f))
            next_tok = str(res.get("nextPageToken") or "").strip()
            if not next_tok:
                break
            page_token = next_tok
        return out

    def get_file_meta(self, file_id: str) -> Optional[Dict[str, Any]]:
        fid = str(file_id or "").strip()
        if not fid:
            return None
        url = (
            f"{self.api_base}/files/{urllib.parse.quote(fid, safe='')}"
            "?fields=id,name,mimeType,size,md5Checksum,modifiedTime,trashed"
        )
        try:
            meta = self.get_json(url)
        except Exception:
            return None
        if not isinstance(meta, Mapping) or meta.get("trashed") is True:
            return None
        return dict(meta)

    def read_json_object(self, file_id: str) -> Dict[str, Any]:
        url = f"{self.api_base}/files/{urllib.parse.quote(file_id, safe='')}?alt=media"
        _, _, raw = self._client._drive_request("GET", url, timeout=30.0, expect_json=False)
        parsed = json.loads(bytes(raw).decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError(f"Drive JSON file '{file_id}' did not contain a top-level object.")
        return parsed

    def download_to_temp_file(self, file_id: str, dest_path: Path) -> Tuple[int, str]:
        """Streams a Drive file in `256 KiB` chunks (`<= 16 MiB` RAM) and returns `(size_bytes, md5_b64)`."""
        url = f"{self.api_base}/files/{urllib.parse.quote(file_id, safe='')}?alt=media"
        auth_mgr = getattr(self._client, "auth_manager", None)
        opener = getattr(self._client, "_http_opener", None) or urllib.request.urlopen

        if auth_mgr is not None and hasattr(auth_mgr, "get_valid_access_token"):
            token = auth_mgr.get_valid_access_token()
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"}, method="GET")
            hasher = hashlib.md5()
            written = 0
            fd = os.open(str(dest_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "wb") as fh:
                with opener(req, timeout=180.0) as resp:
                    while True:
                        chunk = resp.read(STREAM_BUFFER_BYTES)
                        if not chunk:
                            break
                        fh.write(chunk)
                        hasher.update(chunk)
                        written += len(chunk)
                fh.flush()
                os.fsync(fh.fileno())
            return written, base64.b64encode(hasher.digest()).decode("ascii")

        # Fallback for custom injected test drive_client implementations without auth_manager
        _, _, raw_bytes = self._client._drive_request("GET", url, timeout=120.0, expect_json=False)
        payload = bytes(raw_bytes)
        fd = os.open(str(dest_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        return len(payload), base64.b64encode(hashlib.md5(payload).digest()).decode("ascii")


def _build_default_drive_client(env: Mapping[str, str]) -> Any:
    from platodoom.films import FilmsAuthManager, FilmsDriveClient

    cfg = resolve_platodoom_config(env=dict(env))
    auth_mgr = FilmsAuthManager(config=cfg, env=env)
    return FilmsDriveClient(auth_manager=auth_mgr, env=env)


def _map_drive_rel_path_to_canonical_gcs(
    raw_rel_path: str,
    *,
    refs_root: str,
    studio_root: str,
    fallback_category: Optional[str] = None,
    fallback_channel_id: Optional[str] = None,
    fallback_name: Optional[str] = None,
) -> Optional[str]:
    rel = str(raw_rel_path or "").strip().replace("\\", "/").lstrip("/")
    if rel:
        for root_alias in (refs_root, "PLATODOOM_FILMS_REFS"):
            pfx = f"{root_alias}/"
            if rel.startswith(pfx):
                sub = rel[len(pfx) :]
                parts = [p for p in sub.split("/") if p]
                if len(parts) == 2 and parts[0] == "assets":
                    return f"refs/assets/props/{_sanitize_object_segment(parts[1])}"
                if len(parts) >= 2 and parts[0] in ("people", "scenes", "videos", "voices", "assets"):
                    clean_tail = "/".join(_sanitize_object_segment(p) for p in parts)
                    return f"refs/{clean_tail}"

        for s_alias in (studio_root, "PLATODOOM_FILMS"):
            spfx = f"{s_alias}/"
            if rel.startswith(spfx):
                sub = rel[len(spfx) :]
                if sub == ".assets/platodoom_logo.png":
                    return STUDIO_LOGO_OBJECT_PATH
                if sub.startswith("channels/"):
                    parts = [p for p in sub.split("/") if p]
                    if len(parts) >= 3:
                        return "/".join(_sanitize_object_segment(p) for p in parts)

        if rel.startswith(("refs/", "channels/", "studio_assets/")):
            try:
                return validate_gcs_object_path(rel)
            except GCSStorageError:
                return None

    fname = _sanitize_object_segment(fallback_name or "") if fallback_name else ""
    if not fname:
        return None
    cat = str(fallback_category or "").strip().lower()
    if cat in ("people", "scenes", "videos", "voices"):
        return f"refs/{cat}/{fname}"
    if cat == "assets":
        return f"refs/assets/props/{fname}"
    if cat in ("sets", "music") and fallback_channel_id:
        return f"channels/{fallback_channel_id}/{cat}/{fname}"
    return None


def _rewrite_asset_ref_dict(
    ref_obj: Mapping[str, Any],
    *,
    bucket: str,
    id_index: Mapping[str, Dict[str, Any]],
    rel_index: Mapping[str, Dict[str, Any]],
    gcs: FilmsGCSStore,
    refs_root: str,
    studio_root: str,
    channel_id: str,
    manifest_path: str,
    field_label: str,
    dry_run: bool,
    unresolvable_out: List[Dict[str, Any]],
) -> Tuple[Dict[str, Any], bool]:
    """
    Rewrites a single reference dict (`clips[i].references[j]`, `voice_references[j]`,
    `assets.music`, `source_video`, `character_image`) to canonical GCS fields.
    Returns `(updated_dict, changed_bool)`. Logs unresolvable Drive references instead of
    fabricating broken `gs://` URIs.
    """
    updated = copy.deepcopy(dict(ref_obj))

    # Already migrated and verified in GCS?
    existing_obj_path = str(updated.get("object_path") or "").strip()
    if not existing_obj_path and str(updated.get("gcs_uri") or "").startswith("gs://"):
        _, existing_obj_path = str(updated["gcs_uri"])[5:].split("/", 1)
    if existing_obj_path:
        try:
            valid_existing = validate_gcs_object_path(existing_obj_path)
            meta = id_index.get(f"gcs::{valid_existing}") or (None if dry_run else gcs.head_object(valid_existing))
            if meta is not None or dry_run:
                gen = str((meta or {}).get("generation") or updated.get("generation") or "1")
                canonical_uri = build_gcs_uri(bucket, valid_existing)
                changed = (
                    updated.get("gcs_uri") != canonical_uri
                    or updated.get("object_path") != valid_existing
                    or updated.get("id") != encode_object_id(valid_existing)
                )
                updated["id"] = encode_object_id(valid_existing)
                updated["object_path"] = valid_existing
                updated["gcs_uri"] = canonical_uri
                updated["generation"] = gen
                updated.setdefault("name", os.path.basename(valid_existing))
                return updated, changed
        except GCSStorageError:
            pass

    fid = str(updated.get("drive_file_id") or updated.get("id") or "").strip()
    rel_path = str(updated.get("drive_rel_path") or "").strip().replace("\\", "/").lstrip("/")
    fname = str(updated.get("drive_name") or updated.get("name") or os.path.basename(rel_path)).strip()
    cat = str(updated.get("category") or "").strip().lower()
    sub = str(updated.get("asset_subfolder") or "").strip().lower()
    if cat == "assets" and sub in ("props", "weapons", "vehicles") and fname and not rel_path:
        rel_path = f"{refs_root}/assets/{sub}/{fname}"

    resolved_meta: Optional[Dict[str, Any]] = None
    if fid and fid in id_index:
        resolved_meta = id_index[fid]
    elif rel_path and rel_path in rel_index:
        resolved_meta = rel_index[rel_path]
    else:
        guessed_gcs_path = _map_drive_rel_path_to_canonical_gcs(
            rel_path,
            refs_root=refs_root,
            studio_root=studio_root,
            fallback_category=cat,
            fallback_channel_id=channel_id,
            fallback_name=fname,
        )
        if guessed_gcs_path:
            if f"gcs::{guessed_gcs_path}" in id_index:
                resolved_meta = id_index[f"gcs::{guessed_gcs_path}"]
            elif not dry_run:
                probed = gcs.head_object(guessed_gcs_path)
                if probed is not None:
                    resolved_meta = probed

    if resolved_meta is None:
        unresolvable_out.append(
            {
                "manifest_path": manifest_path,
                "field": field_label,
                "drive_file_id": fid or None,
                "drive_rel_path": rel_path or None,
                "name": fname or None,
                "reason": "Referenced Google Drive file is missing, trashed, or could not be verified in GCS.",
            }
        )
        return updated, False

    obj_path = str(resolved_meta["object_path"])
    gcs_uri = build_gcs_uri(bucket, obj_path)
    gen = str(resolved_meta.get("generation") or "1")
    enc_id = encode_object_id(obj_path)
    base_name = os.path.basename(obj_path)

    before = copy.deepcopy(updated)
    updated["id"] = enc_id
    updated["name"] = base_name
    updated["object_path"] = obj_path
    updated["gcs_uri"] = gcs_uri
    updated["generation"] = gen
    if "drive_file_id" in updated and fid:
        updated["legacy_drive_file_id"] = fid
    return updated, (updated != before)


def _rewrite_manifest_payload(
    manifest_kind: str,
    payload: Mapping[str, Any],
    *,
    bucket: str,
    channel_id: str,
    manifest_object_path: str,
    id_index: Mapping[str, Dict[str, Any]],
    rel_index: Mapping[str, Dict[str, Any]],
    gcs: FilmsGCSStore,
    refs_root: str,
    studio_root: str,
    dry_run: bool,
    unresolvable_out: List[Dict[str, Any]],
) -> Tuple[Dict[str, Any], bool]:
    doc = copy.deepcopy(dict(payload))
    any_changed = False

    if manifest_kind == "channel":
        w = int(doc.get("width") or 0)
        h = int(doc.get("height") or 0)
        if "aspect_ratio" not in doc and doc.get("channel_kind") != "character_swap":
            doc["aspect_ratio"] = "16:9" if (w == 1344 and h == 768) else "9:16"
            any_changed = True
        sb = doc.get("seed_bank")
        if isinstance(sb, dict):
            for bank_key, fallback_cat in (("subjects", "people"), ("sets", "sets"), ("items", "assets")):
                arr = sb.get(bank_key)
                if isinstance(arr, list):
                    for idx, item in enumerate(arr):
                        if isinstance(item, dict) and (
                            item.get("drive_file_id") or item.get("drive_rel_path") or item.get("object_path")
                        ):
                            item_with_cat = dict(item)
                            item_with_cat.setdefault("category", fallback_cat)
                            rewritten, chg = _rewrite_asset_ref_dict(
                                item_with_cat,
                                bucket=bucket,
                                id_index=id_index,
                                rel_index=rel_index,
                                gcs=gcs,
                                refs_root=refs_root,
                                studio_root=studio_root,
                                channel_id=channel_id,
                                manifest_path=manifest_object_path,
                                field_label=f"seed_bank.{bank_key}[{idx}]",
                                dry_run=dry_run,
                                unresolvable_out=unresolvable_out,
                            )
                            arr[idx] = rewritten
                            any_changed = any_changed or chg
        return doc, any_changed

    if manifest_kind == "episode":
        vspec = doc.get("video_spec")
        if isinstance(vspec, dict) and "aspect_ratio" not in vspec:
            vw = int(vspec.get("width") or 1344)
            vh = int(vspec.get("height") or 768)
            vspec["aspect_ratio"] = "9:16" if vh > vw else "16:9"
            any_changed = True

        clips = doc.get("clips")
        if isinstance(clips, list):
            for c_idx, clip in enumerate(clips):
                if not isinstance(clip, dict):
                    continue
                for r_key, r_cat in (("references", None), ("voice_references", "voices")):
                    r_list = clip.get(r_key)
                    if isinstance(r_list, list):
                        for r_idx, ref in enumerate(r_list):
                            if isinstance(ref, dict):
                                ref_in = dict(ref)
                                if r_cat:
                                    ref_in.setdefault("category", r_cat)
                                rewritten, chg = _rewrite_asset_ref_dict(
                                    ref_in,
                                    bucket=bucket,
                                    id_index=id_index,
                                    rel_index=rel_index,
                                    gcs=gcs,
                                    refs_root=refs_root,
                                    studio_root=studio_root,
                                    channel_id=channel_id,
                                    manifest_path=manifest_object_path,
                                    field_label=f"clips[{c_idx}].{r_key}[{r_idx}]",
                                    dry_run=dry_run,
                                    unresolvable_out=unresolvable_out,
                                )
                                r_list[r_idx] = rewritten
                                any_changed = any_changed or chg

        assets = doc.get("assets")
        if isinstance(assets, dict):
            for a_key, a_cat in (
                ("subjects", "people"),
                ("items", "assets"),
                ("sets", "sets"),
                ("voices", "voices"),
            ):
                a_list = assets.get(a_key)
                if isinstance(a_list, list):
                    for a_idx, a_ref in enumerate(a_list):
                        if isinstance(a_ref, dict) and (
                            a_ref.get("drive_file_id")
                            or a_ref.get("drive_rel_path")
                            or a_ref.get("id")
                            or a_ref.get("object_path")
                        ):
                            a_in = dict(a_ref)
                            a_in.setdefault("category", a_cat)
                            rewritten, chg = _rewrite_asset_ref_dict(
                                a_in,
                                bucket=bucket,
                                id_index=id_index,
                                rel_index=rel_index,
                                gcs=gcs,
                                refs_root=refs_root,
                                studio_root=studio_root,
                                channel_id=channel_id,
                                manifest_path=manifest_object_path,
                                field_label=f"assets.{a_key}[{a_idx}]",
                                dry_run=dry_run,
                                unresolvable_out=unresolvable_out,
                            )
                            a_list[a_idx] = rewritten
                            any_changed = any_changed or chg

            music = assets.get("music")
            if isinstance(music, dict) and (
                music.get("drive_file_id")
                or music.get("drive_rel_path")
                or music.get("drive_name")
                or music.get("object_path")
            ):
                m_in = dict(music)
                m_in.setdefault("category", "music")
                rewritten, chg = _rewrite_asset_ref_dict(
                    m_in,
                    bucket=bucket,
                    id_index=id_index,
                    rel_index=rel_index,
                    gcs=gcs,
                    refs_root=refs_root,
                    studio_root=studio_root,
                    channel_id=channel_id,
                    manifest_path=manifest_object_path,
                    field_label="assets.music",
                    dry_run=dry_run,
                    unresolvable_out=unresolvable_out,
                )
                assets["music"] = rewritten
                any_changed = any_changed or chg

        return doc, any_changed

    if manifest_kind == "swap_job":
        for field_name, default_cat in (("source_video", "videos"), ("character_image", "people")):
            raw_blk = doc.get(field_name)
            if isinstance(raw_blk, dict):
                b_in = dict(raw_blk)
                b_in.setdefault("category", default_cat)
                rewritten, chg = _rewrite_asset_ref_dict(
                    b_in,
                    bucket=bucket,
                    id_index=id_index,
                    rel_index=rel_index,
                    gcs=gcs,
                    refs_root=refs_root,
                    studio_root=studio_root,
                    channel_id=channel_id,
                    manifest_path=manifest_object_path,
                    field_label=field_name,
                    dry_run=dry_run,
                    unresolvable_out=unresolvable_out,
                )
                doc[field_name] = rewritten
                any_changed = any_changed or chg
        return doc, any_changed

    return doc, False


def run_drive_to_gcs_migration(
    *,
    gcs: Optional[FilmsGCSStore] = None,
    drive_client: Optional[Any] = None,
    bucket: Optional[str] = None,
    project_id: Optional[str] = None,
    studio_root_name: Optional[str] = None,
    refs_root_name: Optional[str] = None,
    dry_run: bool = False,
    skip_web_backfill: bool = False,
    receipt_path: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    progress_cb: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Executes the idempotent, non-destructive Google Drive -> GCS migration, manifest URI
    rewrite, and showcase web-package backfill, returning a structured verification receipt.
    """
    started_at = _utc_now_iso()
    eff_env: Dict[str, str] = dict(env) if env is not None else dict(os.environ)
    eff_gcs = gcs or FilmsGCSStore(bucket=bucket, project_id=project_id, env=eff_env)
    target_bucket = eff_gcs.require_bucket()
    target_project = eff_gcs.project_id or DEFAULT_GCP_PROJECT_ID

    cfg = resolve_platodoom_config(env=eff_env)
    films_cfg = cfg.get("films") if isinstance(cfg.get("films"), Mapping) else {}
    eff_refs_root = str(
        refs_root_name
        or eff_env.get("PLATODOOM_REFS_ROOT_NAME")
        or films_cfg.get("refs_root_name")
        or "PLATODOOM_FILMS_REFS"
    ).strip()
    eff_studio_root = str(
        studio_root_name
        or eff_env.get("PLATODOOM_STUDIO_ROOT_NAME")
        or "PLATODOOM_FILMS"
    ).strip()

    eff_drive_client = drive_client if drive_client is not None else _build_default_drive_client(eff_env)
    ro_drive = _ReadOnlyDriveAdapter(eff_drive_client)

    migrated_objects = 0
    skipped_identical_objects = 0
    rewritten_manifests = 0
    backfilled_web_packages = 0
    unresolvable_references: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    id_index: Dict[str, Dict[str, Any]] = {}
    rel_index: Dict[str, Dict[str, Any]] = {}
    deferred_manifests: List[Tuple[str, str, Dict[str, Any], str]] = []
    backfill_candidates: List[Dict[str, Any]] = []

    def _emit(stage: str, message: str, **extra: Any) -> None:
        if progress_cb is not None:
            progress_cb({"stage": stage, "message": message, **extra})

    tmp_dir = Path(tempfile.mkdtemp(prefix="platodoom_drive_migrate_"))
    try:
        try:
            os.chmod(str(tmp_dir), 0o700)
        except OSError:
            pass

        if not dry_run:
            _emit("init", f"Verifying GCS bucket backbone gs://{target_bucket}/ ...")
            eff_gcs.initialize_bucket_backbone(configure_cors=True)

        def _transfer_binary_file(
            drive_item: Mapping[str, Any],
            *,
            object_path: str,
            drive_rel_path: str,
        ) -> Optional[Dict[str, Any]]:
            nonlocal migrated_objects, skipped_identical_objects
            fid = str(drive_item.get("id") or "").strip()
            mime = str(drive_item.get("mimeType") or "").strip()
            if not fid or mime.startswith(DRIVE_GOOGLE_APP_PREFIX):
                return None

            valid_obj_path = validate_gcs_object_path(object_path)
            d_size = int(drive_item.get("size") or 0)
            d_md5_b64 = _md5_hex_to_b64(drive_item.get("md5Checksum"))

            try:
                existing = eff_gcs.head_object(valid_obj_path)
                if existing is not None:
                    same_size = int(existing["size"]) == d_size
                    r_md5 = existing.get("md5_hash")
                    same_hash = (d_md5_b64 is not None and r_md5 == d_md5_b64) or (
                        d_md5_b64 is None and d_size > 0 and same_size
                    )
                    if same_size and same_hash:
                        skipped_identical_objects += 1
                        id_index[fid] = existing
                        id_index[f"gcs::{valid_obj_path}"] = existing
                        rel_index[drive_rel_path] = existing
                        return existing

                if dry_run:
                    planned = {
                        "id": encode_object_id(valid_obj_path),
                        "object_path": valid_obj_path,
                        "gcs_uri": build_gcs_uri(target_bucket, valid_obj_path),
                        "generation": "dry-run",
                        "size": d_size,
                    }
                    migrated_objects += 1
                    id_index[fid] = planned
                    id_index[f"gcs::{valid_obj_path}"] = planned
                    rel_index[drive_rel_path] = planned
                    return planned

                _emit("transfer", f"Copying {drive_rel_path} -> gs://{target_bucket}/{valid_obj_path}")
                local_tmp = tmp_dir / f"dl_{fid}_{_sanitize_object_segment(os.path.basename(valid_obj_path))}"
                try:
                    dl_bytes, dl_md5_b64 = ro_drive.download_to_temp_file(fid, local_tmp)
                    if d_size > 0 and dl_bytes != d_size:
                        raise GCSStorageError(
                            "MIGRATION_SIZE_MISMATCH",
                            f"Drive download size mismatch for '{drive_rel_path}' ({dl_bytes} != {d_size}).",
                            status_code=502,
                        )
                    if d_md5_b64 and dl_md5_b64 != d_md5_b64:
                        raise GCSStorageError(
                            "MIGRATION_CHECKSUM_MISMATCH",
                            f"Drive download MD5 mismatch for '{drive_rel_path}'.",
                            status_code=502,
                        )
                    uploaded = eff_gcs.put_file_streaming(
                        valid_obj_path,
                        local_tmp,
                        content_type=mime if mime and mime != "application/octet-stream" else "",
                        conflict_policy="replace",
                    )
                    if int(uploaded["size"]) != dl_bytes:
                        raise GCSStorageError(
                            "MIGRATION_VERIFY_FAILED",
                            f"GCS uploaded size ({uploaded['size']}) != local size ({dl_bytes}) for '{valid_obj_path}'.",
                            status_code=502,
                        )
                    if uploaded.get("md5_hash") and uploaded["md5_hash"] != dl_md5_b64:
                        raise GCSStorageError(
                            "MIGRATION_VERIFY_FAILED",
                            f"GCS uploaded MD5 mismatch for '{valid_obj_path}'.",
                            status_code=502,
                        )
                    migrated_objects += 1
                    id_index[fid] = uploaded
                    id_index[f"gcs::{valid_obj_path}"] = uploaded
                    rel_index[drive_rel_path] = uploaded
                    return uploaded
                finally:
                    try:
                        if local_tmp.exists():
                            local_tmp.unlink()
                    except OSError:
                        pass
            except Exception as exc:
                errors.append(
                    {
                        "stage": "transfer_binary",
                        "drive_file_id": fid,
                        "drive_rel_path": drive_rel_path,
                        "object_path": valid_obj_path,
                        "error": str(exc),
                    }
                )
                return None

        # 1. Enumerate PLATODOOM_FILMS_REFS/*
        _emit("scan_refs", f"Scanning Google Drive '{eff_refs_root}' (read-only)...")
        refs_root_folder = ro_drive.find_folder(eff_refs_root, "root")
        if refs_root_folder:
            for child in ro_drive.list_children(refs_root_folder["id"]):
                cname = str(child.get("name") or "").strip().lower()
                if child.get("mimeType") != DRIVE_FOLDER_MIME:
                    continue
                if cname in ("people", "scenes", "videos", "voices"):
                    for f_item in ro_drive.list_children(child["id"]):
                        if f_item.get("mimeType") == DRIVE_FOLDER_MIME:
                            continue
                        fname = _sanitize_object_segment(str(f_item.get("name") or ""))
                        _transfer_binary_file(
                            f_item,
                            object_path=f"refs/{cname}/{fname}",
                            drive_rel_path=f"{eff_refs_root}/{cname}/{f_item.get('name')}",
                        )
                elif cname == "assets":
                    for asset_child in ro_drive.list_children(child["id"]):
                        if asset_child.get("mimeType") == DRIVE_FOLDER_MIME:
                            sub_name = str(asset_child.get("name") or "").strip().lower()
                            if sub_name in ("props", "weapons", "vehicles"):
                                for sub_file in ro_drive.list_children(asset_child["id"]):
                                    if sub_file.get("mimeType") == DRIVE_FOLDER_MIME:
                                        continue
                                    fname = _sanitize_object_segment(str(sub_file.get("name") or ""))
                                    _transfer_binary_file(
                                        sub_file,
                                        object_path=f"refs/assets/{sub_name}/{fname}",
                                        drive_rel_path=f"{eff_refs_root}/assets/{sub_name}/{sub_file.get('name')}",
                                    )
                        else:
                            fname = _sanitize_object_segment(str(asset_child.get("name") or ""))
                            _transfer_binary_file(
                                asset_child,
                                object_path=f"refs/assets/props/{fname}",
                                drive_rel_path=f"{eff_refs_root}/assets/{asset_child.get('name')}",
                            )

        # 2. Enumerate PLATODOOM_FILMS/.assets & PLATODOOM_FILMS/channels/*
        _emit("scan_studio", f"Scanning Google Drive '{eff_studio_root}' (read-only)...")
        studio_root_folder = ro_drive.find_folder(eff_studio_root, "root")
        channel_titles: Dict[str, str] = {}
        if studio_root_folder:
            for top_child in ro_drive.list_children(studio_root_folder["id"]):
                tname = str(top_child.get("name") or "").strip()
                if top_child.get("mimeType") != DRIVE_FOLDER_MIME:
                    continue
                if tname == ".assets":
                    for asset_f in ro_drive.list_children(top_child["id"]):
                        if str(asset_f.get("name") or "") == "platodoom_logo.png":
                            _transfer_binary_file(
                                asset_f,
                                object_path=STUDIO_LOGO_OBJECT_PATH,
                                drive_rel_path=f"{eff_studio_root}/.assets/platodoom_logo.png",
                            )
                elif tname == "channels":
                    for ch_folder in ro_drive.list_children(top_child["id"]):
                        if ch_folder.get("mimeType") != DRIVE_FOLDER_MIME:
                            continue
                        cid = _sanitize_object_segment(str(ch_folder.get("name") or "").lower())
                        for ch_child in ro_drive.list_children(ch_folder["id"]):
                            ch_cname = str(ch_child.get("name") or "").strip()
                            if ch_child.get("mimeType") != DRIVE_FOLDER_MIME:
                                if ch_cname == "channel.json":
                                    deferred_manifests.append(
                                        ("channel", cid, ch_child, f"channels/{cid}/channel.json")
                                    )
                                continue

                            if ch_cname in ("sets", "music"):
                                for media_f in ro_drive.list_children(ch_child["id"]):
                                    if media_f.get("mimeType") == DRIVE_FOLDER_MIME:
                                        continue
                                    fname = _sanitize_object_segment(str(media_f.get("name") or ""))
                                    _transfer_binary_file(
                                        media_f,
                                        object_path=f"channels/{cid}/{ch_cname}/{fname}",
                                        drive_rel_path=f"{eff_studio_root}/channels/{cid}/{ch_cname}/{media_f.get('name')}",
                                    )
                            elif ch_cname in ("episodes", "jobs"):
                                v_kind = "scene" if ch_cname == "episodes" else "swap"
                                manifest_fname = "episode.json" if v_kind == "scene" else "swap_job.json"
                                m_kind = "episode" if v_kind == "scene" else "swap_job"

                                for unit_folder in ro_drive.list_children(ch_child["id"]):
                                    if unit_folder.get("mimeType") != DRIVE_FOLDER_MIME:
                                        continue
                                    unit_id = _sanitize_object_segment(str(unit_folder.get("name") or ""))
                                    unit_files = ro_drive.list_children(unit_folder["id"])
                                    unit_transferred: Dict[str, Dict[str, Any]] = {}
                                    unit_manifest_drive: Optional[Dict[str, Any]] = None

                                    for uf in unit_files:
                                        if uf.get("mimeType") == DRIVE_FOLDER_MIME:
                                            continue
                                        uf_name = str(uf.get("name") or "").strip()
                                        if uf_name.endswith(".ipynb"):
                                            # Legacy Drive-coupled staged notebooks are intentionally not copied over new GCS ones
                                            continue
                                        clean_uf = _sanitize_object_segment(uf_name)
                                        target_obj = f"channels/{cid}/{ch_cname}/{unit_id}/{clean_uf}"
                                        if uf_name == manifest_fname:
                                            unit_manifest_drive = uf
                                            deferred_manifests.append((m_kind, cid, uf, target_obj))
                                        else:
                                            meta_written = _transfer_binary_file(
                                                uf,
                                                object_path=target_obj,
                                                drive_rel_path=(
                                                    f"{eff_studio_root}/channels/{cid}/{ch_cname}/{unit_id}/{uf_name}"
                                                ),
                                            )
                                            if meta_written is not None:
                                                unit_transferred[clean_uf] = meta_written

                                    backfill_candidates.append(
                                        {
                                            "channel_id": cid,
                                            "video_id": unit_id,
                                            "video_kind": v_kind,
                                            "files": unit_transferred,
                                            "manifest_drive": unit_manifest_drive,
                                            "manifest_object_path": f"channels/{cid}/{ch_cname}/{unit_id}/{manifest_fname}",
                                        }
                                    )

        # 3. Rewrite and commit deferred manifests AFTER binary assets are verified in GCS
        _emit("manifests", f"Rewriting {len(deferred_manifests)} manifest(s) to canonical GCS URIs...")
        parsed_manifests_by_path: Dict[str, Dict[str, Any]] = {}
        for m_kind, cid, drive_m_item, target_m_path in deferred_manifests:
            fid = str(drive_m_item.get("id") or "")
            try:
                raw_doc = ro_drive.read_json_object(fid)
                # Last-chance lookup by direct Drive file_id for any asset outside standard folders
                rewritten_doc, _ = _rewrite_manifest_payload(
                    m_kind,
                    raw_doc,
                    bucket=target_bucket,
                    channel_id=cid,
                    manifest_object_path=target_m_path,
                    id_index=id_index,
                    rel_index=rel_index,
                    gcs=eff_gcs,
                    refs_root=eff_refs_root,
                    studio_root=eff_studio_root,
                    dry_run=dry_run,
                    unresolvable_out=unresolvable_references,
                )
                parsed_manifests_by_path[target_m_path] = rewritten_doc
                if m_kind == "channel" and rewritten_doc.get("display_title"):
                    channel_titles[cid] = str(rewritten_doc["display_title"])

                existing_m_doc, _ = (None, "0") if dry_run else eff_gcs.get_json(target_m_path, default=None)
                if existing_m_doc == rewritten_doc:
                    skipped_identical_objects += 1
                    continue

                if not dry_run:
                    eff_gcs.put_json(target_m_path, rewritten_doc)
                rewritten_manifests += 1
            except Exception as exc:
                errors.append(
                    {
                        "stage": "rewrite_manifest",
                        "manifest_path": target_m_path,
                        "drive_file_id": fid,
                        "error": str(exc),
                    }
                )

        # 4. Backfill web_<id>.mp4, poster_<id>.jpg, video_meta.json & feeds/catalog.json for rendered videos
        if not skip_web_backfill and not dry_run:
            existing_catalog, _ = eff_gcs.get_json(CATALOG_OBJECT_PATH, default={"entries": []})
            catalog_keys = {
                (
                    str(e.get("channel_id") or ""),
                    str(e.get("video_id") or ""),
                    str(e.get("video_kind") or "scene"),
                )
                for e in (existing_catalog.get("entries") or [])
                if isinstance(e, Mapping)
            }

            for cand in backfill_candidates:
                cid = cand["channel_id"]
                vid = cand["video_id"]
                v_kind = cand["video_kind"]
                files_map: Dict[str, Dict[str, Any]] = cand["files"]
                folder = "episodes" if v_kind == "scene" else "jobs"
                prefix = f"channels/{cid}/{folder}/{vid}"

                if v_kind == "scene":
                    master_names = [
                        f"master_{vid}.mp4",
                        f"draft_master_{vid}.mp4",
                    ]
                    wm_names = [
                        f"master_{vid}_watermarked.mp4",
                        f"draft_master_{vid}_watermarked.mp4",
                    ]
                else:
                    master_names = [f"swap_{vid}.mp4"]
                    wm_names = [f"swap_{vid}_watermarked.mp4"]

                master_obj = next((files_map[n]["object_path"] for n in master_names if n in files_map), None)
                wm_obj = next((files_map[n]["object_path"] for n in wm_names if n in files_map), None)
                active_obj = wm_obj or master_obj
                if not active_obj:
                    continue
                if not master_obj:
                    master_obj = active_obj

                web_path = f"{prefix}/web_{vid}.mp4"
                poster_path = f"{prefix}/poster_{vid}.jpg"
                meta_path = f"{prefix}/video_meta.json"
                already_complete = (
                    (cid, vid, v_kind) in catalog_keys
                    and eff_gcs.head_object(web_path) is not None
                    and eff_gcs.head_object(poster_path) is not None
                    and eff_gcs.head_object(meta_path) is not None
                )
                if already_complete:
                    continue

                _emit("backfill", f"Backfilling web package & catalog entry for {cid}/{vid}...")
                local_master_tmp = tmp_dir / f"bf_{cid}_{vid}.mp4"
                try:
                    eff_gcs.download_to_path(active_obj, local_master_tmp)
                    m_doc = parsed_manifests_by_path.get(cand["manifest_object_path"]) or {}
                    title_str = str(
                        m_doc.get("premise")
                        or m_doc.get("raw_instruction")
                        or m_doc.get("prompt")
                        or vid
                    ).strip()[:160]
                    vspec = m_doc.get("video_spec") if isinstance(m_doc.get("video_spec"), Mapping) else {}
                    aspect = str(vspec.get("aspect_ratio") or "").strip() or None
                    created_ts = str(m_doc.get("created_at") or "").strip() or None
                    is_wm = bool(
                        wm_obj is not None
                        or bool(m_doc.get("watermark_enabled") and v_kind in ("scene", "swap"))
                    )
                    package_rendered_video_for_web(
                        eff_gcs,
                        local_master_or_active_mp4=local_master_tmp,
                        channel_id=cid,
                        channel_title=channel_titles.get(cid, cid),
                        video_id=vid,
                        video_kind=v_kind,
                        master_object_path=master_obj,
                        watermarked_object_path=wm_obj,
                        watermarked=is_wm,
                        source="studio",
                        title=title_str,
                        aspect_ratio=aspect,
                        created_at=created_ts,
                    )
                    backfilled_web_packages += 1
                except Exception as exc:
                    errors.append(
                        {
                            "stage": "web_backfill",
                            "channel_id": cid,
                            "video_id": vid,
                            "object_path": active_obj,
                            "error": str(exc),
                        }
                    )
                finally:
                    try:
                        if local_master_tmp.exists():
                            local_master_tmp.unlink()
                    except OSError:
                        pass

    finally:
        shutil.rmtree(str(tmp_dir), ignore_errors=True)

    finished_at = _utc_now_iso()
    ts_slug = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    eff_receipt_path = (
        Path(receipt_path).expanduser().resolve()
        if receipt_path is not None
        else (resolve_platodoom_home(env=eff_env) / f"migration_receipt_{ts_slug}.json")
    )

    ok = len(errors) == 0 and len(unresolvable_references) == 0
    receipt: Dict[str, Any] = {
        "ok": ok,
        "dry_run": bool(dry_run),
        "bucket": target_bucket,
        "project_id": target_project,
        "started_at": started_at,
        "finished_at": finished_at,
        "migrated_objects": migrated_objects,
        "skipped_identical_objects": skipped_identical_objects,
        "rewritten_manifests": rewritten_manifests,
        "backfilled_web_packages": backfilled_web_packages,
        "unresolvable_references": unresolvable_references,
        "errors": errors,
        "receipt_path": str(eff_receipt_path),
    }
    atomic_write_json(eff_receipt_path, receipt)
    return receipt


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="platodoom films migrate-gcs",
        description="Idempotent, non-destructive Google Drive -> GCS migrator & catalog backfiller.",
    )
    parser.add_argument("--bucket", default=None, help="Target GCS bucket name (overrides config).")
    parser.add_argument("--project", default=None, help=f"GCP project ID (default: {DEFAULT_GCP_PROJECT_ID}).")
    parser.add_argument("--studio-root", default=None, help="Source Drive studio folder (default: PLATODOOM_FILMS).")
    parser.add_argument("--refs-root", default=None, help="Source Drive refs folder (default: PLATODOOM_FILMS_REFS).")
    parser.add_argument("--dry-run", action="store_true", help="Scan Drive and compute plan without writing to GCS.")
    parser.add_argument("--skip-web-backfill", action="store_true", help="Skip web_*.mp4 / poster_*.jpg backfill.")
    parser.add_argument("--receipt-out", default=None, help="Explicit output path for migration JSON receipt.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print machine-readable JSON receipt.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    def _print_progress(evt: Dict[str, Any]) -> None:
        if not args.as_json:
            print(f"[{evt.get('stage', 'migrate')}] {evt.get('message', '')}", file=sys.stderr)

    try:
        receipt = run_drive_to_gcs_migration(
            bucket=args.bucket,
            project_id=args.project,
            studio_root_name=args.studio_root,
            refs_root_name=args.refs_root,
            dry_run=bool(args.dry_run),
            skip_web_backfill=bool(args.skip_web_backfill),
            receipt_path=Path(args.receipt_out) if args.receipt_out else None,
            progress_cb=_print_progress,
        )
    except GCSStorageError as exc:
        if args.as_json:
            print(json.dumps(exc.to_payload(), indent=2))
        else:
            print(f"ERROR [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    except Exception as exc:
        if args.as_json:
            print(json.dumps({"ok": False, "error": "MIGRATION_FAILED", "message": str(exc)}, indent=2))
        else:
            print(f"ERROR [MIGRATION_FAILED]: {exc}", file=sys.stderr)
        return 1

    if args.as_json:
        print(json.dumps(receipt, indent=2))
    else:
        status_lbl = "SUCCESS" if receipt["ok"] else "COMPLETED WITH ERRORS"
        mode_lbl = " (DRY RUN)" if receipt["dry_run"] else ""
        print(f"=== Drive -> GCS Migration {status_lbl}{mode_lbl} ===")
        print(f"  Target Bucket:             gs://{receipt['bucket']}/ (project {receipt['project_id']})")
        print(f"  Migrated Objects:          {receipt['migrated_objects']}")
        print(f"  Skipped Identical Objects: {receipt['skipped_identical_objects']}")
        print(f"  Rewritten Manifests:       {receipt['rewritten_manifests']}")
        print(f"  Backfilled Web Packages:   {receipt['backfilled_web_packages']}")
        print(f"  Unresolvable References:   {len(receipt['unresolvable_references'])}")
        print(f"  Transfer/Verify Errors:    {len(receipt['errors'])}")
        print(f"  Receipt Saved:             {receipt['receipt_path']}")
        for u in receipt["unresolvable_references"][:10]:
            print(f"  [UNRESOLVABLE] {u['manifest_path']} :: {u['field']} -> {u['reason']}", file=sys.stderr)
        for e in receipt["errors"][:10]:
            print(f"  [ERROR] {e.get('stage')}: {e.get('error')}", file=sys.stderr)

    return 0 if receipt["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
