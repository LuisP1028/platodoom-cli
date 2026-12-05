/**
 * PLATODOOM Spec 005 — Main Application Bootstrapper
 *
 * Orchestrates:
 *   - Direct GCS public catalog boot (<= 500ms, zero SSH Server Mac dependency)
 *   - Non-blocking SSH Server Mac health check for `+ Create`
 *   - Persistent 3-tab hardware bottom dock ([FEED | + CREATE | CHANNELS])
 *   - Random Feed non-repeating Fisher-Yates shuffle + Channel Feed with top-left BACK TO CHANNELS
 *   - Deep links (?v=<video_id>, ?ch=<channel_id>, ?tab=create|channels)
 */

import { resolvePublicConfig } from '../config.js';
import { createStore } from './state.js';
import { fetchPublicCatalog, buildShuffledDeck, buildChannelDirectory } from './gcs-feed.js';
import { createApiClient } from './api-client.js';
import { FeedPlayerController } from './player.js';
import { ChannelsViewController } from './channels-view.js';
import { CreateDeckController } from './create-deck.js';

const config = resolvePublicConfig();
const apiClient = createApiClient(config);

const store = createStore({
  activeTab: 'feed', // 'feed' | 'create' | 'channels'
  activeChannelId: null, // null = directory, string = channel feed
  muted: true,
  catalog: { entries: [], channels: {}, updated_at: null, empty: true },
  backendHealth: { ok: false, online: false, status: 'checking' },
  backendChannels: [],
});

const els = {
  splash: document.getElementById('splash-overlay'),
  splashLcd: document.getElementById('splash-lcd'),
  toast: document.getElementById('lcd-toast'),
  viewFeed: document.getElementById('view-feed'),
  viewCreate: document.getElementById('view-create'),
  viewChannels: document.getElementById('view-channels'),
  channelsDirectoryPanel: document.getElementById('channels-directory-panel'),
  channelFeedPanel: document.getElementById('channel-feed-panel'),
  btnBackChannels: document.getElementById('btn-back-channels'),
  randomFeedStage: document.getElementById('random-feed-stage'),
  channelFeedStage: document.getElementById('channel-feed-stage'),
  channelsDirectoryRoot: document.getElementById('channels-directory-root'),
  createDeckRoot: document.getElementById('create-deck-root'),
  dockFeed: document.getElementById('dock-btn-feed'),
  dockCreate: document.getElementById('dock-btn-create'),
  dockChannels: document.getElementById('dock-btn-channels'),
};

let toastTimer = null;
function showToast(message, isError = false) {
  if (!els.toast) return;
  els.toast.textContent = String(message || '');
  els.toast.classList.toggle('is-error', Boolean(isError));
  els.toast.classList.add('is-visible');
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    els.toast.classList.remove('is-visible');
  }, 2600);
}

const randomPlayer = new FeedPlayerController(els.randomFeedStage, {
  store,
  mode: 'random',
  onChannelJump: (channelId) => openChannelFeed(channelId),
  onOpenCreate: () => switchTab('create'),
  onNearEnd: (lastVideoId) => {
    const visible = store.getState().catalog.entries || [];
    if (visible.length > 1) {
      randomPlayer.appendEntries(buildShuffledDeck(visible, lastVideoId));
    }
  },
  onToast: showToast,
});

const channelPlayer = new FeedPlayerController(els.channelFeedStage, {
  store,
  mode: 'channel',
  onOpenCreate: () => switchTab('create'),
  onToast: showToast,
});

const channelsView = new ChannelsViewController(els.channelsDirectoryRoot, {
  store,
  onSelectChannel: (channelId) => openChannelFeed(channelId),
  onOpenCreate: () => switchTab('create'),
});

const createDeck = new CreateDeckController(els.createDeckRoot, {
  apiClient,
  config,
  store,
  onToast: showToast,
  onWatchVideo: async (outputs) => {
    await refreshCatalog({ focusVideoId: outputs?.video_id || null, focusChannelId: outputs?.channel_id || null });
  },
});

function refreshChannelsDirectoryUi() {
  const { catalog, backendChannels } = store.getState();
  const dir = buildChannelDirectory(catalog, backendChannels, config);
  channelsView.render(dir);
  return dir;
}

function updateDockUi() {
  const { activeTab, activeChannelId } = store.getState();
  const feedActive = activeTab === 'feed' || (activeTab === 'channels' && Boolean(activeChannelId));
  const channelsActive = activeTab === 'channels' && !activeChannelId;
  const createActive = activeTab === 'create';

  els.dockFeed.classList.toggle('is-active', feedActive);
  els.dockFeed.setAttribute('aria-pressed', String(feedActive));

  els.dockCreate.classList.toggle('is-active', createActive);
  els.dockCreate.setAttribute('aria-pressed', String(createActive));

  els.dockChannels.classList.toggle('is-active', channelsActive);
  els.dockChannels.setAttribute('aria-pressed', String(channelsActive));
}

function switchTab(nextTab) {
  const prev = store.getState();
  if (prev.activeTab === 'create' && nextTab !== 'create') {
    createDeck.stopAudioAudition();
  }

  // Pause both players before switching surfaces
  randomPlayer.deactivate();
  channelPlayer.deactivate();

  if (nextTab === 'feed') {
    store.setState({ activeTab: 'feed', activeChannelId: null });
    els.viewFeed.hidden = false;
    els.viewCreate.hidden = true;
    els.viewChannels.hidden = true;
    randomPlayer.activate();
  } else if (nextTab === 'create') {
    store.setState({ activeTab: 'create', activeChannelId: null });
    els.viewFeed.hidden = true;
    els.viewCreate.hidden = false;
    els.viewChannels.hidden = true;
    createDeck.open();
  } else if (nextTab === 'channels') {
    store.setState({ activeTab: 'channels', activeChannelId: null });
    els.viewFeed.hidden = true;
    els.viewCreate.hidden = true;
    els.viewChannels.hidden = false;
    els.channelsDirectoryPanel.hidden = false;
    els.channelFeedPanel.hidden = true;
    refreshChannelsDirectoryUi();
  }

  updateDockUi();
}

function openChannelFeed(channelId, { startVideoId = null } = {}) {
  const cid = String(channelId || '').trim().toLowerCase();
  if (!cid) {
    switchTab('channels');
    return;
  }
  randomPlayer.deactivate();
  createDeck.stopAudioAudition();

  const dir = refreshChannelsDirectoryUi();
  const ch = dir.find((item) => item.channel_id === cid);
  const chEntries = ch ? ch.entries : [];

  store.setState({ activeTab: 'channels', activeChannelId: cid });
  els.viewFeed.hidden = true;
  els.viewCreate.hidden = true;
  els.viewChannels.hidden = false;
  els.channelsDirectoryPanel.hidden = true;
  els.channelFeedPanel.hidden = false;

  channelPlayer.setEntries(chEntries, {
    startVideoId,
    emptyMessage: `NO VISIBLE CLIPS IN ${(ch?.display_title || cid).toUpperCase()} YET.`,
  });
  channelPlayer.activate();
  updateDockUi();
}

function closeChannelFeedToDirectory() {
  channelPlayer.deactivate();
  store.setState({ activeTab: 'channels', activeChannelId: null });
  els.channelsDirectoryPanel.hidden = false;
  els.channelFeedPanel.hidden = true;
  refreshChannelsDirectoryUi();
  updateDockUi();
}

async function refreshCatalog({ focusVideoId = null, focusChannelId = null } = {}) {
  try {
    const catalog = await fetchPublicCatalog(config);
    store.setState({ catalog });
    refreshChannelsDirectoryUi();

    const deck = buildShuffledDeck(catalog.entries);
    if (focusVideoId) {
      const idx = deck.findIndex((e) => e.video_id === focusVideoId);
      if (idx > 0) {
        const [target] = deck.splice(idx, 1);
        deck.unshift(target);
      }
    }
    randomPlayer.setEntries(deck, { startVideoId: focusVideoId });

    if (focusChannelId) {
      openChannelFeed(focusChannelId, { startVideoId: focusVideoId });
    } else if (focusVideoId) {
      switchTab('feed');
    }
  } catch (err) {
    console.error('[platodoom:catalog] fetch failed:', err);
    randomPlayer.setEntries([], {
      emptyMessage: 'COULD NOT REACH CLOUD FEED CATALOG — CHECK CONNECTION OR CREATE A CLIP.',
    });
    refreshChannelsDirectoryUi();
  }
}

async function boot() {
  els.dockFeed.addEventListener('click', () => switchTab('feed'));
  els.dockCreate.addEventListener('click', () => switchTab('create'));
  els.dockChannels.addEventListener('click', () => switchTab('channels'));
  els.btnBackChannels.addEventListener('click', () => closeChannelFeedToDirectory());

  const params = new URLSearchParams(window.location.search);
  const deepVideo = String(params.get('v') || '').trim() || null;
  const deepChannel = String(params.get('ch') || '').trim().toLowerCase() || null;
  const deepTab = String(params.get('tab') || '').trim().toLowerCase() || null;

  // Parallel at t=0: Direct GCS catalog fetch (never blocked by SSH Server Mac) + non-blocking health probe
  const catalogPromise = fetchPublicCatalog(config).catch((err) => {
    console.warn('[platodoom:boot] direct GCS catalog error:', err);
    return { ok: false, entries: [], channels: {}, empty: true, error: err?.message || 'Catalog unreachable' };
  });

  apiClient.checkHealth().then((health) => {
    store.setState({ backendHealth: health });
    if (health.online) {
      if (!config.explicitBucket && health.bucket && health.bucket !== config.gcsBucket) {
        config.gcsBucket = health.bucket;
        if (health.gcs_public_host) config.gcsPublicHost = health.gcs_public_host;
        if (store.getState().catalog.empty) {
          refreshCatalog();
        }
      }
      apiClient
        .fetchChannels()
        .then((chRes) => {
          if (Array.isArray(chRes?.channels)) {
            store.setState({ backendChannels: chRes.channels });
            refreshChannelsDirectoryUi();
          }
        })
        .catch(() => {});
    }
  });

  const catalog = await catalogPromise;
  store.setState({ catalog });
  refreshChannelsDirectoryUi();

  const initialDeck = buildShuffledDeck(catalog.entries);
  if (deepVideo) {
    const idx = initialDeck.findIndex((e) => e.video_id === deepVideo);
    if (idx > 0) {
      const [item] = initialDeck.splice(idx, 1);
      initialDeck.unshift(item);
    }
  }
  randomPlayer.setEntries(initialDeck, {
    startVideoId: deepVideo,
    emptyMessage: catalog.error
      ? 'CLOUD FEED CATALOG UNAVAILABLE RIGHT NOW — TRY REFRESHING OR TAP + CREATE.'
      : 'NO VIDEOS PUBLISHED YET — TAP + CREATE TO LAUNCH THE FIRST CLIP.',
  });

  // Hide boot splash smoothly
  if (els.splash) {
    els.splash.classList.add('is-hidden');
    setTimeout(() => {
      if (els.splash) els.splash.hidden = true;
    }, 280);
  }

  // Restore deep link or land on Left Tab (Random Feed)
  if (deepChannel) {
    openChannelFeed(deepChannel, { startVideoId: deepVideo });
  } else if (deepTab === 'create') {
    switchTab('create');
  } else if (deepTab === 'channels') {
    switchTab('channels');
  } else {
    switchTab('feed');
  }
}

boot();
