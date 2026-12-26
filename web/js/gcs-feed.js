/**
 * PLATODOOM Spec 005 — Direct GCS Public Feed Catalog, Non-Repeating Shuffle & Channels Builder
 *
 * Operates directly against public GCS HTTP endpoints with ZERO dependency on the SSH Server Mac,
 * keeping Random Feed and Channels 100% browsable and playable even when the backend is offline.
 */

export const CATALOG_OBJECT_PATH = 'feeds/catalog.json';

const CHANNEL_VIBE_HINTS = {
  knightcore: 'Nocturnal armored chaos, steel & neon fog',
  'character-swap': 'Instant face & full-body performance swaps',
};

export function resolvePublicObjectUrl(config, objectPath) {
  const raw = String(objectPath || '').trim();
  if (!raw) return '';
  if (/^https?:\/\//i.test(raw) || raw.startsWith('/') || raw.startsWith('./') || raw.startsWith('blob:')) {
    return raw;
  }
  const cleanPath = raw.replace(/^\/+/, '');
  const encodedPath = cleanPath
    .split('/')
    .map((seg) => encodeURIComponent(seg))
    .join('/');
  const host = String(config.gcsPublicHost || 'https://storage.googleapis.com').replace(/\/+$/, '');
  const bucket = encodeURIComponent(String(config.gcsBucket || ''));
  return `${host}/${bucket}/${encodedPath}`;
}

export function isLandscapeEntry(entry) {
  if (!entry || typeof entry !== 'object') return false;
  const ar = String(entry.aspect_ratio || '').trim();
  if (ar === '16:9') return true;
  if (ar === '9:16') return false;
  const w = Number(entry.width || 0);
  const h = Number(entry.height || 0);
  if (w > 0 && h > 0) return w > h;
  return false;
}

export function normalizeCatalogEntry(raw, config) {
  if (!raw || typeof raw !== 'object') return null;
  if (raw.hidden === true) return null;

  const videoId = String(raw.video_id || raw.id || '').trim();
  const webPath = String(raw.web_video_path || raw.public_web_video_url || raw.video_url || '').trim();
  const posterPath = String(raw.poster_path || raw.public_poster_url || raw.poster_url || '').trim();
  if (!videoId || !webPath) return null;

  const channelId = String(raw.channel_id || 'knightcore').trim().toLowerCase();
  const channelTitle = String(raw.channel_title || channelId).trim();
  const videoKind = String(raw.video_kind || 'scene').trim().toLowerCase() === 'swap' ? 'swap' : 'scene';
  const width = Number(raw.width || 0) || null;
  const height = Number(raw.height || 0) || null;
  const landscape = isLandscapeEntry({ aspect_ratio: raw.aspect_ratio, width, height });
  const aspectRatio = String(raw.aspect_ratio || (landscape ? '16:9' : '9:16')).trim();

  const tags = Array.isArray(raw.tags)
    ? raw.tags.map((t) => String(t || '').trim()).filter(Boolean)
    : [];

  return {
    video_id: videoId,
    channel_id: channelId,
    channel_title: channelTitle,
    video_kind: videoKind,
    source: String(raw.source || 'studio'),
    aspect_ratio: aspectRatio,
    is_landscape: landscape,
    width,
    height,
    duration_sec: Number(raw.duration_sec || 0) || null,
    fps: Number(raw.fps || 0) || null,
    creator: String(raw.creator ?? '').trim(),
    creator_user_id: String(raw.creator_user_id ?? '').trim(),
    creator_handle: String(raw.creator_handle ?? '').trim().replace(/^@+/, '').toLowerCase(),
    title: String(raw.title ?? '').trim(),
    description: String(raw.description ?? '').trim(),
    tags,
    hidden: false,
    created_at: String(raw.created_at || ''),
    updated_at: String(raw.updated_at || ''),
    web_video_path: webPath,
    poster_path: posterPath,
    video_url: raw.public_web_video_url || resolvePublicObjectUrl(config, webPath),
    poster_url: raw.public_poster_url || (posterPath ? resolvePublicObjectUrl(config, posterPath) : ''),
  };
}

export async function fetchPublicCatalog(config, { timeoutMs = 8000 } = {}) {
  const url = config.catalogUrl || resolvePublicObjectUrl(config, CATALOG_OBJECT_PATH);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(url, {
      method: 'GET',
      cache: 'no-store',
      mode: 'cors',
      signal: controller.signal,
    });
    if (res.status === 404) {
      return {
        ok: true,
        schema_version: 1,
        updated_at: null,
        channels: {},
        entries: [],
        empty: true,
      };
    }
    if (!res.ok) {
      throw new Error(`GCS catalog HTTP ${res.status}`);
    }
    const data = await res.json();
    const rawEntries = Array.isArray(data?.entries) ? data.entries : [];
    const entries = rawEntries
      .map((item) => normalizeCatalogEntry(item, config))
      .filter(Boolean);

    return {
      ok: true,
      schema_version: Number(data?.schema_version || 1),
      updated_at: data?.updated_at || null,
      channels: data?.channels && typeof data.channels === 'object' ? data.channels : {},
      entries,
      empty: entries.length === 0,
    };
  } finally {
    clearTimeout(timer);
  }
}

/**
 * Fisher-Yates shuffle ensuring zero repeats within a full pass and zero consecutive repeats
 * across cycle boundaries when `avoidFirstId` matches the last played video.
 */
export function buildShuffledDeck(entries, avoidFirstId = null, rng = Math.random) {
  const deck = Array.isArray(entries) ? entries.slice() : [];
  for (let i = deck.length - 1; i > 0; i -= 1) {
    const j = Math.floor(rng() * (i + 1));
    const tmp = deck[i];
    deck[i] = deck[j];
    deck[j] = tmp;
  }
  if (avoidFirstId && deck.length > 1 && deck[0].video_id === avoidFirstId) {
    const swapIdx = 1 + Math.floor(rng() * (deck.length - 1));
    const tmp = deck[0];
    deck[0] = deck[swapIdx];
    deck[swapIdx] = tmp;
  }
  return deck;
}

/**
 * Builds the Channels directory from GCS `catalog.json` (100% offline-resilient) and optionally
 * enriches it with live channel metadata from `/api/web/channels` when the backend is online.
 */
export function buildChannelDirectory(catalog, backendChannels = [], config = {}) {
  const byId = new Map();
  const visibleEntries = Array.isArray(catalog?.entries) ? catalog.entries : [];

  // 1. Seed from catalog.channels
  const catChannels = catalog?.channels && typeof catalog.channels === 'object' ? catalog.channels : {};
  for (const [cidRaw, info] of Object.entries(catChannels)) {
    const cid = String(cidRaw || info?.channel_id || '').trim().toLowerCase();
    if (!cid) continue;
    byId.set(cid, {
      channel_id: cid,
      display_title: String(info?.display_title || cid).trim(),
      channel_kind: cid === 'character-swap' ? 'character_swap' : 'ref2va',
      description: String(info?.description || CHANNEL_VIBE_HINTS[cid] || 'Curated vertical video channel'),
      video_count: 0,
      poster_url: info?.public_poster_url || '',
      entries: [],
    });
  }

  // 2. Enrich with live backend channels (captures active channels even if they currently have 0 clips)
  if (Array.isArray(backendChannels)) {
    for (const ch of backendChannels) {
      const cid = String(ch?.channel_id || '').trim().toLowerCase();
      if (!cid) continue;
      const existing = byId.get(cid) || {
        channel_id: cid,
        display_title: String(ch?.display_title || cid).trim(),
        channel_kind: String(ch?.channel_kind || (cid === 'character-swap' ? 'character_swap' : 'ref2va')),
        description: String(ch?.description || CHANNEL_VIBE_HINTS[cid] || 'Curated vertical video channel'),
        video_count: 0,
        poster_url: '',
        entries: [],
      };
      if (ch?.display_title) existing.display_title = String(ch.display_title).trim();
      if (ch?.channel_kind) existing.channel_kind = String(ch.channel_kind);
      if (ch?.description) existing.description = String(ch.description);
      if (ch?.public_poster_url && !existing.poster_url) {
        existing.poster_url = resolvePublicObjectUrl(config, ch.public_poster_url);
      }
      byId.set(cid, existing);
    }
  }

  // 3. Attach visible entries sorted newest-first
  const sortedEntries = visibleEntries.slice().sort((a, b) => {
    const cmp = String(b.created_at || '').localeCompare(String(a.created_at || ''));
    if (cmp !== 0) return cmp;
    return String(a.video_id || '').localeCompare(String(b.video_id || ''));
  });

  for (const entry of sortedEntries) {
    const cid = entry.channel_id;
    let rec = byId.get(cid);
    if (!rec) {
      rec = {
        channel_id: cid,
        display_title: entry.channel_title || cid,
        channel_kind: entry.video_kind === 'swap' ? 'character_swap' : 'ref2va',
        description: CHANNEL_VIBE_HINTS[cid] || 'Curated vertical video channel',
        video_count: 0,
        poster_url: '',
        entries: [],
      };
      byId.set(cid, rec);
    }
    rec.entries.push(entry);
    rec.video_count = rec.entries.length;
    if (!rec.poster_url && entry.poster_url) {
      rec.poster_url = entry.poster_url;
    }
  }

  // Deterministic order: knightcore first, character-swap second, then highest video count / alpha
  const list = Array.from(byId.values());
  list.sort((a, b) => {
    const rank = (id) => (id === 'knightcore' ? 0 : id === 'character-swap' ? 1 : 2);
    const rDiff = rank(a.channel_id) - rank(b.channel_id);
    if (rDiff !== 0) return rDiff;
    if (b.video_count !== a.video_count) return b.video_count - a.video_count;
    return a.display_title.localeCompare(b.display_title);
  });

  return list;
}

/**
 * Filters normalized catalog entries strictly by verified creator attribution
 * (`creator_user_id` or canonical lowercase `creator_handle`).
 * NEVER matches unverified free-text `entry.creator` strings.
 * Returns a fresh array sorted newest-first (`created_at` DESC, `video_id` ASC).
 */
export function filterEntriesByCreator(entries, { userId = '', handle = '' } = {}) {
  const normUid = String(userId || '').trim();
  const normHandle = String(handle || '').trim().replace(/^@+/, '').toLowerCase();
  if (!normUid && !normHandle) return [];

  const list = Array.isArray(entries) ? entries : [];
  const matched = list.filter((entry) => {
    if (!entry || typeof entry !== 'object') return false;
    const entryUid = String(entry.creator_user_id || '').trim();
    const entryHandle = String(entry.creator_handle || '').trim().replace(/^@+/, '').toLowerCase();
    return Boolean((normUid && entryUid === normUid) || (normHandle && entryHandle === normHandle));
  });

  matched.sort((a, b) => {
    const cmp = String(b.created_at || '').localeCompare(String(a.created_at || ''));
    if (cmp !== 0) return cmp;
    return String(a.video_id || '').localeCompare(String(b.video_id || ''));
  });

  return matched;
}
