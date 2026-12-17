"""
Cloud & Local Model Weight Caching, Shard Completeness Verification, and Manifest Persistence for platodoom.
Document ID: platodoom_cache_model_857_v1
Authoring Agent: storage-implementer
Governing Standards: refined_specification_857 (FR-2.4, FR-3.1, AC-4) & RULE[user_global]
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from platodoom.catalog import (
    get_model_catalog,
    normalize_engine_preference,
    resolve_download_ignore_patterns,
    resolve_model_precision_variant,
)
from platodoom.config import (
    atomic_write_json,
    load_user_config,
    parse_storage_uri,
    resolve_platodoom_config,
    save_user_config,
)

logger = logging.getLogger("platodoom.cache_model")

CACHE_MANIFEST_FILENAME = "platodoom_cache_manifest.json"
_GGUF_SHARD_RE = re.compile(r"^(?P<stem>.+)-(?P<idx>\d{5})-of-(?P<total>\d{5})\.gguf$", re.IGNORECASE)


def _resolve_alias_and_hf_repo(
    alias_or_hf_id: str,
    config: Dict[str, Any],
    precision: Optional[str] = None,
    *,
    engine: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
) -> Dict[str, str]:
    cleaned = (alias_or_hf_id or "").strip()
    if not cleaned:
        raise ValueError("alias_or_hf_id must be a non-empty model alias or HuggingFace repo ID.")

    if "@" in cleaned and precision is None:
        cleaned, precision = [p.strip() for p in cleaned.split("@", 1)]

    norm_engine = normalize_engine_preference(engine)
    catalog = get_model_catalog(config)

    if cleaned in catalog:
        entry = catalog[cleaned]
        hf_repo = str(
            gguf_repo_id
            or entry.get("hf_repo_id")
            or entry.get("quantized_hf_repo_id")
            or entry.get("repo_id")
            or cleaned
        )
        if norm_engine == "llama.cpp" and not gguf_repo_id:
            gguf_list = list(entry.get("gguf_artifacts") or [])
            if gguf_list:
                hf_repo = str(gguf_list[0].get("hf_repo_id") or hf_repo)
        elif precision and norm_engine != "llama.cpp":
            var = resolve_model_precision_variant(cleaned, precision=precision, config=config)
            hf_repo = str(var.get("hf_repo_id") or hf_repo)
        return {
            "model_alias": cleaned,
            "model_slug": re.sub(r"[^a-zA-Z0-9._-]+", "-", cleaned).strip("-").lower(),
            "hf_repo_id": hf_repo,
        }

    # Check if cleaned matches any hf_repo_id, precision variant, or gguf_artifacts repo in SSOT catalog
    cleaned_low = cleaned.lower()
    for alias, entry in catalog.items():
        if not isinstance(entry, dict):
            continue
        candidate_repos = {
            str(entry.get("hf_repo_id") or "").lower(),
            str(entry.get("quantized_hf_repo_id") or "").lower(),
            str(entry.get("base_hf_repo_id") or "").lower(),
        }
        for v_meta in (entry.get("precision_variants") or {}).values():
            if isinstance(v_meta, dict) and v_meta.get("hf_repo_id"):
                candidate_repos.add(str(v_meta["hf_repo_id"]).lower())
        for g_meta in (entry.get("gguf_artifacts") or []):
            if isinstance(g_meta, dict) and g_meta.get("hf_repo_id"):
                candidate_repos.add(str(g_meta["hf_repo_id"]).lower())
        if cleaned_low in candidate_repos:
            return {
                "model_alias": alias,
                "model_slug": re.sub(r"[^a-zA-Z0-9._-]+", "-", alias).strip("-").lower(),
                "hf_repo_id": str(gguf_repo_id or cleaned),
            }

    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", cleaned.split("/")[-1]).strip("-").lower() or "custom-model"
    return {
        "model_alias": slug,
        "model_slug": slug,
        "hf_repo_id": str(gguf_repo_id or cleaned),
    }


def _compute_file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_local_checkpoint_shards(checkpoint_dir: Path | str) -> Dict[str, Any]:
    """
    Verifies shard completeness for a local model directory (safetensors OR GGUF):
    - GGUF mode: detects `*.gguf` (top-level or under `gguf/`), verifies every `.gguf` is > 0 bytes,
      verifies multi-shard `-00001-of-0000N.gguf` continuity, and reports optional `mmproj*.gguf` files.
    - Safetensors mode: requires config.json, tokenizer_config.json (or tokenizer.json), at least one
      .safetensors shard, and every shard listed in model.safetensors.index.json weight_map (> 0 bytes).
    """
    root = Path(checkpoint_dir).expanduser().resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Checkpoint source directory does not exist: {root}")

    safetensor_files = sorted(p for p in root.glob("*.safetensors") if p.is_file())
    gguf_files = sorted(
        p for p in list(root.glob("*.gguf")) + list((root / "gguf").glob("*.gguf") if (root / "gguf").is_dir() else [])
        if p.is_file()
    )

    missing_required: List[str] = []
    checkpoint_format = "safetensors"
    mmproj_files: List[str] = []
    model_gguf_files: List[str] = []

    if gguf_files and not safetensor_files:
        checkpoint_format = "gguf"
        shard_groups: Dict[tuple[Path, str, int], set[int]] = {}
        for gf in gguf_files:
            rel_g = gf.relative_to(root).as_posix()
            if gf.stat().st_size == 0:
                missing_required.append(f"{rel_g} (0 bytes)")
                continue
            if "mmproj" in gf.name.lower():
                mmproj_files.append(rel_g)
                continue
            model_gguf_files.append(rel_g)
            m_sh = _GGUF_SHARD_RE.match(gf.name)
            if m_sh:
                stem = m_sh.group("stem")
                idx_n = int(m_sh.group("idx"))
                tot_n = int(m_sh.group("total"))
                shard_groups.setdefault((gf.parent, stem, tot_n), set()).add(idx_n)
        if not model_gguf_files:
            missing_required.append("*.gguf (non-mmproj model weights)")
        for (parent_dir, stem, tot_n), present_indices in shard_groups.items():
            for expected_idx in range(1, tot_n + 1):
                if expected_idx not in present_indices:
                    expected_name = f"{stem}-{expected_idx:05d}-of-{tot_n:05d}.gguf"
                    rel_parent = parent_dir.relative_to(root).as_posix()
                    missing_required.append(
                        f"{rel_parent}/{expected_name}" if rel_parent != "." else expected_name
                    )
    else:
        if not (root / "config.json").is_file():
            missing_required.append("config.json")
        if not (root / "tokenizer_config.json").is_file() and not (root / "tokenizer.json").is_file():
            missing_required.append("tokenizer_config.json")
        if not safetensor_files:
            missing_required.append("*.safetensors")

        index_file = root / "model.safetensors.index.json"
        if index_file.is_file():
            try:
                index_data = json.loads(index_file.read_text(encoding="utf-8"))
                weight_map = index_data.get("weight_map", {}) if isinstance(index_data, dict) else {}
                expected_shards = sorted({str(v) for v in weight_map.values() if v})
                for shard_name in expected_shards:
                    shard_path = root / shard_name
                    if not shard_path.is_file() or shard_path.stat().st_size == 0:
                        missing_required.append(shard_name)
            except Exception as exc:
                raise ValueError(f"Corrupted model.safetensors.index.json in {root}: {exc}") from exc

    if missing_required:
        raise ValueError(
            f"Incomplete model checkpoint in {root}; missing required files/shards: {missing_required}"
        )

    files_manifest: List[Dict[str, Any]] = []
    total_bytes = 0
    for file_path in sorted(root.rglob("*")):
        if not file_path.is_file():
            continue
        if file_path.name == CACHE_MANIFEST_FILENAME or file_path.name.startswith("."):
            continue
        rel_path = file_path.relative_to(root).as_posix()
        size_bytes = file_path.stat().st_size
        total_bytes += size_bytes
        files_manifest.append(
            {
                "relative_path": rel_path,
                "size_bytes": size_bytes,
                "sha256": _compute_file_sha256(file_path),
            }
        )

    return {
        "verified": True,
        "format": checkpoint_format,
        "gguf_files": model_gguf_files,
        "mmproj_files": mmproj_files,
        "total_files": len(files_manifest),
        "total_size_bytes": total_bytes,
        "files": files_manifest,
    }


def _resolve_destination_storage_uri(
    model_slug: str,
    storage_uri: Optional[str],
    config: Dict[str, Any],
) -> str:
    if storage_uri and str(storage_uri).strip():
        raw = str(storage_uri).strip()
        if raw.startswith("gs://"):
            base = raw.rstrip("/")
            if not base.endswith(f"/{model_slug}"):
                return f"{base}/{model_slug}/"
            return f"{base}/"
        return raw

    storage_cfg = config.get("storage", {}) if isinstance(config.get("storage"), dict) else {}
    gcs_bucket = storage_cfg.get("gcs_bucket")
    if gcs_bucket and str(gcs_bucket).strip():
        prefix = str(storage_cfg.get("gcs_models_prefix") or "models/").strip("/")
        if prefix:
            return f"gs://{str(gcs_bucket).strip()}/{prefix}/{model_slug}/"
        return f"gs://{str(gcs_bucket).strip()}/{model_slug}/"

    gdrive_dir = str(storage_cfg.get("gdrive_models_dir") or "/content/drive/MyDrive/platodoom_models").rstrip("/")
    return f"{gdrive_dir}/{model_slug}/"


def cache_model_to_cloud(
    alias_or_hf_id: str,
    storage_uri: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
    dry_run: bool = False,
    local_source_dir: Optional[Path | str] = None,
    to_uri: Optional[str] = None,
    precision: Optional[str] = None,
    engine: Optional[str] = None,
    gguf_repo_id: Optional[str] = None,
    gguf_file: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Resolves alias_or_hf_id via SSOT `platodoom.catalog`, applies single-format ignore filters
    (`vllm` vs `llama.cpp`), verifies shard completeness (safetensors or multi-shard GGUF + mmproj),
    writes `platodoom_cache_manifest.json`, and updates `~/.platodoom/config.json`.
    """
    cfg = config if isinstance(config, dict) else resolve_platodoom_config()
    eff_engine = normalize_engine_preference(
        engine or ("llama.cpp" if (gguf_repo_id or gguf_file) else cfg.get("default_engine") or "auto")
    )
    resolved_model = _resolve_alias_and_hf_id(
        alias_or_hf_id,
        cfg,
        precision=precision,
        engine=eff_engine,
        gguf_repo_id=gguf_repo_id,
    )
    model_alias = resolved_model["model_alias"]
    model_slug = resolved_model["model_slug"]
    hf_repo_id = resolved_model["hf_repo_id"]
    ignore_patterns = resolve_download_ignore_patterns(
        hf_repo_id or model_alias,
        precision=precision,
        engine=eff_engine if eff_engine in ("vllm", "llama.cpp") else None,
        config=cfg,
    )

    eff_storage_uri = storage_uri if storage_uri is not None else to_uri
    target_uri = _resolve_destination_storage_uri(
        model_slug=model_slug,
        storage_uri=eff_storage_uri,
        config=cfg,
    )
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    verification: Dict[str, Any] = {
        "verified": True,
        "format": "gguf" if eff_engine == "llama.cpp" else "safetensors",
        "gguf_files": [],
        "mmproj_files": [],
        "total_files": 0,
        "total_size_bytes": 0,
        "files": [],
    }
    if local_source_dir is not None:
        verification = verify_local_checkpoint_shards(local_source_dir)

    manifest: Dict[str, Any] = {
        "schema_version": 2,
        "model_alias": model_alias,
        "model_slug": model_slug,
        "hf_repo_id": hf_repo_id,
        "engine": eff_engine,
        "gguf_file": gguf_file,
        "format": verification.get("format", "safetensors"),
        "ignore_patterns": ignore_patterns,
        "revision": "main",
        "storage_uri": target_uri,
        "total_files": verification["total_files"],
        "total_size_bytes": verification["total_size_bytes"],
        "verified": verification["verified"],
        "created_at": now_iso,
        "files": verification["files"],
    }

    manifest_path_written: Optional[str] = None
    if not dry_run:
        if local_source_dir is not None:
            src_root = Path(local_source_dir).expanduser().resolve()
            local_manifest_path = src_root / CACHE_MANIFEST_FILENAME
            atomic_write_json(local_manifest_path, manifest, mode=0o644)
            manifest_path_written = str(local_manifest_path)

            if not target_uri.startswith(("gs://", "hf://", "gdrive://")) and not target_uri.startswith("/content/drive"):
                dest_dir = Path(target_uri.replace("file://", "")).expanduser().resolve()
                dest_dir.mkdir(parents=True, exist_ok=True)
                if dest_dir != src_root:
                    for entry in verification["files"]:
                        rel = entry["relative_path"]
                        dst_file = dest_dir / rel
                        dst_file.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_root / rel, dst_file)
                dest_manifest_path = dest_dir / CACHE_MANIFEST_FILENAME
                atomic_write_json(dest_manifest_path, manifest, mode=0o644)
                manifest_path_written = str(dest_manifest_path)

        # Persist storage_uri into ~/.platodoom/config.json (0600)
        user_cfg_path = cfg.get("user_config_path")
        user_cfg = load_user_config(config_path=user_cfg_path)
        user_cfg.setdefault("models", {}).setdefault("custom", {})
        existing_custom = user_cfg["models"]["custom"].get(model_alias, {})
        if not isinstance(existing_custom, dict):
            existing_custom = {}
        existing_custom.update(
            {
                "alias": model_alias,
                "hf_repo_id": hf_repo_id,
                "storage_uri": target_uri,
                "cached_at": now_iso,
            }
        )
        user_cfg["models"]["custom"][model_alias] = existing_custom
        if target_uri.startswith("gs://"):
            parsed_gcs = parse_storage_uri(target_uri)
            if parsed_gcs.get("gcs_bucket") and not user_cfg.get("storage", {}).get("gcs_bucket"):
                user_cfg.setdefault("storage", {})["gcs_bucket"] = parsed_gcs["gcs_bucket"]
        saved_cfg_path = save_user_config(user_cfg, config_path=user_cfg_path)
    else:
        saved_cfg_path = Path(str(cfg.get("user_config_path") or (Path.home() / ".platodoom" / "config.json")))

    return {
        "ok": True,
        "dry_run": bool(dry_run),
        "model_alias": model_alias,
        "model_slug": model_slug,
        "hf_repo_id": hf_repo_id,
        "engine": eff_engine,
        "gguf_file": gguf_file,
        "format": verification.get("format", "safetensors"),
        "ignore_patterns": ignore_patterns,
        "storage_uri": target_uri,
        "verified": verification["verified"],
        "total_files": verification["total_files"],
        "total_size_bytes": verification["total_size_bytes"],
        "manifest": manifest,
        "manifest_path": manifest_path_written,
        "config_path": str(saved_cfg_path),
    }


_resolve_alias_and_hf_id = _resolve_alias_and_hf_repo
