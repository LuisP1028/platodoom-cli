/**
 * PLATODOOM Spec 005 — Channels Directory View Controller
 *
 * Renders collectible brushed-pewter media-cartridge channel cards with corner rivets,
 * glowing phosphor-cyan vertical LED tubes, and recessed 16:9 poster viewports.
 */

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export class ChannelsViewController {
  constructor(rootEl, { store, onSelectChannel, onOpenCreate }) {
    this.rootEl = rootEl;
    this.store = store;
    this.onSelectChannel = onSelectChannel;
    this.onOpenCreate = onOpenCreate;
  }

  render(channels) {
    const list = Array.isArray(channels) ? channels : [];
    if (list.length === 0) {
      this.rootEl.innerHTML = `
        <div class="channels-empty-slate">
          <div>NO ACTIVE CHANNELS PUBLISHED IN CATALOG YET.</div>
          <button type="button" class="feed-empty-cta" data-action="channels-create">+ CREATE FIRST CLIP</button>
        </div>
      `;
      const btn = this.rootEl.querySelector('[data-action="channels-create"]');
      if (btn && this.onOpenCreate) btn.addEventListener('click', () => this.onOpenCreate());
      return;
    }

    const wrap = document.createElement('div');
    wrap.className = 'channels-list';

    for (const ch of list) {
      const card = document.createElement('button');
      card.type = 'button';
      card.className = 'channel-cartridge';
      card.dataset.channelId = ch.channel_id;
      const countText = `${ch.video_count} ${ch.video_count === 1 ? 'CLIP' : 'CLIPS'}`;

      card.innerHTML = `
        <span class="rivet tl" aria-hidden="true"></span>
        <span class="rivet tr" aria-hidden="true"></span>
        <span class="rivet bl" aria-hidden="true"></span>
        <span class="rivet br" aria-hidden="true"></span>
        <span class="cartridge-led" aria-hidden="true"></span>
        <div class="cartridge-head">
          <h2 class="cartridge-title">${escapeHtml(ch.display_title || ch.channel_id)}</h2>
          <span class="cartridge-count">${escapeHtml(countText)}</span>
        </div>
        <p class="cartridge-vibe">${escapeHtml(ch.description || 'Curated vertical video channel')}</p>
        <div class="cartridge-viewport">
          ${
            ch.poster_url
              ? `<img class="cartridge-poster" src="${escapeHtml(ch.poster_url)}" alt="${escapeHtml(ch.display_title)} preview" loading="lazy" />`
              : `<div class="cartridge-empty-poster">NO CLIPS YET // TAP TO INSPECT</div>`
          }
        </div>
      `;

      card.addEventListener('click', () => {
        if (this.onSelectChannel) this.onSelectChannel(ch.channel_id);
      });
      wrap.appendChild(card);
    }

    this.rootEl.innerHTML = '';
    this.rootEl.appendChild(wrap);
  }
}
