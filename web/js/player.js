/**
 * PLATODOOM Spec 005 — Virtualized Vertical Feed Player Controller
 *
 * Guarantees:
 *   - Strictly <= 3 mounted <video> elements at any instant (prev, active, next)
 *   - Native 9:16 edge-to-edge playback with ZERO blur layers
 *   - Uncropped 16:9 centered playback over slide-scoped blurred poster + 160x90 rAF canvas mirror
 *     (zero bleed across adjacent slides, zero drift, never doubling <video> decoders)
 *   - Persisted unmute state across swipes, tap-to-pause/resume, share link copy, channel jump
 *   - Mid-session 404 / MEDIA_ERR_SRC_NOT_SUPPORTED graceful auto-skip
 */

const SPEAKER_MUTED_SVG = `
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon>
    <line x1="23" y1="9" x2="17" y2="15"></line>
    <line x1="17" y1="9" x2="23" y2="15"></line>
  </svg>
`;

const SPEAKER_ON_SVG = `
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon>
    <path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path>
    <path d="M19.07 4.93a10 10 0 0 1 0 14.14"></path>
  </svg>
`;

const SHARE_SVG = `
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <circle cx="18" cy="5" r="3"></circle>
    <circle cx="6" cy="12" r="3"></circle>
    <circle cx="18" cy="19" r="3"></circle>
    <line x1="8.59" y1="13.51" x2="15.42" y2="17.49"></line>
    <line x1="15.41" y1="6.51" x2="8.59" y2="10.49"></line>
  </svg>
`;

const PLAY_SVG = `
  <svg width="26" height="26" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <polygon points="7 4 20 12 7 20 7 4"></polygon>
  </svg>
`;

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function formatChannelPillLabel(entry) {
  const raw = String(entry?.channel_title || entry?.channel_id || 'CHANNEL').trim();
  const base = raw.replace(/\s+[—–-]{1,2}\s+.+$/, '').trim();
  return (base || String(entry?.channel_id || 'CHANNEL').trim() || 'CHANNEL').toUpperCase();
}

export function resolveCleanDisplayTitle(rawTitle, videoId = '') {
  const cleaned = String(rawTitle || '').trim();
  if (!cleaned) return '';
  const vid = String(videoId || '').trim();
  if (vid && cleaned.toLowerCase() === vid.toLowerCase()) return '';
  if (/^(?:ep|swap|job|clip|ps)_[0-9a-z_-]+$/i.test(cleaned)) return '';
  if (/<(?:Video|Picture|Subject|Audio)\s+\d+>/i.test(cleaned)) return '';
  if (/^\[\d+\]\s+[a-z0-9_-]+:/i.test(cleaned) || /\bkc-seed-\d+/i.test(cleaned)) return '';
  if (/^replace\s+the\s+selected\s+person\s+in\b/i.test(cleaned)) return '';
  return cleaned;
}

export function formatCreatorAttribution(entry) {
  const verifiedHandle = String(entry?.creator_handle || '').trim().replace(/^@+/, '').toLowerCase();
  const rawCreator = String(entry?.creator || '').trim();
  if (verifiedHandle) {
    const cleanCreator = rawCreator.replace(/^@+/, '').trim();
    const displayHandle =
      cleanCreator && cleanCreator.toLowerCase() === verifiedHandle ? cleanCreator : verifiedHandle;
    return {
      clickable: true,
      handle: verifiedHandle,
      label: `@${displayHandle}`,
      isAnonymous: false,
    };
  }
  if (rawCreator) {
    return {
      clickable: false,
      handle: '',
      label: rawCreator.startsWith('@') ? rawCreator : `@${rawCreator}`,
      isAnonymous: false,
    };
  }
  return {
    clickable: false,
    handle: '',
    label: 'Anonymous',
    isAnonymous: true,
  };
}

export class FeedPlayerController {
  constructor(containerEl, opts = {}) {
    this.containerEl = containerEl;
    this.store = opts.store;
    this.mode = opts.mode || 'random'; // 'random' | 'channel' | 'profile'
    this.onChannelJump = opts.onChannelJump || null;
    this.onProfileOpen = opts.onProfileOpen || null;
    this.onOpenCreate = opts.onOpenCreate || null;
    this.onNearEnd = opts.onNearEnd || null;
    this.onToast = opts.onToast || null;

    this.entries = [];
    this.slideEls = [];
    this.mountedVideos = new Map(); // index -> { videoEl, bgCanvasEl, bgCtx, rafId, tainted }
    this.brokenVideoIds = new Set();
    this.activeIndex = 0;
    this.isActiveSurface = false;
    this.trackEl = null;
    this.scrollTimer = null;

    this._onScroll = this._onScroll.bind(this);
    this._onKeyDown = this._onKeyDown.bind(this);
    this._unsubscribe = this.store.subscribe((state, prev) => {
      if (state.muted !== prev.muted) {
        this._syncMuteUi();
      }
    });
  }

  setEntries(entries, { startVideoId = null, emptyMessage = '' } = {}) {
    this.destroyVideos();
    this.entries = Array.isArray(entries) ? entries.slice() : [];
    this.slideEls = [];
    this.activeIndex = 0;

    if (this.entries.length === 0) {
      this._renderEmpty(
        emptyMessage ||
          (this.mode === 'channel'
            ? 'NO VISIBLE CLIPS IN THIS CHANNEL YET.'
            : this.mode === 'profile'
              ? 'NO PUBLISHED CLIPS FOR THIS CREATOR YET.'
              : 'NO CLIPS IN THE CLOUD FEED YET — LAUNCH THE FIRST ONE.')
      );
      return;
    }

    if (startVideoId) {
      const idx = this.entries.findIndex((e) => e.video_id === startVideoId);
      if (idx >= 0) this.activeIndex = idx;
    }

    this.containerEl.innerHTML = '';
    const track = document.createElement('div');
    track.className = 'feed-track';
    track.setAttribute('role', 'region');
    track.setAttribute(
      'aria-label',
      this.mode === 'channel'
        ? 'Channel video feed'
        : this.mode === 'profile'
          ? 'Creator profile video feed'
          : 'Random video feed'
    );
    this.trackEl = track;

    this.entries.forEach((entry, idx) => {
      const slideEl = this._buildSlideShell(entry, idx);
      this.slideEls.push(slideEl);
      track.appendChild(slideEl);
    });

    track.addEventListener('scroll', this._onScroll, { passive: true });
    this.containerEl.appendChild(track);

    this._syncWindow(this.activeIndex);
    if (this.activeIndex > 0) {
      requestAnimationFrame(() => {
        if (this.trackEl) {
          this.trackEl.scrollTo({ top: this.activeIndex * this.trackEl.clientHeight, behavior: 'auto' });
        }
      });
    }
    if (this.isActiveSurface) {
      this._playActive();
    }
  }

  appendEntries(moreEntries) {
    if (!this.trackEl || !Array.isArray(moreEntries) || moreEntries.length === 0) return;
    const startIdx = this.entries.length;
    moreEntries.forEach((entry, offset) => {
      const idx = startIdx + offset;
      this.entries.push(entry);
      const slideEl = this._buildSlideShell(entry, idx);
      this.slideEls.push(slideEl);
      this.trackEl.appendChild(slideEl);
    });
    this._syncWindow(this.activeIndex);
  }

  activate() {
    this.isActiveSurface = true;
    window.addEventListener('keydown', this._onKeyDown);
    if (this.entries.length > 0) {
      this._syncWindow(this.activeIndex);
      this._playActive();
    }
  }

  deactivate() {
    this.isActiveSurface = false;
    window.removeEventListener('keydown', this._onKeyDown);
    this.pauseAll();
  }

  pauseAll() {
    for (const [idx, rec] of this.mountedVideos.entries()) {
      this._stopBlurLoop(rec);
      if (rec.videoEl && !rec.videoEl.paused) {
        rec.videoEl.pause();
      }
      const slideEl = this.slideEls[idx];
      if (slideEl) slideEl.classList.remove('is-paused');
    }
  }

  destroyVideos() {
    if (this.scrollTimer) {
      clearTimeout(this.scrollTimer);
      this.scrollTimer = null;
    }
    for (const idx of Array.from(this.mountedVideos.keys())) {
      this._unmountSlideMedia(idx);
    }
    this.mountedVideos.clear();
  }

  goToIndex(nextIndex, smooth = true) {
    if (!this.trackEl || this.entries.length === 0) return;
    const clamped = Math.max(0, Math.min(this.entries.length - 1, nextIndex));
    const slideH = this.trackEl.clientHeight || this.containerEl.clientHeight || 1;
    this.trackEl.scrollTo({
      top: clamped * slideH,
      behavior: smooth ? 'smooth' : 'auto',
    });
    if (clamped !== this.activeIndex) {
      this._setActiveIndex(clamped);
    }
  }

  _renderEmpty(message) {
    this.trackEl = null;
    this.containerEl.innerHTML = `
      <div class="feed-empty-state">
        <div class="feed-empty-card">
          <img src="./assets/platodoom_logo.png" alt="PLATODOOM" class="feed-empty-logo" />
          <div class="feed-empty-lcd">${escapeHtml(message)}</div>
          <button type="button" class="feed-empty-cta" data-action="empty-create">+ CREATE FIRST CLIP</button>
        </div>
      </div>
    `;
    const btn = this.containerEl.querySelector('[data-action="empty-create"]');
    if (btn && this.onOpenCreate) {
      btn.addEventListener('click', () => this.onOpenCreate());
    }
  }

  _buildSlideShell(entry, idx) {
    const slide = document.createElement('article');
    slide.className = 'feed-slide';
    slide.dataset.index = String(idx);
    slide.dataset.videoId = entry.video_id;
    slide.dataset.aspect = entry.is_landscape ? '16:9' : '9:16';

    const channelLabel = formatChannelPillLabel(entry);
    const attr = formatCreatorAttribution(entry);
    const creatorHtml = attr.clickable
      ? `<button type="button" class="lcd-creator-line lcd-creator-btn" data-action="open-profile" data-handle="${escapeHtml(attr.handle)}" title="View ${escapeHtml(attr.label)} profile">${escapeHtml(attr.label)}</button>`
      : `<span class="lcd-creator-line${attr.isAnonymous ? ' is-anonymous' : ''}">${escapeHtml(attr.label)}</span>`;
    const cleanTitle = resolveCleanDisplayTitle(entry.title, entry.video_id);
    const rawDesc = String(entry.description || '').trim();
    const descLabel = rawDesc || 'No description available';
    const isMuted = Boolean(this.store.getState().muted);

    slide.innerHTML = `
      <div class="slide-media-slot" style="position:absolute;inset:0;overflow:hidden;display:flex;align-items:center;justify-content:center;">
        ${
          entry.poster_url
            ? `<img class="slide-poster-placeholder ${entry.is_landscape ? 'is-landscape' : ''}" src="${escapeHtml(entry.poster_url)}" alt="" loading="lazy" />`
            : ''
        }
      </div>
      <div class="slide-pause-badge" aria-hidden="true">${PLAY_SVG}</div>
      <div class="feed-hud-overlay">
        <div class="lcd-hud-strip">
          <div class="lcd-well">
            <div class="lcd-meta-top">
              <button type="button" class="lcd-channel-jump" data-action="jump-channel" title="Open channel feed">
                ${escapeHtml(channelLabel)}
              </button>
              ${creatorHtml}
            </div>
            ${cleanTitle ? `<p class="lcd-title-line">${escapeHtml(cleanTitle)}</p>` : ''}
            <p class="lcd-description-line${rawDesc ? '' : ' is-fallback'}">${escapeHtml(descLabel)}</p>
          </div>
        </div>
        <div class="feed-side-controls">
          <div class="hw-round-wrap">
            <button
              type="button"
              class="hw-round-btn ${isMuted ? '' : 'is-unmuted'}"
              data-action="toggle-mute"
              aria-label="${isMuted ? 'Unmute video' : 'Mute video'}"
              aria-pressed="${String(!isMuted)}"
            >
              ${isMuted ? SPEAKER_MUTED_SVG : SPEAKER_ON_SVG}
            </button>
            <span class="hw-round-label" data-role="mute-label">${isMuted ? 'MUTE' : 'SOUND'}</span>
          </div>
          <div class="hw-round-wrap">
            <button type="button" class="hw-round-btn" data-action="share" aria-label="Copy share link">
              ${SHARE_SVG}
            </button>
            <span class="hw-round-label">SHARE</span>
          </div>
        </div>
      </div>
    `;

    // Tap media area to pause/resume
    slide.addEventListener('click', (ev) => {
      if (ev.target.closest('button')) return;
      if (idx !== this.activeIndex) return;
      this._togglePlayPause(idx);
    });

    const jumpBtn = slide.querySelector('[data-action="jump-channel"]');
    if (jumpBtn) {
      jumpBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        if ((this.mode === 'random' || this.mode === 'profile') && this.onChannelJump) {
          this.onChannelJump(entry.channel_id);
        }
      });
    }

    const profileBtn = slide.querySelector('[data-action="open-profile"]');
    if (profileBtn) {
      profileBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        this.pauseAll();
        if (this.onProfileOpen && attr.handle) {
          this.onProfileOpen(attr.handle);
        }
      });
    }

    const muteBtn = slide.querySelector('[data-action="toggle-mute"]');
    if (muteBtn) {
      muteBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        const nextMuted = !this.store.getState().muted;
        this.store.setState({ muted: nextMuted });
        const rec = this.mountedVideos.get(this.activeIndex);
        if (rec && rec.videoEl) {
          rec.videoEl.muted = nextMuted;
          if (!nextMuted && rec.videoEl.paused && this.isActiveSurface) {
            rec.videoEl.play().catch(() => {});
          }
        }
      });
    }

    const shareBtn = slide.querySelector('[data-action="share"]');
    if (shareBtn) {
      shareBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        this._shareVideo(entry);
      });
    }

    return slide;
  }

  _syncWindow(centerIdx) {
    const keep = new Set([centerIdx - 1, centerIdx, centerIdx + 1]);

    // Strictly unmount anything outside [centerIdx - 1, centerIdx + 1] (enforces <= 3 decoders!)
    for (const mountedIdx of Array.from(this.mountedVideos.keys())) {
      if (!keep.has(mountedIdx)) {
        this._unmountSlideMedia(mountedIdx);
      }
    }

    for (const idx of [centerIdx, centerIdx + 1, centerIdx - 1]) {
      if (idx >= 0 && idx < this.entries.length && !this.mountedVideos.has(idx)) {
        this._mountSlideMedia(idx);
      }
    }

    // Random Feed infinite non-repeating cycle extension when nearing the end
    if (this.mode === 'random' && this.onNearEnd && this.entries.length > 1 && centerIdx >= this.entries.length - 2) {
      this.onNearEnd(this.entries[this.entries.length - 1]?.video_id || null);
    }
  }

  _mountSlideMedia(idx) {
    const slideEl = this.slideEls[idx];
    const entry = this.entries[idx];
    if (!slideEl || !entry) return;
    const slot = slideEl.querySelector('.slide-media-slot');
    if (!slot) return;

    slot.innerHTML = '';
    const isMuted = Boolean(this.store.getState().muted);
    const videoEl = document.createElement('video');
    videoEl.playsInline = true;
    videoEl.setAttribute('playsinline', '');
    videoEl.setAttribute('webkit-playsinline', '');
    videoEl.loop = true;
    videoEl.muted = isMuted;
    videoEl.preload = idx === this.activeIndex ? 'auto' : 'metadata';
    if (entry.poster_url) {
      videoEl.poster = entry.poster_url;
    }

    let bgCanvasEl = null;
    let bgCtx = null;

    if (entry.is_landscape) {
      // Strictly slide-scoped 16:9 blurred background: instant poster + lightweight 160x90 rAF canvas mirror
      videoEl.crossOrigin = 'anonymous';
      videoEl.className = 'slide-media-16x9';

      if (entry.poster_url) {
        const bgImg = document.createElement('img');
        bgImg.className = 'slide-bg-blur slide-bg-poster';
        bgImg.src = entry.poster_url;
        bgImg.alt = '';
        bgImg.setAttribute('aria-hidden', 'true');
        slot.appendChild(bgImg);
      }

      bgCanvasEl = document.createElement('canvas');
      bgCanvasEl.className = 'slide-bg-blur slide-bg-canvas';
      bgCanvasEl.width = 160;
      bgCanvasEl.height = 90;
      bgCanvasEl.setAttribute('aria-hidden', 'true');
      slot.appendChild(bgCanvasEl);
      bgCtx = bgCanvasEl.getContext('2d', { alpha: false });

      const fgStage = document.createElement('div');
      fgStage.className = 'slide-media-16x9-stage';
      fgStage.appendChild(videoEl);
      slot.appendChild(fgStage);
    } else {
      // Native 9:16 portrait — zero blur layers mounted
      videoEl.className = 'slide-media-9x16';
      slot.appendChild(videoEl);
    }

    videoEl.src = entry.video_url;

    const rec = {
      videoEl,
      bgCanvasEl,
      bgCtx,
      rafId: null,
      lastDrawTs: 0,
      tainted: false,
      corsRetried: false,
    };

    videoEl.addEventListener('error', () => {
      // If a CORS-enabled 16:9 video failed due to missing CORS header, retry once without crossOrigin
      if (entry.is_landscape && videoEl.crossOrigin && !rec.corsRetried) {
        rec.corsRetried = true;
        rec.tainted = true;
        videoEl.removeAttribute('crossorigin');
        videoEl.src = entry.video_url;
        videoEl.load();
        if (idx === this.activeIndex && this.isActiveSurface) {
          videoEl.play().catch(() => {});
        }
        return;
      }
      this._handleBrokenMedia(idx, entry);
    });

    videoEl.addEventListener('play', () => {
      slideEl.classList.remove('is-paused');
      if (entry.is_landscape && idx === this.activeIndex) {
        this._startBlurLoop(rec);
      }
    });

    videoEl.addEventListener('pause', () => {
      this._stopBlurLoop(rec);
    });

    this.mountedVideos.set(idx, rec);
  }

  _unmountSlideMedia(idx) {
    const rec = this.mountedVideos.get(idx);
    if (!rec) return;
    this._stopBlurLoop(rec);
    if (rec.videoEl) {
      try {
        rec.videoEl.pause();
        rec.videoEl.removeAttribute('src');
        rec.videoEl.load();
      } catch {
        // Ignore teardown errors
      }
    }
    this.mountedVideos.delete(idx);

    const slideEl = this.slideEls[idx];
    const entry = this.entries[idx];
    if (slideEl && entry) {
      const slot = slideEl.querySelector('.slide-media-slot');
      if (slot) {
        slot.innerHTML = entry.poster_url
          ? `<img class="slide-poster-placeholder ${entry.is_landscape ? 'is-landscape' : ''}" src="${escapeHtml(entry.poster_url)}" alt="" loading="lazy" />`
          : '';
      }
      slideEl.classList.remove('is-paused');
    }
  }

  _startBlurLoop(rec) {
    if (!rec || !rec.bgCanvasEl || !rec.bgCtx || rec.tainted) return;
    if (rec.rafId !== null) return;

    const drawFrame = (ts) => {
      if (!rec.videoEl || rec.videoEl.paused || rec.videoEl.ended || rec.tainted) {
        rec.rafId = null;
        return;
      }
      // ~18 fps mirror keeps CPU tiny while matching foreground motion smoothly
      if (ts - rec.lastDrawTs >= 55 && rec.videoEl.readyState >= 2) {
        rec.lastDrawTs = ts;
        try {
          rec.bgCtx.drawImage(rec.videoEl, 0, 0, rec.bgCanvasEl.width, rec.bgCanvasEl.height);
          if (!rec.bgCanvasEl.classList.contains('is-ready')) {
            rec.bgCanvasEl.classList.add('is-ready');
          }
        } catch {
          // Graceful fallback to blurred poster image if canvas tainting occurs
          rec.tainted = true;
          rec.bgCanvasEl.classList.remove('is-ready');
          rec.rafId = null;
          return;
        }
      }
      rec.rafId = requestAnimationFrame(drawFrame);
    };

    rec.rafId = requestAnimationFrame(drawFrame);
  }

  _stopBlurLoop(rec) {
    if (rec && rec.rafId !== null) {
      cancelAnimationFrame(rec.rafId);
      rec.rafId = null;
    }
  }

  _playActive() {
    if (!this.isActiveSurface) return;
    const isMuted = Boolean(this.store.getState().muted);

    for (const [idx, rec] of this.mountedVideos.entries()) {
      if (idx !== this.activeIndex) {
        this._stopBlurLoop(rec);
        if (rec.videoEl && !rec.videoEl.paused) {
          rec.videoEl.pause();
        }
      }
    }

    const activeRec = this.mountedVideos.get(this.activeIndex);
    if (!activeRec || !activeRec.videoEl) return;
    const vid = activeRec.videoEl;
    vid.muted = isMuted;
    const p = vid.play();
    if (p && typeof p.catch === 'function') {
      p.catch((err) => {
        if (!vid.muted && err && err.name === 'NotAllowedError') {
          // Browser autoplay policy requires initial mute; honor cleanly and update HUD
          vid.muted = true;
          this.store.setState({ muted: true });
          vid.play().catch(() => {});
        }
      });
    }
  }

  _togglePlayPause(idx) {
    const rec = this.mountedVideos.get(idx);
    const slideEl = this.slideEls[idx];
    if (!rec || !rec.videoEl || !slideEl) return;
    if (rec.videoEl.paused) {
      slideEl.classList.remove('is-paused');
      rec.videoEl.play().catch(() => {});
    } else {
      rec.videoEl.pause();
      slideEl.classList.add('is-paused');
    }
  }

  _handleBrokenMedia(idx, entry) {
    if (this.brokenVideoIds.has(entry.video_id)) return;
    this.brokenVideoIds.add(entry.video_id);
    if (idx !== this.activeIndex || !this.isActiveSurface) return;

    const nextIdx = this.entries.findIndex((e, i) => i > idx && !this.brokenVideoIds.has(e.video_id));
    if (nextIdx >= 0) {
      if (this.onToast) this.onToast('CLIP UNAVAILABLE — SKIPPING TO NEXT');
      this.goToIndex(nextIdx, true);
    } else {
      const prevIdx = this.entries.findIndex((e, i) => i < idx && !this.brokenVideoIds.has(e.video_id));
      if (prevIdx >= 0) {
        if (this.onToast) this.onToast('CLIP UNAVAILABLE — RETURNING TO AVAILABLE CLIP');
        this.goToIndex(prevIdx, true);
      }
    }
  }

  _setActiveIndex(idx) {
    if (idx === this.activeIndex) return;
    this.activeIndex = idx;
    this._syncWindow(idx);
    this._playActive();
  }

  _onScroll() {
    if (!this.trackEl || this.entries.length === 0) return;
    const h = this.trackEl.clientHeight;
    if (h <= 0) return;
    const idx = Math.max(0, Math.min(this.entries.length - 1, Math.round(this.trackEl.scrollTop / h)));
    if (idx !== this.activeIndex) {
      this._setActiveIndex(idx);
    }
    if (this.scrollTimer) clearTimeout(this.scrollTimer);
    this.scrollTimer = setTimeout(() => {
      if (!this.trackEl) return;
      const settled = Math.max(0, Math.min(this.entries.length - 1, Math.round(this.trackEl.scrollTop / h)));
      if (settled !== this.activeIndex) {
        this._setActiveIndex(settled);
      }
    }, 90);
  }

  _onKeyDown(ev) {
    if (!this.isActiveSurface) return;
    const tag = String(ev.target?.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
    if (ev.key === 'ArrowDown' || ev.key === 'PageDown') {
      ev.preventDefault();
      this.goToIndex(this.activeIndex + 1, true);
    } else if (ev.key === 'ArrowUp' || ev.key === 'PageUp') {
      ev.preventDefault();
      this.goToIndex(this.activeIndex - 1, true);
    } else if (ev.key === ' ') {
      ev.preventDefault();
      this._togglePlayPause(this.activeIndex);
    }
  }

  _syncMuteUi() {
    const isMuted = Boolean(this.store.getState().muted);
    for (const slideEl of this.slideEls) {
      const btn = slideEl.querySelector('[data-action="toggle-mute"]');
      const lbl = slideEl.querySelector('[data-role="mute-label"]');
      if (btn) {
        btn.classList.toggle('is-unmuted', !isMuted);
        btn.setAttribute('aria-label', isMuted ? 'Unmute video' : 'Mute video');
        btn.setAttribute('aria-pressed', String(!isMuted));
        btn.innerHTML = isMuted ? SPEAKER_MUTED_SVG : SPEAKER_ON_SVG;
      }
      if (lbl) {
        lbl.textContent = isMuted ? 'MUTE' : 'SOUND';
      }
    }
    for (const rec of this.mountedVideos.values()) {
      if (rec.videoEl) rec.videoEl.muted = isMuted;
    }
  }

  async _shareVideo(entry) {
    const url = new URL(window.location.href);
    url.searchParams.delete('u');
    url.searchParams.delete('tab');
    url.searchParams.set('v', entry.video_id);
    if (this.mode === 'channel') {
      url.searchParams.set('ch', entry.channel_id);
    } else {
      url.searchParams.delete('ch');
    }
    const shareStr = url.toString();

    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        await navigator.clipboard.writeText(shareStr);
      } else {
        const tmp = document.createElement('input');
        tmp.value = shareStr;
        document.body.appendChild(tmp);
        tmp.select();
        document.execCommand('copy');
        tmp.remove();
      }
      if (this.onToast) this.onToast('LINK COPIED');
    } catch {
      if (this.onToast) this.onToast('SHARE READY: ' + entry.video_id);
    }
  }
}
