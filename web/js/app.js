/**
 * PLATODOOM WORLD FS-039 — Main Application Bootstrapper
 *
 * Orchestrates:
 *   - Parallel non-blocking boot at t=0: direct GCS catalog + /api/web/health + /api/web/auth/me
 *   - Persistent 4-tab hardware bottom dock ([FEED | + CREATE | CHANNELS | PROFILE])
 *   - Strictly <= 3 global <video> decoders across randomPlayer, channelPlayer, and profilePlayer
 *   - Deep-link routing (?u=<handle>, ?ch=<channel_id>, ?v=<video_id>, ?tab=profile|create|channels)
 *     and history pushState/popstate preserving runtime override params
 */

import { resolvePublicConfig } from '../config.js';
import { createStore } from './state.js';
import { fetchPublicCatalog, buildShuffledDeck, buildChannelDirectory } from './gcs-feed.js';
import { createApiClient } from './api-client.js';
import { FeedPlayerController } from './player.js';
import { ChannelsViewController } from './channels-view.js';
import { CreateDeckController } from './create-deck.js';
import { ProfileViewController } from './profile-view.js';

const config = resolvePublicConfig();
const apiClient = createApiClient(config);

const store = createStore({
  activeTab: 'feed', // 'feed' | 'create' | 'channels' | 'profile'
  activeChannelId: null, // null = directory, string = channel feed
  muted: true,
  catalog: { entries: [], channels: {}, updated_at: null, empty: true },
  backendHealth: {
    ok: false,
    online: false,
    status: 'checking',
    google_auth_enabled: false,
    anon_render_limit: 1,
    anon_render_window_sec: 86400,
  },
  backendChannels: [],
  auth: {
    status: 'checking', // 'checking' | 'authenticated' | 'anonymous' | 'offline'
    authenticated: false,
    user: null,
    error: '',
  },
  quota: null,
  viewingProfileHandle: null,
  profileFeedActive: false,
  previousSurface: {
    tab: 'feed',
    channelId: null,
  },
});

const els = {
  splash: document.getElementById('splash-overlay'),
  splashLcd: document.getElementById('splash-lcd'),
  toast: document.getElementById('lcd-toast'),
  viewFeed: document.getElementById('view-feed'),
  viewCreate: document.getElementById('view-create'),
  viewChannels: document.getElementById('view-channels'),
  viewProfile: document.getElementById('view-profile'),
  channelsDirectoryPanel: document.getElementById('channels-directory-panel'),
  channelFeedPanel: document.getElementById('channel-feed-panel'),
  profileMainPanel: document.getElementById('profile-main-panel'),
  profileFeedPanel: document.getElementById('profile-feed-panel'),
  profileLintelTitle: document.getElementById('profile-lintel-title'),
  btnBackChannels: document.getElementById('btn-back-channels'),
  btnBackProfile: document.getElementById('btn-back-profile'),
  randomFeedStage: document.getElementById('random-feed-stage'),
  channelFeedStage: document.getElementById('channel-feed-stage'),
  profileFeedStage: document.getElementById('profile-feed-stage'),
  channelsDirectoryRoot: document.getElementById('channels-directory-root'),
  createDeckRoot: document.getElementById('create-deck-root'),
  profileViewRoot: document.getElementById('profile-view-root'),
  dockFeed: document.getElementById('dock-btn-feed'),
  dockCreate: document.getElementById('dock-btn-create'),
  dockChannels: document.getElementById('dock-btn-channels'),
  dockProfile: document.getElementById('dock-btn-profile'),
};

function parseRouteFromSearch(searchStr) {
  const params = new URLSearchParams(searchStr || '');
  const rawU = String(params.get('u') || '').trim().replace(/^@+/, '').toLowerCase();
  const rawCh = String(params.get('ch') || '').trim().toLowerCase();
  const rawV = String(params.get('v') || '').trim();
  const rawTab = String(params.get('tab') || '').trim().toLowerCase();
  return {
    u: rawU || null,
    ch: rawCh || null,
    v: rawV || null,
    tab: ['feed', 'create', 'channels', 'profile'].includes(rawTab) ? rawTab : null,
  };
}

function buildRouteUrl({ u = null, ch = null, v = null, tab = null } = {}) {
  const url = new URL(window.location.href);
  url.searchParams.delete('u');
  url.searchParams.delete('ch');
  url.searchParams.delete('v');
  url.searchParams.delete('tab');
  if (u) url.searchParams.set('u', u);
  if (ch) url.searchParams.set('ch', ch);
  if (v) url.searchParams.set('v', v);
  if (tab && tab !== 'feed') url.searchParams.set('tab', tab);
  return url.toString();
}

function syncBrowserUrl(routeSpec, { mode = 'push' } = {}) {
  if (mode === 'none' || typeof window === 'undefined' || !window.history) return;
  const target = buildRouteUrl(routeSpec);
  if (target === window.location.href) return;
  try {
    if (mode === 'replace') {
      window.history.replaceState({ route: routeSpec }, '', target);
    } else {
      window.history.pushState({ route: routeSpec }, '', target);
    }
  } catch {
    // Ignore restricted history state environments
  }
}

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
  onChannelJump: (channelId) => openChannelFeed(channelId, { historyMode: 'push' }),
  onProfileOpen: (handle) => openPublicProfile(handle, { historyMode: 'push' }),
  onOpenCreate: () => switchTab('create', { historyMode: 'push' }),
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
  onProfileOpen: (handle) => openPublicProfile(handle, { historyMode: 'push' }),
  onOpenCreate: () => switchTab('create', { historyMode: 'push' }),
  onToast: showToast,
});

const profilePlayer = new FeedPlayerController(els.profileFeedStage, {
  store,
  mode: 'profile',
  onChannelJump: (channelId) => openChannelFeed(channelId, { historyMode: 'push' }),
  onProfileOpen: (handle) => {
    const clean = String(handle || '').trim().toLowerCase();
    const curViewing = store.getState().viewingProfileHandle;
    if (curViewing && clean === curViewing) {
      closeProfileFeed();
      return;
    }
    openPublicProfile(clean, { historyMode: 'push' });
  },
  onOpenCreate: () => switchTab('create', { historyMode: 'push' }),
  onToast: showToast,
});

const channelsView = new ChannelsViewController(els.channelsDirectoryRoot, {
  store,
  onSelectChannel: (channelId) => openChannelFeed(channelId, { historyMode: 'push' }),
  onOpenCreate: () => switchTab('create', { historyMode: 'push' }),
});

const createDeck = new CreateDeckController(els.createDeckRoot, {
  apiClient,
  config,
  store,
  onToast: showToast,
  onOpenProfile: ({ fromCreate = false, focusSection = '' } = {}) => {
    switchTab('profile', { historyMode: 'push', fromCreate, focusSection });
  },
  onAuthRefresh: () => refreshAuthSession(),
  onWatchVideo: async (outputs) => {
    await refreshCatalog({ focusVideoId: outputs?.video_id || null, focusChannelId: outputs?.channel_id || null });
  },
});

const profileView = new ProfileViewController(els.profileViewRoot, {
  lintelTitleEl: els.profileLintelTitle,
  apiClient,
  config,
  store,
  onToast: showToast,
  onAuthSuccess: (user) => handleAuthSuccess(user),
  onAuthCleared: () => handleAuthCleared(),
  onOpenProfileFeed: (entries, startVideoId) => openProfileFeed(entries, startVideoId),
  onBackFromPublicProfile: () => closePublicProfile(),
  onOpenCreate: () => switchTab('create', { historyMode: 'push' }),
  onOpenFeed: () => switchTab('feed', { historyMode: 'push' }),
  onOpenMyDashboard: () => switchTab('profile', { historyMode: 'push' }),
  onCatalogRefresh: () => refreshCatalog({ preserveSurface: true }),
  onAuthRefresh: () => refreshAuthSession(),
});

function refreshChannelsDirectoryUi() {
  const { catalog, backendChannels } = store.getState();
  const dir = buildChannelDirectory(catalog, backendChannels, config);
  channelsView.render(dir);
  return dir;
}

function updateDockUi() {
  const { activeTab, activeChannelId, auth } = store.getState();
  const feedActive = activeTab === 'feed' || (activeTab === 'channels' && Boolean(activeChannelId));
  const channelsActive = activeTab === 'channels' && !activeChannelId;
  const createActive = activeTab === 'create';
  const profileActive = activeTab === 'profile';
  const isAuthenticated = Boolean(auth?.authenticated);

  els.dockFeed.classList.toggle('is-active', feedActive);
  els.dockFeed.setAttribute('aria-pressed', String(feedActive));

  els.dockCreate.classList.toggle('is-active', createActive);
  els.dockCreate.setAttribute('aria-pressed', String(createActive));

  els.dockChannels.classList.toggle('is-active', channelsActive);
  els.dockChannels.setAttribute('aria-pressed', String(channelsActive));

  if (els.dockProfile) {
    els.dockProfile.classList.toggle('is-active', profileActive);
    els.dockProfile.classList.toggle('is-authenticated', isAuthenticated);
    els.dockProfile.setAttribute('aria-pressed', String(profileActive));
  }
}

async function refreshAuthSession() {
  try {
    const res = await apiClient.fetchMe();
    const authenticated = Boolean(res?.authenticated && res?.user);
    store.setState({
      auth: {
        status: authenticated ? 'authenticated' : 'anonymous',
        authenticated,
        user: authenticated ? res.user : null,
        error: '',
      },
      quota: res?.quota || null,
    });
  } catch (err) {
    const curAuth = store.getState().auth;
    if (err && err.offline) {
      store.setState({
        auth: {
          status: 'offline',
          authenticated: false,
          user: null,
          error: err.message || 'Account server temporarily offline.',
        },
      });
    } else if (curAuth.status === 'checking') {
      store.setState({
        auth: {
          status: 'anonymous',
          authenticated: false,
          user: null,
          error: '',
        },
      });
    }
  }
  updateDockUi();
}

async function handleAuthSuccess(user) {
  store.setState({
    auth: {
      status: 'authenticated',
      authenticated: true,
      user: user || null,
      error: '',
    },
  });
  updateDockUi();
  await refreshAuthSession();
}

async function handleAuthCleared() {
  store.setState({
    auth: {
      status: 'anonymous',
      authenticated: false,
      user: null,
      error: '',
    },
  });
  updateDockUi();
  await refreshAuthSession();
}

function deactivateAllPlayers({ destroyRandom = false, destroyChannel = true, destroyProfile = true } = {}) {
  randomPlayer.deactivate();
  channelPlayer.deactivate();
  profilePlayer.deactivate();
  if (destroyRandom) randomPlayer.destroyVideos();
  if (destroyChannel) channelPlayer.destroyVideos();
  if (destroyProfile) profilePlayer.destroyVideos();
}

function switchTab(
  nextTab,
  { historyMode = 'push', fromCreate = false, focusSection = '' } = {}
) {
  const prev = store.getState();
  if (prev.activeTab === 'create' && nextTab !== 'create') {
    createDeck.stopAudioAudition();
  }

  deactivateAllPlayers({ destroyRandom: false, destroyChannel: true, destroyProfile: true });
  if (nextTab !== 'profile') {
    profileView.setVisible(false);
  }

  els.viewFeed.hidden = nextTab !== 'feed';
  els.viewCreate.hidden = nextTab !== 'create';
  els.viewChannels.hidden = nextTab !== 'channels';
  els.viewProfile.hidden = nextTab !== 'profile';

  if (nextTab === 'feed') {
    store.setState({
      activeTab: 'feed',
      activeChannelId: null,
      viewingProfileHandle: null,
      profileFeedActive: false,
    });
    syncBrowserUrl({}, { mode: historyMode });
    randomPlayer.activate();
  } else if (nextTab === 'create') {
    store.setState({
      activeTab: 'create',
      activeChannelId: null,
      viewingProfileHandle: null,
      profileFeedActive: false,
    });
    syncBrowserUrl({ tab: 'create' }, { mode: historyMode });
    createDeck.open();
  } else if (nextTab === 'channels') {
    store.setState({
      activeTab: 'channels',
      activeChannelId: null,
      viewingProfileHandle: null,
      profileFeedActive: false,
    });
    els.channelsDirectoryPanel.hidden = false;
    els.channelFeedPanel.hidden = true;
    syncBrowserUrl({ tab: 'channels' }, { mode: historyMode });
    refreshChannelsDirectoryUi();
  } else if (nextTab === 'profile') {
    store.setState({
      activeTab: 'profile',
      activeChannelId: null,
      viewingProfileHandle: null,
      profileFeedActive: false,
    });
    els.profileMainPanel.hidden = false;
    els.profileFeedPanel.hidden = true;
    syncBrowserUrl({ tab: 'profile' }, { mode: historyMode });
    profileView.setVisible(true);
    profileView.openOwnProfile({ fromCreate, focusSection });
  }

  updateDockUi();
}

function openChannelFeed(channelId, { startVideoId = null, historyMode = 'push' } = {}) {
  const cid = String(channelId || '').trim().toLowerCase();
  if (!cid) {
    switchTab('channels', { historyMode });
    return;
  }
  createDeck.stopAudioAudition();
  profileView.setVisible(false);
  deactivateAllPlayers({ destroyRandom: true, destroyChannel: true, destroyProfile: true });

  const dir = refreshChannelsDirectoryUi();
  const ch = dir.find((item) => item.channel_id === cid);
  const chEntries = ch ? ch.entries : [];

  store.setState({
    activeTab: 'channels',
    activeChannelId: cid,
    viewingProfileHandle: null,
    profileFeedActive: false,
  });
  els.viewFeed.hidden = true;
  els.viewCreate.hidden = true;
  els.viewChannels.hidden = false;
  els.viewProfile.hidden = true;
  els.channelsDirectoryPanel.hidden = true;
  els.channelFeedPanel.hidden = false;

  syncBrowserUrl({ ch: cid, v: startVideoId }, { mode: historyMode });

  channelPlayer.setEntries(chEntries, {
    startVideoId,
    emptyMessage: `NO VISIBLE CLIPS IN ${(ch?.display_title || cid).toUpperCase()} YET.`,
  });
  channelPlayer.activate();
  updateDockUi();
}

function closeChannelFeedToDirectory() {
  channelPlayer.deactivate();
  channelPlayer.destroyVideos();
  store.setState({
    activeTab: 'channels',
    activeChannelId: null,
    viewingProfileHandle: null,
    profileFeedActive: false,
  });
  els.channelsDirectoryPanel.hidden = false;
  els.channelFeedPanel.hidden = true;
  syncBrowserUrl({ tab: 'channels' }, { mode: 'push' });
  refreshChannelsDirectoryUi();
  updateDockUi();
}

function openPublicProfile(handle, { historyMode = 'push' } = {}) {
  const cleanHandle = String(handle || '').trim().replace(/^@+/, '').toLowerCase();
  if (!cleanHandle) {
    switchTab('profile', { historyMode });
    return;
  }

  const prev = store.getState();
  const nextPreviousSurface = prev.viewingProfileHandle
    ? prev.previousSurface
    : {
        tab: prev.activeTab || 'feed',
        channelId: prev.activeChannelId || null,
      };

  if (prev.activeTab === 'create') {
    createDeck.stopAudioAudition();
  }
  deactivateAllPlayers({ destroyRandom: false, destroyChannel: true, destroyProfile: true });

  store.setState({
    activeTab: 'profile',
    activeChannelId: null,
    viewingProfileHandle: cleanHandle,
    profileFeedActive: false,
    previousSurface: nextPreviousSurface,
  });

  els.viewFeed.hidden = true;
  els.viewCreate.hidden = true;
  els.viewChannels.hidden = true;
  els.viewProfile.hidden = false;
  els.profileMainPanel.hidden = false;
  els.profileFeedPanel.hidden = true;

  syncBrowserUrl({ u: cleanHandle }, { mode: historyMode });
  profileView.setVisible(true);
  profileView.openPublicProfile(cleanHandle);
  updateDockUi();
}

function closePublicProfile() {
  const { previousSurface } = store.getState();
  const target = previousSurface || { tab: 'feed', channelId: null };
  if (target.tab === 'channels' && target.channelId) {
    openChannelFeed(target.channelId, { historyMode: 'push' });
  } else if (target.tab === 'create' || target.tab === 'channels' || target.tab === 'profile') {
    switchTab(target.tab, { historyMode: 'push' });
  } else {
    switchTab('feed', { historyMode: 'push' });
  }
}

function openProfileFeed(entries, startVideoId = null) {
  deactivateAllPlayers({ destroyRandom: true, destroyChannel: true, destroyProfile: true });
  profileView.setVisible(false);

  store.setState({ profileFeedActive: true });
  els.profileMainPanel.hidden = true;
  els.profileFeedPanel.hidden = false;

  profilePlayer.setEntries(entries, {
    startVideoId,
    emptyMessage: 'NO PUBLISHED CLIPS FOR THIS CREATOR YET.',
  });
  profilePlayer.activate();
}

function closeProfileFeed() {
  profilePlayer.deactivate();
  profilePlayer.destroyVideos();
  store.setState({ profileFeedActive: false });
  els.profileFeedPanel.hidden = true;
  els.profileMainPanel.hidden = false;
  profileView.setVisible(true);
}

async function refreshCatalog({
  focusVideoId = null,
  focusChannelId = null,
  preserveSurface = false,
} = {}) {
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

    if (preserveSurface) {
      return;
    }

    if (focusChannelId) {
      openChannelFeed(focusChannelId, { startVideoId: focusVideoId, historyMode: 'push' });
    } else if (focusVideoId) {
      switchTab('feed', { historyMode: 'push' });
    }
  } catch {
    if (!preserveSurface) {
      randomPlayer.setEntries([], {
        emptyMessage: 'COULD NOT REACH CLOUD FEED CATALOG — CHECK CONNECTION OR CREATE A CLIP.',
      });
      refreshChannelsDirectoryUi();
    }
  }
}

function applyRoute(route, { historyMode = 'none' } = {}) {
  if (route.u) {
    openPublicProfile(route.u, { historyMode });
  } else if (route.ch) {
    openChannelFeed(route.ch, { startVideoId: route.v, historyMode });
  } else if (route.tab === 'profile') {
    switchTab('profile', { historyMode });
  } else if (route.tab === 'create') {
    switchTab('create', { historyMode });
  } else if (route.tab === 'channels') {
    switchTab('channels', { historyMode });
  } else {
    switchTab('feed', { historyMode });
  }
}

async function boot() {
  els.dockFeed.addEventListener('click', () => switchTab('feed', { historyMode: 'push' }));
  els.dockCreate.addEventListener('click', () => switchTab('create', { historyMode: 'push' }));
  els.dockChannels.addEventListener('click', () => switchTab('channels', { historyMode: 'push' }));
  els.dockProfile?.addEventListener('click', () => switchTab('profile', { historyMode: 'push' }));
  els.btnBackChannels.addEventListener('click', () => closeChannelFeedToDirectory());
  els.btnBackProfile?.addEventListener('click', () => closeProfileFeed());

  window.addEventListener('popstate', () => {
    const route = parseRouteFromSearch(window.location.search);
    applyRoute(route, { historyMode: 'none' });
  });

  const initialRoute = parseRouteFromSearch(window.location.search);

  // Parallel at t=0:
  //   A) Direct GCS catalog fetch (blocks ONLY splash dismissal; zero SSH Server Mac dependency)
  //   B) Non-blocking /api/web/health + /api/web/channels
  //   C) Non-blocking /api/web/auth/me session hydration
  const catalogPromise = fetchPublicCatalog(config).catch((err) => {
    return {
      ok: false,
      entries: [],
      channels: {},
      empty: true,
      error: err?.message || 'Catalog unreachable',
    };
  });

  apiClient.checkHealth().then((health) => {
    store.setState({ backendHealth: health });
    if (health.online) {
      if (!config.explicitBucket && health.bucket && health.bucket !== config.gcsBucket) {
        config.gcsBucket = health.bucket;
        if (health.gcs_public_host) config.gcsPublicHost = health.gcs_public_host;
        if (store.getState().catalog.empty) {
          refreshCatalog({ preserveSurface: true });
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

  refreshAuthSession();

  const catalog = await catalogPromise;
  store.setState({ catalog });
  refreshChannelsDirectoryUi();

  const initialDeck = buildShuffledDeck(catalog.entries);
  if (initialRoute.v) {
    const idx = initialDeck.findIndex((e) => e.video_id === initialRoute.v);
    if (idx > 0) {
      const [item] = initialDeck.splice(idx, 1);
      initialDeck.unshift(item);
    }
  }
  randomPlayer.setEntries(initialDeck, {
    startVideoId: initialRoute.v,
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

  // Activate deep-linked route or default Random Feed
  applyRoute(initialRoute, { historyMode: 'replace' });
}

boot();
