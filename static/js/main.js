/* ==========================================================================
   AgroSense Production Client Controller — Safe Vanilla JS
   ZERO innerHTML, outerHTML, insertAdjacentHTML, or document.write calls.
   ========================================================================== */

(function () {
  'use strict';

  var MAX_UPLOAD_BYTES = 5 * 1024 * 1024; // 5 MB
  var ALLOWED_EXTS = ['.jpg', '.jpeg', '.png'];
  var ALLOWED_MIMES = ['image/jpeg', 'image/png', 'image/jpg'];

  var FERT_LIMITS = {
    n: { min: 0, max: 140, label: 'Nitrogen (N)' },
    p: { min: 0, max: 145, label: 'Phosphorus (P)' },
    k: { min: 0, max: 205, label: 'Potassium (K)' },
    soil_ph: { min: 3.5, max: 9.5, label: 'Soil pH' }
  };

  function formatDiseaseLabel(rawName) {
    return String(rawName || '')
      .replace(/___/g, ' — ')
      .replace(/_/g, ' ')
      .trim();
  }

  function formatAssistantMode(rawMode) {
    var key = String(rawMode || '').trim().toLowerCase();
    if (!key || key === 'offline kb' || key === 'offline') return 'Verified Guide';
    if (key === 'gemini') return 'AI Assistant';
    if (key === 'conversation') return 'Assistant';
    return String(rawMode);
  }

  function formatAssistantSources(rawSources) {
    var list = Array.isArray(rawSources)
      ? rawSources
      : String(rawSources || '').split(',');
    var cleaned = list
      .map(function (item) {
        var s = String(item || '').trim();
        var lower = s.toLowerCase();
        if (!s || lower === 'general') return 'General Guide';
        if (lower === 'gov_schemes') return 'Government Schemes';
        return s;
      })
      .filter(Boolean);
    return cleaned.length ? cleaned.join(', ') : 'General Guide';
  }

  function isSafeHttpUrl(rawUrl) {
    try {
      var parsed = new URL(rawUrl, window.location.origin);
      return parsed.protocol === 'https:' || parsed.protocol === 'http:';
    } catch (_err) {
      return false;
    }
  }

  /* Strict allowlist DOM builder using DOMParser (only STRONG, BR, and safe A). */
  function appendSafeFormattedText(container, rawText) {
    var text = String(rawText || '');
    var parser = new DOMParser();
    var parsed = parser.parseFromString(text, 'text/html');

    function walk(sourceNode, targetNode) {
      sourceNode.childNodes.forEach(function (child) {
        if (child.nodeType === Node.TEXT_NODE) {
          targetNode.appendChild(document.createTextNode(child.textContent || ''));
          return;
        }
        if (child.nodeType !== Node.ELEMENT_NODE) {
          return;
        }
        var tag = child.tagName.toUpperCase();
        if (tag === 'BR') {
          targetNode.appendChild(document.createElement('br'));
        } else if (tag === 'STRONG' || tag === 'B') {
          var strong = document.createElement('strong');
          walk(child, strong);
          targetNode.appendChild(strong);
        } else if (tag === 'A') {
          var href = child.getAttribute('href') || '';
          if (isSafeHttpUrl(href)) {
            var anchor = document.createElement('a');
            anchor.setAttribute('href', href);
            anchor.setAttribute('target', '_blank');
            anchor.setAttribute('rel', 'noopener noreferrer');
            walk(child, anchor);
            targetNode.appendChild(anchor);
          } else {
            walk(child, targetNode);
          }
        } else {
          walk(child, targetNode);
        }
      });
    }

    walk(parsed.body, container);
  }

  /* ------------------------------------------------------------------------
     0. Light / Dark Theme Toggle Controller
     ------------------------------------------------------------------------ */
  function initThemeToggle() {
    var btn = document.getElementById('themeToggleBtn');
    var STORAGE_KEY = 'agrosense-theme';

    function getCurrentTheme() {
      return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
    }

    function applyTheme(theme, persist) {
      var normalized = theme === 'dark' ? 'dark' : 'light';
      document.documentElement.setAttribute('data-theme', normalized);
      document.documentElement.style.colorScheme = normalized;
      if (btn) {
        var nextLabel = normalized === 'dark' ? 'Switch to light mode' : 'Switch to dark mode';
        btn.setAttribute('aria-label', nextLabel);
        btn.setAttribute('title', nextLabel);
        btn.setAttribute('aria-pressed', String(normalized === 'dark'));
      }
      if (persist) {
        try {
          window.localStorage.setItem(STORAGE_KEY, normalized);
        } catch (_err) {
          // Ignore storage restrictions.
        }
      }
    }

    applyTheme(getCurrentTheme(), false);

    if (btn) {
      btn.addEventListener('click', function () {
        applyTheme(getCurrentTheme() === 'dark' ? 'light' : 'dark', true);
      });
    }

    window.addEventListener('storage', function (e) {
      if (e.key === STORAGE_KEY && (e.newValue === 'dark' || e.newValue === 'light')) {
        applyTheme(e.newValue, false);
      }
    });

    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-color-scheme: dark)');
      var onMediaChange = function (evt) {
        try {
          var saved = window.localStorage.getItem(STORAGE_KEY);
          if (saved === 'dark' || saved === 'light') return;
        } catch (_err) {
          // Proceed with system change.
        }
        applyTheme(evt.matches ? 'dark' : 'light', false);
      };
      if (typeof mq.addEventListener === 'function') {
        mq.addEventListener('change', onMediaChange);
      }
    }
  }

  /* ------------------------------------------------------------------------
     1. Navigation & Mobile Slide-Down Sheet Controller
     ------------------------------------------------------------------------ */
  function initNavigation() {
    var toggle = document.getElementById('mobileNavToggle');
    var sheet = document.getElementById('mobileNavSheet');
    if (!toggle || !sheet) return;

    function setOpen(open) {
      sheet.classList.toggle('is-open', open);
      toggle.setAttribute('aria-expanded', String(open));
    }

    toggle.addEventListener('click', function (e) {
      e.stopPropagation();
      setOpen(!sheet.classList.contains('is-open'));
    });

    document.addEventListener('click', function (e) {
      if (sheet.classList.contains('is-open') && !sheet.contains(e.target) && !toggle.contains(e.target)) {
        setOpen(false);
      }
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && sheet.classList.contains('is-open')) {
        setOpen(false);
        toggle.focus();
      }
    });
  }

  /* ------------------------------------------------------------------------
     2. Global AI Krishi Assistant Drawer (POST /api/chat)
     ------------------------------------------------------------------------ */
  function initChatbot() {
    var toggleBtn = document.getElementById('chatToggleBtn');
    var closeBtn = document.getElementById('chatCloseBtn');
    var panel = document.getElementById('chatPanel');
    var form = document.getElementById('chatForm');
    var input = document.getElementById('chatInput');
    var sendBtn = document.getElementById('chatSendBtn');
    var messagesEl = document.getElementById('chatMessages');

    if (!toggleBtn || !panel || !form || !input || !messagesEl) return;

    var isBusy = false;

    function setDrawerOpen(open) {
      panel.classList.toggle('is-open', open);
      toggleBtn.setAttribute('aria-expanded', String(open));
      if (open) {
        input.focus();
        scrollToBottom();
      }
    }

    function scrollToBottom() {
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function setChipsDisabled(disabled) {
      document.querySelectorAll('.quick-chip').forEach(function (chip) {
        chip.disabled = disabled;
      });
    }

    function appendUserBubble(text) {
      var bubble = document.createElement('div');
      bubble.className = 'chat-bubble chat-bubble-user';
      bubble.textContent = text;
      messagesEl.appendChild(bubble);
      scrollToBottom();
    }

    function appendTypingIndicator() {
      var wrap = document.createElement('div');
      wrap.className = 'chat-typing';
      wrap.setAttribute('data-typing-indicator', 'true');

      var dots = document.createElement('span');
      dots.className = 'typing-dots';
      dots.setAttribute('aria-hidden', 'true');
      dots.appendChild(document.createElement('span'));
      dots.appendChild(document.createElement('span'));
      dots.appendChild(document.createElement('span'));

      var label = document.createElement('span');
      label.textContent = 'Searching knowledge base...';

      wrap.appendChild(dots);
      wrap.appendChild(label);
      messagesEl.appendChild(wrap);
      scrollToBottom();
      return wrap;
    }

    function appendBotBubble(replyText, sources, mode, isError) {
      var bubble = document.createElement('div');
      bubble.className = isError ? 'chat-bubble chat-bubble-error' : 'chat-bubble chat-bubble-bot';

      var body = document.createElement('div');
      if (isError) {
        body.textContent = String(replyText || 'Unable to reach assistant.');
      } else {
        appendSafeFormattedText(body, replyText);
      }
      bubble.appendChild(body);

      if (!isError) {
        var meta = document.createElement('div');
        meta.className = 'chat-bubble-meta';

        var srcLabel = formatAssistantSources(sources);
        var srcSpan = document.createElement('span');
        srcSpan.className = 'chat-source-text';
        srcSpan.textContent = 'SRC: ' + srcLabel;

        var modeBadge = document.createElement('span');
        modeBadge.className = 'agro-badge agro-badge-kb';
        modeBadge.textContent = formatAssistantMode(mode);

        meta.appendChild(srcSpan);
        meta.appendChild(modeBadge);
        bubble.appendChild(meta);
      }

      messagesEl.appendChild(bubble);
      scrollToBottom();
    }

    function sendMessage(rawMessage) {
      var trimmed = String(rawMessage || '').trim();
      if (!trimmed || isBusy) return;
      if (trimmed.length > 600) {
        appendBotBubble('Please keep your message within 600 characters.', null, null, true);
        return;
      }

      isBusy = true;
      sendBtn.disabled = true;
      setChipsDisabled(true);
      input.value = '';
      appendUserBubble(trimmed);
      var typingEl = appendTypingIndicator();

      fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: trimmed })
      })
        .then(function (resp) {
          return resp.json().then(function (data) {
            return { ok: resp.ok, status: resp.status, data: data };
          });
        })
        .then(function (res) {
          typingEl.remove();
          if (!res.ok) {
            appendBotBubble(
              (res.data && (res.data.reply || res.data.error)) || 'Assistant request failed.',
              null,
              null,
              true
            );
            return;
          }
          appendBotBubble(
            (res.data && res.data.reply) || 'No response returned.',
            res.data && res.data.sources,
            res.data && res.data.mode,
            false
          );
        })
        .catch(function () {
          typingEl.remove();
          appendBotBubble(
            'Unable to reach the assistant right now. Please try again shortly.',
            null,
            null,
            true
          );
        })
        .finally(function () {
          isBusy = false;
          sendBtn.disabled = false;
          setChipsDisabled(false);
          input.focus();
        });
    }

    toggleBtn.addEventListener('click', function () {
      setDrawerOpen(!panel.classList.contains('is-open'));
    });

    if (closeBtn) {
      closeBtn.addEventListener('click', function () {
        setDrawerOpen(false);
        toggleBtn.focus();
      });
    }

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      sendMessage(input.value);
    });

    document.querySelectorAll('.quick-chip').forEach(function (chip) {
      chip.addEventListener('click', function () {
        sendMessage(chip.getAttribute('data-msg') || chip.textContent || '');
      });
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && panel.classList.contains('is-open')) {
        setDrawerOpen(false);
        toggleBtn.focus();
      }
    });
  }

  /* ------------------------------------------------------------------------
     3. Animated KPI Counters ([data-animate-count])
     ------------------------------------------------------------------------ */
  function initAnimatedCounters() {
    var nodes = document.querySelectorAll('[data-animate-count]');
    if (!nodes.length) return;

    var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    nodes.forEach(function (node) {
      var target = Number(node.getAttribute('data-animate-count'));
      if (!Number.isFinite(target)) return;
      if (reduced || target === 0) {
        node.textContent = String(target);
        return;
      }

      var start = performance.now();
      var duration = 450;

      function step(now) {
        var progress = Math.min(1, (now - start) / duration);
        var eased = 1 - Math.pow(1 - progress, 3);
        node.textContent = String(Math.round(target * eased));
        if (progress < 1) {
          requestAnimationFrame(step);
        }
      }

      requestAnimationFrame(step);
    });
  }

  /* ------------------------------------------------------------------------
     4. Dual-Mode Leaf Upload Drop-Zone & Validation (<= 5 MB, JPG/PNG)
     ------------------------------------------------------------------------ */
  function initLeafUpload() {
    var dropZone = document.getElementById('dropZone');
    var fileInput = document.getElementById('fileInput');
    var previewContainer = document.getElementById('previewContainer');
    var imagePreview = document.getElementById('imagePreview');
    var fileNameEl = document.getElementById('fileNameDisplay');
    var fileSizeEl = document.getElementById('fileSizeDisplay');
    var removeBtn = document.getElementById('removeFileBtn');
    var submitBtn = document.getElementById('submitUploadBtn');
    var errorBox = document.getElementById('uploadErrorBox');

    if (!dropZone || !fileInput) return;

    function showError(msg) {
      if (!errorBox) return;
      errorBox.textContent = msg;
      errorBox.classList.remove('d-none');
    }

    function clearError() {
      if (!errorBox) return;
      errorBox.textContent = '';
      errorBox.classList.add('d-none');
    }

    function resetSelection() {
      fileInput.value = '';
      if (previewContainer) previewContainer.classList.add('d-none');
      dropZone.classList.remove('d-none');
      if (submitBtn) submitBtn.disabled = true;
    }

    function validateAndPreview(file) {
      clearError();
      if (!file) return;

      var lowerName = file.name.toLowerCase();
      var extOk = ALLOWED_EXTS.some(function (ext) {
        return lowerName.endsWith(ext);
      });
      var mimeOk = !file.type || ALLOWED_MIMES.indexOf(file.type.toLowerCase()) !== -1;

      if (!extOk || !mimeOk) {
        resetSelection();
        showError('Invalid file format. Please upload a valid .jpg, .jpeg, or .png leaf image.');
        return;
      }

      if (file.size > MAX_UPLOAD_BYTES) {
        resetSelection();
        var mb = (file.size / (1024 * 1024)).toFixed(2);
        showError('Image is too large (' + mb + ' MB). Please choose a JPG or PNG file under 5 MB.');
        return;
      }

      if (fileNameEl) fileNameEl.textContent = file.name;
      if (fileSizeEl) fileSizeEl.textContent = (file.size / (1024 * 1024)).toFixed(2) + ' MB';

      var reader = new FileReader();
      reader.onload = function (evt) {
        if (imagePreview && evt.target && typeof evt.target.result === 'string') {
          imagePreview.src = evt.target.result;
        }
        if (previewContainer) previewContainer.classList.remove('d-none');
        dropZone.classList.add('d-none');
        if (submitBtn) submitBtn.disabled = false;
      };
      reader.readAsDataURL(file);
    }

    dropZone.addEventListener('click', function () {
      fileInput.click();
    });

    dropZone.addEventListener('dragover', function (e) {
      e.preventDefault();
      dropZone.classList.add('is-dragover');
    });

    dropZone.addEventListener('dragleave', function () {
      dropZone.classList.remove('is-dragover');
    });

    dropZone.addEventListener('drop', function (e) {
      e.preventDefault();
      dropZone.classList.remove('is-dragover');
      var file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (!file) return;
      try {
        var dt = new DataTransfer();
        dt.items.add(file);
        fileInput.files = dt.files;
      } catch (_err) {
        // Fallback: browser may disallow programmatic FileList assignment
      }
      validateAndPreview(file);
    });

    fileInput.addEventListener('change', function () {
      var file = fileInput.files && fileInput.files[0];
      validateAndPreview(file);
    });

    if (removeBtn) {
      removeBtn.addEventListener('click', function () {
        clearError();
        resetSelection();
      });
    }
  }

  /* ------------------------------------------------------------------------
     5. WebRTC Live Camera Scanner (POST /api/scan-leaf-frame + Capture Submit)
     ------------------------------------------------------------------------ */
  function initLiveScanner() {
    var video = document.getElementById('cameraFeed');
    var canvas = document.getElementById('cropCanvas');
    var viewfinder = document.getElementById('lensViewfinder');
    var startBtn = document.getElementById('startCamBtn');
    var stopBtn = document.getElementById('stopCamBtn');
    var captureBtn = document.getElementById('captureAndSaveBtn');
    var badgeClass = document.getElementById('hudDiagnosisBadge');
    var badgeConf = document.getElementById('hudConfidenceBadge');
    var summaryText = document.getElementById('hudSummaryText');
    var errorBox = document.getElementById('cameraErrorBox');

    if (!video || !canvas || !startBtn) return;

    var stream = null;
    var pollTimer = null;
    var inFlight = false;

    function showCamError(msg) {
      if (!errorBox) return;
      errorBox.textContent = msg;
      errorBox.classList.remove('d-none');
    }

    function clearCamError() {
      if (!errorBox) return;
      errorBox.textContent = '';
      errorBox.classList.add('d-none');
    }

    function stopCamera() {
      if (pollTimer !== null) {
        clearInterval(pollTimer);
        pollTimer = null;
      }
      if (stream) {
        stream.getTracks().forEach(function (track) {
          track.stop();
        });
        stream = null;
      }
      video.srcObject = null;
      inFlight = false;
      if (viewfinder) viewfinder.classList.remove('is-active');
      startBtn.disabled = false;
      if (stopBtn) stopBtn.disabled = true;
      if (captureBtn) captureBtn.disabled = true;
      if (badgeClass) badgeClass.textContent = 'Camera Ready';
      if (badgeConf) badgeConf.textContent = '--%';
      if (summaryText) summaryText.textContent = 'Click Start Camera and center a single leaf.';
    }

    function drawCroppedFrame() {
      if (!video.videoWidth || !video.videoHeight) return false;
      var ctx = canvas.getContext('2d');
      if (!ctx) return false;
      var vw = video.videoWidth;
      var vh = video.videoHeight;
      var side = Math.min(vw, vh);
      ctx.drawImage(video, (vw - side) / 2, (vh - side) / 2, side, side, 0, 0, 224, 224);
      return true;
    }

    function pollFrame() {
      if (!stream || inFlight) return;
      if (!drawCroppedFrame()) return;

      inFlight = true;
      canvas.toBlob(function (blob) {
        if (!blob) {
          inFlight = false;
          return;
        }
        var fd = new FormData();
        fd.append('frame', blob, 'frame.jpg');
        fetch('/api/scan-leaf-frame', { method: 'POST', body: fd })
          .then(function (r) { return r.json(); })
          .then(function (data) {
            if (!stream) return;
            if (data.class_name) {
              if (badgeClass) badgeClass.textContent = formatDiseaseLabel(data.class_name);
              if (badgeConf) badgeConf.textContent = Number(data.confidence || 0).toFixed(1) + '%';
              if (summaryText) {
                summaryText.textContent = data.low_confidence
                  ? 'Hold Steady — Low confidence (<60%). Center a single leaf clearly.'
                  : 'In-memory preview active. Click Capture & View Full Care Guide to save.';
              }
            }
          })
          .catch(function () {
            // Keep polling quiet on transient frame errors.
          })
          .finally(function () {
            inFlight = false;
          });
      }, 'image/jpeg', 0.85);
    }

    function startCamera() {
      clearCamError();
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        showCamError('Live camera API unavailable (requires localhost or HTTPS). Please use the Upload Leaf Image tab.');
        return;
      }

      navigator.mediaDevices
        .getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: 640, height: 640 }, audio: false })
        .then(function (mediaStream) {
          stream = mediaStream;
          video.srcObject = mediaStream;
          if (viewfinder) viewfinder.classList.add('is-active');
          startBtn.disabled = true;
          if (stopBtn) stopBtn.disabled = false;
          if (captureBtn) captureBtn.disabled = false;
          if (badgeClass) badgeClass.textContent = 'Scanning...';
          pollTimer = setInterval(pollFrame, 1500);
        })
        .catch(function (err) {
          showCamError('Camera permission denied or unavailable (' + (err && err.message ? err.message : 'blocked') + '). Please switch to the Upload Leaf Image tab.');
        });
    }

    function captureAndSubmit() {
      if (!stream || !drawCroppedFrame()) return;
      canvas.toBlob(function (blob) {
        if (!blob) return;
        stopCamera();
        var file = new File([blob], 'live_capture_' + Date.now() + '.jpg', { type: 'image/jpeg' });
        var form = document.createElement('form');
        form.method = 'POST';
        form.action = '/detect-disease';
        form.enctype = 'multipart/form-data';
        form.className = 'd-none';

        var input = document.createElement('input');
        input.type = 'file';
        input.name = 'leaf_image';
        var dt = new DataTransfer();
        dt.items.add(file);
        input.files = dt.files;

        form.appendChild(input);
        document.body.appendChild(form);
        form.submit();
      }, 'image/jpeg', 0.92);
    }

    startBtn.addEventListener('click', startCamera);
    if (stopBtn) stopBtn.addEventListener('click', stopCamera);
    if (captureBtn) captureBtn.addEventListener('click', captureAndSubmit);

    /* Ensure camera tracks and timer always stop when leaving tab or page */
    document.querySelectorAll('[data-bs-toggle="pill"], [data-bs-toggle="tab"]').forEach(function (tabEl) {
      tabEl.addEventListener('hidden.bs.tab', stopCamera);
      tabEl.addEventListener('shown.bs.tab', function (e) {
        if (e.target && e.target.getAttribute('data-bs-target') !== '#camera-pane') {
          stopCamera();
        }
      });
    });

    window.addEventListener('beforeunload', stopCamera);
  }

  /* ------------------------------------------------------------------------
     6. Fertilizer Form Bounds Validation & Quick Presets
     ------------------------------------------------------------------------ */
  function initFertilizerForm() {
    var form = document.getElementById('fertilizerForm');
    if (!form) return;

    var errorBanner = document.getElementById('fertClientError');

    form.addEventListener('submit', function (e) {
      var errors = [];
      Object.keys(FERT_LIMITS).forEach(function (name) {
        var field = form.elements[name];
        if (!field) return;
        field.classList.remove('is-invalid');
        var raw = String(field.value || '').trim();
        var num = Number(raw);
        var cfg = FERT_LIMITS[name];
        if (!raw || !Number.isFinite(num) || num < cfg.min || num > cfg.max) {
          field.classList.add('is-invalid');
          errors.push(cfg.label + ' must be between ' + cfg.min + ' and ' + cfg.max + '.');
        }
      });

      if (errors.length > 0) {
        e.preventDefault();
        if (errorBanner) {
          errorBanner.textContent = errors.join(' ');
          errorBanner.classList.remove('d-none');
        }
      } else if (errorBanner) {
        errorBanner.textContent = '';
        errorBanner.classList.add('d-none');
      }
    });
  }

  /* ------------------------------------------------------------------------
     7. Progressive-Enhancement Scroll/Load Reveal Animations
     ------------------------------------------------------------------------ */
  function initRevealAnimations() {
    var items = document.querySelectorAll('[data-reveal]');
    if (!items.length) return;

    function revealAll() {
      items.forEach(function (el) {
        el.classList.add('is-visible');
      });
    }

    var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced || typeof window.IntersectionObserver !== 'function') {
      revealAll();
      return;
    }

    document.documentElement.classList.add('agro-reveal-ready');

    function revealInViewport() {
      var vh = window.innerHeight || document.documentElement.clientHeight || 800;
      items.forEach(function (el) {
        if (el.classList.contains('is-visible')) return;
        var rect = el.getBoundingClientRect();
        if (rect.top < vh + 24 && rect.bottom > -24) {
          el.classList.add('is-visible');
        }
      });
    }

    try {
      var observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              entry.target.classList.add('is-visible');
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.08, rootMargin: '0px 0px -24px 0px' }
      );

      items.forEach(function (el) {
        observer.observe(el);
      });

      requestAnimationFrame(revealInViewport);
      window.setTimeout(revealInViewport, 1000);
    } catch (_err) {
      revealAll();
    }
  }

  /* ------------------------------------------------------------------------
     8. Animated Ratio & Confidence Progress Bars ([data-animate-width])
     ------------------------------------------------------------------------ */
  function initAnimatedBars() {
    var bars = document.querySelectorAll('[data-animate-width]');
    if (!bars.length) return;

    var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function applyWidth(el) {
      var raw = Number(el.getAttribute('data-animate-width'));
      if (!Number.isFinite(raw)) return;
      var clamped = Math.max(0, Math.min(100, raw));
      el.style.width = clamped + '%';
    }

    if (reduced) {
      bars.forEach(applyWidth);
      return;
    }

    bars.forEach(function (el) {
      el.style.width = '0%';
    });

    requestAnimationFrame(function () {
      requestAnimationFrame(function () {
        bars.forEach(applyWidth);
      });
    });
  }

  /* ------------------------------------------------------------------------
     9. Live Soil pH Scale & Synchronized Range Sliders
     ------------------------------------------------------------------------ */
  function initFertilizerInteractiveControls() {
    var inputPh = document.getElementById('inputPh');
    var sliderPh = document.getElementById('sliderPh');
    var needle = document.getElementById('phScaleNeedle');
    var readout = document.getElementById('phLiveReadout');
    var badge = document.getElementById('phZoneBadge');
    var hint = document.getElementById('phZoneHint');
    var inlineStatus = document.getElementById('phInlineStatus');

    var pairs = [
      { inputId: 'inputN', sliderId: 'sliderN', min: 0, max: 140 },
      { inputId: 'inputP', sliderId: 'sliderP', min: 0, max: 145 },
      { inputId: 'inputK', sliderId: 'sliderK', min: 0, max: 205 },
      { inputId: 'inputPh', sliderId: 'sliderPh', min: 3.5, max: 9.5 }
    ];

    var hasAnyControl = Boolean(needle || sliderPh);
    if (!hasAnyControl) return;

    function setSliderPct(slider, value, min, max) {
      if (!slider) return;
      var clamped = Math.max(min, Math.min(max, value));
      var pct = ((clamped - min) / (max - min)) * 100;
      slider.style.setProperty('--range-pct', pct.toFixed(2) + '%');
    }

    function setBadge(label, modifierClass) {
      if (!badge) return;
      badge.textContent = label;
      badge.className = 'agro-ph-badge ' + modifierClass;
    }

    function updatePhScale(rawVal) {
      var trimmed = String(rawVal == null ? '' : rawVal).trim();
      var numPh = Number(trimmed);

      if (!trimmed || !Number.isFinite(numPh)) {
        if (needle) {
          needle.style.left = '50%';
          needle.classList.add('is-muted');
        }
        if (readout) readout.textContent = 'pH --';
        if (inlineStatus) inlineStatus.textContent = '3.5–9.5';
        setBadge('Enter pH', 'agro-ph-badge-neutral');
        if (hint) {
          hint.textContent = 'Move the slider or type a Soil pH value (3.5 – 9.5) to preview soil balance.';
        }
        return;
      }

      var pct = Math.max(0, Math.min(100, ((numPh - 3.0) / 7.5) * 100));
      if (needle) {
        needle.style.left = pct.toFixed(2) + '%';
        needle.classList.remove('is-muted');
      }
      if (readout) readout.textContent = 'pH ' + numPh.toFixed(1);

      if (numPh < 3.5 || numPh > 9.5) {
        if (inlineStatus) inlineStatus.textContent = 'Outside range';
        setBadge('Outside Safe Range', 'agro-ph-badge-danger');
        if (hint) {
          hint.textContent = 'Outside the supported 3.5–9.5 soil pH range. Please check your Soil Health Card value.';
        }
      } else if (numPh < 5.5) {
        if (inlineStatus) inlineStatus.textContent = 'Acidic';
        setBadge('Acidic Advisory', 'agro-ph-badge-advisory');
        if (hint) {
          hint.textContent = 'Strongly acidic soil (< 5.5). A laboratory soil test and lime amendment review is advised.';
        }
      } else if (numPh > 8.0) {
        if (inlineStatus) inlineStatus.textContent = 'Alkaline';
        setBadge('Alkaline Advisory', 'agro-ph-badge-advisory');
        if (hint) {
          hint.textContent = 'Strongly alkaline soil (> 8.0). A laboratory soil test is advised to avoid nutrient lockup.';
        }
      } else {
        if (inlineStatus) inlineStatus.textContent = 'Optimal';
        setBadge('Optimal Range', 'agro-ph-badge-optimal');
        if (hint) {
          hint.textContent = 'Balanced soil pH (5.5–8.0) supports healthy crop nutrient uptake.';
        }
      }
    }

    pairs.forEach(function (cfg) {
      var numInput = document.getElementById(cfg.inputId);
      var slider = document.getElementById(cfg.sliderId);
      if (!numInput || !slider) return;

      /* Initial hydrate (preserves sticky out-of-range numeric value) */
      var initRaw = String(numInput.value || '').trim();
      var initNum = Number(initRaw);
      if (initRaw && Number.isFinite(initNum)) {
        var clampedInit = Math.max(cfg.min, Math.min(cfg.max, initNum));
        slider.value = String(clampedInit);
        setSliderPct(slider, clampedInit, cfg.min, cfg.max);
      } else {
        var fallback = Number(slider.value);
        if (Number.isFinite(fallback)) {
          setSliderPct(slider, fallback, cfg.min, cfg.max);
        }
      }

      slider.addEventListener('input', function () {
        var val = Number(slider.value);
        numInput.value = slider.value;
        numInput.classList.remove('is-invalid');
        if (Number.isFinite(val)) {
          setSliderPct(slider, val, cfg.min, cfg.max);
        }
        if (cfg.inputId === 'inputPh') {
          updatePhScale(slider.value);
        }
      });

      numInput.addEventListener('input', function () {
        var raw = String(numInput.value || '').trim();
        var val = Number(raw);
        if (raw && Number.isFinite(val)) {
          var clamped = Math.max(cfg.min, Math.min(cfg.max, val));
          slider.value = String(clamped);
          setSliderPct(slider, clamped, cfg.min, cfg.max);
        }
        if (cfg.inputId === 'inputPh') {
          updatePhScale(raw);
        }
      });
    });

    if (inputPh) {
      updatePhScale(inputPh.value);
    }
  }

  /* ------------------------------------------------------------------------
     10. History Client-Side Category Filter & Live Keyword Search
     ------------------------------------------------------------------------ */
  function initHistoryFilter() {
    var searchInput = document.getElementById('historySearchInput');
    var clearBtn = document.getElementById('historySearchClear');
    var resetBtn = document.getElementById('historyResetBtn');
    var summary = document.getElementById('historyMatchSummary');
    var globalEmpty = document.getElementById('historyGlobalEmpty');
    var diseaseSection = document.getElementById('historyDiseaseSection');
    var fertSection = document.getElementById('historyFertSection');
    var diseaseCount = document.getElementById('historyDiseaseCount');
    var fertCount = document.getElementById('historyFertCount');
    var diseaseNoMatch = document.getElementById('historyDiseaseNoMatch');
    var fertNoMatch = document.getElementById('historyFertNoMatch');
    var filterBtns = document.querySelectorAll('[data-history-filter]');

    if (!searchInput && !filterBtns.length) return;

    var activeCategory = 'all';

    function formatRecordCount(count) {
      return count + (count === 1 ? ' record' : ' records');
    }

    function filterTable(sectionEl, rowType, query, noMatchEl, countEl) {
      if (!sectionEl) return 0;
      var rows = sectionEl.querySelectorAll('[data-history-row="' + rowType + '"]');
      var matched = 0;

      rows.forEach(function (row) {
        var hay = (row.getAttribute('data-search') || row.textContent || '').toLowerCase();
        var hit = !query || hay.indexOf(query) !== -1;
        row.classList.toggle('d-none', !hit);
        if (hit) matched += 1;
      });

      if (countEl) {
        countEl.textContent = formatRecordCount(matched);
      }
      if (noMatchEl) {
        noMatchEl.classList.toggle('d-none', !(query && rows.length > 0 && matched === 0));
      }
      return matched;
    }

    function applyFilters() {
      var query = searchInput ? String(searchInput.value || '').trim().toLowerCase() : '';
      if (clearBtn) {
        clearBtn.classList.toggle('d-none', !query);
      }

      var showDisease = activeCategory === 'all' || activeCategory === 'disease';
      var showFert = activeCategory === 'all' || activeCategory === 'fertilizer';

      if (diseaseSection) diseaseSection.classList.toggle('d-none', !showDisease);
      if (fertSection) fertSection.classList.toggle('d-none', !showFert);

      var dMatched = filterTable(diseaseSection, 'disease', query, diseaseNoMatch, diseaseCount);
      var fMatched = filterTable(fertSection, 'fertilizer', query, fertNoMatch, fertCount);

      var visibleTotal = (showDisease ? dMatched : 0) + (showFert ? fMatched : 0);
      if (summary) {
        summary.textContent = 'Showing ' + formatRecordCount(visibleTotal);
      }

      if (globalEmpty) {
        var hasAnyRowsInScope =
          (showDisease && diseaseSection && diseaseSection.querySelectorAll('[data-history-row="disease"]').length > 0) ||
          (showFert && fertSection && fertSection.querySelectorAll('[data-history-row="fertilizer"]').length > 0);
        globalEmpty.classList.toggle('d-none', !(query && hasAnyRowsInScope && visibleTotal === 0));
      }
    }

    filterBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        activeCategory = btn.getAttribute('data-history-filter') || 'all';
        filterBtns.forEach(function (other) {
          var isActive = other === btn;
          other.classList.toggle('is-active', isActive);
          other.setAttribute('aria-pressed', isActive ? 'true' : 'false');
        });
        applyFilters();
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', applyFilters);
      searchInput.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && searchInput.value) {
          searchInput.value = '';
          applyFilters();
        }
      });
    }

    if (clearBtn && searchInput) {
      clearBtn.addEventListener('click', function () {
        searchInput.value = '';
        searchInput.focus();
        applyFilters();
      });
    }

    if (resetBtn && searchInput) {
      resetBtn.addEventListener('click', function () {
        searchInput.value = '';
        activeCategory = 'all';
        filterBtns.forEach(function (other) {
          var isAll = other.getAttribute('data-history-filter') === 'all';
          other.classList.toggle('is-active', isAll);
          other.setAttribute('aria-pressed', isAll ? 'true' : 'false');
        });
        applyFilters();
      });
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    initThemeToggle();
    initNavigation();
    initChatbot();
    initAnimatedCounters();
    initRevealAnimations();
    initAnimatedBars();
    initLeafUpload();
    initLiveScanner();
    initFertilizerForm();
    initFertilizerInteractiveControls();
    initHistoryFilter();
  });
})();
