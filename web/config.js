/**
 * PLATODOOM Spec 005 — Zero-Secret Public Runtime Configuration
 *
 * Strictly public endpoints only (GCS public read host/bucket + public HTTPS Cloudflare Tunnel API base).
 * NEVER store API keys, GCP credentials, or private tokens here.
 */

const DEFAULT_GCS_PUBLIC_HOST = 'https://storage.googleapis.com';
const DEFAULT_GCS_BUCKET = 'platodoom-films';
const DEFAULT_DEV_API_BASE = 'http://127.0.0.1:8787';

function readMeta(name) {
  if (typeof document === 'undefined') return '';
  const el = document.querySelector(`meta[name="${name}"]`);
  return el ? String(el.getAttribute('content') || '').trim() : '';
}

function stripTrailingSlash(url) {
  return String(url || '').trim().replace(/\/+$/, '');
}

function isLocalhostHost(hostname) {
  const h = String(hostname || '').toLowerCase();
  return h === 'localhost' || h === '127.0.0.1' || h === '[::1]';
}

export function resolvePublicConfig() {
  const winCfg =
    typeof window !== 'undefined' && window.__PLATODOOM_PUBLIC_CONFIG__
      ? window.__PLATODOOM_PUBLIC_CONFIG__
      : {};

  const params =
    typeof window !== 'undefined' && window.location
      ? new URLSearchParams(window.location.search || '')
      : new URLSearchParams();

  const metaBucket = readMeta('platodoom-gcs-bucket');
  const metaHost = readMeta('platodoom-gcs-host');
  const metaApi = readMeta('platodoom-api-base');
  const metaGoogleClientId = readMeta('platodoom-google-client-id');

  const queryBucket = String(params.get('bucket') || '').trim();
  const queryHost = String(params.get('gcsHost') || '').trim();
  const queryApi = String(params.get('api') || '').trim();
  const queryCatalogUrl = String(params.get('catalogUrl') || '').trim();
  const queryGoogleClientId = String(params.get('googleClientId') || '').trim();

  const gcsBucket = queryBucket || String(winCfg.gcsBucket || '').trim() || metaBucket || DEFAULT_GCS_BUCKET;
  const gcsPublicHost = stripTrailingSlash(
    queryHost || String(winCfg.gcsPublicHost || '').trim() || metaHost || DEFAULT_GCS_PUBLIC_HOST
  );

  let apiBaseUrl = stripTrailingSlash(queryApi || String(winCfg.apiBaseUrl || '').trim() || metaApi || '');
  if (!apiBaseUrl && typeof window !== 'undefined' && isLocalhostHost(window.location?.hostname)) {
    apiBaseUrl = DEFAULT_DEV_API_BASE;
  }

  const catalogUrl = queryCatalogUrl || String(winCfg.catalogUrl || '').trim() || '';
  const googleClientId =
    queryGoogleClientId || String(winCfg.googleClientId || '').trim() || metaGoogleClientId || '';

  return {
    gcsBucket,
    gcsPublicHost,
    apiBaseUrl,
    catalogUrl,
    googleClientId,
    explicitBucket: Boolean(queryBucket || winCfg.gcsBucket),
    maxAvatarBytes: 5 * 1024 * 1024,
    maxImageBytes: 25 * 1024 * 1024,
    maxVideoBytes: 250 * 1024 * 1024,
    maxSwapVideoSec: 15.0,
    maxVisualRefs: 9,
    maxVoiceRefs: 3,
    maxVoiceDurationSec: 15.0,
    voiceDurationToleranceSec: 0.25,
    maxCombinedRefs: 12,
  };
}
