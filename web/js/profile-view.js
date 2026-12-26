/**
 * PLATODOOM WORLD FS-039 Part 3 — Profile Tab, Auth Deck, Dashboard & Public Creator Profiles
 *
 * Manages:
 *   1. Signed-Out Auth Deck (Lazy Google GIS + Native Log In / Sign Up + 1-Step @username onboarding + Privacy Policy modal)
 *   2. Signed-In Dashboard (Identity Header, Edit Profile & Avatar Upload, Account Security, Bounded Active Renders Poll, My Videos Grid)
 *   3. Public Creator Profiles (?u=<handle>) with 100% Offline GCS Catalog Fallback
 *
 * Security & Hygiene Invariants:
 *   - Zero tokens in localStorage/sessionStorage (HttpOnly cookie managed solely by browser)
 *   - Strict escapeHtml() on EVERY user-supplied string (username, display_name, bio, title, description, errors)
 *   - Bounded Active Renders polling: runs ONLY when visible && own dashboard && authenticated && !hidden && activeJobs > 0
 *   - Module top-level is strictly DOM-free for direct Node ESM unit verification
 */

import { filterEntriesByCreator } from './gcs-feed.js';
import { formatChannelPillLabel, resolveCleanDisplayTitle } from './player.js';

const GIS_SCRIPT_URL = 'https://accounts.google.com/gsi/client';
const JOBS_POLL_INTERVAL_MS = 9000;
const ACTIVE_JOB_STATUSES = new Set([
  'PENDING_COMPILE',
  'QUEUED',
  'CLAIMED',
  'RENDERING',
  'POST_PROCESSING',
]);

export function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function normalizeHandleInput(raw) {
  const cleaned = String(raw ?? '').trim().replace(/^@+/, '');
  const lower = cleaned.toLowerCase();
  if (!cleaned) {
    return { raw: '', lower: '', valid: false, error: 'Username is required.' };
  }
  if (cleaned.length < 3 || cleaned.length > 24) {
    return {
      raw: cleaned,
      lower,
      valid: false,
      error: 'Username must be 3–24 characters (letters, numbers, underscores).',
    };
  }
  if (!/^[A-Za-z0-9_]+$/.test(cleaned)) {
    return {
      raw: cleaned,
      lower,
      valid: false,
      error: 'Username may only contain letters, numbers, and underscores.',
    };
  }
  if (!/[A-Za-z0-9]/.test(cleaned)) {
    return {
      raw: cleaned,
      lower,
      valid: false,
      error: 'Username must include at least one letter or number.',
    };
  }
  return { raw: cleaned, lower, valid: true, error: '' };
}

export function extractInitials(displayName, username) {
  const source = String(displayName || '').trim() || String(username || '').trim().replace(/^@+/, '');
  if (!source) return 'PD';
  const parts = source
    .split(/[\s_-]+/)
    .map((p) => p.replace(/[^A-Za-z0-9]/g, ''))
    .filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  const alnum = source.replace(/[^A-Za-z0-9]/g, '');
  if (alnum.length >= 2) return alnum.slice(0, 2).toUpperCase();
  if (alnum.length === 1) return alnum.toUpperCase();
  return 'PD';
}

export function mapJobStatusPill(status, queuePosition = null) {
  const s = String(status || '').trim().toUpperCase();
  if (s === 'PENDING_COMPILE') {
    return { label: 'COMPILING', tone: 'active' };
  }
  if (s === 'QUEUED') {
    const pos = Number(queuePosition);
    return {
      label: Number.isFinite(pos) && pos > 0 ? `QUEUED #${Math.round(pos)}` : 'QUEUED',
      tone: 'active',
    };
  }
  if (s === 'CLAIMED' || s === 'RENDERING' || s === 'POST_PROCESSING') {
    return { label: 'RENDERING', tone: 'active' };
  }
  if (s === 'COMPLETED') {
    return { label: 'COMPLETED', tone: 'done' };
  }
  if (s === 'FAILED' || s === 'CANCELLED') {
    return { label: 'FAILED', tone: 'failed' };
  }
  return { label: s || 'QUEUED', tone: 'active' };
}

export function validateAvatarFile(file, maxBytes = 5 * 1024 * 1024) {
  if (!file || typeof file !== 'object') {
    return { ok: false, error: 'Please select an image file.' };
  }
  const size = Number(file.size ?? 0);
  if (!Number.isFinite(size) || size <= 0) {
    return { ok: false, error: 'Avatar file is empty.' };
  }
  if (size > maxBytes) {
    const mb = (size / (1024 * 1024)).toFixed(1);
    const maxMb = (maxBytes / (1024 * 1024)).toFixed(0);
    return { ok: false, error: `Avatar must be ${maxMb} MB or smaller (got ${mb} MB).` };
  }
  const name = String(file.name || '').trim().toLowerCase();
  const type = String(file.type || '').trim().toLowerCase();
  if (/(?:svg|html?|xml)/i.test(type) || /\.(?:svgz?|html?|xhtml|xml)$/i.test(name)) {
    return { ok: false, error: 'Avatar must be a PNG, JPEG, or WebP image (SVG/HTML files are not allowed).' };
  }
  const extOk = /\.(?:png|jpe?g|webp)$/i.test(name);
  const mimeOk = /^image\/(?:png|jpeg|jpg|webp)$/i.test(type);
  const badMime = Boolean(type && !mimeOk);
  const badExt = Boolean(name && name.includes('.') && !extOk);
  if (badMime || badExt || (!extOk && !mimeOk)) {
    return { ok: false, error: 'Avatar must be a PNG, JPEG, or WebP image.' };
  }
  return { ok: true, error: '' };
}

function formatShortTimestamp(isoStr) {
  const raw = String(isoStr || '').trim();
  if (!raw) return '';
  const dt = new Date(raw);
  if (Number.isNaN(dt.getTime())) return raw.slice(0, 16);
  try {
    return dt.toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return raw.slice(0, 16);
  }
}

export class ProfileViewController {
  constructor(rootEl, opts = {}) {
    this.rootEl = rootEl;
    this.lintelTitleEl = opts.lintelTitleEl || null;
    this.apiClient = opts.apiClient;
    this.config = opts.config || {};
    this.store = opts.store;
    this.onToast = opts.onToast || (() => {});
    this.onAuthSuccess = opts.onAuthSuccess || (() => {});
    this.onAuthCleared = opts.onAuthCleared || (() => {});
    this.onOpenProfileFeed = opts.onOpenProfileFeed || (() => {});
    this.onBackFromPublicProfile = opts.onBackFromPublicProfile || (() => {});
    this.onOpenCreate = opts.onOpenCreate || (() => {});
    this.onOpenFeed = opts.onOpenFeed || (() => {});
    this.onOpenMyDashboard = opts.onOpenMyDashboard || (() => {});
    this.onCatalogRefresh = opts.onCatalogRefresh || (() => {});
    this.onAuthRefresh = opts.onAuthRefresh || (() => {});

    this.isVisible = false;
    this.fromCreateShortcut = false;

    this.authMode = 'login'; // 'login' | 'signup'
    this.authBusy = false;
    this.authError = '';
    this.loginDraft = { username: '', password: '' };
    this.signupDraft = { username: '', displayName: '', password: '', confirm: '' };
    this.pendingGoogle = null; // { pending_token, suggested_username, suggested_display_name, username, displayName }

    this.editOpen = false;
    this.editBusy = false;
    this.avatarBusy = false;
    this.securityBusy = false;
    this.editError = '';
    this.editSuccess = '';
    this.editDraft = { displayName: '', bio: '' };
    this.linkPasswordDraft = { password: '', confirm: '' };

    this.jobs = [];
    this.jobsLoaded = false;
    this.jobsError = '';
    this.jobsPollTimer = null;
    this.prevActiveJobIds = new Set();

    this.publicProfile = {
      handle: '',
      status: 'idle', // 'idle' | 'loading' | 'ready' | 'offline' | 'not_found'
      profile: null,
      error: '',
    };
    this._publicLoadSeq = 0;

    this.gisState = 'idle'; // 'idle' | 'loading' | 'ready' | 'unavailable'
    this._gisInitialized = false;
    this._gisIntent = 'signin'; // 'signin' | 'link'
    this._gisPromise = null;
    this._failedAvatarUrls = new Set();
    this.privacyModalOpen = false;

    this._onVisibilityChange = this._onVisibilityChange.bind(this);
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', this._onVisibilityChange);
    }

    this._unsubscribe = this.store.subscribe((state, prev) => {
      const authChanged =
        state.auth?.authenticated !== prev.auth?.authenticated ||
        state.auth?.status !== prev.auth?.status ||
        state.auth?.user !== prev.auth?.user;
      const handleChanged = state.viewingProfileHandle !== prev.viewingProfileHandle;
      const quotaChanged = state.quota !== prev.quota;
      const catalogChanged = state.catalog !== prev.catalog;
      const onlineChanged = state.backendHealth?.online !== prev.backendHealth?.online;

      if (state.auth?.authenticated && !prev.auth?.authenticated) {
        this._clearSensitiveDrafts();
        this.pendingGoogle = null;
        this.authError = '';
        if (this.isVisible && !state.viewingProfileHandle && !state.profileFeedActive) {
          this.loadJobs({ silent: true });
        }
      } else if (!state.auth?.authenticated && prev.auth?.authenticated) {
        this._clearSensitiveDrafts();
        this.authMode = 'login';
        this.editOpen = false;
        this.editError = '';
        this.editSuccess = '';
        this.jobs = [];
        this.jobsLoaded = false;
        this.jobsError = '';
        this.prevActiveJobIds.clear();
        this._stopJobsPolling();
      }

      if (!this.isVisible) return;
      if (!authChanged && !handleChanged && !quotaChanged && !catalogChanged && !onlineChanged) return;

      // Focus safety: never clobber an active form input unless auth status or route handle changed
      if (!authChanged && !handleChanged && this._hasActiveFormFocus()) {
        return;
      }
      this.render();
    });
  }

  _hasActiveFormFocus() {
    if (typeof document === 'undefined') return false;
    const active = document.activeElement;
    if (!active || !this.rootEl || !this.rootEl.contains(active)) return false;
    const tag = String(active.tagName || '').toLowerCase();
    return tag === 'input' || tag === 'textarea' || tag === 'select';
  }

  _clearSensitiveDrafts() {
    this.loginDraft.password = '';
    this.signupDraft.password = '';
    this.signupDraft.confirm = '';
    this.linkPasswordDraft.password = '';
    this.linkPasswordDraft.confirm = '';
  }

  _onVisibilityChange() {
    if (typeof document === 'undefined') return;
    if (document.visibilityState === 'hidden') {
      this._stopJobsPolling();
    } else if (this._shouldPollJobs()) {
      this.loadJobs({ silent: true });
    }
  }

  setVisible(visible) {
    this.isVisible = Boolean(visible);
    if (!this.isVisible) {
      this._stopJobsPolling();
      return;
    }
    const state = this.store.getState();
    if (!state.viewingProfileHandle && !state.profileFeedActive && state.auth?.authenticated) {
      this.loadJobs({ silent: true });
    }
    this.render();
  }

  openOwnProfile({ fromCreate = false, focusSection = '' } = {}) {
    this.fromCreateShortcut = Boolean(fromCreate);
    this.publicProfile = { handle: '', status: 'idle', profile: null, error: '' };
    this._publicLoadSeq += 1;
    this.authError = '';
    this.editError = '';
    this.editSuccess = '';

    const state = this.store.getState();
    if (state.auth?.authenticated) {
      this.loadJobs({ silent: true });
    } else {
      this._stopJobsPolling();
    }
    this.render();

    if (focusSection === 'jobs') {
      requestAnimationFrame(() => {
        const jobsEl = this.rootEl?.querySelector('#profile-jobs-section');
        if (jobsEl && typeof jobsEl.scrollIntoView === 'function') {
          jobsEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    }
  }

  async openPublicProfile(handle) {
    const cleanHandle = String(handle || '').trim().replace(/^@+/, '').toLowerCase();
    this._stopJobsPolling();
    this.fromCreateShortcut = false;
    const seq = ++this._publicLoadSeq;
    this.publicProfile = {
      handle: cleanHandle,
      status: 'loading',
      profile: null,
      error: '',
    };
    this.render();

    if (!cleanHandle) {
      this.publicProfile = { handle: '', status: 'not_found', profile: null, error: 'Creator not found.' };
      this.render();
      return;
    }

    try {
      const res = await this.apiClient.fetchPublicUser(cleanHandle);
      if (seq !== this._publicLoadSeq) return;
      if (res && res.profile) {
        this.publicProfile = {
          handle: cleanHandle,
          status: 'ready',
          profile: res.profile,
          error: '',
        };
      } else {
        this.publicProfile = {
          handle: cleanHandle,
          status: 'not_found',
          profile: null,
          error: 'Creator not found.',
        };
      }
    } catch (err) {
      if (seq !== this._publicLoadSeq) return;
      if (err && (err.status === 404 || err.code === 'USER_NOT_FOUND')) {
        this.publicProfile = {
          handle: cleanHandle,
          status: 'not_found',
          profile: null,
          error: err.message || 'Creator not found.',
        };
      } else {
        this.publicProfile = {
          handle: cleanHandle,
          status: 'offline',
          profile: null,
          error: err?.message || 'Extended profile details unavailable while server is offline.',
        };
      }
    }
    if (this.isVisible) {
      this.render();
    }
  }

  _shouldPollJobs() {
    const state = this.store.getState();
    const hidden = typeof document !== 'undefined' && document.visibilityState === 'hidden';
    if (!this.isVisible || hidden) return false;
    if (state.viewingProfileHandle || state.profileFeedActive) return false;
    if (!state.auth?.authenticated) return false;
    return this.jobs.some((j) => ACTIVE_JOB_STATUSES.has(String(j?.status || '').toUpperCase()));
  }

  _stopJobsPolling() {
    if (this.jobsPollTimer) {
      clearTimeout(this.jobsPollTimer);
      this.jobsPollTimer = null;
    }
  }

  _scheduleJobsPoll() {
    this._stopJobsPolling();
    if (!this._shouldPollJobs()) return;
    this.jobsPollTimer = setTimeout(() => {
      this.jobsPollTimer = null;
      if (this._shouldPollJobs()) {
        this.loadJobs({ silent: true });
      }
    }, JOBS_POLL_INTERVAL_MS);
  }

  async loadJobs({ silent = false } = {}) {
    const state = this.store.getState();
    if (!state.auth?.authenticated) {
      this._stopJobsPolling();
      return;
    }
    try {
      const res = await this.apiClient.fetchProfileJobs(20);
      const nextJobs = Array.isArray(res?.jobs) ? res.jobs : [];
      const newlyCompleted = nextJobs.some(
        (j) =>
          String(j?.status || '').toUpperCase() === 'COMPLETED' &&
          this.prevActiveJobIds.has(String(j?.batch_job_id || ''))
      );
      this.prevActiveJobIds = new Set(
        nextJobs
          .filter((j) => ACTIVE_JOB_STATUSES.has(String(j?.status || '').toUpperCase()))
          .map((j) => String(j?.batch_job_id || ''))
          .filter(Boolean)
      );
      this.jobs = nextJobs;
      this.jobsLoaded = true;
      this.jobsError = '';

      if (newlyCompleted) {
        Promise.resolve(this.onCatalogRefresh()).catch(() => {});
        Promise.resolve(this.onAuthRefresh()).catch(() => {});
      }
    } catch (err) {
      if (err && err.status === 401) {
        this._stopJobsPolling();
        Promise.resolve(this.onAuthRefresh()).catch(() => {});
        return;
      }
      if (!silent) {
        this.jobsError = err?.message || 'Could not load active renders right now.';
      }
    }

    if (this.isVisible && !this.store.getState().viewingProfileHandle && !this._hasActiveFormFocus()) {
      this._patchJobsSectionOnly();
    }
    this._scheduleJobsPoll();
  }

  _patchJobsSectionOnly() {
    const listEl = this.rootEl?.querySelector('#profile-jobs-list');
    if (!listEl) {
      if (this.isVisible && !this._hasActiveFormFocus()) this.render();
      return;
    }
    listEl.innerHTML = this._renderJobsListInnerHtml();
    const countEl = this.rootEl?.querySelector('#profile-jobs-count');
    if (countEl) {
      countEl.textContent = `${this.jobs.length} RECENT`;
    }
  }

  async _ensureGisReady() {
    const clientId = String(this.config?.googleClientId || '').trim();
    if (!clientId) {
      this.gisState = 'unavailable';
      return 'unavailable';
    }
    if (typeof window !== 'undefined' && window.google?.accounts?.id) {
      this.gisState = 'ready';
      return 'ready';
    }
    if (this.gisState === 'unavailable') return 'unavailable';
    if (this._gisPromise) return this._gisPromise;

    this.gisState = 'loading';
    this._gisPromise = new Promise((resolve) => {
      if (typeof document === 'undefined') {
        this.gisState = 'unavailable';
        resolve('unavailable');
        return;
      }
      let settled = false;
      const finish = (status) => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        this.gisState = status;
        resolve(status);
      };
      const timer = setTimeout(() => {
        finish(window.google?.accounts?.id ? 'ready' : 'unavailable');
      }, 6000);

      let script = document.querySelector(`script[src="${GIS_SCRIPT_URL}"]`);
      if (!script) {
        script = document.createElement('script');
        script.src = GIS_SCRIPT_URL;
        script.async = true;
        script.defer = true;
        script.addEventListener('load', () => {
          finish(window.google?.accounts?.id ? 'ready' : 'unavailable');
        });
        script.addEventListener('error', () => {
          finish('unavailable');
        });
        document.head.appendChild(script);
      } else {
        script.addEventListener('load', () => finish(window.google?.accounts?.id ? 'ready' : 'unavailable'));
        script.addEventListener('error', () => finish('unavailable'));
        if (window.google?.accounts?.id) {
          finish('ready');
        }
      }
    });
    return this._gisPromise;
  }

  _mountGisSlot(slotEl, intent) {
    if (!slotEl) return;
    const clientId = String(this.config?.googleClientId || '').trim();
    if (!clientId) return;

    const mountNow = () => {
      if (!slotEl.isConnected) return;
      const gis = typeof window !== 'undefined' ? window.google?.accounts?.id : null;
      if (!gis || typeof gis.initialize !== 'function' || typeof gis.renderButton !== 'function') {
        const wrap = slotEl.closest('.profile-gis-wrap');
        if (wrap) wrap.hidden = true;
        return;
      }
      this._gisIntent = intent;
      try {
        if (!this._gisInitialized) {
          gis.initialize({
            client_id: clientId,
            callback: (resp) => this._handleGoogleCredential(resp),
            ux_mode: 'popup',
          });
          this._gisInitialized = true;
        }
        slotEl.innerHTML = '';
        const width = Math.min(296, Math.max(216, Math.floor(slotEl.clientWidth || 256)));
        gis.renderButton(slotEl, {
          theme: 'filled_black',
          size: 'large',
          shape: 'pill',
          text: 'continue_with',
          width,
        });
      } catch {
        const wrap = slotEl.closest('.profile-gis-wrap');
        if (wrap) wrap.hidden = true;
      }
    };

    if (typeof window !== 'undefined' && window.google?.accounts?.id) {
      this.gisState = 'ready';
      mountNow();
      return;
    }

    this._ensureGisReady().then((status) => {
      if (status === 'ready') {
        mountNow();
      } else if (slotEl.isConnected) {
        const wrap = slotEl.closest('.profile-gis-wrap');
        if (wrap) wrap.hidden = true;
      }
    });
  }

  async _handleGoogleCredential(response) {
    const idToken = String(response?.credential || '').trim();
    if (!idToken) return;

    if (this._gisIntent === 'link') {
      this.securityBusy = true;
      this.editError = '';
      this.editSuccess = '';
      this.render();
      try {
        const res = await this.apiClient.linkGoogle(idToken);
        const curAuth = this.store.getState().auth;
        if (curAuth?.user) {
          const updatedUser = {
            ...curAuth.user,
            providers: Array.isArray(res?.providers) ? res.providers : curAuth.user.providers,
          };
          this.store.setState({ auth: { ...curAuth, user: updatedUser } });
        }
        this.editSuccess = 'Google account linked cleanly.';
        this.onToast('GOOGLE LINKED');
      } catch (err) {
        this.editError = err?.message || 'Could not link Google account.';
        this.onToast('GOOGLE LINK FAILED', true);
      } finally {
        this.securityBusy = false;
        this.render();
      }
      return;
    }

    this.authBusy = true;
    this.authError = '';
    this.render();
    try {
      const res = await this.apiClient.loginWithGoogle(idToken);
      if (res?.status === 'needs_username' && res?.pending_token) {
        this.pendingGoogle = {
          pending_token: res.pending_token,
          suggested_username: String(res.suggested_username || ''),
          suggested_display_name: String(res.suggested_display_name || ''),
          username: String(res.suggested_username || ''),
          displayName: String(res.suggested_display_name || ''),
        };
        this.authError = '';
      } else if (res?.user) {
        this.pendingGoogle = null;
        this._clearSensitiveDrafts();
        this.onToast(`SIGNED IN AS @${res.user.username}`);
        await this.onAuthSuccess(res.user);
      } else {
        this.authError = 'Unexpected Google sign-in response.';
      }
    } catch (err) {
      this.authError = err?.message || 'Google sign-in failed.';
      this.onToast('GOOGLE SIGN-IN FAILED', true);
    } finally {
      this.authBusy = false;
      this.render();
    }
  }

  async _handleGoogleCompleteSubmit(ev) {
    ev.preventDefault();
    if (!this.pendingGoogle || this.authBusy) return;
    const check = normalizeHandleInput(this.pendingGoogle.username);
    if (!check.valid) {
      this.authError = check.error;
      this.render();
      return;
    }

    this.authBusy = true;
    this.authError = '';
    this.render();
    try {
      const res = await this.apiClient.completeGoogleSignup({
        pending_token: this.pendingGoogle.pending_token,
        username: check.raw,
        display_name: String(this.pendingGoogle.displayName || '').trim(),
      });
      this.pendingGoogle = null;
      this._clearSensitiveDrafts();
      this.onToast(`WELCOME @${res.user.username}`);
      await this.onAuthSuccess(res.user);
    } catch (err) {
      if (err?.code === 'PENDING_TOKEN_INVALID_OR_EXPIRED' || err?.status === 401) {
        this.pendingGoogle = null;
      }
      this.authError = err?.message || 'Could not complete Google sign-up.';
      this.onToast('SIGN-UP ERROR', true);
    } finally {
      this.authBusy = false;
      this.render();
    }
  }

  async _handleLoginSubmit(ev) {
    ev.preventDefault();
    if (this.authBusy) return;
    const username = String(this.loginDraft.username || '').trim().replace(/^@+/, '');
    const password = String(this.loginDraft.password || '');
    if (!username || !password) {
      this.authError = 'Enter both your username and password.';
      this.render();
      return;
    }

    this.authBusy = true;
    this.authError = '';
    this.render();
    try {
      const res = await this.apiClient.login({ username, password });
      this._clearSensitiveDrafts();
      this.onToast(`SIGNED IN AS @${res.user.username}`);
      await this.onAuthSuccess(res.user);
    } catch (err) {
      this.authError = err?.message || 'Invalid username or password.';
    } finally {
      this.authBusy = false;
      this.render();
    }
  }

  async _handleSignupSubmit(ev) {
    ev.preventDefault();
    if (this.authBusy) return;
    const check = normalizeHandleInput(this.signupDraft.username);
    if (!check.valid) {
      this.authError = check.error;
      this.render();
      return;
    }
    const password = String(this.signupDraft.password || '');
    const confirm = String(this.signupDraft.confirm || '');
    if (password.length < 8 || password.length > 128) {
      this.authError = 'Password must be 8–128 characters.';
      this.render();
      return;
    }
    if (password !== confirm) {
      this.authError = 'Passwords do not match.';
      this.render();
      return;
    }

    this.authBusy = true;
    this.authError = '';
    this.render();
    try {
      const res = await this.apiClient.register({
        username: check.raw,
        password,
        display_name: String(this.signupDraft.displayName || '').trim(),
      });
      this._clearSensitiveDrafts();
      this.signupDraft.username = '';
      this.signupDraft.displayName = '';
      this.onToast(`ACCOUNT CREATED: @${res.user.username}`);
      await this.onAuthSuccess(res.user);
    } catch (err) {
      this.authError = err?.message || 'Could not create account.';
    } finally {
      this.authBusy = false;
      this.render();
    }
  }

  async _handleProfileSave(ev) {
    ev.preventDefault();
    if (this.editBusy) return;
    const displayName = String(this.editDraft.displayName ?? '').trim();
    const bio = String(this.editDraft.bio ?? '').trim();
    if (displayName.length > 60) {
      this.editError = 'Display name must be 60 characters or fewer.';
      this.editSuccess = '';
      this.render();
      return;
    }
    if (bio.length > 280) {
      this.editError = 'Bio must be 280 characters or fewer.';
      this.editSuccess = '';
      this.render();
      return;
    }

    this.editBusy = true;
    this.editError = '';
    this.editSuccess = '';
    this.render();
    try {
      const res = await this.apiClient.updateProfile({ display_name: displayName, bio });
      const curAuth = this.store.getState().auth;
      if (res?.user) {
        this.store.setState({ auth: { ...curAuth, user: res.user } });
      }
      this.editSuccess = 'Profile updated.';
      this.onToast('PROFILE SAVED');
    } catch (err) {
      this.editError = err?.message || 'Could not save profile changes.';
      this.onToast('SAVE FAILED', true);
    } finally {
      this.editBusy = false;
      this.render();
    }
  }

  async _handleAvatarSelected(file) {
    if (!file || this.avatarBusy) return;
    const maxBytes = this.config?.maxAvatarBytes || 5 * 1024 * 1024;
    const check = validateAvatarFile(file, maxBytes);
    if (!check.ok) {
      this.editError = check.error;
      this.editSuccess = '';
      this.onToast('INVALID AVATAR FILE', true);
      this.render();
      return;
    }

    this.avatarBusy = true;
    this.editError = '';
    this.editSuccess = '';
    this.render();
    try {
      const res = await this.apiClient.uploadAvatar(file);
      const curAuth = this.store.getState().auth;
      if (res?.user) {
        const resolved = this.apiClient.resolveAvatarUrl(res.user.avatar_url);
        if (resolved) this._failedAvatarUrls.delete(resolved);
        this.store.setState({ auth: { ...curAuth, user: res.user } });
      }
      this.editSuccess = 'Avatar updated.';
      this.onToast('AVATAR UPDATED');
    } catch (err) {
      this.editError = err?.message || 'Avatar upload rejected.';
      this.onToast('AVATAR UPLOAD FAILED', true);
    } finally {
      this.avatarBusy = false;
      this.render();
    }
  }

  async _handleLinkPasswordSubmit(ev) {
    ev.preventDefault();
    if (this.securityBusy) return;
    const password = String(this.linkPasswordDraft.password || '');
    const confirm = String(this.linkPasswordDraft.confirm || '');
    if (password.length < 8 || password.length > 128) {
      this.editError = 'Password must be 8–128 characters.';
      this.editSuccess = '';
      this.render();
      return;
    }
    if (password !== confirm) {
      this.editError = 'Passwords do not match.';
      this.editSuccess = '';
      this.render();
      return;
    }

    this.securityBusy = true;
    this.editError = '';
    this.editSuccess = '';
    this.render();
    try {
      const res = await this.apiClient.linkPassword(password);
      this.linkPasswordDraft.password = '';
      this.linkPasswordDraft.confirm = '';
      const curAuth = this.store.getState().auth;
      if (curAuth?.user) {
        const updatedUser = {
          ...curAuth.user,
          providers: Array.isArray(res?.providers) ? res.providers : curAuth.user.providers,
        };
        this.store.setState({ auth: { ...curAuth, user: updatedUser } });
      }
      this.editSuccess = 'Password added to your account.';
      this.onToast('PASSWORD ADDED');
    } catch (err) {
      this.editError = err?.message || 'Could not add password.';
      this.onToast('ADD PASSWORD FAILED', true);
    } finally {
      this.securityBusy = false;
      this.render();
    }
  }

  async _handleLogout(allDevices = false) {
    if (this.securityBusy) return;
    this.securityBusy = true;
    this.render();
    try {
      if (allDevices) {
        await this.apiClient.logoutAll();
        this.onToast('SIGNED OUT ALL DEVICES');
      } else {
        await this.apiClient.logout();
        this.onToast('SIGNED OUT');
      }
      this._clearSensitiveDrafts();
      this.authMode = 'login';
      this.editOpen = false;
      this.jobs = [];
      this.jobsLoaded = false;
      this.prevActiveJobIds.clear();
      this._stopJobsPolling();
      await this.onAuthCleared();
    } catch (err) {
      this.editError = err?.message || 'Sign-out failed.';
      this.onToast('SIGN-OUT FAILED', true);
    } finally {
      this.securityBusy = false;
      this.render();
    }
  }

  async _copyProfileLink(handle) {
    const clean = String(handle || '').trim().replace(/^@+/, '').toLowerCase();
    if (!clean || typeof window === 'undefined') return;
    const url = new URL(window.location.href);
    url.search = '';
    url.searchParams.set('u', clean);
    const linkStr = url.toString();
    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        await navigator.clipboard.writeText(linkStr);
      } else {
        const tmp = document.createElement('input');
        tmp.value = linkStr;
        document.body.appendChild(tmp);
        tmp.select();
        document.execCommand('copy');
        tmp.remove();
      }
      this.onToast(`COPIED @${clean.toUpperCase()} LINK`);
    } catch {
      this.onToast(`PROFILE: ?u=${clean}`);
    }
  }

  _updateLintelTitle() {
    if (!this.lintelTitleEl) return;
    const state = this.store.getState();
    if (state.viewingProfileHandle) {
      this.lintelTitleEl.textContent = `CREATOR PROFILE // @${state.viewingProfileHandle.toUpperCase()}`;
    } else if (state.auth?.authenticated && state.auth?.user?.username) {
      this.lintelTitleEl.textContent = `MY PROFILE // @${String(state.auth.user.username).toUpperCase()}`;
    } else {
      this.lintelTitleEl.textContent = 'CREATOR DECK // PROFILE';
    }
  }

  _renderAvatarHtml(avatarUrl, displayName, username) {
    const resolved = this.apiClient.resolveAvatarUrl(avatarUrl);
    const initials = extractInitials(displayName, username);
    if (resolved && !this._failedAvatarUrls.has(resolved)) {
      return `
        <div class="profile-avatar-frame" data-role="avatar-frame">
          <img
            id="profile-avatar-img"
            class="profile-avatar-img"
            src="${escapeHtml(resolved)}"
            alt="${escapeHtml(displayName || username || 'Creator')} avatar"
            data-avatar-url="${escapeHtml(resolved)}"
          />
        </div>
      `;
    }
    return `
      <div class="profile-avatar-frame" data-role="avatar-frame">
        <span id="profile-avatar-initials" class="profile-avatar-initials" aria-hidden="true">${escapeHtml(initials)}</span>
      </div>
    `;
  }

  _renderVideoGridHtml(entries, emptyMessage, { showCreateCta = false } = {}) {
    if (!Array.isArray(entries) || entries.length === 0) {
      return `
        <div class="profile-empty-well">
          <span>${escapeHtml(emptyMessage)}</span>
          ${
            showCreateCta
              ? `<button type="button" class="hw-pill-btn is-crimson profile-btn-sm" data-action="go-create">+ CREATE FIRST CLIP</button>`
              : ''
          }
        </div>
      `;
    }
    return `
      <div class="profile-videos-grid" id="profile-videos-grid">
        ${entries
          .map((entry) => {
            const cleanTitle = resolveCleanDisplayTitle(entry.title, entry.video_id);
            const chLabel = formatChannelPillLabel(entry);
            return `
              <button
                type="button"
                class="profile-video-tile"
                data-action="play-profile-video"
                data-video-id="${escapeHtml(entry.video_id)}"
                aria-label="Play ${escapeHtml(cleanTitle || chLabel)}"
              >
                ${
                  entry.poster_url
                    ? `<img class="profile-video-poster" src="${escapeHtml(entry.poster_url)}" alt="${escapeHtml(cleanTitle || chLabel)}" loading="lazy" />`
                    : `<div class="profile-video-fallback">${escapeHtml(chLabel)}</div>`
                }
                <span class="profile-video-play-chip" aria-hidden="true">▶</span>
                <div class="profile-video-overlay">
                  <span class="profile-video-channel">${escapeHtml(chLabel)}</span>
                  ${cleanTitle ? `<span class="profile-video-title">${escapeHtml(cleanTitle)}</span>` : ''}
                </div>
              </button>
            `;
          })
          .join('')}
      </div>
    `;
  }

  _renderJobsListInnerHtml() {
    if (this.jobsError) {
      return `<div class="profile-alert is-error">${escapeHtml(this.jobsError)}</div>`;
    }
    if (!this.jobsLoaded) {
      return `<div class="profile-empty-well">SYNCING ACTIVE RENDERS...</div>`;
    }
    if (this.jobs.length === 0) {
      return `<div class="profile-empty-well">NO RENDERS SUBMITTED YET — LAUNCH A CLIP IN + CREATE</div>`;
    }
    return this.jobs
      .map((job) => {
        const pill = mapJobStatusPill(job.status, job.queue_position);
        const title =
          String(job.title || '').trim() ||
          `${job.job_kind === 'swap' ? 'Character Swap' : 'Custom Scene'} (${job.channel_id || 'knightcore'})`;
        const ts = formatShortTimestamp(job.created_at || job.updated_at);
        const sub = job.status_label || (job.job_kind === 'swap' ? 'CHARACTER SWAP' : job.channel_id || 'SCENE');
        return `
          <div class="profile-job-card" data-job-id="${escapeHtml(job.batch_job_id || '')}" data-job-status="${escapeHtml(job.status || '')}">
            <div class="profile-job-top">
              <span class="profile-job-title">${escapeHtml(title)}</span>
              <span class="profile-job-pill is-${pill.tone}">
                <span class="profile-job-pill-dot" aria-hidden="true"></span>
                <span>${escapeHtml(pill.label)}</span>
              </span>
            </div>
            <div class="profile-job-meta">
              <span>${escapeHtml(sub)}</span>
              <span>${escapeHtml(ts)}</span>
            </div>
          </div>
        `;
      })
      .join('');
  }

  _renderPrivacyModalHtml() {
    if (!this.privacyModalOpen) return '';
    return `
      <div class="profile-modal-backdrop" id="profile-privacy-modal" role="dialog" aria-modal="true" aria-labelledby="profile-privacy-modal-title">
        <div class="profile-modal-card">
          <div class="profile-modal-head">
            <h2 class="profile-heading" id="profile-privacy-modal-title">PRIVACY POLICY</h2>
            <button type="button" class="hw-pill-btn profile-btn-sm" data-action="close-privacy-modal">CLOSE</button>
          </div>
          <div class="profile-modal-body">
            <p><strong>No Email Required:</strong> Native accounts store only your chosen @username, a salted scrypt password hash, and optional profile fields.</p>
            <p><strong>Optional Google Sign-In:</strong> Google ID tokens verify your identity on api.platodoom.com using your immutable Google sub ID. Your email is never published or exposed on public profiles.</p>
            <p><strong>First-Party HttpOnly Session:</strong> Authentication uses a single HttpOnly, SameSite=Lax cookie (pd_session) with zero tokens in JavaScript storage.</p>
            <p><strong>Public vs Private Separation:</strong> Only your @username, display name, bio, EXIF-stripped WebP avatar, and published videos appear on ?u=&lt;handle&gt;. Credentials and rate-limit records stay private on the API server.</p>
          </div>
          <a href="./privacy.html" target="_blank" rel="noopener noreferrer" class="profile-text-link">OPEN FULL PRIVACY PAGE</a>
        </div>
      </div>
    `;
  }

  _renderCheckingCardHtml() {
    return `
      <div class="profile-stack">
        <div class="profile-plate">
          <h2 class="profile-heading">SYNCING CREATOR SESSION...</h2>
          <div class="profile-empty-well">CHECKING ACCOUNT STATUS WITH API SERVER...</div>
        </div>
      </div>
    `;
  }

  _renderGoogleOnboardingHtml() {
    const pg = this.pendingGoogle;
    return `
      <div class="profile-stack">
        <div class="profile-plate" id="profile-google-onboarding">
          <h2 class="profile-heading">CHOOSE YOUR @USERNAME</h2>
          <p class="profile-subtext">Confirm your public creator handle to finish signing in with Google. Your @handle will credit all videos you create.</p>
          ${this.authError ? `<div class="profile-alert is-error" id="profile-auth-error" role="alert">${escapeHtml(this.authError)}</div>` : ''}
          <form class="profile-form" id="google-onboarding-form">
            <div class="profile-field">
              <label class="profile-label" for="google-onboarding-username">PUBLIC HANDLE (3–24 CHARS)</label>
              <div class="profile-handle-input-wrap">
                <span class="profile-handle-at" aria-hidden="true">@</span>
                <input
                  type="text"
                  id="google-onboarding-username"
                  class="profile-input"
                  maxlength="24"
                  autocomplete="username"
                  value="${escapeHtml(pg.username)}"
                  placeholder="your_handle"
                  ${this.authBusy ? 'disabled' : ''}
                  required
                />
              </div>
            </div>
            <div class="profile-field">
              <label class="profile-label" for="google-onboarding-display-name">DISPLAY NAME (OPTIONAL)</label>
              <input
                type="text"
                id="google-onboarding-display-name"
                class="profile-input"
                maxlength="60"
                value="${escapeHtml(pg.displayName)}"
                placeholder="Display Name"
                ${this.authBusy ? 'disabled' : ''}
              />
            </div>
            <button type="submit" class="hw-pill-btn is-cyan" id="btn-google-complete" ${this.authBusy ? 'disabled' : ''}>
              ${this.authBusy ? 'CREATING PROFILE...' : 'CONFIRM @USERNAME'}
            </button>
            <button type="button" class="hw-pill-btn profile-btn-sm" data-action="cancel-google-onboarding" ${this.authBusy ? 'disabled' : ''}>
              CANCEL
            </button>
          </form>
        </div>
      </div>
    `;
  }

  _renderAuthDeckHtml() {
    const state = this.store.getState();
    const isOffline =
      state.auth?.status === 'offline' ||
      (!state.backendHealth?.online && state.backendHealth?.status !== 'checking');
    const showGisSlot = Boolean(this.config?.googleClientId) && this.gisState !== 'unavailable' && !isOffline;

    return `
      <div class="profile-stack">
        ${
          isOffline
            ? `
          <div class="profile-offline-banner" id="profile-offline-banner" role="alert">
            <span class="profile-offline-dot" aria-hidden="true"></span>
            <span>ACCOUNT SERVER TEMPORARILY OFFLINE — FEED &amp; CHANNELS BROWSING STAY ONLINE</span>
          </div>
        `
            : ''
        }

        <div class="profile-plate" id="profile-auth-deck">
          <h2 class="profile-heading">CREATOR ACCOUNT</h2>
          <p class="profile-subtext">Sign in to claim your public @handle profile, unlock 10 daily renders, and track active renders.</p>

          ${
            showGisSlot
              ? `
            <div class="profile-gis-wrap">
              <div class="profile-gis-slot" id="gis-signin-slot"></div>
            </div>
            <div class="profile-divider">OR USE USERNAME &amp; PASSWORD</div>
          `
              : ''
          }

          <div class="profile-seg-toggle" role="tablist" aria-label="Authentication mode">
            <button
              type="button"
              role="tab"
              id="auth-mode-login"
              class="profile-seg-btn ${this.authMode === 'login' ? 'is-active' : ''}"
              data-action="auth-mode"
              data-mode="login"
              aria-selected="${String(this.authMode === 'login')}"
            >
              LOG IN
            </button>
            <button
              type="button"
              role="tab"
              id="auth-mode-signup"
              class="profile-seg-btn ${this.authMode === 'signup' ? 'is-active' : ''}"
              data-action="auth-mode"
              data-mode="signup"
              aria-selected="${String(this.authMode === 'signup')}"
            >
              SIGN UP
            </button>
          </div>

          ${this.authError ? `<div class="profile-alert is-error" id="profile-auth-error" role="alert">${escapeHtml(this.authError)}</div>` : ''}

          ${
            this.authMode === 'login'
              ? `
            <form class="profile-form" id="auth-login-form">
              <div class="profile-field">
                <label class="profile-label" for="auth-login-username">USERNAME</label>
                <div class="profile-handle-input-wrap">
                  <span class="profile-handle-at" aria-hidden="true">@</span>
                  <input
                    type="text"
                    id="auth-login-username"
                    class="profile-input"
                    maxlength="24"
                    autocomplete="username"
                    placeholder="username"
                    value="${escapeHtml(this.loginDraft.username)}"
                    ${isOffline || this.authBusy ? 'disabled' : ''}
                    required
                  />
                </div>
              </div>
              <div class="profile-field">
                <label class="profile-label" for="auth-login-password">PASSWORD</label>
                <input
                  type="password"
                  id="auth-login-password"
                  class="profile-input"
                  maxlength="128"
                  autocomplete="current-password"
                  placeholder="Enter password"
                  value="${escapeHtml(this.loginDraft.password)}"
                  ${isOffline || this.authBusy ? 'disabled' : ''}
                  required
                />
              </div>
              <button
                type="submit"
                class="hw-pill-btn is-cyan"
                id="btn-auth-login"
                ${isOffline || this.authBusy ? 'disabled' : ''}
              >
                ${this.authBusy ? 'SIGNING IN...' : 'LOG IN'}
              </button>
            </form>
          `
              : `
            <form class="profile-form" id="auth-signup-form">
              <div class="profile-field">
                <label class="profile-label" for="auth-signup-username">@USERNAME (3–24 CHARS)</label>
                <div class="profile-handle-input-wrap">
                  <span class="profile-handle-at" aria-hidden="true">@</span>
                  <input
                    type="text"
                    id="auth-signup-username"
                    class="profile-input"
                    maxlength="24"
                    autocomplete="username"
                    placeholder="your_handle"
                    value="${escapeHtml(this.signupDraft.username)}"
                    ${isOffline || this.authBusy ? 'disabled' : ''}
                    required
                  />
                </div>
              </div>
              <div class="profile-field">
                <label class="profile-label" for="auth-signup-display-name">DISPLAY NAME (OPTIONAL)</label>
                <input
                  type="text"
                  id="auth-signup-display-name"
                  class="profile-input"
                  maxlength="60"
                  autocomplete="nickname"
                  placeholder="Display Name"
                  value="${escapeHtml(this.signupDraft.displayName)}"
                  ${isOffline || this.authBusy ? 'disabled' : ''}
                />
              </div>
              <div class="profile-field">
                <label class="profile-label" for="auth-signup-password">PASSWORD (8+ CHARS)</label>
                <input
                  type="password"
                  id="auth-signup-password"
                  class="profile-input"
                  minlength="8"
                  maxlength="128"
                  autocomplete="new-password"
                  placeholder="At least 8 characters"
                  value="${escapeHtml(this.signupDraft.password)}"
                  ${isOffline || this.authBusy ? 'disabled' : ''}
                  required
                />
              </div>
              <div class="profile-field">
                <label class="profile-label" for="auth-signup-confirm">CONFIRM PASSWORD</label>
                <input
                  type="password"
                  id="auth-signup-confirm"
                  class="profile-input"
                  minlength="8"
                  maxlength="128"
                  autocomplete="new-password"
                  placeholder="Repeat password"
                  value="${escapeHtml(this.signupDraft.confirm)}"
                  ${isOffline || this.authBusy ? 'disabled' : ''}
                  required
                />
              </div>
              <p class="profile-notice">No email required — link Google in Profile after sign-up if you want password recovery.</p>
              <button
                type="submit"
                class="hw-pill-btn is-crimson"
                id="btn-auth-signup"
                ${isOffline || this.authBusy ? 'disabled' : ''}
              >
                ${this.authBusy ? 'CREATING ACCOUNT...' : 'CREATE ACCOUNT'}
              </button>
            </form>
          `
          }

          <div class="profile-privacy-footer">
            <span>HTTPONLY SESSION · ZERO TRACKING</span>
            <button type="button" class="profile-text-link" data-action="open-privacy-modal">PRIVACY POLICY</button>
          </div>
        </div>
      </div>
      ${this._renderPrivacyModalHtml()}
    `;
  }

  _renderSignedInDashboardHtml() {
    const state = this.store.getState();
    const user = state.auth?.user || {};
    const quota = state.quota || null;
    const myVideos = filterEntriesByCreator(state.catalog?.entries || [], {
      userId: user.user_id || '',
      handle: user.username_lower || user.username || '',
    });
    const providers = Array.isArray(user.providers) ? user.providers : [];
    const hasGoogle = providers.includes('google');
    const hasPassword = providers.includes('password');
    const showLinkGoogle = !hasGoogle && Boolean(this.config?.googleClientId) && this.gisState !== 'unavailable';
    const displayName = user.display_name || user.username || 'Creator';
    const bioText = String(user.bio || '').trim();

    return `
      <div class="profile-stack" id="profile-dashboard">
        ${
          this.fromCreateShortcut
            ? `
          <div class="profile-alert is-success" style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
            <span>SIGNED IN — YOUR + CREATE DRAFT IS READY</span>
            <button type="button" class="hw-pill-btn is-cyan profile-btn-sm" data-action="go-create">RETURN TO + CREATE</button>
          </div>
        `
            : ''
        }

        <!-- Identity Header Card -->
        <div class="profile-plate" id="profile-identity-card">
          <div class="profile-identity-row">
            ${this._renderAvatarHtml(user.avatar_url, displayName, user.username)}
            <div class="profile-identity-meta">
              <h2 class="profile-display-name" id="profile-display-name">${escapeHtml(displayName)}</h2>
              <div class="profile-handle-label" id="profile-handle-label">@${escapeHtml(user.username || '')}</div>
              <div class="profile-stats-row">
                <span class="profile-stat-pill">${myVideos.length} ${myVideos.length === 1 ? 'VIDEO' : 'VIDEOS'}</span>
                ${
                  quota
                    ? `<span class="profile-stat-pill">${escapeHtml(String(quota.remaining))}/${escapeHtml(String(quota.limit))} RENDERS LEFT</span>`
                    : ''
                }
              </div>
            </div>
          </div>

          <p class="profile-bio-box ${bioText ? '' : 'is-empty'}" id="profile-bio-text">${
            bioText ? escapeHtml(bioText) : 'No bio yet — tap Edit Profile to introduce yourself.'
          }</p>

          <div class="profile-actions-row">
            <button type="button" class="hw-pill-btn is-cyan profile-btn-sm" id="btn-profile-copy-link" data-action="copy-my-link">
              COPY LINK
            </button>
            <button type="button" class="hw-pill-btn profile-btn-sm" id="btn-profile-edit-toggle" data-action="toggle-edit">
              ${this.editOpen ? 'CLOSE EDIT' : 'EDIT PROFILE'}
            </button>
            <button type="button" class="hw-pill-btn is-crimson profile-btn-sm" id="btn-profile-logout" data-action="logout" ${this.securityBusy ? 'disabled' : ''}>
              SIGN OUT
            </button>
          </div>

          ${
            this.editOpen
              ? `
            <div class="profile-edit-panel" id="profile-edit-panel">
              ${
                this.editError
                  ? `<div class="profile-alert is-error" id="profile-edit-alert" role="alert">${escapeHtml(this.editError)}</div>`
                  : this.editSuccess
                    ? `<div class="profile-alert is-success" id="profile-edit-alert" role="status">${escapeHtml(this.editSuccess)}</div>`
                    : ''
              }

              <div class="profile-avatar-upload-row">
                <div class="profile-avatar-upload-meta">
                  <span class="profile-label">PROFILE AVATAR</span>
                  <span class="profile-avatar-hint">PNG / JPG / WEBP · &lt;= 5 MB · EXIF STRIPPED</span>
                </div>
                <input
                  type="file"
                  id="profile-avatar-input"
                  accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp"
                  hidden
                />
                <button
                  type="button"
                  class="hw-pill-btn is-cyan profile-btn-sm"
                  id="btn-profile-avatar-upload"
                  data-action="trigger-avatar"
                  ${this.avatarBusy ? 'disabled' : ''}
                >
                  ${this.avatarBusy ? 'UPLOADING...' : 'UPLOAD AVATAR'}
                </button>
              </div>

              <form class="profile-form" id="profile-edit-form">
                <div class="profile-field">
                  <label class="profile-label" for="profile-edit-display-name">DISPLAY NAME (MAX 60)</label>
                  <input
                    type="text"
                    id="profile-edit-display-name"
                    class="profile-input"
                    maxlength="60"
                    value="${escapeHtml(this.editDraft.displayName)}"
                    placeholder="Display Name"
                    ${this.editBusy ? 'disabled' : ''}
                  />
                </div>
                <div class="profile-field">
                  <label class="profile-label" for="profile-edit-bio">BIO (MAX 280)</label>
                  <textarea
                    id="profile-edit-bio"
                    class="profile-textarea"
                    rows="3"
                    maxlength="280"
                    placeholder="Tell viewers what you create..."
                    ${this.editBusy ? 'disabled' : ''}
                  >${escapeHtml(this.editDraft.bio)}</textarea>
                </div>
                <button type="submit" class="hw-pill-btn is-cyan" id="btn-profile-save" ${this.editBusy ? 'disabled' : ''}>
                  ${this.editBusy ? 'SAVING...' : 'SAVE PROFILE'}
                </button>
              </form>

              <div class="profile-security-box" aria-label="Account Security">
                <div class="profile-security-head">
                  <span class="profile-label">ACCOUNT SECURITY</span>
                  <div class="profile-provider-chips">
                    ${providers
                      .map((p) => `<span class="profile-provider-chip">${escapeHtml(String(p).toUpperCase())}</span>`)
                      .join('')}
                  </div>
                </div>

                ${
                  showLinkGoogle
                    ? `
                  <div class="profile-gis-wrap">
                    <span class="profile-label">LINK GOOGLE FOR 1-TAP RECOVERY</span>
                    <div class="profile-gis-slot" id="gis-link-slot"></div>
                  </div>
                `
                    : ''
                }

                ${
                  !hasPassword
                    ? `
                  <form class="profile-form" id="profile-link-password-form">
                    <div class="profile-field">
                      <label class="profile-label" for="profile-link-password-input">ADD PASSWORD SIGN-IN (8+ CHARS)</label>
                      <input
                        type="password"
                        id="profile-link-password-input"
                        class="profile-input"
                        minlength="8"
                        maxlength="128"
                        autocomplete="new-password"
                        placeholder="New password"
                        value="${escapeHtml(this.linkPasswordDraft.password)}"
                        ${this.securityBusy ? 'disabled' : ''}
                        required
                      />
                    </div>
                    <div class="profile-field">
                      <input
                        type="password"
                        id="profile-link-password-confirm"
                        class="profile-input"
                        minlength="8"
                        maxlength="128"
                        autocomplete="new-password"
                        placeholder="Confirm password"
                        value="${escapeHtml(this.linkPasswordDraft.confirm)}"
                        ${this.securityBusy ? 'disabled' : ''}
                        required
                      />
                    </div>
                    <button type="submit" class="hw-pill-btn profile-btn-sm" id="btn-profile-link-password" ${this.securityBusy ? 'disabled' : ''}>
                      ADD PASSWORD
                    </button>
                  </form>
                `
                    : ''
                }

                <button
                  type="button"
                  class="hw-pill-btn is-crimson profile-btn-sm"
                  id="btn-profile-logout-all"
                  data-action="logout-all"
                  ${this.securityBusy ? 'disabled' : ''}
                >
                  SIGN OUT ALL DEVICES
                </button>
              </div>
            </div>
          `
              : ''
          }
        </div>

        <!-- Active & Recent Renders Strip -->
        <div class="profile-plate" id="profile-jobs-section">
          <div class="profile-section-head">
            <h3 class="profile-section-title">ACTIVE &amp; RECENT RENDERS</h3>
            <span class="profile-section-count" id="profile-jobs-count">${this.jobs.length} RECENT</span>
          </div>
          <div class="profile-jobs-list" id="profile-jobs-list">
            ${this._renderJobsListInnerHtml()}
          </div>
        </div>

        <!-- My Videos 9:16 Grid -->
        <div class="profile-plate">
          <div class="profile-section-head">
            <h3 class="profile-section-title">MY VIDEOS</h3>
            <span class="profile-section-count">${myVideos.length} PUBLISHED</span>
          </div>
          ${this._renderVideoGridHtml(myVideos, 'NO PUBLISHED VIDEOS YET — CREATE YOUR FIRST CLIP!', { showCreateCta: true })}
        </div>
      </div>
    `;
  }

  _renderPublicProfileHtml() {
    const state = this.store.getState();
    const handle = String(state.viewingProfileHandle || this.publicProfile.handle || '').trim().toLowerCase();
    const pp = this.publicProfile;
    const profile = pp.profile;
    const creatorVideos = filterEntriesByCreator(state.catalog?.entries || [], {
      userId: profile?.user_id || '',
      handle,
    });

    const isNotFound = pp.status === 'not_found' && creatorVideos.length === 0;
    const isLoadingEmpty = pp.status === 'loading' && creatorVideos.length === 0;

    if (isNotFound) {
      return `
        <div class="profile-stack" id="public-profile-view">
          <div class="profile-public-topbar">
            <button type="button" class="hw-pill-btn profile-btn-sm" id="btn-public-profile-back" data-action="public-back">
              ← BACK
            </button>
          </div>
          <div class="profile-plate" id="public-profile-not-found">
            <h2 class="profile-heading">CREATOR NOT FOUND</h2>
            <div class="profile-empty-well">
              <span>CREATOR @${escapeHtml(handle)} WAS NOT FOUND.</span>
              <button type="button" class="hw-pill-btn is-cyan profile-btn-sm" data-action="go-feed">
                BACK TO FEED
              </button>
            </div>
          </div>
        </div>
      `;
    }

    if (isLoadingEmpty) {
      return `
        <div class="profile-stack" id="public-profile-view">
          <div class="profile-public-topbar">
            <button type="button" class="hw-pill-btn profile-btn-sm" id="btn-public-profile-back" data-action="public-back">
              ← BACK
            </button>
          </div>
          <div class="profile-plate">
            <h2 class="profile-heading">@${escapeHtml(handle)}</h2>
            <div class="profile-empty-well">LOADING CREATOR PROFILE...</div>
          </div>
        </div>
      `;
    }

    const displayName = profile?.display_name || profile?.username || `@${handle}`;
    const handleDisplay = profile?.username || handle;
    const bioText = String(profile?.bio || '').trim();
    const showOfflineBadge = pp.status === 'offline';

    return `
      <div class="profile-stack" id="public-profile-view">
        <div class="profile-public-topbar">
          <button type="button" class="hw-pill-btn profile-btn-sm" id="btn-public-profile-back" data-action="public-back">
            ← BACK
          </button>
          <button type="button" class="hw-pill-btn is-cyan profile-btn-sm" id="btn-public-profile-share" data-action="copy-public-link" data-handle="${escapeHtml(handle)}">
            SHARE PROFILE
          </button>
        </div>

        <div class="profile-plate" id="profile-identity-card">
          <div class="profile-identity-row">
            ${this._renderAvatarHtml(profile?.avatar_url || '', displayName, handleDisplay)}
            <div class="profile-identity-meta">
              <h2 class="profile-display-name" id="profile-display-name">${escapeHtml(displayName)}</h2>
              <div class="profile-handle-label" id="profile-handle-label">@${escapeHtml(handleDisplay)}</div>
              <div class="profile-stats-row">
                <span class="profile-stat-pill">${creatorVideos.length} ${creatorVideos.length === 1 ? 'VIDEO' : 'VIDEOS'}</span>
              </div>
            </div>
          </div>

          ${bioText ? `<p class="profile-bio-box" id="profile-bio-text">${escapeHtml(bioText)}</p>` : ''}

          ${
            showOfflineBadge
              ? `
            <div class="profile-offline-badge" id="public-profile-offline-badge" role="status">
              EXTENDED PROFILE DETAILS UNAVAILABLE WHILE SERVER IS OFFLINE — VIDEOS STREAM DIRECTLY FROM CLOUD CATALOG
            </div>
          `
              : ''
          }
        </div>

        <div class="profile-plate">
          <div class="profile-section-head">
            <h3 class="profile-section-title">PUBLISHED VIDEOS</h3>
            <span class="profile-section-count">${creatorVideos.length} ${creatorVideos.length === 1 ? 'CLIP' : 'CLIPS'}</span>
          </div>
          ${this._renderVideoGridHtml(
            creatorVideos,
            showOfflineBadge
              ? `SERVER OFFLINE AND NO PUBLIC VIDEOS FOUND FOR @${handle.toUpperCase()}.`
              : `@${handleDisplay.toUpperCase()} HAS NO PUBLISHED VIDEOS YET.`
          )}
        </div>
      </div>
    `;
  }

  render() {
    if (!this.rootEl) return;
    this._updateLintelTitle();
    const state = this.store.getState();

    let html = '';
    if (state.viewingProfileHandle) {
      html = this._renderPublicProfileHtml();
    } else if (state.auth?.status === 'checking') {
      html = this._renderCheckingCardHtml();
    } else if (!state.auth?.authenticated) {
      html = this.pendingGoogle ? this._renderGoogleOnboardingHtml() : this._renderAuthDeckHtml();
    } else {
      html = this._renderSignedInDashboardHtml();
    }

    this.rootEl.innerHTML = html;
    this._bindEvents();

    // Mount Google GIS slots asynchronously after DOM paint
    const gisSignInSlot = this.rootEl.querySelector('#gis-signin-slot');
    if (gisSignInSlot) {
      this._mountGisSlot(gisSignInSlot, 'signin');
    }
    const gisLinkSlot = this.rootEl.querySelector('#gis-link-slot');
    if (gisLinkSlot) {
      this._mountGisSlot(gisLinkSlot, 'link');
    }
  }

  _bindEvents() {
    const q = (sel) => this.rootEl.querySelector(sel);

    // Avatar image error fallback -> stylized initials medallion
    const avatarImg = q('#profile-avatar-img');
    if (avatarImg) {
      avatarImg.addEventListener('error', () => {
        const failedUrl = avatarImg.dataset.avatarUrl || avatarImg.getAttribute('src') || '';
        if (failedUrl) this._failedAvatarUrls.add(failedUrl);
        const state = this.store.getState();
        const dn = state.viewingProfileHandle
          ? this.publicProfile.profile?.display_name || state.viewingProfileHandle
          : state.auth?.user?.display_name || state.auth?.user?.username || '';
        const un = state.viewingProfileHandle
          ? this.publicProfile.profile?.username || state.viewingProfileHandle
          : state.auth?.user?.username || '';
        const frame = avatarImg.closest('[data-role="avatar-frame"]');
        if (frame) {
          frame.innerHTML = `<span id="profile-avatar-initials" class="profile-avatar-initials" aria-hidden="true">${escapeHtml(extractInitials(dn, un))}</span>`;
        }
      });
    }

    // Auth mode toggle
    this.rootEl.querySelectorAll('[data-action="auth-mode"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextMode = btn.dataset.mode === 'signup' ? 'signup' : 'login';
        if (this.authMode !== nextMode) {
          this.authMode = nextMode;
          this.authError = '';
          this.render();
        }
      });
    });

    // Login inputs & submit
    q('#auth-login-username')?.addEventListener('input', (ev) => {
      this.loginDraft.username = ev.target.value;
    });
    q('#auth-login-password')?.addEventListener('input', (ev) => {
      this.loginDraft.password = ev.target.value;
    });
    q('#auth-login-form')?.addEventListener('submit', (ev) => this._handleLoginSubmit(ev));

    // Signup inputs & submit
    q('#auth-signup-username')?.addEventListener('input', (ev) => {
      this.signupDraft.username = ev.target.value;
    });
    q('#auth-signup-display-name')?.addEventListener('input', (ev) => {
      this.signupDraft.displayName = ev.target.value;
    });
    q('#auth-signup-password')?.addEventListener('input', (ev) => {
      this.signupDraft.password = ev.target.value;
    });
    q('#auth-signup-confirm')?.addEventListener('input', (ev) => {
      this.signupDraft.confirm = ev.target.value;
    });
    q('#auth-signup-form')?.addEventListener('submit', (ev) => this._handleSignupSubmit(ev));

    // Google onboarding inputs & submit
    q('#google-onboarding-username')?.addEventListener('input', (ev) => {
      if (this.pendingGoogle) this.pendingGoogle.username = ev.target.value;
    });
    q('#google-onboarding-display-name')?.addEventListener('input', (ev) => {
      if (this.pendingGoogle) this.pendingGoogle.displayName = ev.target.value;
    });
    q('#google-onboarding-form')?.addEventListener('submit', (ev) => this._handleGoogleCompleteSubmit(ev));
    q('[data-action="cancel-google-onboarding"]')?.addEventListener('click', () => {
      this.pendingGoogle = null;
      this.authError = '';
      this.render();
    });

    // Privacy modal
    q('[data-action="open-privacy-modal"]')?.addEventListener('click', () => {
      this.privacyModalOpen = true;
      this.render();
    });
    q('[data-action="close-privacy-modal"]')?.addEventListener('click', () => {
      this.privacyModalOpen = false;
      this.render();
    });
    q('#profile-privacy-modal')?.addEventListener('click', (ev) => {
      if (ev.target === ev.currentTarget) {
        this.privacyModalOpen = false;
        this.render();
      }
    });

    // Dashboard controls
    q('[data-action="copy-my-link"]')?.addEventListener('click', () => {
      const user = this.store.getState().auth?.user;
      if (user) this._copyProfileLink(user.username_lower || user.username);
    });
    q('[data-action="toggle-edit"]')?.addEventListener('click', () => {
      this.editOpen = !this.editOpen;
      this.editError = '';
      this.editSuccess = '';
      if (this.editOpen) {
        const user = this.store.getState().auth?.user || {};
        this.editDraft = {
          displayName: String(user.display_name || ''),
          bio: String(user.bio || ''),
        };
      }
      this.render();
    });
    q('[data-action="logout"]')?.addEventListener('click', () => this._handleLogout(false));
    q('[data-action="logout-all"]')?.addEventListener('click', () => this._handleLogout(true));

    // Edit form & avatar upload
    const avatarInput = q('#profile-avatar-input');
    q('[data-action="trigger-avatar"]')?.addEventListener('click', () => {
      if (avatarInput) avatarInput.click();
    });
    if (avatarInput) {
      avatarInput.addEventListener('change', () => {
        const f = avatarInput.files?.[0];
        avatarInput.value = '';
        if (f) this._handleAvatarSelected(f);
      });
    }
    q('#profile-edit-display-name')?.addEventListener('input', (ev) => {
      this.editDraft.displayName = ev.target.value;
    });
    q('#profile-edit-bio')?.addEventListener('input', (ev) => {
      this.editDraft.bio = ev.target.value;
    });
    q('#profile-edit-form')?.addEventListener('submit', (ev) => this._handleProfileSave(ev));

    // Link password form
    q('#profile-link-password-input')?.addEventListener('input', (ev) => {
      this.linkPasswordDraft.password = ev.target.value;
    });
    q('#profile-link-password-confirm')?.addEventListener('input', (ev) => {
      this.linkPasswordDraft.confirm = ev.target.value;
    });
    q('#profile-link-password-form')?.addEventListener('submit', (ev) => this._handleLinkPasswordSubmit(ev));

    // Public profile actions
    q('[data-action="public-back"]')?.addEventListener('click', () => {
      this.onBackFromPublicProfile();
    });
    q('[data-action="copy-public-link"]')?.addEventListener('click', (ev) => {
      this._copyProfileLink(ev.currentTarget.dataset.handle || this.store.getState().viewingProfileHandle);
    });

    // Shortcuts
    this.rootEl.querySelectorAll('[data-action="go-create"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.fromCreateShortcut = false;
        this.onOpenCreate();
      });
    });
    this.rootEl.querySelectorAll('[data-action="go-feed"]').forEach((btn) => {
      btn.addEventListener('click', () => this.onOpenFeed());
    });

    // Video grid tile click -> open dedicated profile vertical reel
    this.rootEl.querySelectorAll('[data-action="play-profile-video"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const videoId = btn.dataset.videoId || '';
        const state = this.store.getState();
        const entries = state.viewingProfileHandle
          ? filterEntriesByCreator(state.catalog?.entries || [], {
              userId: this.publicProfile.profile?.user_id || '',
              handle: state.viewingProfileHandle,
            })
          : filterEntriesByCreator(state.catalog?.entries || [], {
              userId: state.auth?.user?.user_id || '',
              handle: state.auth?.user?.username_lower || state.auth?.user?.username || '',
            });
        this.onOpenProfileFeed(entries, videoId);
      });
    });
  }
}
