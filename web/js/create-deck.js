/**
 * PLATODOOM Spec 005 — + Create Console Controller
 *
 * Implements:
 *   - Immediate backend health check + fail-fast offline notice (browsing remains unaffected)
 *   - Custom Scene (1 clip, realism_30step, 9:16 default / 16:9 rocker, <=9 visual, <=3 voice <=15.0s, <=12 total)
 *   - Character Swap (strictly 1 character, starter content, <=15.0s client <500ms video pre-check, required target prompt, swap_hero_30step)
 *   - Curved CRT Selfie Ortho preview / APPROVE / RETRY workflow (<=25 MiB PNG/JPG/WebP)
 *   - Live Queue Telemetry Card with polling + direct "WATCH VIDEO" button once COMPLETED
 */

const ALLOWED_IMAGE_EXT = /\.(png|jpe?g|webp)$/i;
const ALLOWED_VIDEO_EXT = /\.(mp4|mov)$/i;

const DEFAULT_STYLE_PRESETS = [
  { id: 'photorealistic', label: 'Photorealistic (Default)' },
  { id: 'low_poly_ps2', label: 'Low-Poly PS2 3D CG' },
  { id: 'claymation', label: 'Claymation Stop-Motion' },
];

const RETENTION_OPTIONS = [
  { id: 'auto', label: 'Auto' },
  { id: 'fully_preserved', label: 'Full' },
  { id: 'partially_preserved', label: 'Partial' },
  { id: 'attribute_transfer', label: 'Transfer' },
  { id: 'weak_reference', label: 'Weak' },
];

const DEFAULT_FRAME_OPTIONS = [124, 243, 362];

const FRAME_PRESET_META = {
  124: { frames: 124, pill: '5s', label: '5s (124f)', visibleSec: 5.0, midpointSec: 2.5 },
  243: { frames: 243, pill: '10s', label: '10s (243f)', visibleSec: 10.12, midpointSec: 5.0 },
  362: { frames: 362, pill: '15s', label: '15s (362f)', visibleSec: 15.08, midpointSec: 7.5 },
};

const FRAME_ROLE_OPTIONS = [
  { id: 'reference', label: 'Reference' },
  { id: 'start_frame', label: 'Start Frame' },
  { id: 'middle_frame', label: 'Middle Frame' },
  { id: 'end_frame', label: 'End Frame' },
];

function getFramePresetMeta(frames) {
  const n = Number(frames) || 124;
  if (FRAME_PRESET_META[n]) return FRAME_PRESET_META[n];
  const vis = Number((n / 24).toFixed(2));
  const mid = Number(Math.max(0.5, Math.min(vis - 0.5, Math.round((vis / 2) * 2) / 2)).toFixed(1));
  return { frames: n, pill: `${Math.round(vis)}s`, label: `${Math.round(vis)}s (${n}f)`, visibleSec: vis, midpointSec: mid };
}

const SCENE_PROFILE_LABELS = {
  realism_30step: '30-STEP REALISM',
  base_30step: '30-STEP BASE',
  turbo_8step: '8-STEP TURBO',
};

const SWAP_PROFILE_LABELS = {
  swap_hero_30step: '30-STEP HERO',
  swap_turbo_8step: '8-STEP TURBO',
};

function isStyleReferenceItem(item) {
  if (!item || typeof item !== 'object') return false;
  return (
    String(item.kind || '').toLowerCase() === 'style' ||
    String(item.category || '').toLowerCase() === 'styles' ||
    String(item.object_path || '').startsWith('refs/styles/')
  );
}

function formatFramesLabel(f) {
  return getFramePresetMeta(f).label;
}

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function pad2(n) {
  return String(Math.max(0, Number(n) || 0)).padStart(2, '0');
}

function stripExt(name) {
  return String(name || '')
    .replace(/\.[^.]+$/, '')
    .replace(/[_-]+/g, ' ')
    .trim();
}

function formatSec(sec) {
  const v = Number(sec);
  if (!Number.isFinite(v) || v <= 0) return '';
  return `${v.toFixed(1)}s`;
}

/**
 * Local browser video metadata duration probe (typically completes in 10-80ms, well under <=500ms budget)
 * so videos > 15.0s are rejected with 0 bytes uploaded over the network.
 */
export function probeVideoFileDuration(file, timeoutMs = 2500) {
  return new Promise((resolve, reject) => {
    const objectUrl = URL.createObjectURL(file);
    const video = document.createElement('video');
    video.preload = 'metadata';
    video.muted = true;
    video.playsInline = true;

    let settled = false;
    const cleanup = () => {
      if (timer) clearTimeout(timer);
      video.onloadedmetadata = null;
      video.onerror = null;
      video.removeAttribute('src');
      try {
        video.load();
      } catch {
        // Ignore cleanup errors
      }
      URL.revokeObjectURL(objectUrl);
    };

    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      cleanup();
      reject(new Error('Could not inspect video duration — please choose a valid .mp4 or .mov clip.'));
    }, timeoutMs);

    video.onloadedmetadata = () => {
      if (settled) return;
      settled = true;
      const duration = Number(video.duration);
      const width = Number(video.videoWidth || 0);
      const height = Number(video.videoHeight || 0);
      cleanup();
      if (!Number.isFinite(duration) || duration <= 0) {
        reject(new Error('Could not read video duration — please upload a valid .mp4 or .mov clip.'));
        return;
      }
      resolve({ duration, width, height });
    };

    video.onerror = () => {
      if (settled) return;
      settled = true;
      cleanup();
      reject(new Error('This video file appears corrupt or unsupported — please choose an .mp4 or .mov clip.'));
    };

    video.src = objectUrl;
  });
}

export class CreateDeckController {
  constructor(rootEl, { apiClient, config, store, onToast, onWatchVideo, onOpenProfile, onAuthRefresh }) {
    this.rootEl = rootEl;
    this.apiClient = apiClient;
    this.config = config;
    this.store = store;
    this.onToast = onToast || (() => {});
    this.onWatchVideo = onWatchVideo || (() => {});
    this.onOpenProfile = onOpenProfile || (() => {});
    this.onAuthRefresh = onAuthRefresh || (() => Promise.resolve());

    this.mode = 'scene'; // 'scene' | 'swap'
    this.aspectRatio = '9:16';
    this.selectedChannelId = 'knightcore';
    this.channels = [];
    this.library = {
      people: [],
      assets: { props: [], weapons: [], vehicles: [] },
      all_assets: [],
      sets: [],
      styles: [],
      voices: [],
      music: [],
      videos: [],
      visualStylePresets: [...DEFAULT_STYLE_PRESETS],
      frameOptions: [...DEFAULT_FRAME_OPTIONS],
    };
    this.libraryLoaded = false;
    this.libraryLoading = false;

    this.sceneTab = 'people'; // 'people' | 'items' | 'sets' | 'styles' | 'voices' | 'music'
    this.swapTab = 'character'; // 'character' | 'video'

    this.sceneDraft = {
      visualRefs: [], // max 9 (includes refs/styles/)
      voiceRefs: [], // max 3, combined <= 15.0s (+0.25s)
      musicRef: null,
      stylePreset: 'photorealistic', // 'photorealistic' | 'low_poly_ps2' | 'claymation' | 'custom'
      customStyleText: '',
      renderProfile: 'realism_30step', // 'realism_30step' | 'base_30step' | 'turbo_8step'
      dialogueEnabled: false,
      numFrames: 124,
      scenario: '',
      creator: '',
      title: '',
      description: '',
    };

    this.swapDraft = {
      character: null, // strictly 1
      sourceVideo: null, // strictly 1 (<=15.0s)
      targetDescription: '',
      targetFromStarterDefault: false,
      renderProfile: 'swap_hero_30step', // 'swap_hero_30step' | 'swap_turbo_8step'
      creator: '',
      title: '',
      description: '',
    };

    this.ortho = {
      status: 'idle', // 'idle' | 'uploading' | 'preview' | 'approving' | 'error'
      previewId: null,
      previewUrl: '',
      targetFilename: '',
      latencyMs: 0,
      errorMessage: '',
    };

    this.uploadingVideo = false;
    this.submitting = false;
    this.inlineAlert = '';
    this.inlineAlertAction = null;
    this.orthoErrorAction = null;
    this.capWarnFlash = false;

    this.activeJob = null;
    this.pollTimer = null;
    this.pollDelayMs = 4000;

    this.auditionAudio = null;
    this.auditionPlayingPath = null;

    this.fileInputs = this._createHiddenInputs();
    this._unsubscribe = this.store.subscribe((state, prev) => {
      if (
        state.auth !== prev.auth ||
        state.quota !== prev.quota ||
        state.backendHealth !== prev.backendHealth
      ) {
        this._patchAccountUi();
      }
    });
  }

  _createHiddenInputs() {
    const selfieInput = document.createElement('input');
    selfieInput.type = 'file';
    selfieInput.accept = 'image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp';
    selfieInput.hidden = true;
    selfieInput.addEventListener('change', () => {
      const f = selfieInput.files?.[0];
      selfieInput.value = '';
      if (f) this._handleSelfieSelected(f);
    });

    const videoInput = document.createElement('input');
    videoInput.type = 'file';
    videoInput.accept = 'video/mp4,video/quicktime,.mp4,.mov';
    videoInput.hidden = true;
    videoInput.addEventListener('change', () => {
      const f = videoInput.files?.[0];
      videoInput.value = '';
      if (f) this._handleSwapVideoSelected(f);
    });

    document.body.appendChild(selfieInput);
    document.body.appendChild(videoInput);
    return { selfieInput, videoInput };
  }

  async open() {
    const wasOnline = this._isOnline();
    this.render();
    const [health] = await Promise.all([
      this.apiClient.checkHealth(),
      Promise.resolve(this.onAuthRefresh()).catch(() => {}),
    ]);
    this.store.setState({ backendHealth: health });
    if (health.online) {
      if (!this.libraryLoaded || !wasOnline) {
        await this._loadChannelsAndLibrary();
      } else {
        this._patchAccountUi();
      }
    } else {
      this.render();
    }
  }

  _renderAccountBannerHtml() {
    const state = this.store.getState();
    const auth = state.auth || {};
    const quota = state.quota || null;
    const health = state.backendHealth || {};

    if (auth.authenticated && auth.user) {
      const handle = auth.user.username || auth.user.username_lower || 'creator';
      const quotaSegment = quota
        ? ` · ${quota.remaining}/${quota.limit} RENDERS LEFT TODAY`
        : '';
      const activeCount = Number(quota?.active_jobs || 0);
      const maxActive = Number(quota?.max_active_jobs || 2);
      return `
        <div class="create-account-banner is-authenticated" id="create-account-banner" role="status">
          <span class="create-account-led" aria-hidden="true"></span>
          <span class="create-account-text">POSTING AS @${escapeHtml(handle)}${escapeHtml(quotaSegment)}</span>
          ${
            activeCount > 0
              ? `<button type="button" class="create-banner-cta" data-action="open-profile-jobs">${activeCount}/${maxActive} ACTIVE</button>`
              : ''
          }
        </div>
      `;
    }

    const limit = Number(quota?.limit ?? health.anon_render_limit ?? 1);
    const remaining = Number(quota?.remaining ?? limit);
    const guestText =
      remaining <= 0
        ? `GUEST LIMIT REACHED (0/${limit}) · SIGN IN FOR @HANDLE CREDIT & HIGHER LIMITS`
        : `GUEST MODE: ${remaining}/${limit} FREE RENDER${limit === 1 ? '' : 'S'} AVAILABLE · SIGN IN FOR @HANDLE CREDIT & HIGHER LIMITS`;

    return `
      <div class="create-account-banner is-guest${remaining <= 0 ? ' is-depleted' : ''}" id="create-account-banner" role="status">
        <span class="create-account-led" aria-hidden="true"></span>
        <span class="create-account-text">${escapeHtml(guestText)}</span>
        <button type="button" class="create-banner-cta" data-action="open-auth">SIGN IN</button>
      </div>
    `;
  }

  _renderAttributionBadgeHtml() {
    const auth = this.store.getState().auth || {};
    if (auth.authenticated && auth.user) {
      const handle = auth.user.username || auth.user.username_lower || 'creator';
      return `
        <div class="create-attribution-badge is-verified" id="create-attribution-badge">
          <span>CREDIT: @${escapeHtml(handle)} (VERIFIED)</span>
        </div>
      `;
    }
    return `
      <div class="create-attribution-badge is-anonymous" id="create-attribution-badge">
        <span>CREDIT: ANONYMOUS</span>
        <button type="button" class="create-attr-link" data-action="open-auth">SIGN IN FOR @HANDLE</button>
      </div>
    `;
  }

  _patchAccountUi() {
    if (!this.rootEl || this.activeJob) return;
    const banner = this.rootEl.querySelector('#create-account-banner');
    if (banner) {
      const tmp = document.createElement('div');
      tmp.innerHTML = this._renderAccountBannerHtml().trim();
      const freshBanner = tmp.firstElementChild;
      if (freshBanner) {
        banner.replaceWith(freshBanner);
        freshBanner.querySelector('[data-action="open-auth"]')?.addEventListener('click', () => {
          this.onOpenProfile({ fromCreate: true });
        });
        freshBanner.querySelector('[data-action="open-profile-jobs"]')?.addEventListener('click', () => {
          this.onOpenProfile({ fromCreate: false, focusSection: 'jobs' });
        });
      }
    }
    const badge = this.rootEl.querySelector('#create-attribution-badge');
    if (badge) {
      const tmp = document.createElement('div');
      tmp.innerHTML = this._renderAttributionBadgeHtml().trim();
      const freshBadge = tmp.firstElementChild;
      if (freshBadge) {
        badge.replaceWith(freshBadge);
        freshBadge.querySelector('[data-action="open-auth"]')?.addEventListener('click', () => {
          this.onOpenProfile({ fromCreate: true });
        });
      }
    }
    if (this.store.getState().auth?.authenticated && this.inlineAlertAction?.action === 'open-auth') {
      this.inlineAlert = '';
      this.inlineAlertAction = null;
      const alertBox = this.rootEl.querySelector('#create-inline-alert');
      if (alertBox) alertBox.remove();
    }
  }

  stopAudioAudition() {
    if (this.auditionAudio) {
      try {
        this.auditionAudio.pause();
      } catch {
        // Ignore
      }
      this.auditionAudio = null;
      this.auditionPlayingPath = null;
    }
  }

  _stopJobPolling() {
    if (this.pollTimer) {
      clearTimeout(this.pollTimer);
      this.pollTimer = null;
    }
  }

  async _loadChannelsAndLibrary(forceChannelId = null) {
    if (this.libraryLoading) return;
    this.libraryLoading = true;
    this.render();
    try {
      const targetChannelId = forceChannelId || this.selectedChannelId || 'knightcore';
      const [chRes, initialLibRes] = await Promise.all([
        this.apiClient.fetchChannels(),
        this.apiClient.fetchLibrary(targetChannelId),
      ]);
      const rawChannels = Array.isArray(chRes?.channels) ? chRes.channels : [];
      this.channels = rawChannels;
      this.store.setState({ backendChannels: rawChannels });

      const ref2vaChannels = rawChannels.filter((c) => c.channel_kind !== 'character_swap');
      let resolvedChannelId = targetChannelId;
      if (
        !forceChannelId &&
        ref2vaChannels.length > 0 &&
        !ref2vaChannels.some((c) => c.channel_id === resolvedChannelId)
      ) {
        resolvedChannelId = ref2vaChannels[0].channel_id;
      }
      this.selectedChannelId = resolvedChannelId;

      const libRes =
        resolvedChannelId === targetChannelId
          ? initialLibRes
          : await this.apiClient.fetchLibrary(resolvedChannelId);
      this._applyLibraryResponse(libRes);
      this.libraryLoaded = true;
    } catch (err) {
      if (err?.offline) {
        this.store.setState({
          backendHealth: {
            ok: false,
            online: false,
            status: 'offline',
            message: err.message,
          },
        });
      } else {
        this.inlineAlert = err?.message || 'Failed to load shared library.';
      }
    } finally {
      this.libraryLoading = false;
      this.render();
    }
  }

  async _reloadChannelLibrary(channelId) {
    this.selectedChannelId = channelId;
    // Remove previously selected channel-scoped sets and music when switching channel
    this.sceneDraft.visualRefs = this.sceneDraft.visualRefs.filter((r) => r.kind !== 'set');
    this.sceneDraft.musicRef = null;
    this.render();
    try {
      const libRes = await this.apiClient.fetchLibrary(channelId);
      this._applyLibraryResponse(libRes);
    } catch (err) {
      this.inlineAlert = err?.message || 'Could not load channel assets.';
    }
    this.render();
  }

  _applyLibraryResponse(res) {
    const assetsObj = res?.assets && typeof res.assets === 'object' ? res.assets : {};
    const props = Array.isArray(assetsObj.props) ? assetsObj.props : [];
    const weapons = Array.isArray(assetsObj.weapons) ? assetsObj.weapons : [];
    const vehicles = Array.isArray(assetsObj.vehicles) ? assetsObj.vehicles : [];
    const allAssets = Array.isArray(res?.all_assets)
      ? res.all_assets
      : [
          ...props.map((x) => ({ ...x, kind: x.kind || 'prop' })),
          ...weapons.map((x) => ({ ...x, kind: x.kind || 'weapon' })),
          ...vehicles.map((x) => ({ ...x, kind: x.kind || 'vehicle' })),
        ];

    const presetsFromApi = Array.isArray(res?.visual_style_presets) && res.visual_style_presets.length > 0
      ? res.visual_style_presets.map((p) => ({
          id: String(p.preset || p.id || '').trim(),
          label: String(p.label || p.preset || p.id || '').trim(),
        })).filter((p) => p.id)
      : [...DEFAULT_STYLE_PRESETS];

    const framesFromApi = Array.isArray(res?.frame_options) && res.frame_options.length > 0
      ? res.frame_options.map((n) => Number(n)).filter((n) => DEFAULT_FRAME_OPTIONS.includes(n))
      : [...DEFAULT_FRAME_OPTIONS];
    const resolvedFrames = framesFromApi.length > 0 ? framesFromApi : [...DEFAULT_FRAME_OPTIONS];
    if (!resolvedFrames.includes(Number(this.sceneDraft.numFrames))) {
      this.sceneDraft.numFrames = resolvedFrames[0] || 124;
    }

    this.library = {
      people: Array.isArray(res?.people) ? res.people : [],
      assets: { props, weapons, vehicles },
      all_assets: allAssets,
      sets: Array.isArray(res?.sets) ? res.sets : [],
      styles: Array.isArray(res?.styles)
        ? res.styles.map((s) => ({ ...s, kind: 'style', category: 'styles', locked_retention_mode: 'attribute_transfer' }))
        : [],
      voices: Array.isArray(res?.voices) ? res.voices : [],
      music: Array.isArray(res?.music) ? res.music : [],
      videos: Array.isArray(res?.videos) ? res.videos : [],
      visualStylePresets: presetsFromApi,
      frameOptions: resolvedFrames,
    };
  }

  _hasStyleRefSelected() {
    return this.sceneDraft.visualRefs.some((r) => isStyleReferenceItem(r));
  }

  _isSceneStylized() {
    return (
      this.sceneDraft.stylePreset !== 'photorealistic' ||
      String(this.sceneDraft.customStyleText || '').trim().length > 0 ||
      this._hasStyleRefSelected()
    );
  }

  _reconcileRenderProfileForStyle() {
    if (this._isSceneStylized() && this.sceneDraft.renderProfile === 'realism_30step') {
      this.sceneDraft.renderProfile = 'base_30step';
    }
  }

  _buildVisualStylePayload() {
    const preset = String(this.sceneDraft.stylePreset || 'photorealistic').trim();
    const customTxt = String(this.sceneDraft.customStyleText || '').trim();
    if (preset === 'custom') {
      return customTxt ? { preset: 'custom', prompt: customTxt } : 'photorealistic';
    }
    if (customTxt) {
      return { preset, prompt: customTxt };
    }
    return preset;
  }

  _isDialogueLockedByVoice() {
    return this.sceneDraft.voiceRefs.length >= 1;
  }

  _effectiveDialogueMode() {
    return this._isDialogueLockedByVoice() || this.sceneDraft.dialogueEnabled
      ? 'dialogue_allowed'
      : 'non_verbal_only';
  }

  _isOnline() {
    return Boolean(this.store.getState().backendHealth?.online);
  }

  _voiceTotalSec() {
    return this.sceneDraft.voiceRefs.reduce((sum, v) => sum + (Number(v.duration_sec) || 0), 0);
  }

  _flashCapWarn(msg) {
    this.inlineAlert = msg;
    this.capWarnFlash = true;
    this.onToast(msg, true);
    this.render();
    setTimeout(() => {
      this.capWarnFlash = false;
      const bar = this.rootEl.querySelector('.lcd-cap-bar');
      if (bar) bar.classList.remove('is-warn');
    }, 1100);
  }

  _toggleVisualRef(item, kind) {
    const idx = this.sceneDraft.visualRefs.findIndex((r) => r.object_path === item.object_path);
    if (idx >= 0) {
      this.sceneDraft.visualRefs.splice(idx, 1);
      this._reconcileRenderProfileForStyle();
      this.inlineAlert = '';
      this.render();
      return;
    }
    const maxVis = this.config.maxVisualRefs || 9;
    const maxTotal = this.config.maxCombinedRefs || 12;
    if (this.sceneDraft.visualRefs.length >= maxVis) {
      this._flashCapWarn(`MAX ${maxVis} VISUAL REFERENCES REACHED`);
      return;
    }
    if (this.sceneDraft.visualRefs.length + this.sceneDraft.voiceRefs.length >= maxTotal) {
      this._flashCapWarn(`MAX ${maxTotal} COMBINED REFERENCES REACHED`);
      return;
    }
    const effKind = isStyleReferenceItem(item) ? 'style' : (item.kind || kind || 'person');
    const isStyle = effKind === 'style';
    this.sceneDraft.visualRefs.push({
      ...item,
      kind: effKind,
      category: isStyle ? 'styles' : (item.category || (effKind === 'person' ? 'people' : effKind === 'set' ? 'sets' : 'assets')),
      label: item.label || stripExt(item.name),
      retention_mode: isStyle ? 'attribute_transfer' : 'auto',
      frame_role: 'reference',
      keyframe_time_sec: null,
      _middleTimeTouched: false,
    });
    this._reconcileRenderProfileForStyle();
    this.inlineAlert = '';
    this.render();
  }

  _toggleVoiceRef(item) {
    const idx = this.sceneDraft.voiceRefs.findIndex((r) => r.object_path === item.object_path);
    if (idx >= 0) {
      this.sceneDraft.voiceRefs.splice(idx, 1);
      this.inlineAlert = '';
      this.render();
      return;
    }
    const maxVoices = this.config.maxVoiceRefs || 3;
    const maxTotal = this.config.maxCombinedRefs || 12;
    const maxDur = (this.config.maxVoiceDurationSec || 15.0) + (this.config.voiceDurationToleranceSec || 0.25);
    const nextDur = this._voiceTotalSec() + (Number(item.duration_sec) || 0);

    if (this.sceneDraft.voiceRefs.length >= maxVoices) {
      this._flashCapWarn(`MAX ${maxVoices} VOICE REFERENCES REACHED`);
      return;
    }
    if (nextDur > maxDur) {
      this._flashCapWarn(`COMBINED VOICE AUDIO EXCEEDS 15.0S (${nextDur.toFixed(1)}S)`);
      return;
    }
    if (this.sceneDraft.visualRefs.length + this.sceneDraft.voiceRefs.length >= maxTotal) {
      this._flashCapWarn(`MAX ${maxTotal} COMBINED REFERENCES REACHED`);
      return;
    }
    this.sceneDraft.voiceRefs.push({
      ...item,
      kind: 'voice',
      label: item.label || stripExt(item.name),
    });
    this.inlineAlert = '';
    this.render();
  }

  _toggleMusicRef(item) {
    if (this.sceneDraft.musicRef?.object_path === item.object_path) {
      this.sceneDraft.musicRef = null;
    } else {
      this.sceneDraft.musicRef = { ...item, kind: 'music' };
    }
    this.inlineAlert = '';
    this.render();
  }

  _selectSwapCharacter(item) {
    // Hard Single-Character Invariant: atomically replaces current character (never >= 2)
    this.swapDraft.character = { ...item, kind: 'person', label: item.label || stripExt(item.name) };
    this.inlineAlert = '';
    this.render();
  }

  _selectSwapVideo(item, { isUserUpload = false } = {}) {
    this.swapDraft.sourceVideo = { ...item, kind: 'video' };
    if (isUserUpload) {
      // User-uploaded video MUST require explicit user target specification
      if (this.swapDraft.targetFromStarterDefault) {
        this.swapDraft.targetDescription = '';
      }
      this.swapDraft.targetFromStarterDefault = false;
    } else if (item.default_target_description && (!this.swapDraft.targetDescription.trim() || this.swapDraft.targetFromStarterDefault)) {
      this.swapDraft.targetDescription = String(item.default_target_description).trim();
      this.swapDraft.targetFromStarterDefault = true;
    }
    this.inlineAlert = '';
    this.render();
  }

  _toggleAuditionAudio(item) {
    const url = item.public_media_url || item.public_url;
    if (!url) return;
    if (this.auditionPlayingPath === item.object_path) {
      this.stopAudioAudition();
      this.render();
      return;
    }
    this.stopAudioAudition();
    const audio = new Audio(url);
    this.auditionAudio = audio;
    this.auditionPlayingPath = item.object_path;
    audio.addEventListener('ended', () => {
      if (this.auditionPlayingPath === item.object_path) {
        this.auditionPlayingPath = null;
        this.auditionAudio = null;
        this.render();
      }
    });
    audio.play().catch(() => {
      this.stopAudioAudition();
      this.render();
    });
    this.render();
  }

  async _handleSelfieSelected(file) {
    if (!this._isOnline()) {
      this.onToast('CREATION SERVER OFFLINE', true);
      return;
    }
    const maxBytes = this.config.maxImageBytes || 25 * 1024 * 1024;
    if (!ALLOWED_IMAGE_EXT.test(file.name || '') && !/^image\/(png|jpeg|webp)$/i.test(file.type || '')) {
      this.ortho = {
        ...this.ortho,
        status: 'error',
        errorMessage: 'Please choose a PNG, JPEG, or WebP selfie photo.',
      };
      this.render();
      return;
    }
    if (file.size <= 0 || file.size > maxBytes) {
      this.ortho = {
        ...this.ortho,
        status: 'error',
        errorMessage: `Selfie must be under 25 MB (got ${(file.size / (1024 * 1024)).toFixed(1)} MB).`,
      };
      this.render();
      return;
    }

    // Cancel any existing unapproved preview first
    if (this.ortho.previewId) {
      this.apiClient.cancelOrthoPreview(this.ortho.previewId).catch(() => {});
    }

    this.ortho = {
      status: 'uploading',
      previewId: null,
      previewUrl: '',
      targetFilename: file.name,
      latencyMs: 0,
      errorMessage: '',
    };
    this.inlineAlert = '';
    this.render();

    try {
      const res = await this.apiClient.uploadOrthoPreview(file, 'standing_neutral');
      this.ortho = {
        status: 'preview',
        previewId: res.preview_id,
        previewUrl: res.resolved_preview_url,
        targetFilename: res.target_filename || file.name,
        latencyMs: Number(res.latency_ms || 0),
        errorMessage: '',
      };
      this.onToast('ORTHO READY — APPROVE OR RETRY');
      this.orthoErrorAction = null;
    } catch (err) {
      this.ortho = {
        status: 'error',
        previewId: null,
        previewUrl: '',
        targetFilename: '',
        latencyMs: 0,
        errorMessage: err?.message || 'Gemini ortho failed — try a clearer frontal photo.',
      };
      this.orthoErrorAction =
        err?.status === 429 && !this.store.getState().auth?.authenticated
          ? { action: 'open-auth', label: 'SIGN IN FOR HIGHER LIMITS' }
          : null;
      this.onToast('ORTHO REJECTED — TRY ANOTHER PHOTO', true);
    }
    this.render();
  }

  async _handleOrthoApprove() {
    if (!this.ortho.previewId || this.ortho.status !== 'preview') return;
    this.ortho.status = 'approving';
    this.render();

    try {
      const res = await this.apiClient.approveOrthoPreview(this.ortho.previewId, this.ortho.targetFilename);
      const item = res?.item;
      if (item) {
        // Insert into local shared people pool immediately (zero roundtrip lag)
        const exists = this.library.people.some((p) => p.object_path === item.object_path);
        if (!exists) {
          this.library.people = [item, ...this.library.people];
        }
        if (this.mode === 'swap') {
          this._selectSwapCharacter(item);
        } else {
          // Auto-select approved selfie into Custom Scene if under cap
          const already = this.sceneDraft.visualRefs.some((r) => r.object_path === item.object_path);
          if (!already && this.sceneDraft.visualRefs.length < (this.config.maxVisualRefs || 9)) {
            this.sceneDraft.visualRefs = [
              { ...item, kind: 'person', label: item.label || stripExt(item.name) },
              ...this.sceneDraft.visualRefs,
            ];
          }
        }
      }
      this.ortho = {
        status: 'idle',
        previewId: null,
        previewUrl: '',
        targetFilename: '',
        latencyMs: 0,
        errorMessage: '',
      };
      this.onToast('SAVED TO CLOUD PEOPLE & SELECTED');
    } catch (err) {
      this.ortho.status = 'error';
      this.ortho.errorMessage = err?.message || 'Could not approve portrait into GCS.';
      this.onToast('APPROVE FAILED', true);
    }
    this.render();
  }

  async _handleOrthoRetry() {
    const pid = this.ortho.previewId;
    this.ortho = {
      status: 'idle',
      previewId: null,
      previewUrl: '',
      targetFilename: '',
      latencyMs: 0,
      errorMessage: '',
    };
    this.render();
    if (pid) {
      this.apiClient.cancelOrthoPreview(pid).catch(() => {});
    }
    this.fileInputs.selfieInput.click();
  }

  async _handleSwapVideoSelected(file) {
    if (!this._isOnline()) {
      this.onToast('CREATION SERVER OFFLINE', true);
      return;
    }
    if (!ALLOWED_VIDEO_EXT.test(file.name || '') && !/^video\/(mp4|quicktime)$/i.test(file.type || '')) {
      this.inlineAlert = 'Unsupported video format — please upload an .mp4 or .mov clip.';
      this.onToast('UNSUPPORTED VIDEO FORMAT', true);
      this.render();
      return;
    }
    if (file.size <= 0 || file.size > (this.config.maxVideoBytes || 250 * 1024 * 1024)) {
      this.inlineAlert = 'Video file is empty or exceeds the 250 MB upload limit.';
      this.onToast('VIDEO TOO LARGE', true);
      this.render();
      return;
    }

    // Mandatory Client-Side <= 500ms Duration Pre-Check (0 bytes uploaded if > 15.0s!)
    const maxSec = this.config.maxSwapVideoSec || 15.0;
    try {
      const meta = await probeVideoFileDuration(file);
      if (meta.duration > maxSec) {
        const msg = `Videos must be 15 seconds or shorter — this clip is ${meta.duration.toFixed(1)}s`;
        this.inlineAlert = msg;
        this.onToast(msg, true);
        this.render();
        return;
      }
      if (meta.duration < 0.5) {
        const msg = `Video clip is too short (${meta.duration.toFixed(1)}s). Minimum length is 0.5s.`;
        this.inlineAlert = msg;
        this.onToast(msg, true);
        this.render();
        return;
      }
    } catch (probeErr) {
      this.inlineAlert = probeErr.message || 'Could not validate video duration.';
      this.onToast('INVALID VIDEO FILE', true);
      this.render();
      return;
    }

    // Upload validated clip to SSH Server Mac (authoritative ffprobe re-verification + GCS upload)
    this.uploadingVideo = true;
    this.inlineAlert = '';
    this.render();
    try {
      const res = await this.apiClient.uploadSwapVideo(file);
      const item = res?.item;
      if (item) {
        this.library.videos = [item, ...this.library.videos.filter((v) => v.object_path !== item.object_path)];
        this._selectSwapVideo(item, { isUserUpload: true });
        this.onToast(`VIDEO UPLOADED (${formatSec(item.duration_sec)})`);
      }
    } catch (err) {
      this.inlineAlert = err?.message || 'Video upload rejected by server.';
      this.onToast(this.inlineAlert, true);
    } finally {
      this.uploadingVideo = false;
      this.render();
    }
  }

  _canSubmit() {
    if (!this._isOnline() || this.submitting || this.uploadingVideo) return false;
    if (this.mode === 'scene') {
      return (
        this.sceneDraft.visualRefs.length >= 1 &&
        this.sceneDraft.visualRefs.length <= (this.config.maxVisualRefs || 9) &&
        this.sceneDraft.voiceRefs.length <= (this.config.maxVoiceRefs || 3)
      );
    }
    return Boolean(
      this.swapDraft.character &&
        this.swapDraft.sourceVideo &&
        this.swapDraft.targetDescription.trim().length > 0
    );
  }

  _handleSubmitError(err, fallbackMsg) {
    this.inlineAlert = err?.message || fallbackMsg;
    this.inlineAlertAction = null;

    if (err?.code === 'ANONYMOUS_QUOTA_EXCEEDED') {
      const curQuota = this.store.getState().quota || {
        scope: 'anonymous',
        remaining: 0,
        limit: this.store.getState().backendHealth?.anon_render_limit ?? 1,
        window_sec: this.store.getState().backendHealth?.anon_render_window_sec ?? 86400,
        active_jobs: 0,
        max_active_jobs: 1,
      };
      this.store.setState({ quota: { ...curQuota, remaining: 0 } });
      this.inlineAlertAction = {
        action: 'open-auth',
        label: 'SIGN UP / CONTINUE WITH GOOGLE',
      };
      Promise.resolve(this.onAuthRefresh()).catch(() => {});
    } else if (err?.code === 'USER_ACTIVE_JOB_LIMIT') {
      this.inlineAlertAction = {
        action: 'open-profile-jobs',
        label: 'VIEW ACTIVE RENDERS',
      };
      Promise.resolve(this.onAuthRefresh()).catch(() => {});
    } else if (err?.code === 'USER_QUOTA_EXCEEDED' || err?.status === 429) {
      Promise.resolve(this.onAuthRefresh()).catch(() => {});
    }
    this.onToast(this.inlineAlert, true);
  }

  _syncQuotaAfterSubmit(res) {
    if (res && typeof res.quota_remaining === 'number') {
      const curQuota = this.store.getState().quota;
      if (curQuota) {
        this.store.setState({
          quota: {
            ...curQuota,
            remaining: res.quota_remaining,
          },
        });
      }
    }
    Promise.resolve(this.onAuthRefresh()).catch(() => {});
  }

  async _handleSubmit() {
    if (!this._isOnline()) {
      this.onToast('CREATION SERVER OFFLINE', true);
      return;
    }

    if (this.mode === 'scene') {
      if (this.sceneDraft.visualRefs.length < 1) {
        this._flashCapWarn('SELECT AT LEAST 1 VISUAL REFERENCE FIRST');
        return;
      }
      this.submitting = true;
      this.inlineAlert = '';
      this.inlineAlertAction = null;
      this.render();
      try {
        this._reconcileRenderProfileForStyle();
        const res = await this.apiClient.submitCustomScene({
          channel_id: this.selectedChannelId || 'knightcore',
          visual_refs: this.sceneDraft.visualRefs,
          voice_refs: this.sceneDraft.voiceRefs,
          music_ref: this.sceneDraft.musicRef,
          scenario: this.sceneDraft.scenario,
          aspect_ratio: this.aspectRatio,
          visual_style: this._buildVisualStylePayload(),
          render_profile: this.sceneDraft.renderProfile,
          dialogue_mode: this._effectiveDialogueMode(),
          num_frames: this.sceneDraft.numFrames,
          creator: '',
          title: this.sceneDraft.title,
          description: this.sceneDraft.description,
        });
        this._syncQuotaAfterSubmit(res);
        this._enterJobTelemetry(res);
      } catch (err) {
        this._handleSubmitError(err, 'Submission failed.');
      } finally {
        this.submitting = false;
        this.render();
      }
      return;
    }

    // Character Swap validation
    if (!this.swapDraft.character) {
      this._flashCapWarn('SELECT OR UPLOAD 1 CHARACTER REFERENCE');
      return;
    }
    if (!this.swapDraft.sourceVideo) {
      this._flashCapWarn('SELECT OR UPLOAD 1 SOURCE VIDEO (<= 15.0S)');
      return;
    }
    if (!this.swapDraft.targetDescription.trim()) {
      this._flashCapWarn('DESCRIBE WHICH CHARACTER IN THE VIDEO TO SWAP');
      const textarea = this.rootEl.querySelector('#create-prompt-input');
      if (textarea) textarea.focus();
      return;
    }

    this.submitting = true;
    this.inlineAlert = '';
    this.inlineAlertAction = null;
    this.render();
    try {
      const res = await this.apiClient.submitCharacterSwap({
        character_image: this.swapDraft.character,
        source_video: this.swapDraft.sourceVideo,
        target_description: this.swapDraft.targetDescription.trim(),
        render_profile: this.swapDraft.renderProfile,
        creator: '',
        title: this.swapDraft.title,
        description: this.swapDraft.description,
      });
      this._syncQuotaAfterSubmit(res);
      this._enterJobTelemetry(res);
    } catch (err) {
      this._handleSubmitError(err, 'Character swap submission failed.');
    } finally {
      this.submitting = false;
      this.render();
    }
  }

  _enterJobTelemetry(res) {
    this.stopAudioAudition();
    this._stopJobPolling();
    const defaultRp = this.mode === 'swap' ? this.swapDraft.renderProfile : this.sceneDraft.renderProfile;
    this.activeJob = {
      batch_job_id: res.batch_job_id,
      episode_id: res.episode_id || res.job?.target_id || '',
      queue_kind: res.queue_kind || (this.mode === 'swap' ? 'swap' : 'episodes'),
      render_profile_id: res.job?.render_profile_id || defaultRp,
      state: res.state || 'QUEUED',
      status_label: res.status_label || (res.queue_position ? `Queued — #${res.queue_position} in line` : 'Queued'),
      queue_position: res.queue_position ?? null,
      queued_ahead: res.queued_ahead ?? null,
      outputs: res.outputs || null,
      error: res.error || null,
    };
    this.pollDelayMs = 4000;
    this.onToast('JOB SUBMITTED TO FIFO QUEUE');
    this.render();
    this._schedulePoll();
  }

  _schedulePoll() {
    this._stopJobPolling();
    if (!this.activeJob || !this.activeJob.batch_job_id) return;
    if (['COMPLETED', 'FAILED', 'CANCELLED'].includes(this.activeJob.state)) return;

    this.pollTimer = setTimeout(async () => {
      if (!this.activeJob) return;
      try {
        const res = await this.apiClient.pollJobStatus(this.activeJob.batch_job_id);
        this.activeJob = {
          ...this.activeJob,
          state: res.state || this.activeJob.state,
          status_label: res.status_label || this.activeJob.status_label,
          queue_position: res.queue_position ?? this.activeJob.queue_position,
          queued_ahead: res.queued_ahead ?? this.activeJob.queued_ahead,
          outputs: res.outputs || this.activeJob.outputs,
          error: res.error || null,
        };
        this.render();
        if (this.activeJob.state === 'COMPLETED') {
          this.onToast('YOUR VIDEO IS LIVE IN FEED!');
          return;
        }
        if (this.activeJob.state === 'FAILED' || this.activeJob.state === 'CANCELLED') {
          this.onToast('JOB FAILED — SEE DETAILS', true);
          return;
        }
      } catch {
        // Keep polling with backoff on transient network hiccup
      }
      this.pollDelayMs = Math.min(12000, Math.round(this.pollDelayMs * 1.25));
      this._schedulePoll();
    }, this.pollDelayMs);
  }

  _resetForAnother() {
    this._stopJobPolling();
    this.activeJob = null;
    this.inlineAlert = '';
    const activeDraft = this.mode === 'scene' ? this.sceneDraft : this.swapDraft;
    activeDraft.creator = '';
    activeDraft.title = '';
    activeDraft.description = '';
    this.render();
  }

  _renderQueueCard() {
    const job = this.activeJob;
    const state = String(job.state || 'QUEUED').toUpperCase();
    const isComplete = state === 'COMPLETED';
    const isFailed = state === 'FAILED' || state === 'CANCELLED';

    // Truthful 4-stage lifecycle: Preparing Prompt (0) -> Queued (1) -> Booting/Rendering (2) -> Live in Feed (3)
    const stageIndex =
      state === 'PENDING_COMPILE'
        ? 0
        : state === 'QUEUED'
          ? 1
          : ['CLAIMED', 'RENDERING', 'POST_PROCESSING'].includes(state)
            ? 2
            : isComplete
              ? 3
              : 0;

    const rpId = String(job.render_profile_id || '').toLowerCase();
    const rpDisplay =
      SCENE_PROFILE_LABELS[rpId] ||
      SWAP_PROFILE_LABELS[rpId] ||
      (job.queue_kind === 'swap' ? '30-STEP HERO' : '30-STEP REALISM');

    const steps = [
      { label: 'PREPARING PROMPT (GEMINI API)' },
      { label: job.queue_position ? `QUEUED — #${job.queue_position} IN LINE` : 'QUEUED IN FIFO BATCH' },
      { label: state === 'CLAIMED' ? 'BOOTING RENDERER (COLAB GPU)' : `RENDERING (${rpDisplay})` },
      { label: 'LIVE IN FEED!' },
    ];

    const stepClass = (idx) => {
      if (isFailed && idx === stageIndex) return 'is-failed';
      if (isComplete || idx < stageIndex) return 'is-done';
      if (idx === stageIndex) return 'is-current';
      return '';
    };

    const modeSummary =
      job.queue_kind === 'swap'
        ? `CHARACTER SWAP · ${rpDisplay}`
        : `CUSTOM SCENE · 1 CLIP · ${rpDisplay}`;

    this.rootEl.innerHTML = `
      <div class="queue-telemetry-card">
        <h2 class="queue-header-title">BATCH QUEUE TELEMETRY</h2>
        <div class="queue-lcd-screen">
          <div class="queue-job-id">JOB // ${escapeHtml(job.batch_job_id)}</div>
          <div class="queue-job-id">${escapeHtml(modeSummary)}</div>
          <div class="queue-stage-badge">${escapeHtml(job.status_label || state)}</div>
          <ul class="queue-steps">
            ${steps
              .map(
                (st, idx) => `
              <li class="queue-step ${stepClass(idx)}">
                <span class="queue-step-led" aria-hidden="true"></span>
                <span>${escapeHtml(st.label)}</span>
              </li>
            `
              )
              .join('')}
          </ul>
          ${
            job.error?.message
              ? `<div class="create-inline-alert">${escapeHtml(job.error.message)}</div>`
              : ''
          }
        </div>
        <div class="queue-actions">
          <button
            type="button"
            class="hw-pill-btn is-cyan"
            id="btn-queue-watch"
            ${isComplete ? '' : 'disabled'}
          >
            WATCH VIDEO
          </button>
          <button type="button" class="hw-pill-btn" id="btn-queue-another">
            CREATE ANOTHER
          </button>
        </div>
      </div>
    `;

    const watchBtn = this.rootEl.querySelector('#btn-queue-watch');
    if (watchBtn && isComplete) {
      watchBtn.addEventListener('click', () => {
        this.onWatchVideo(job.outputs || null);
      });
    }
    const anotherBtn = this.rootEl.querySelector('#btn-queue-another');
    if (anotherBtn) {
      anotherBtn.addEventListener('click', () => this._resetForAnother());
    }
  }

  render() {
    if (this.activeJob) {
      this._renderQueueCard();
      return;
    }

    const online = this._isOnline();
    const health = this.store.getState().backendHealth || {};
    const ref2vaChannels = this.channels.filter((c) => c.channel_kind !== 'character_swap');
    const channelOptions =
      ref2vaChannels.length > 0
        ? ref2vaChannels
        : [{ channel_id: 'knightcore', display_title: 'KNIGHTCORE' }];

    this._reconcileRenderProfileForStyle();
    const visCount = this.sceneDraft.visualRefs.length;
    const voiceCount = this.sceneDraft.voiceRefs.length;
    const voiceSec = this._voiceTotalSec();
    const sceneProfileShort = SCENE_PROFILE_LABELS[this.sceneDraft.renderProfile] || '30-STEP REALISM';
    const swapProfileShort = SWAP_PROFILE_LABELS[this.swapDraft.renderProfile] || '30-STEP HERO';
    const capText =
      this.mode === 'scene'
        ? `<span>VISUAL [${pad2(visCount)}/09]</span><span>VOICES [${voiceCount}/3${voiceCount > 0 ? ` · ${voiceSec.toFixed(1)}S` : ''}]</span><span>${escapeHtml(sceneProfileShort)} · ${this.sceneDraft.numFrames}F</span>`
        : `<span>CHAR [${this.swapDraft.character ? '1' : '0'}/1]</span><span>VID &lt;=15S</span><span>${escapeHtml(swapProfileShort)}</span>`;

    const promptPlaceholder =
      this.mode === 'scene'
        ? 'SCENARIO PROMPT (OR LEAVE BLANK FOR CHANNEL PRESET)'
        : "WHICH CHARACTER IN THE VIDEO SHOULD BE SWAPPED? (e.g. 'man in red hoodie on the left')";

    const promptValue = this.mode === 'scene' ? this.sceneDraft.scenario : this.swapDraft.targetDescription;
    const activeDraft = this.mode === 'scene' ? this.sceneDraft : this.swapDraft;
    const needTargetHighlight =
      this.mode === 'swap' && this.swapDraft.sourceVideo && !this.swapDraft.targetDescription.trim();

    this.rootEl.innerHTML = `
      ${
        !online
          ? `
        <div class="create-offline-banner" role="alert">
          <span class="create-offline-dot" aria-hidden="true"></span>
          <span>${escapeHtml(
            health.message || 'CREATION SERVER OFFLINE — VIDEO BROWSING STILL WORKS'
          )}</span>
        </div>
      `
          : ''
      }

      <div class="console-plate">
        ${this._renderAccountBannerHtml()}

        <!-- Top Hardware Controls: Mode Rockers + Aspect Rocker -->
        <div class="create-top-controls">
          <div class="mode-rocker-stack" role="group" aria-label="Creation mode">
            <button
              type="button"
              class="hw-pill-btn ${this.mode === 'scene' ? 'is-active' : ''}"
              data-action="mode-scene"
              aria-pressed="${String(this.mode === 'scene')}"
            >
              CUSTOM SCENE
            </button>
            <button
              type="button"
              class="hw-pill-btn ${this.mode === 'swap' ? 'is-active' : ''}"
              data-action="mode-swap"
              aria-pressed="${String(this.mode === 'swap')}"
            >
              CHARACTER SWAP
            </button>
          </div>

          <div class="aspect-rocker-box ${this.aspectRatio === '16:9' ? 'is-16x9' : ''}">
            ${
              this.mode === 'scene'
                ? `
              <div class="aspect-btn-stack" role="group" aria-label="Aspect ratio">
                <button
                  type="button"
                  class="aspect-mini-btn ${this.aspectRatio === '9:16' ? 'is-active' : ''}"
                  data-action="aspect-9x16"
                  aria-pressed="${String(this.aspectRatio === '9:16')}"
                >
                  9:16
                </button>
                <button
                  type="button"
                  class="aspect-mini-btn ${this.aspectRatio === '16:9' ? 'is-active' : ''}"
                  data-action="aspect-16x9"
                  aria-pressed="${String(this.aspectRatio === '16:9')}"
                >
                  16:9
                </button>
              </div>
              <div class="aspect-slider-track" aria-hidden="true">
                <span class="aspect-slider-thumb"></span>
              </div>
            `
                : `
              <div class="aspect-locked-badge">
                SOURCE<br/>ASPECT<br/>LOCKED
              </div>
            `
            }
          </div>
        </div>

        ${
          this.mode === 'scene'
            ? `
          <div class="channel-select-row">
            <label class="channel-select-label" for="channel-preset-select">CH PRESET:</label>
            <select class="channel-select-ctrl" id="channel-preset-select" ${online ? '' : 'disabled'}>
              ${channelOptions
                .map(
                  (c) =>
                    `<option value="${escapeHtml(c.channel_id)}" ${c.channel_id === this.selectedChannelId ? 'selected' : ''}>${escapeHtml(c.display_title || c.channel_id)}</option>`
                )
                .join('')}
            </select>
          </div>
          ${this._renderSceneProductionControlsHtml(online)}
        `
            : this._renderSwapProductionControlsHtml(online)
        }

        <!-- Curved CRT Selfie Ortho Viewport -->
        <div class="crt-housing">
          <div class="crt-bezel">
            <div class="crt-screen">
              ${this._renderCrtScreenHtml(online)}
            </div>
          </div>
          <div class="crt-actions">
            <button
              type="button"
              class="hw-pill-btn is-cyan"
              data-action="ortho-approve"
              ${this.ortho.status === 'preview' && online ? '' : 'disabled'}
            >
              ${this.ortho.status === 'approving' ? 'SAVING...' : 'APPROVE'}
            </button>
            <button
              type="button"
              class="hw-pill-btn is-crimson"
              data-action="ortho-retry"
              ${(this.ortho.status === 'preview' || this.ortho.status === 'error') && online ? '' : 'disabled'}
            >
              RETRY
            </button>
          </div>
        </div>

        <!-- Recessed Phosphor Cyan LCD Cap Strip -->
        <div class="lcd-cap-bar ${this.capWarnFlash ? 'is-warn' : ''}" role="status" aria-live="polite">
          ${capText}
        </div>

        ${this._renderSelectedChipsHtml()}

        <!-- Library Picker Tabs -->
        <div class="picker-tabs" role="tablist">
          ${this._renderPickerTabsHtml()}
        </div>

        <!-- 4-Column Riveted Pewter Reference Tray -->
        <div class="ref-tray" id="create-ref-tray">
          ${this._renderRefTrayHtml(online)}
        </div>

        ${this.mode === 'swap' && this.swapDraft.sourceVideo ? this._renderSwapVideoPreviewBarHtml() : ''}

        ${
          this.inlineAlert
            ? `
          <div class="create-inline-alert" id="create-inline-alert" role="alert">
            <span>${escapeHtml(this.inlineAlert)}</span>
            ${
              this.inlineAlertAction
                ? `<button type="button" class="hw-pill-btn is-cyan create-alert-cta" data-action="${escapeHtml(this.inlineAlertAction.action)}">${escapeHtml(this.inlineAlertAction.label)}</button>`
                : ''
            }
          </div>
        `
            : ''
        }

        <!-- Optional Human Video Metadata (Title, Verified/Anonymous Attribution, Description) -->
        <div class="create-meta-box" aria-label="Optional video metadata">
          <div class="create-meta-row create-meta-row-single">
            <input
              type="text"
              id="create-title-input"
              class="create-meta-input"
              maxlength="140"
              placeholder="Title (optional)"
              aria-label="Video title (optional)"
              value="${escapeHtml(activeDraft.title || '')}"
              ${online ? '' : 'disabled'}
            />
          </div>
          ${this._renderAttributionBadgeHtml()}
          <textarea
            id="create-description-input"
            class="create-meta-textarea"
            rows="2"
            maxlength="1000"
            placeholder="Description (optional)"
            aria-label="Video description (optional)"
            ${online ? '' : 'disabled'}
          >${escapeHtml(activeDraft.description || '')}</textarea>
        </div>

        <!-- Prompt Well + Glowing Crimson Submit Pod -->
        <div class="submit-row">
          <textarea
            id="create-prompt-input"
            class="prompt-well ${needTargetHighlight ? 'is-required-missing' : ''}"
            placeholder="${escapeHtml(promptPlaceholder)}"
            aria-label="${this.mode === 'scene' ? 'Custom scenario prompt' : 'Which character in the video should be swapped'}"
            ${online ? '' : 'disabled'}
          >${escapeHtml(promptValue)}</textarea>
          <button
            type="button"
            class="submit-pod"
            id="btn-submit-queue"
            ${this._canSubmit() ? '' : 'disabled'}
          >
            ${this.submitting ? 'QUEUING...' : 'SUBMIT<br/>TO QUEUE'}
          </button>
        </div>
      </div>
    `;

    this._bindEvents();
  }

  _renderCrtScreenHtml(online) {
    if (this.ortho.status === 'uploading') {
      return `
        <div class="crt-scanning">
          <div class="crt-scan-beam" aria-hidden="true"></div>
          <div class="crt-upload-title">RUNNING GEMINI ORTHO...</div>
          <div class="crt-upload-sub">NORMALIZING 1024x1024 FRONTAL PORTRAIT</div>
        </div>
      `;
    }
    if (this.ortho.status === 'preview' || this.ortho.status === 'approving') {
      return `
        <span class="crt-status-chip">ORTHO READY ${this.ortho.latencyMs ? `· ${(this.ortho.latencyMs / 1000).toFixed(1)}S` : ''}</span>
        <div class="crt-ortho-frame">
          <img class="crt-ortho-img" src="${escapeHtml(this.ortho.previewUrl)}" alt="Normalized frontal ortho portrait preview" />
        </div>
      `;
    }
    if (this.ortho.status === 'error') {
      return `
        <div class="crt-error-box">
          <div class="crt-error-msg">${escapeHtml(this.ortho.errorMessage)}</div>
          ${
            this.orthoErrorAction
              ? `<button type="button" class="hw-pill-btn is-cyan" data-action="${escapeHtml(this.orthoErrorAction.action)}" style="height:28px;padding:0 12px;">${escapeHtml(this.orthoErrorAction.label)}</button>`
              : ''
          }
          <button type="button" class="hw-pill-btn is-cyan" data-action="trigger-selfie" style="height:28px;padding:0 12px;" ${online ? '' : 'disabled'}>
            TRY ANOTHER PHOTO
          </button>
        </div>
      `;
    }
    return `
      <button type="button" class="crt-upload-trigger" data-action="trigger-selfie" ${online ? '' : 'disabled'}>
        <span class="crt-upload-title">+ TAP TO UPLOAD SELFIE</span>
        <span class="crt-upload-sub">INSTANT GEMINI ORTHO · PNG / JPG / WEBP · &lt;= 25 MB</span>
      </button>
    `;
  }

  _renderSceneProductionControlsHtml(online) {
    const isStylized = this._isSceneStylized();
    const voiceLocked = this._isDialogueLockedByVoice();
    const dialogueOn = voiceLocked || this.sceneDraft.dialogueEnabled;
    const presets = this.library.visualStylePresets || DEFAULT_STYLE_PRESETS;
    const frameOpts = this.library.frameOptions || DEFAULT_FRAME_OPTIONS;

    return `
      <div class="prod-controls-panel" aria-label="Production controls">
        <div class="prod-row">
          <label class="prod-field-label" for="create-visual-style-select">VISUAL STYLE</label>
          <select class="channel-select-ctrl prod-select" id="create-visual-style-select" ${online ? '' : 'disabled'}>
            ${presets
              .map(
                (p) =>
                  `<option value="${escapeHtml(p.id)}" ${this.sceneDraft.stylePreset === p.id ? 'selected' : ''}>${escapeHtml(p.label)}</option>`
              )
              .join('')}
            <option value="custom" ${this.sceneDraft.stylePreset === 'custom' ? 'selected' : ''}>Custom...</option>
          </select>
        </div>

        <div class="prod-row">
          <input
            type="text"
            id="create-custom-style-input"
            class="create-meta-input prod-custom-style-input"
            maxlength="240"
            placeholder="Custom visual style (optional — e.g. 1990s VHS anime cel shading)"
            aria-label="Custom visual style description"
            value="${escapeHtml(this.sceneDraft.customStyleText || '')}"
            ${online ? '' : 'disabled'}
          />
        </div>

        <div class="prod-profile-block">
          <div class="prod-sub-header">
            <span class="prod-field-label">RENDER PROFILE</span>
            <span class="prod-lock-hint" id="create-realism-lock-hint">${
              isStylized ? 'STYLIZED: REALISM LORA OFF' : 'ALL 3 PROFILES READY'
            }</span>
          </div>
          <div class="prod-profile-seg" role="group" aria-label="Render profile">
            <button
              type="button"
              class="prod-seg-btn ${this.sceneDraft.renderProfile === 'realism_30step' ? 'is-active' : ''} ${isStylized ? 'is-locked' : ''}"
              data-action="scene-profile"
              data-profile="realism_30step"
              aria-pressed="${String(this.sceneDraft.renderProfile === 'realism_30step')}"
              ${!online || isStylized ? 'disabled' : ''}
              title="${isStylized ? '30-Step Realism is locked out while a Visual Style or Style Reference is active' : '30-Step Realism (Realism LoRA)'}"
            >
              30-STEP REALISM
            </button>
            <button
              type="button"
              class="prod-seg-btn ${this.sceneDraft.renderProfile === 'base_30step' ? 'is-active' : ''}"
              data-action="scene-profile"
              data-profile="base_30step"
              aria-pressed="${String(this.sceneDraft.renderProfile === 'base_30step')}"
              ${online ? '' : 'disabled'}
              title="30-Step Base (Non-Realism / Zero-LoRA)"
            >
              30-STEP BASE
            </button>
            <button
              type="button"
              class="prod-seg-btn ${this.sceneDraft.renderProfile === 'turbo_8step' ? 'is-active' : ''}"
              data-action="scene-profile"
              data-profile="turbo_8step"
              aria-pressed="${String(this.sceneDraft.renderProfile === 'turbo_8step')}"
              ${online ? '' : 'disabled'}
              title="8-Step Turbo (Fast Generation)"
            >
              8-STEP TURBO
            </button>
          </div>
        </div>

        <div class="prod-inline-grid">
          <button
            type="button"
            role="switch"
            id="create-dialogue-toggle"
            class="prod-toggle-btn ${dialogueOn ? 'is-on' : ''} ${voiceLocked ? 'is-voice-locked' : ''}"
            data-action="toggle-dialogue"
            aria-checked="${String(dialogueOn)}"
            ${!online || voiceLocked ? 'disabled' : ''}
            title="${voiceLocked ? 'Dialogue is automatically locked ON while a voice reference is attached' : 'Toggle spoken dialogue conditioning'}"
          >
            <span class="prod-toggle-led" aria-hidden="true"></span>
            <span>${voiceLocked ? 'DIALOGUE: ON (VOICE LOCKED)' : dialogueOn ? 'DIALOGUE: ON' : 'DIALOGUE: OFF'}</span>
          </button>

          <div class="prod-frames-wrap">
            <span class="prod-field-label">LENGTH</span>
            <div class="prod-frames-pills" id="create-frames-pills" role="group" aria-label="Clip duration preset">
              ${frameOpts
                .map((f) => {
                  const meta = getFramePresetMeta(f);
                  const active = Number(this.sceneDraft.numFrames) === Number(f);
                  return `<button
                    type="button"
                    class="prod-frames-pill ${active ? 'is-active' : ''}"
                    data-action="scene-frames"
                    data-frames="${f}"
                    aria-pressed="${String(active)}"
                    title="${escapeHtml(meta.label)}"
                    ${online ? '' : 'disabled'}
                  >${escapeHtml(meta.pill)}</button>`;
                })
                .join('')}
            </div>
          </div>
        </div>
      </div>
    `;
  }

  _renderSwapProductionControlsHtml(online) {
    return `
      <div class="prod-controls-panel" aria-label="Character swap render profile">
        <div class="prod-sub-header">
          <span class="prod-field-label">SWAP RENDER PROFILE</span>
          <span class="prod-lock-hint">ZERO REALISM LORA</span>
        </div>
        <div class="prod-profile-seg prod-profile-seg-2" role="group" aria-label="Character swap render profile">
          <button
            type="button"
            class="prod-seg-btn ${this.swapDraft.renderProfile === 'swap_hero_30step' ? 'is-active' : ''}"
            data-action="swap-profile"
            data-profile="swap_hero_30step"
            aria-pressed="${String(this.swapDraft.renderProfile === 'swap_hero_30step')}"
            ${online ? '' : 'disabled'}
          >
            30-STEP HERO
          </button>
          <button
            type="button"
            class="prod-seg-btn ${this.swapDraft.renderProfile === 'swap_turbo_8step' ? 'is-active' : ''}"
            data-action="swap-profile"
            data-profile="swap_turbo_8step"
            aria-pressed="${String(this.swapDraft.renderProfile === 'swap_turbo_8step')}"
            ${online ? '' : 'disabled'}
          >
            8-STEP TURBO
          </button>
        </div>
      </div>
    `;
  }

  _renderSelectedChipsHtml() {
    if (this.mode === 'scene') {
      const hasAny =
        this.sceneDraft.visualRefs.length > 0 ||
        this.sceneDraft.voiceRefs.length > 0 ||
        Boolean(this.sceneDraft.musicRef);
      if (!hasAny) return '';

      const frameMeta = getFramePresetMeta(this.sceneDraft.numFrames);
      const maxMidSec = Number(Math.max(0.5, frameMeta.visibleSec - 0.5).toFixed(1));
      const visualChipsHtml = this.sceneDraft.visualRefs
        .map((r, idx) => {
          const isStyle = isStyleReferenceItem(r);
          const label = stripExt(r.label || r.name);
          const curRet = isStyle ? 'attribute_transfer' : String(r.retention_mode || 'auto');
          const curRole = isStyle ? 'reference' : String(r.frame_role || 'reference');
          const curMidVal =
            curRole === 'middle_frame'
              ? Number(r.keyframe_time_sec !== null && r.keyframe_time_sec !== undefined && r.keyframe_time_sec !== '' ? r.keyframe_time_sec : frameMeta.midpointSec)
              : null;
          const retentionCtrl = isStyle
            ? `<span class="chip-retention-fixed" data-retention-fixed="attribute_transfer" title="Style references are locked to attribute_transfer">TRANSFER</span>`
            : `<select
                class="chip-retention-select"
                data-action="chip-retention"
                data-path="${escapeHtml(r.object_path)}"
                aria-label="Retention analysis for ${escapeHtml(label)}"
                title="Retention Analysis (FS-030)"
              >
                ${RETENTION_OPTIONS.map(
                  (opt) => `<option value="${opt.id}" ${curRet === opt.id ? 'selected' : ''}>${escapeHtml(opt.label)}</option>`
                ).join('')}
              </select>`;
          const roleCtrl = isStyle
            ? `<span class="chip-role-fixed" data-role-fixed="reference" title="Style references remain Reference only">REF</span>`
            : `<select
                class="chip-role-select"
                data-action="chip-role"
                data-path="${escapeHtml(r.object_path)}"
                aria-label="Bridging role for ${escapeHtml(label)}"
                title="Keyframe Role (Reference / Start / Middle / End)"
              >
                ${FRAME_ROLE_OPTIONS.map(
                  (opt) => `<option value="${opt.id}" ${curRole === opt.id ? 'selected' : ''}>${escapeHtml(opt.label)}</option>`
                ).join('')}
              </select>`;
          const midTimeCtrl =
            !isStyle && curRole === 'middle_frame'
              ? `<span class="chip-kf-time-wrap" title="Middle frame timestamp (${0.5}s – ${maxMidSec}s)"><input
                  type="number"
                  class="chip-keyframe-time-input"
                  data-action="chip-keyframe-time"
                  data-path="${escapeHtml(r.object_path)}"
                  step="0.5"
                  min="0.5"
                  max="${maxMidSec}"
                  value="${Number(curMidVal).toFixed(1)}"
                  aria-label="Middle frame time in seconds for ${escapeHtml(label)}"
                /><span>s</span></span>`
              : '';
          return `
            <div class="selected-chip has-retention ${isStyle ? 'is-style-chip' : ''}" data-chip-kind="${isStyle ? 'style' : 'visual'}" data-frame-role="${escapeHtml(curRole)}">
              <span class="selected-chip-slot">P${idx + 1}</span>
              <span class="selected-chip-name">${escapeHtml(isStyle ? `STY:${label}` : label)}</span>
              ${roleCtrl}
              ${midTimeCtrl}
              ${retentionCtrl}
              <button type="button" class="selected-chip-remove" data-action="remove-chip" data-chip-type="visual" data-path="${escapeHtml(r.object_path)}" aria-label="Remove ${escapeHtml(label)}" title="Remove">×</button>
            </div>
          `;
        })
        .join('');

      const voiceChipsHtml = this.sceneDraft.voiceRefs
        .map((r) => {
          const label = stripExt(r.label || r.name);
          return `
            <div class="selected-chip is-voice-chip" data-chip-kind="voice">
              <span class="selected-chip-name">MIC:${escapeHtml(label)}</span>
              <button type="button" class="selected-chip-remove" data-action="remove-chip" data-chip-type="voice" data-path="${escapeHtml(r.object_path)}" aria-label="Remove voice ${escapeHtml(label)}" title="Remove">×</button>
            </div>
          `;
        })
        .join('');

      const musicChipHtml = this.sceneDraft.musicRef
        ? `
          <div class="selected-chip is-music-chip" data-chip-kind="music">
            <span class="selected-chip-name">BGM:${escapeHtml(stripExt(this.sceneDraft.musicRef.name))}</span>
            <button type="button" class="selected-chip-remove" data-action="remove-chip" data-chip-type="music" data-path="${escapeHtml(this.sceneDraft.musicRef.object_path)}" aria-label="Remove music" title="Remove">×</button>
          </div>
        `
        : '';

      return `
        <div class="selected-chips-bar">
          ${visualChipsHtml}
          ${voiceChipsHtml}
          ${musicChipHtml}
        </div>
      `;
    }

    const swapChips = [];
    if (this.swapDraft.character) {
      swapChips.push({ type: 'swap-char', label: `CHAR: ${stripExt(this.swapDraft.character.name)}` });
    }
    if (this.swapDraft.sourceVideo) {
      swapChips.push({
        type: 'swap-vid',
        label: `VID: ${stripExt(this.swapDraft.sourceVideo.name)} (${formatSec(this.swapDraft.sourceVideo.duration_sec)})`,
      });
    }
    if (swapChips.length === 0) return '';
    return `
      <div class="selected-chips-bar">
        ${swapChips
          .map(
            (c) => `
          <span class="selected-chip">
            <span class="selected-chip-name">${escapeHtml(c.label)}</span>
          </span>
        `
          )
          .join('')}
      </div>
    `;
  }

  _renderPickerTabsHtml() {
    if (this.mode === 'scene') {
      const tabs = [
        { id: 'people', label: 'PEOPLE' },
        { id: 'items', label: 'ITEMS' },
        { id: 'sets', label: 'SETS' },
        { id: 'styles', label: 'STYLES' },
        { id: 'voices', label: 'VOICES' },
        { id: 'music', label: 'MUSIC' },
      ];
      return tabs
        .map(
          (t) => `
        <button
          type="button"
          role="tab"
          aria-selected="${String(this.sceneTab === t.id)}"
          class="picker-tab-btn ${this.sceneTab === t.id ? 'is-active' : ''}"
          data-action="scene-tab"
          data-tab-id="${t.id}"
        >
          ${escapeHtml(t.label)}
        </button>
      `
        )
        .join('');
    }

    const tabs = [
      { id: 'character', label: `CHARACTER (1) · ${this.library.people.length}` },
      { id: 'video', label: `SOURCE VIDEO (<=15S) · ${this.library.videos.length}` },
    ];
    return tabs
      .map(
        (t) => `
      <button
        type="button"
        role="tab"
        aria-selected="${String(this.swapTab === t.id)}"
        class="picker-tab-btn ${this.swapTab === t.id ? 'is-active' : ''}"
        data-action="swap-tab"
        data-tab-id="${t.id}"
      >
        ${escapeHtml(t.label)}
      </button>
    `
      )
      .join('');
  }

  _renderRefTrayHtml(online) {
    if (!online) {
      return `<div class="ref-tray-empty">LIBRARY UNAVAILABLE WHILE CREATION SERVER IS OFFLINE</div>`;
    }
    if (this.libraryLoading && !this.libraryLoaded) {
      return `<div class="ref-tray-empty">LOADING SHARED CLOUD LIBRARY...</div>`;
    }

    if (this.mode === 'swap') {
      if (this.swapTab === 'character') {
        const uploadTile = `
          <button type="button" class="ref-tile ref-tile-upload" data-action="trigger-selfie">
            <span>+ UPLOAD</span>
            <span>SELFIE</span>
          </button>
        `;
        const tiles = this.library.people
          .map((item) => {
            const selected = this.swapDraft.character?.object_path === item.object_path;
            const imgUrl = item.public_thumbnail_url || item.public_url;
            return `
              <button
                type="button"
                class="ref-tile ${selected ? 'is-selected' : ''}"
                data-action="pick-swap-char"
                data-path="${escapeHtml(item.object_path)}"
              >
                ${selected ? '<span class="ref-tile-check" aria-hidden="true">✓</span>' : ''}
                ${imgUrl ? `<img class="ref-tile-img" src="${escapeHtml(imgUrl)}" alt="${escapeHtml(stripExt(item.name))}" loading="lazy" />` : ''}
                <span class="ref-tile-label">${escapeHtml(stripExt(item.name))}</span>
              </button>
            `;
          })
          .join('');
        return uploadTile + tiles;
      }

      // Source Video tab
      const uploadVidTile = `
        <button type="button" class="ref-tile ref-tile-upload" data-action="trigger-video" ${this.uploadingVideo ? 'disabled' : ''}>
          <span>${this.uploadingVideo ? 'PROBING...' : '+ UPLOAD'}</span>
          <span>&lt;= 15.0S</span>
        </button>
      `;
      const vidTiles = this.library.videos
        .map((item) => {
          const selected = this.swapDraft.sourceVideo?.object_path === item.object_path;
          const mediaUrl = item.public_media_url || item.public_url;
          const durLabel = formatSec(item.duration_sec);
          return `
            <button
              type="button"
              class="ref-tile ${selected ? 'is-selected' : ''}"
              data-action="pick-swap-video"
              data-path="${escapeHtml(item.object_path)}"
            >
              ${selected ? '<span class="ref-tile-check" aria-hidden="true">✓</span>' : ''}
              ${durLabel ? `<span class="ref-tile-badge">${escapeHtml(durLabel)}</span>` : ''}
              ${
                mediaUrl
                  ? `<video class="ref-tile-vid" src="${escapeHtml(mediaUrl)}#t=0.1" muted playsinline preload="metadata"></video>`
                  : ''
              }
              <span class="ref-tile-label">${escapeHtml(stripExt(item.name))}</span>
            </button>
          `;
        })
        .join('');
      return uploadVidTile + vidTiles;
    }

    // Custom Scene tabs
    const visualAtCap =
      this.sceneDraft.visualRefs.length >= (this.config.maxVisualRefs || 9) ||
      this.sceneDraft.visualRefs.length + this.sceneDraft.voiceRefs.length >= (this.config.maxCombinedRefs || 12);

    if (this.sceneTab === 'people' || this.sceneTab === 'items' || this.sceneTab === 'sets' || this.sceneTab === 'styles') {
      const items =
        this.sceneTab === 'people'
          ? this.library.people
          : this.sceneTab === 'items'
            ? this.library.all_assets
            : this.sceneTab === 'sets'
              ? this.library.sets
              : this.library.styles;

      const defaultKind =
        this.sceneTab === 'people'
          ? 'person'
          : this.sceneTab === 'sets'
            ? 'set'
            : this.sceneTab === 'styles'
              ? 'style'
              : 'prop';
      const uploadTile =
        this.sceneTab === 'people'
          ? `
          <button type="button" class="ref-tile ref-tile-upload" data-action="trigger-selfie">
            <span>+ UPLOAD</span>
            <span>SELFIE</span>
          </button>
        `
          : '';

      if (!uploadTile && items.length === 0) {
        return `<div class="ref-tray-empty">NO ${escapeHtml(this.sceneTab.toUpperCase())} IN LIBRARY YET</div>`;
      }

      const tiles = items
        .map((item) => {
          const selected = this.sceneDraft.visualRefs.some((r) => r.object_path === item.object_path);
          const disabled = !selected && visualAtCap;
          const imgUrl = item.public_thumbnail_url || item.public_url;
          const subBadge =
            this.sceneTab === 'styles'
              ? 'STYLE'
              : this.sceneTab === 'items' && item.kind
                ? String(item.kind).slice(0, 4).toUpperCase()
                : '';
          return `
            <button
              type="button"
              class="ref-tile ${selected ? 'is-selected' : ''} ${disabled ? 'is-disabled' : ''}"
              data-action="pick-visual"
              data-kind="${escapeHtml(item.kind || defaultKind)}"
              data-path="${escapeHtml(item.object_path)}"
            >
              ${selected ? '<span class="ref-tile-check" aria-hidden="true">✓</span>' : ''}
              ${subBadge ? `<span class="ref-tile-badge">${escapeHtml(subBadge)}</span>` : ''}
              ${imgUrl ? `<img class="ref-tile-img" src="${escapeHtml(imgUrl)}" alt="${escapeHtml(stripExt(item.name))}" loading="lazy" />` : ''}
              <span class="ref-tile-label">${escapeHtml(stripExt(item.name))}</span>
            </button>
          `;
        })
        .join('');
      return uploadTile + tiles;
    }

    // Audio tabs (VOICES / MUSIC)
    const audioItems = this.sceneTab === 'voices' ? this.library.voices : this.library.music;
    if (audioItems.length === 0) {
      return `<div class="ref-tray-empty">NO ${escapeHtml(this.sceneTab.toUpperCase())} TRACKS AVAILABLE</div>`;
    }

    const maxVoices = this.config.maxVoiceRefs || 3;
    const maxDur = (this.config.maxVoiceDurationSec || 15.0) + (this.config.voiceDurationToleranceSec || 0.25);
    const curDur = this._voiceTotalSec();

    return audioItems
      .map((item) => {
        const isVoice = this.sceneTab === 'voices';
        const selected = isVoice
          ? this.sceneDraft.voiceRefs.some((r) => r.object_path === item.object_path)
          : this.sceneDraft.musicRef?.object_path === item.object_path;
        const disabled =
          isVoice &&
          !selected &&
          (this.sceneDraft.voiceRefs.length >= maxVoices ||
            curDur + (Number(item.duration_sec) || 0) > maxDur ||
            this.sceneDraft.visualRefs.length + this.sceneDraft.voiceRefs.length >= (this.config.maxCombinedRefs || 12));
        const playing = this.auditionPlayingPath === item.object_path;
        const durLabel = formatSec(item.duration_sec);

        return `
          <div
            role="button"
            tabindex="0"
            class="ref-tile ref-tile-audio ${selected ? 'is-selected' : ''} ${disabled ? 'is-disabled' : ''}"
            data-action="${isVoice ? 'pick-voice' : 'pick-music'}"
            data-path="${escapeHtml(item.object_path)}"
          >
            <button
              type="button"
              class="ref-play-mini"
              data-action="audition-audio"
              data-path="${escapeHtml(item.object_path)}"
              aria-label="${playing ? 'Stop preview' : 'Play preview'}"
            >
              ${playing ? '■' : '▶'}
            </button>
            ${durLabel ? `<span class="ref-tile-badge">${escapeHtml(durLabel)}</span>` : ''}
            <span aria-hidden="true" style="font-size:18px;line-height:1;">${isVoice ? '🎙' : '♫'}</span>
            <span class="ref-tile-label">${escapeHtml(stripExt(item.name))}</span>
          </div>
        `;
      })
      .join('');
  }

  _renderSwapVideoPreviewBarHtml() {
    const vid = this.swapDraft.sourceVideo;
    const mediaUrl = vid.public_media_url || vid.public_url;
    return `
      <div class="swap-video-preview-bar">
        <video
          class="swap-video-thumb"
          id="swap-inline-preview-vid"
          src="${escapeHtml(mediaUrl)}"
          muted
          playsinline
          loop
          autoplay
        ></video>
        <div class="swap-video-meta">
          <div class="swap-video-name">${escapeHtml(vid.name)}</div>
          <div>DURATION: ${escapeHtml(formatSec(vid.duration_sec) || '<= 15.0S')} · ${escapeHtml(vid.aspect_ratio || 'AUTO')}</div>
        </div>
        <button type="button" class="swap-video-play-btn" data-action="toggle-swap-vid-play">PAUSE</button>
      </div>
    `;
  }

  _bindEvents() {
    const q = (sel) => this.rootEl.querySelector(sel);

    q('[data-action="mode-scene"]')?.addEventListener('click', () => {
      this.mode = 'scene';
      this.inlineAlert = '';
      this.render();
    });

    q('[data-action="mode-swap"]')?.addEventListener('click', () => {
      this.mode = 'swap';
      this.inlineAlert = '';
      this.render();
    });

    q('[data-action="aspect-9x16"]')?.addEventListener('click', () => {
      this.aspectRatio = '9:16';
      this.render();
    });

    q('[data-action="aspect-16x9"]')?.addEventListener('click', () => {
      this.aspectRatio = '16:9';
      this.render();
    });

    q('#channel-preset-select')?.addEventListener('change', (ev) => {
      this._reloadChannelLibrary(ev.target.value);
    });

    q('#create-visual-style-select')?.addEventListener('change', (ev) => {
      this.sceneDraft.stylePreset = String(ev.target.value || 'photorealistic');
      this._reconcileRenderProfileForStyle();
      this.render();
      if (this.sceneDraft.stylePreset === 'custom') {
        const customInput = this.rootEl.querySelector('#create-custom-style-input');
        if (customInput) customInput.focus();
      }
    });

    q('#create-custom-style-input')?.addEventListener('input', (ev) => {
      const prevStylized = this._isSceneStylized();
      const prevProfile = this.sceneDraft.renderProfile;
      this.sceneDraft.customStyleText = ev.target.value;
      this._reconcileRenderProfileForStyle();
      const nowStylized = this._isSceneStylized();
      if (nowStylized !== prevStylized || this.sceneDraft.renderProfile !== prevProfile) {
        const realismBtn = this.rootEl.querySelector('[data-action="scene-profile"][data-profile="realism_30step"]');
        const baseBtn = this.rootEl.querySelector('[data-action="scene-profile"][data-profile="base_30step"]');
        const turboBtn = this.rootEl.querySelector('[data-action="scene-profile"][data-profile="turbo_8step"]');
        const hintEl = this.rootEl.querySelector('#create-realism-lock-hint');
        if (realismBtn) {
          realismBtn.disabled = !this._isOnline() || nowStylized;
          realismBtn.classList.toggle('is-locked', nowStylized);
          realismBtn.classList.toggle('is-active', this.sceneDraft.renderProfile === 'realism_30step');
          realismBtn.setAttribute('aria-pressed', String(this.sceneDraft.renderProfile === 'realism_30step'));
        }
        if (baseBtn) {
          baseBtn.classList.toggle('is-active', this.sceneDraft.renderProfile === 'base_30step');
          baseBtn.setAttribute('aria-pressed', String(this.sceneDraft.renderProfile === 'base_30step'));
        }
        if (turboBtn) {
          turboBtn.classList.toggle('is-active', this.sceneDraft.renderProfile === 'turbo_8step');
          turboBtn.setAttribute('aria-pressed', String(this.sceneDraft.renderProfile === 'turbo_8step'));
        }
        if (hintEl) {
          hintEl.textContent = nowStylized ? 'STYLIZED: REALISM LORA OFF' : 'ALL 3 PROFILES READY';
        }
        const lcdBar = this.rootEl.querySelector('.lcd-cap-bar');
        if (lcdBar && this.mode === 'scene') {
          const visCount = this.sceneDraft.visualRefs.length;
          const voiceCount = this.sceneDraft.voiceRefs.length;
          const voiceSec = this._voiceTotalSec();
          const profLbl = SCENE_PROFILE_LABELS[this.sceneDraft.renderProfile] || '30-STEP REALISM';
          lcdBar.innerHTML = `<span>VISUAL [${pad2(visCount)}/09]</span><span>VOICES [${voiceCount}/3${voiceCount > 0 ? ` · ${voiceSec.toFixed(1)}S` : ''}]</span><span>${escapeHtml(profLbl)} · ${this.sceneDraft.numFrames}F</span>`;
        }
      }
    });

    this.rootEl.querySelectorAll('[data-action="scene-profile"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const prof = btn.dataset.profile;
        if (prof === 'realism_30step' && this._isSceneStylized()) {
          this._flashCapWarn('REALISM LORA LOCKED OUT FOR STYLIZED SCENES');
          return;
        }
        this.sceneDraft.renderProfile = prof;
        this.inlineAlert = '';
        this.render();
      });
    });

    this.rootEl.querySelectorAll('[data-action="swap-profile"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.swapDraft.renderProfile = btn.dataset.profile || 'swap_hero_30step';
        this.inlineAlert = '';
        this.render();
      });
    });

    q('[data-action="toggle-dialogue"]')?.addEventListener('click', () => {
      if (this._isDialogueLockedByVoice()) return;
      this.sceneDraft.dialogueEnabled = !this.sceneDraft.dialogueEnabled;
      this.render();
    });

    this.rootEl.querySelectorAll('[data-action="scene-frames"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const parsed = Number(btn.dataset.frames);
        if (Number.isFinite(parsed) && parsed > 0) {
          this.sceneDraft.numFrames = parsed;
          const meta = getFramePresetMeta(parsed);
          const maxMid = Number(Math.max(0.5, meta.visibleSec - 0.5).toFixed(1));
          this.sceneDraft.visualRefs.forEach((r) => {
            if (r.frame_role === 'middle_frame') {
              if (!r._middleTimeTouched) {
                r.keyframe_time_sec = meta.midpointSec;
              } else {
                const cur = Number(r.keyframe_time_sec);
                r.keyframe_time_sec = Number.isFinite(cur)
                  ? Number(Math.max(0.5, Math.min(maxMid, cur)).toFixed(1))
                  : meta.midpointSec;
              }
            }
          });
        }
        this.render();
      });
    });

    this.rootEl.querySelectorAll('[data-action="chip-role"]').forEach((sel) => {
      sel.addEventListener('change', (ev) => {
        const path = sel.dataset.path;
        const nextRole = String(ev.target.value || 'reference').trim().toLowerCase();
        const target = this.sceneDraft.visualRefs.find((r) => r.object_path === path);
        if (!target || isStyleReferenceItem(target)) return;
        if (nextRole === 'start_frame' || nextRole === 'middle_frame' || nextRole === 'end_frame') {
          this.sceneDraft.visualRefs.forEach((other) => {
            if (other !== target && other.frame_role === nextRole) {
              other.frame_role = 'reference';
              other.keyframe_time_sec = null;
              other._middleTimeTouched = false;
            }
          });
        }
        target.frame_role = nextRole;
        if (nextRole === 'middle_frame') {
          const meta = getFramePresetMeta(this.sceneDraft.numFrames);
          target.keyframe_time_sec = meta.midpointSec;
          target._middleTimeTouched = false;
        } else {
          target.keyframe_time_sec = null;
          target._middleTimeTouched = false;
        }
        this.render();
      });
    });

    this.rootEl.querySelectorAll('[data-action="chip-keyframe-time"]').forEach((inp) => {
      const applyMid = (commitClamp) => {
        if (!inp.isConnected) return;
        const path = inp.dataset.path;
        const target = this.sceneDraft.visualRefs.find((r) => r.object_path === path);
        if (!target || target.frame_role !== 'middle_frame') return;
        const meta = getFramePresetMeta(this.sceneDraft.numFrames);
        const maxMid = Number(Math.max(0.5, meta.visibleSec - 0.5).toFixed(1));
        const parsed = Number(inp.value);
        if (Number.isFinite(parsed)) {
          const clamped = Number(Math.max(0.5, Math.min(maxMid, parsed)).toFixed(1));
          target.keyframe_time_sec = commitClamp ? clamped : parsed;
          target._middleTimeTouched = true;
          if (commitClamp) inp.value = clamped.toFixed(1);
        } else if (commitClamp) {
          target.keyframe_time_sec = meta.midpointSec;
          target._middleTimeTouched = false;
          inp.value = meta.midpointSec.toFixed(1);
        }
      };
      inp.addEventListener('input', () => applyMid(false));
      inp.addEventListener('change', () => applyMid(true));
    });

    this.rootEl.querySelectorAll('[data-action="chip-retention"]').forEach((sel) => {
      sel.addEventListener('change', (ev) => {
        const path = sel.dataset.path;
        const target = this.sceneDraft.visualRefs.find((r) => r.object_path === path);
        if (target && !isStyleReferenceItem(target)) {
          target.retention_mode = String(ev.target.value || 'auto');
        }
      });
    });

    q('[data-action="ortho-approve"]')?.addEventListener('click', () => this._handleOrthoApprove());
    q('[data-action="ortho-retry"]')?.addEventListener('click', () => this._handleOrthoRetry());

    this.rootEl.querySelectorAll('[data-action="trigger-selfie"]').forEach((btn) => {
      btn.addEventListener('click', () => this.fileInputs.selfieInput.click());
    });

    this.rootEl.querySelectorAll('[data-action="trigger-video"]').forEach((btn) => {
      btn.addEventListener('click', () => this.fileInputs.videoInput.click());
    });

    this.rootEl.querySelectorAll('[data-action="scene-tab"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.sceneTab = btn.dataset.tabId;
        this.render();
      });
    });

    this.rootEl.querySelectorAll('[data-action="swap-tab"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.swapTab = btn.dataset.tabId;
        this.render();
      });
    });

    this.rootEl.querySelectorAll('[data-action="remove-chip"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const type = btn.dataset.chipType;
        const path = btn.dataset.path;
        if (type === 'visual') {
          this.sceneDraft.visualRefs = this.sceneDraft.visualRefs.filter((r) => r.object_path !== path);
          this._reconcileRenderProfileForStyle();
        } else if (type === 'voice') {
          this.sceneDraft.voiceRefs = this.sceneDraft.voiceRefs.filter((r) => r.object_path !== path);
        } else if (type === 'music') {
          this.sceneDraft.musicRef = null;
        }
        this.render();
      });
    });

    const lookupItem = (list, path) => list.find((x) => x.object_path === path);

    this.rootEl.querySelectorAll('[data-action="pick-visual"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const path = btn.dataset.path;
        const kind = btn.dataset.kind;
        const pool = [...this.library.people, ...this.library.all_assets, ...this.library.sets, ...this.library.styles];
        const item = lookupItem(pool, path);
        if (item) this._toggleVisualRef(item, kind);
      });
    });

    this.rootEl.querySelectorAll('[data-action="pick-voice"]').forEach((el) => {
      el.addEventListener('click', (ev) => {
        if (ev.target.closest('[data-action="audition-audio"]')) return;
        const item = lookupItem(this.library.voices, el.dataset.path);
        if (item) this._toggleVoiceRef(item);
      });
    });

    this.rootEl.querySelectorAll('[data-action="pick-music"]').forEach((el) => {
      el.addEventListener('click', (ev) => {
        if (ev.target.closest('[data-action="audition-audio"]')) return;
        const item = lookupItem(this.library.music, el.dataset.path);
        if (item) this._toggleMusicRef(item);
      });
    });

    this.rootEl.querySelectorAll('[data-action="audition-audio"]').forEach((btn) => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        const pool = [...this.library.voices, ...this.library.music];
        const item = lookupItem(pool, btn.dataset.path);
        if (item) this._toggleAuditionAudio(item);
      });
    });

    this.rootEl.querySelectorAll('[data-action="pick-swap-char"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const item = lookupItem(this.library.people, btn.dataset.path);
        if (item) this._selectSwapCharacter(item);
      });
    });

    this.rootEl.querySelectorAll('[data-action="pick-swap-video"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const item = lookupItem(this.library.videos, btn.dataset.path);
        if (item) this._selectSwapVideo(item, { isUserUpload: false });
      });
    });

    const promptInput = q('#create-prompt-input');
    if (promptInput) {
      promptInput.addEventListener('input', (ev) => {
        const val = ev.target.value;
        if (this.mode === 'scene') {
          this.sceneDraft.scenario = val;
        } else {
          this.swapDraft.targetDescription = val;
          this.swapDraft.targetFromStarterDefault = false;
          promptInput.classList.toggle('is-required-missing', Boolean(this.swapDraft.sourceVideo && !val.trim()));
        }
        const submitBtn = q('#btn-submit-queue');
        if (submitBtn) submitBtn.disabled = !this._canSubmit();
      });
    }

    const bindMetaField = (selector, field) => {
      const el = q(selector);
      if (!el) return;
      el.addEventListener('input', (ev) => {
        const targetDraft = this.mode === 'scene' ? this.sceneDraft : this.swapDraft;
        targetDraft[field] = ev.target.value;
      });
    };
    bindMetaField('#create-title-input', 'title');
    bindMetaField('#create-description-input', 'description');

    this.rootEl.querySelectorAll('[data-action="open-auth"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.onOpenProfile({ fromCreate: true });
      });
    });

    this.rootEl.querySelectorAll('[data-action="open-profile-jobs"]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this.onOpenProfile({ fromCreate: false, focusSection: 'jobs' });
      });
    });

    q('[data-action="toggle-swap-vid-play"]')?.addEventListener('click', (ev) => {
      const vidEl = q('#swap-inline-preview-vid');
      if (!vidEl) return;
      if (vidEl.paused) {
        vidEl.play().catch(() => {});
        ev.currentTarget.textContent = 'PAUSE';
      } else {
        vidEl.pause();
        ev.currentTarget.textContent = 'PLAY';
      }
    });

    q('#btn-submit-queue')?.addEventListener('click', () => this._handleSubmit());
  }
}
