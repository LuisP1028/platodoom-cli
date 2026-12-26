/**
 * PLATODOOM Spec 005 — SSH Server Mac Public Web API Client
 *
 * Strictly matched to the Blackboard-locked HTTP & JSON contract (`seq=#4`):
 *   - GET  /api/web/health
 *   - GET  /api/web/channels
 *   - GET  /api/web/library?channel_id=<cid>
 *   - POST /api/web/ortho/preview      (multipart: front_image, pose)
 *   - GET  /api/web/ortho/preview/<id> (image/png)
 *   - POST /api/web/ortho/approve      ({ preview_id, filename? })
 *   - POST /api/web/ortho/cancel       ({ preview_id })
 *   - POST /api/web/upload/video       (multipart: video)
 *   - POST /api/web/submit/scene       ({ channel_id, visual_refs, voice_refs, music_ref, scenario, aspect_ratio })
 *   - POST /api/web/submit/swap        ({ character_image, source_video, target_description })
 *   - GET  /api/web/jobs/<batch_job_id>
 */

export class ApiClientError extends Error {
  constructor(message, { status = 0, code = 'API_ERROR', details = null, offline = false } = {}) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = code;
    this.details = details;
    this.offline = offline;
  }
}

export function createApiClient(config) {
  function getBaseUrl() {
    return String(config.apiBaseUrl || '').trim().replace(/\/+$/, '');
  }

  function resolveUrl(path) {
    const p = String(path || '');
    if (/^https?:\/\//i.test(p)) return p;
    const base = getBaseUrl();
    if (!base) {
      throw new ApiClientError('Creation server URL is not configured.', {
        code: 'API_NOT_CONFIGURED',
        offline: true,
      });
    }
    return `${base}${p.startsWith('/') ? p : `/${p}`}`;
  }

  async function requestJson(path, { method = 'GET', body = null, headers = {}, timeoutMs = 15000 } = {}) {
    const url = resolveUrl(path);
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const fetchOpts = {
        method: String(method || 'GET').toUpperCase(),
        mode: 'cors',
        credentials: 'include',
        cache: 'no-store',
        headers: {
          'X-Platodoom-Request': '1',
          ...headers,
        },
        signal: controller.signal,
      };
      if (body instanceof FormData) {
        fetchOpts.body = body;
      } else if (body !== null && body !== undefined) {
        fetchOpts.headers['Content-Type'] = 'application/json';
        fetchOpts.body = JSON.stringify(body);
      }

      const res = await fetch(url, fetchOpts);
      let payload = null;
      const contentType = String(res.headers.get('content-type') || '');
      if (contentType.includes('application/json')) {
        try {
          payload = await res.json();
        } catch {
          payload = null;
        }
      } else {
        const text = await res.text().catch(() => '');
        payload = text ? { message: text } : null;
      }

      if (!res.ok || (payload && payload.ok === false)) {
        const code = String(payload?.error_code || payload?.code || payload?.error || `HTTP_${res.status}`);
        const msg = String(payload?.message || `Server responded with HTTP ${res.status}`);
        throw new ApiClientError(msg, {
          status: res.status,
          code,
          details: payload?.details || null,
          offline: res.status === 502 || res.status === 503 || res.status === 504,
        });
      }
      return payload || { ok: true };
    } catch (err) {
      if (err instanceof ApiClientError) throw err;
      if (err && err.name === 'AbortError') {
        throw new ApiClientError('Request timed out reaching the creation server.', {
          code: 'REQUEST_TIMEOUT',
          offline: true,
        });
      }
      throw new ApiClientError('Creation server is unreachable right now.', {
        code: 'NETWORK_OFFLINE',
        offline: true,
      });
    } finally {
      clearTimeout(timer);
    }
  }

  async function checkHealth() {
    if (!getBaseUrl()) {
      return {
        ok: false,
        online: false,
        status: 'unconfigured',
        message: 'Creation server is not connected yet — video browsing still works.',
      };
    }
    try {
      const data = await requestJson('/api/web/health', { timeoutMs: 3500 });
      return {
        ...data,
        ok: Boolean(data.ok),
        online: Boolean(data.ok),
      };
    } catch (err) {
      return {
        ok: false,
        online: false,
        status: 'offline',
        code: err.code || 'NETWORK_OFFLINE',
        message: err.message || 'Creation server is temporarily offline — video browsing still works.',
      };
    }
  }

  async function fetchChannels() {
    return requestJson('/api/web/channels', { timeoutMs: 10000 });
  }

  async function fetchLibrary(channelId = '') {
    const qs = channelId ? `?channel_id=${encodeURIComponent(channelId)}` : '';
    return requestJson(`/api/web/library${qs}`, { timeoutMs: 12000 });
  }

  async function uploadOrthoPreview(file, pose = 'standing_neutral') {
    const form = new FormData();
    form.append('front_image', file, file.name || 'selfie.jpg');
    form.append('pose', pose);
    const data = await requestJson('/api/web/ortho/preview', {
      method: 'POST',
      body: form,
      timeoutMs: 48000,
    });
    const resolvedPreviewUrl = data.preview_url
      ? `${resolveUrl(data.preview_url)}${String(data.preview_url).includes('?') ? '&' : '?'}t=${Date.now()}`
      : '';
    return {
      ...data,
      resolved_preview_url: resolvedPreviewUrl,
    };
  }

  async function approveOrthoPreview(previewId, filename = null) {
    const body = { preview_id: previewId };
    if (filename) body.filename = filename;
    return requestJson('/api/web/ortho/approve', {
      method: 'POST',
      body,
      timeoutMs: 25000,
    });
  }

  async function cancelOrthoPreview(previewId) {
    return requestJson('/api/web/ortho/cancel', {
      method: 'POST',
      body: { preview_id: previewId },
      timeoutMs: 8000,
    });
  }

  async function uploadSwapVideo(file) {
    const form = new FormData();
    form.append('video', file, file.name || 'source.mp4');
    return requestJson('/api/web/upload/video', {
      method: 'POST',
      body: form,
      timeoutMs: 90000,
    });
  }

  async function submitCustomScene({
    channel_id,
    visual_refs,
    voice_refs,
    music_ref,
    scenario,
    aspect_ratio,
    visual_style,
    render_profile,
    dialogue_mode,
    num_frames,
    creator,
    title,
    description,
  }) {
    const cleanVisuals = (Array.isArray(visual_refs) ? visual_refs : []).map((ref) => {
      const copy = { ...ref };
      const isStyle =
        String(copy.kind || '').toLowerCase() === 'style' ||
        String(copy.category || '').toLowerCase() === 'styles' ||
        String(copy.object_path || '').startsWith('refs/styles/');
      if (isStyle) {
        copy.kind = 'style';
        copy.category = 'styles';
        copy.retention_mode = 'attribute_transfer';
        copy.frame_role = 'reference';
        copy.keyframe_time_sec = null;
      } else {
        if (copy.retention_mode) {
          copy.retention_mode = String(copy.retention_mode).trim();
        }
        const role = String(copy.frame_role || 'reference').trim().toLowerCase() || 'reference';
        copy.frame_role = role;
        copy.keyframe_time_sec =
          role === 'middle_frame' &&
          copy.keyframe_time_sec !== undefined &&
          copy.keyframe_time_sec !== null &&
          copy.keyframe_time_sec !== ''
            ? Number(copy.keyframe_time_sec)
            : null;
      }
      delete copy._middleTimeTouched;
      return copy;
    });

    const cleanVoices = (Array.isArray(voice_refs) ? voice_refs : []).map((vref) => {
      const copy = { ...vref };
      delete copy.retention_mode;
      delete copy.retention_override;
      return copy;
    });

    const payload = {
      channel_id,
      visual_refs: cleanVisuals,
      voice_refs: cleanVoices,
      music_ref: music_ref || null,
      scenario: String(scenario || '').trim(),
      aspect_ratio: aspect_ratio === '16:9' ? '16:9' : '9:16',
      creator: String(creator || '').trim(),
      title: String(title || '').trim(),
      description: String(description || '').trim(),
    };
    if (visual_style !== undefined && visual_style !== null && visual_style !== '') {
      payload.visual_style = visual_style;
    }
    if (render_profile) {
      payload.render_profile = String(render_profile).trim();
    }
    if (dialogue_mode) {
      payload.dialogue_mode = String(dialogue_mode).trim();
    }
    if (num_frames !== undefined && num_frames !== null) {
      payload.num_frames = Number(num_frames);
    }

    return requestJson('/api/web/submit/scene', {
      method: 'POST',
      body: payload,
      timeoutMs: 50000,
    });
  }

  async function submitCharacterSwap({
    character_image,
    source_video,
    target_description,
    render_profile,
    creator,
    title,
    description,
  }) {
    const payload = {
      character_image,
      source_video,
      target_description: String(target_description || '').trim(),
      creator: String(creator || '').trim(),
      title: String(title || '').trim(),
      description: String(description || '').trim(),
    };
    if (render_profile) {
      payload.render_profile = String(render_profile).trim();
    }
    return requestJson('/api/web/submit/swap', {
      method: 'POST',
      body: payload,
      timeoutMs: 50000,
    });
  }

  async function pollJobStatus(batchJobId) {
    return requestJson(`/api/web/jobs/${encodeURIComponent(batchJobId)}`, {
      timeoutMs: 10000,
    });
  }

  return {
    getBaseUrl,
    resolveUrl,
    checkHealth,
    fetchChannels,
    fetchLibrary,
    uploadOrthoPreview,
    approveOrthoPreview,
    cancelOrthoPreview,
    uploadSwapVideo,
    submitCustomScene,
    submitCharacterSwap,
    pollJobStatus,
  };
}
