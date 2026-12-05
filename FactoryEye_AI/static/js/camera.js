(() => {
  const $ = id => document.getElementById(id);
  const video = $('camVideo'), overlay = $('camOverlay'), placeholder = $('camPlaceholder');
  const startBtn = $('camStartBtn'), stopBtn = $('camStopBtn'), saveBtn = $('camSaveBtn'), select = $('camSelect');
  const errorBox = $('camError'), savedBox = $('camSaved');
  if (!video || !overlay || !startBtn || !stopBtn) return;

  const grab = document.createElement('canvas');
  let stream = null, running = false, starting = false, lastFrameBlob = null, lastTime = 0, detectCtrl = null;

  function showError(msg) {
    if (!errorBox) return;
    errorBox.textContent = msg;
    errorBox.classList.remove('d-none');
  }
  function setText(id, value) {
    const el = $(id);
    if (el) el.textContent = value;
  }
  function setBadge(active) {
    const badge = $('dashCamBadge');
    if (!badge) return;
    badge.textContent = active ? 'Live' : 'Off';
    badge.className = 'badge ' + (active ? 'bg-success-subtle text-success' : 'bg-secondary-subtle text-secondary');
  }
  function esc(v) { return String(v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
  const COLORS = { tuoi: '#28b428', hong: '#e62323' };

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? (meta.getAttribute('content') || '') : '';
  }
  function getRoi() {
    const stage = $('camStage');
    return stage && stage.dataset ? (stage.dataset.roi || '') : '';
  }

  function mediaErrorMessage(e) {
    if (!e) return 'không xác định.';
    switch (e.name) {
      case 'NotAllowedError':
      case 'PermissionDeniedError':
        return 'bạn chưa cho phép trình duyệt dùng camera. Hãy nhấn vào biểu tượng ổ khóa/camera trên thanh địa chỉ để cho phép.';
      case 'NotFoundError':
      case 'DevicesNotFoundError':
        return 'không tìm thấy camera nào trên thiết bị.';
      case 'NotReadableError':
      case 'TrackStartError':
        return 'camera đang được ứng dụng hoặc tab khác sử dụng, hoặc không thể truy cập phần cứng camera.';
      case 'OverconstrainedError':
      case 'ConstraintNotSatisfiedError':
        return 'camera không hỗ trợ cấu hình hoặc thiết bị đã chọn.';
      case 'SecurityError':
        return 'trình duyệt chặn camera vì kết nối không an toàn. Hãy mở web bằng http://127.0.0.1:5000 hoặc http://localhost:5000.';
      default:
        return e.message || e.name || 'không xác định.';
    }
  }

  async function listCameras() {
    if (!select || !navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput' && d.deviceId);
      const current = select.value;
      select.innerHTML = '<option value="">Camera mặc định</option>' +
        devices.map((d, i) => `<option value="${esc(d.deviceId)}">${esc(d.label || 'Camera ' + (i + 1))}</option>`).join('');
      if ([...select.options].some(o => o.value === current)) select.value = current;
      else select.value = '';
    } catch (e) { /* bỏ qua */ }
  }

  async function openCameraStream() {
    const chosen = select ? select.value : '';
    const attempts = chosen
      ? [
          { video: { deviceId: { exact: chosen }, width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false },
          { video: { deviceId: { exact: chosen } }, audio: false },
          { video: true, audio: false },
        ]
      : [
          { video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false },
          { video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false },
          { video: true, audio: false },
        ];
    let lastErr = null;
    for (const constraints of attempts) {
      try {
        return await navigator.mediaDevices.getUserMedia(constraints);
      } catch (err) {
        lastErr = err;
        if (err && (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError' || err.name === 'SecurityError')) {
          throw err;
        }
      }
    }
    throw lastErr;
  }

  function releaseStream() {
    if (stream) {
      stream.getTracks().forEach(t => t.stop());
      stream = null;
    }
    video.pause();
    video.srcObject = null;
  }

  async function start() {
    if (running || starting) return;
    if (errorBox) errorBox.classList.add('d-none');
    if (savedBox) savedBox.classList.add('d-none');
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showError(window.isSecureContext === false
        ? 'Trình duyệt chặn camera vì trang không ở ngữ cảnh bảo mật. Hãy mở web bằng http://127.0.0.1:5000 hoặc http://localhost:5000.'
        : 'Trình duyệt không hỗ trợ camera. Hãy mở web bằng http://127.0.0.1:5000 hoặc localhost trên Chrome, Edge hoặc Firefox.');
      return;
    }

    starting = true;
    startBtn.disabled = true;
    try {
      stream = await openCameraStream();
      if (!starting) {
        releaseStream();
        return;
      }

      const [track] = stream.getVideoTracks();
      if (track) {
        track.addEventListener('ended', () => {
          if (running) {
            stop();
            showError('Camera đã bị ngắt kết nối hoặc bị ứng dụng khác chiếm dụng.');
          }
        }, { once: true });
      }

      video.srcObject = stream;
      await new Promise(resolve => {
        if (video.readyState >= 1) return resolve();
        const done = () => {
          video.removeEventListener('loadedmetadata', done);
          resolve();
        };
        video.addEventListener('loadedmetadata', done);
        setTimeout(done, 1500);
      });

      try {
        if (video.paused) await video.play();
      } catch (e) {
        if (!(e && e.name === 'AbortError' && !video.paused)) {
          releaseStream();
          showError('Không thể bắt đầu luồng video camera: ' + mediaErrorMessage(e));
          return;
        }
      }

      await listCameras();
      if (placeholder) placeholder.style.display = 'none';
      startBtn.classList.add('d-none');
      stopBtn.classList.remove('d-none');
      if (saveBtn) saveBtn.disabled = false;
      setText('camStatusText', 'Camera đang bật · đang nhận diện');
      setBadge(true);
      lastTime = 0;
      running = true;
      loop();
    } catch (e) {
      releaseStream();
      showError('Không mở được camera: ' + mediaErrorMessage(e));
    } finally {
      starting = false;
      if (!running) startBtn.disabled = false;
    }
  }

  function stop() {
    starting = false;
    running = false;
    if (detectCtrl) { detectCtrl.abort(); detectCtrl = null; }
    releaseStream();
    const ctx = overlay.getContext('2d');
    if (ctx) ctx.clearRect(0, 0, overlay.width, overlay.height);
    if (placeholder) placeholder.style.display = 'flex';
    startBtn.classList.remove('d-none');
    startBtn.disabled = false;
    stopBtn.classList.add('d-none');
    if (saveBtn) saveBtn.disabled = true;
    setText('camStatusText', 'Camera đang tắt');
    setText('camFps', '—');
    setBadge(false);
  }

  function captureBlob(quality = 0.85) {
    return new Promise(resolve => {
      const w = video.videoWidth, h = video.videoHeight;
      if (!w || !h) return resolve(null);
      // Thu nhỏ khung gửi lên để nhanh hơn nhưng vẫn đủ nét
      const scale = Math.min(1, 960 / Math.max(w, h));
      grab.width = Math.round(w * scale); grab.height = Math.round(h * scale);
      grab.getContext('2d').drawImage(video, 0, 0, grab.width, grab.height);
      grab.toBlob(resolve, 'image/jpeg', quality);
    });
  }

  async function readJsonResponse(res, fallbackMsg) {
    const raw = await res.text();
    let data = null;
    try {
      data = raw ? JSON.parse(raw) : {};
    } catch (_) {
      throw new Error(res.ok ? 'Phản hồi từ máy chủ không hợp lệ.' : (fallbackMsg + ` (HTTP ${res.status})`));
    }
    if (!res.ok) throw new Error((data && data.error) || fallbackMsg);
    return data;
  }

  async function loop() {
    while (running) {
      const blob = await captureBlob();
      if (!blob) { await new Promise(r => setTimeout(r, 100)); continue; }
      lastFrameBlob = blob;
      const form = new FormData(); form.append('frame', blob, 'frame.jpg');
      const csrf = getCsrfToken();
      if (csrf) form.append('csrf_token', csrf);
      const roi = getRoi();
      if (roi) form.append('roi', roi);
      try {
        detectCtrl = new AbortController();
        const headers = csrf ? { 'X-CSRF-Token': csrf } : {};
        const res = await fetch('/camera/detect', { method: 'POST', body: form, headers, signal: detectCtrl.signal });
        const data = await readJsonResponse(res, 'Lỗi nhận diện.');
        if (!running) break;
        draw(data);
        const now = performance.now();
        if (lastTime) setText('camFps', (1000 / (now - lastTime)).toFixed(1) + ' khung/giây');
        lastTime = now;
      } catch (e) {
        if (e.name === 'AbortError' || !running) break;
        showError(e.message || 'Lỗi nhận diện từ máy chủ.'); stop(); break;
      } finally {
        detectCtrl = null;
      }
    }
  }

  function draw(data) {
    // Canvas phủ lên video: dùng kích thước hiển thị của video
    const rect = video.getBoundingClientRect();
    if (!rect.width || !rect.height || !data.width || !data.height) return;
    overlay.width = rect.width; overlay.height = rect.height;
    const ctx = overlay.getContext('2d');
    ctx.clearRect(0, 0, overlay.width, overlay.height);
    const sx = overlay.width / data.width, sy = overlay.height / data.height;
    ctx.lineWidth = 3; ctx.font = '600 14px sans-serif';
    (data.detections || []).forEach(d => {
      const [l, t, r, b] = d.box, color = COLORS[d.condition] || '#e6c800';
      ctx.strokeStyle = color; ctx.strokeRect(l * sx, t * sy, (r - l) * sx, (b - t) * sy);
      const text = `${d.label} · YOLO ${d.yolo_score_label}`, tw = ctx.measureText(text).width + 10;
      const ty = Math.max(0, t * sy - 22);
      ctx.fillStyle = color; ctx.fillRect(l * sx, ty, tw, 22);
      ctx.fillStyle = '#fff'; ctx.fillText(text, l * sx + 5, ty + 16);
    });
    const dets = data.detections || [];
    const bad = dets.filter(d => d.condition === 'hong').length;
    const good = dets.filter(d => d.condition === 'tuoi').length;
    setText('camCount', dets.length);
    setText('camGood', good);
    setText('camBad', bad);
    const status = $('camStatus');
    if (status) {
      if (!dets.length) { status.textContent = 'Chưa thấy sản phẩm'; status.className = 'status-pill'; }
      else { status.textContent = bad ? 'Không đạt' : 'Đạt'; status.className = 'status-pill ' + (bad ? 'danger' : 'success'); }
    }
    const list = $('camList');
    if (list) {
      list.innerHTML = dets.length ? dets.map(d =>
        `<div class="detection-row"><span>${esc(d.label)}</span><span>YOLO ${esc(d.yolo_score_label)}${d.condition_score_label ? ` · Tươi/hỏng ${esc(d.condition_score_label)}` : ''}</span></div>`).join('')
        : '<div class="small text-secondary">Không phát hiện sản phẩm nào.</div>';
    }
  }

  async function save() {
    const blob = await captureBlob(0.95) || lastFrameBlob;
    if (!blob || !saveBtn) return;
    saveBtn.disabled = true;
    if (savedBox) savedBox.classList.add('d-none');
    if (errorBox) errorBox.classList.add('d-none');
    const form = new FormData(); form.append('frame', blob, 'frame.jpg');
    const csrf = getCsrfToken();
    if (csrf) form.append('csrf_token', csrf);
    const roi = getRoi();
    if (roi) form.append('roi', roi);
    try {
      const headers = csrf ? { 'X-CSRF-Token': csrf } : {};
      const res = await fetch('/camera/save', { method: 'POST', body: form, headers });
      const data = await readJsonResponse(res, 'Không lưu được.');
      if (savedBox) {
        savedBox.textContent = `Đã lưu vào lịch sử: ${data.main_label} · ${data.status} · ${data.count} sản phẩm.`;
        savedBox.classList.remove('d-none');
      }
    } catch (e) { showError(e.message || 'Không lưu được.'); }
    finally { saveBtn.disabled = !running; }
  }

  startBtn.addEventListener('click', start);
  stopBtn.addEventListener('click', stop);
  if (saveBtn) saveBtn.addEventListener('click', save);
  if (select) select.addEventListener('change', () => { if (running) { stop(); start(); } });
  if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
    navigator.mediaDevices.addEventListener('devicechange', listCameras);
  }
  listCameras();
  window.addEventListener('beforeunload', () => { releaseStream(); });
})();
