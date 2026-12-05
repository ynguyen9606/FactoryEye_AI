(() => {
  const input = document.getElementById('videoInput');
  const zone = document.getElementById('videoDropZone');
  const placeholder = document.getElementById('videoPlaceholder');
  const previewWrap = document.getElementById('videoPreviewWrap');
  const preview = document.getElementById('videoPreview');
  const analyze = document.getElementById('analyzeVideoBtn');
  const cancelBtn = document.getElementById('cancelVideoBtn');
  const errorBox = document.getElementById('videoError');
  let selected = null, activeTaskId = null, videoAbortCtrl = null;

  function setProcess(step, state) {
    document.querySelectorAll('.video-process-step')
      .forEach((item, index) => {

        item.classList.remove('is-done', 'is-active');

        const label = item.querySelector('.step-state');

        if (index < step || state === 'done') {
          item.classList.add('is-done');
          label.textContent = 'Hoàn tất';
        }
        else if (index === step && state === 'active') {
          item.classList.add('is-active');
          label.textContent = 'Đang xử lý';
        }
        else {
          label.textContent = 'Chờ xử lý';
        }
      });
  }


  function choose(file) {
    if (!file) return;
    const ext = file.name.split('.').pop().toLowerCase();
    if (!['mp4', 'mov', 'avi', 'mkv'].includes(ext)) {
      showError('Định dạng không được hỗ trợ. Hãy chọn MP4, MOV, AVI hoặc MKV.'); return;
    }
    if (file.size <= 0) {
      showError('Tệp video rỗng hoặc không thể đọc. Hãy chọn lại.'); return;
    }
    if (file.size > 300 * 1024 * 1024) {
      showError('Video vượt quá dung lượng cho phép 300 MB.'); return;
    }
    selected = file;
    preview.src = URL.createObjectURL(file);
    updateLine();
    document.getElementById('videoName').textContent = file.name;
    placeholder.classList.add('d-none');
    previewWrap.classList.remove('d-none');
    analyze.disabled = false;
    errorBox.classList.add('d-none');
  }
  // Vẽ vạch vàng lên video xem trước, giống cách backend tính vạch.
  const REGION_AXIS = { 1: 'x', 2: 'x', 3: 'x', 4: 'y', 5: 'y', 6: 'y' };
  function currentAxis() {
    const chosen = document.getElementById('lineAxis').value;
    if (chosen !== 'auto') return chosen;
    const stem = selected ? selected.name.replace(/\.[^.]+$/, '') : '';
    return REGION_AXIS[stem] || 'x';
  }
  function updateLine() {
    const line = document.getElementById('previewLine');
    if (!selected) { line.classList.add('d-none'); return; }
    const pct = Math.min(90, Math.max(10, Number(document.getElementById('linePosition').value || 50)));
    const horizontal = currentAxis() === 'y';
    line.className = 'preview-line ' + (horizontal ? 'is-h' : 'is-v');
    line.style.left = horizontal ? '0' : pct + '%';
    line.style.top = horizontal ? pct + '%' : '0';
  }
  document.getElementById('lineAxis').addEventListener('change', updateLine);
  document.getElementById('linePosition').addEventListener('input', updateLine);
  function showError(message) {
    errorBox.textContent = message;
    errorBox.classList.remove('d-none');
  }
  document.getElementById('chooseVideoBtn').addEventListener('click', () => input.click());
  document.getElementById('changeVideoBtn').addEventListener('click', () => input.click());
  input.addEventListener('change', () => choose(input.files[0]));
  ['dragenter', 'dragover'].forEach(name => zone.addEventListener(name, e => { e.preventDefault(); zone.classList.add('drag-over'); }));
  ['dragleave', 'drop'].forEach(name => zone.addEventListener(name, e => { e.preventDefault(); zone.classList.remove('drag-over'); }));
  zone.addEventListener('drop', e => choose(e.dataTransfer.files[0]));

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? (meta.getAttribute('content') || '') : '';
  }

  if (cancelBtn) {
    cancelBtn.addEventListener('click', async () => {
      cancelBtn.disabled = true;
      const csrf = getCsrfToken();
      if (activeTaskId) {
        try {
          await fetch(`/inspect-video/cancel/${encodeURIComponent(activeTaskId)}`, {
            method: 'POST',
            headers: csrf ? { 'X-CSRF-Token': csrf } : {},
          });
        } catch (_) {}
      }
      if (videoAbortCtrl) videoAbortCtrl.abort();
    });
  }

  analyze.addEventListener('click', async () => {
    if (!selected) return;
    analyze.disabled = true;
    if (cancelBtn) { cancelBtn.classList.remove('d-none'); cancelBtn.disabled = false; }
    setProcess(0, 'active');
    document.getElementById('videoProgress').classList.remove('d-none');
    errorBox.classList.add('d-none');
    activeTaskId = (crypto.randomUUID ? crypto.randomUUID().replace(/-/g, '') : String(Date.now()));
    videoAbortCtrl = new AbortController();
    const csrf = getCsrfToken();
    const form = new FormData();
    if (csrf) form.append('csrf_token', csrf);
    form.append('video', selected);
    form.append('task_id', activeTaskId);
    form.append('axis', document.getElementById('lineAxis').value);
    form.append('position', (Number(document.getElementById('linePosition').value || 50) / 100).toString());
    form.append('mode', document.getElementById('videoMode').value);
    try {
      const response = await fetch('/inspect-video', {
        method: 'POST',
        body: form,
        headers: csrf ? { 'X-CSRF-Token': csrf } : {},
        signal: videoAbortCtrl.signal,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Có lỗi khi xử lý video.');
      setProcess(3, 'done');
      document.getElementById('videoResultEmpty').classList.add('d-none');
      document.getElementById('videoResult').classList.remove('d-none');
      const output = document.getElementById('videoOutput');
      output.src = `/static/${data.result}?t=${Date.now()}`;
      output.load();
      document.getElementById('videoWarn').classList.toggle('d-none', data.playable !== false);
      document.getElementById('videoDownload').href = `/static/${data.result}`;
      const status = document.getElementById('videoStatus');
      status.textContent = data.status;
      status.className = 'status-pill ' + (data.status === 'Đạt' ? 'success' : 'danger');
      document.getElementById('videoFrames').textContent = data.frames;
      document.getElementById('videoCount').textContent = data.count;
      document.getElementById('videoClasses').innerHTML = (data.detections || []).map(x =>
        `<div class="d-flex justify-content-between py-2 border-bottom"><span>${escapeHtml(x.label)}</span><b>${x.count}</b></div>`
      ).join('') || '<span class="text-secondary small">Không phát hiện đối tượng.</span>';
    } catch (err) {
      if (err.name === 'AbortError') {
        showError('Đã dừng kiểm tra video giữa chừng.');
        setProcess(-1, 'reset');
      } else {
        showError(err.message);
      }
    } finally {
      analyze.disabled = false;
      activeTaskId = null;
      videoAbortCtrl = null;
      if (cancelBtn) cancelBtn.classList.add('d-none');
      document.getElementById('videoProgress').classList.add('d-none');
    }
  });
  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }
})();