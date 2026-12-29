/* ==========================================================================
   AgroSense Native Vector Dashboard Chart Engine (Zero Dependencies)
   Strict safe DOM construction: createElement, createElementNS, textContent.
   ========================================================================== */

(function () {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function svgEl(tag, attrs) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        if (attrs[k] !== undefined && attrs[k] !== null) {
          node.setAttribute(k, String(attrs[k]));
        }
      });
    }
    return node;
  }

  function prefersReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches
    );
  }

  function fmtPct(count, total) {
    if (!total || total <= 0) return '0%';
    var val = (count / total) * 100;
    return val % 1 === 0 || val >= 10 ? val.toFixed(0) + '%' : val.toFixed(1) + '%';
  }

  function readPalette() {
    var cs = window.getComputedStyle(document.documentElement);
    function tok(name, fallback) {
      var v = cs.getPropertyValue(name);
      return v && v.trim() ? v.trim() : fallback;
    }
    return {
      series: [
        tok('--chart-series-1', '#15803d'),
        tok('--chart-series-2', '#0f766e'),
        tok('--chart-series-3', '#a7561b'),
        tok('--chart-series-4', '#14532d'),
        tok('--chart-series-5', '#4f6d7a'),
        tok('--chart-series-6', '#65a30d')
      ],
      leaf: tok('--chart-leaf', '#15803d'),
      soil: tok('--chart-soil', '#a7561b'),
      good: tok('--chart-good', '#15803d'),
      warn: tok('--chart-warn', '#d97706'),
      danger: tok('--chart-danger', '#dc2626'),
      neutral: tok('--chart-neutral', '#9ca3af')
    };
  }

  /* ------------------------------------------------------------------------
     Shared Floating Tooltip Controller
     ------------------------------------------------------------------------ */
  function createTooltipController() {
    var tip = el('div', 'agro-chart-tooltip');
    tip.setAttribute('role', 'tooltip');
    tip.setAttribute('aria-hidden', 'true');
    document.body.appendChild(tip);

    var active = false;

    function position(evtOrRect) {
      var pad = 12;
      var offset = 14;
      var cx = window.innerWidth / 2;
      var cy = window.innerHeight / 2;

      if (evtOrRect && typeof evtOrRect.clientX === 'number' && typeof evtOrRect.clientY === 'number') {
        cx = evtOrRect.clientX;
        cy = evtOrRect.clientY;
      } else if (evtOrRect && typeof evtOrRect.getBoundingClientRect === 'function') {
        var r = evtOrRect.getBoundingClientRect();
        cx = r.left + r.width / 2;
        cy = r.top;
      }

      var rect = tip.getBoundingClientRect();
      var left = cx + offset;
      var top = cy - rect.height - 10;

      if (left + rect.width + pad > window.innerWidth) {
        left = cx - rect.width - offset;
      }
      if (left < pad) {
        left = pad;
      }
      if (top < pad) {
        top = cy + offset;
      }
      if (top + rect.height + pad > window.innerHeight) {
        top = Math.max(pad, window.innerHeight - rect.height - pad);
      }

      tip.style.left = Math.round(left) + 'px';
      tip.style.top = Math.round(top) + 'px';
    }

    function show(evtOrRect, title, rows) {
      tip.replaceChildren();
      tip.appendChild(el('div', 'agro-tooltip-title', title || ''));

      var list = el('div', 'agro-tooltip-rows');
      (rows || []).forEach(function (row) {
        var line = el('div', 'agro-tooltip-row');
        var left = el('span', 'agro-tooltip-left');
        var dot = el('span', 'agro-tooltip-dot');
        if (row.color) dot.style.backgroundColor = row.color;
        left.appendChild(dot);
        left.appendChild(el('span', '', row.label || ''));
        line.appendChild(left);
        line.appendChild(el('span', 'agro-tooltip-val', row.value || ''));
        list.appendChild(line);
      });
      tip.appendChild(list);

      tip.setAttribute('aria-hidden', 'false');
      tip.classList.add('is-visible');
      active = true;
      position(evtOrRect);
    }

    function move(evt) {
      if (active) position(evt);
    }

    function hide() {
      if (!active) return;
      active = false;
      tip.classList.remove('is-visible');
      tip.setAttribute('aria-hidden', 'true');
    }

    return { show: show, move: move, hide: hide };
  }

  /* ------------------------------------------------------------------------
     1. Leaf Screening Donut Chart (#chartLeafDonut)
     ------------------------------------------------------------------------ */
  function renderLeafDonut(mount, data, palette, tooltip, skipAnim) {
    if (!mount) return;
    var items = Array.isArray(data.disease_classes) ? data.disease_classes : [];
    var total = data.totals && Number(data.totals.disease) ? Number(data.totals.disease) : 0;
    if (!items.length || total <= 0) return;

    mount.replaceChildren();

    var layout = el('div', 'agro-donut-layout');
    var wrap = el('div', 'agro-donut-wrap');
    var svg = svgEl('svg', {
      viewBox: '0 0 180 180',
      class: 'agro-donut-svg',
      role: 'img',
      'aria-label': 'Leaf screening distribution donut chart'
    });

    var radius = 68;
    var strokeW = 22;
    var circumference = 2 * Math.PI * radius;
    var gap = items.length > 1 ? 2.5 : 0;

    svg.appendChild(
      svgEl('circle', {
        cx: 90,
        cy: 90,
        r: radius,
        'stroke-width': strokeW,
        class: 'agro-donut-track'
      })
    );

    var center = el('div', 'agro-donut-center');
    var centerVal = el('div', 'agro-donut-center-val', String(total));
    var centerLabel = el('div', 'agro-donut-center-label', 'Leaf Scans');
    center.appendChild(centerVal);
    center.appendChild(centerLabel);

    var legend = el('div', 'agro-legend-list');
    var arcs = [];
    var rows = [];
    var reduce = skipAnim || prefersReducedMotion();
    var offset = 0;

    function setActive(activeIdx) {
      if (activeIdx === null || activeIdx === undefined) {
        centerVal.textContent = String(total);
        centerLabel.textContent = 'Leaf Scans';
        arcs.forEach(function (a) {
          a.classList.remove('is-active', 'is-dimmed');
        });
        rows.forEach(function (r) {
          r.classList.remove('is-active', 'is-dimmed');
        });
        return;
      }

      var item = items[activeIdx];
      var pct = ((item.count / total) * 100).toFixed(1) + '%';
      centerVal.textContent = String(item.count);
      centerLabel.textContent = pct;

      arcs.forEach(function (a, i) {
        a.classList.toggle('is-active', i === activeIdx);
        a.classList.toggle('is-dimmed', i !== activeIdx);
      });
      rows.forEach(function (r, i) {
        r.classList.toggle('is-active', i === activeIdx);
        r.classList.toggle('is-dimmed', i !== activeIdx);
      });
    }

    items.forEach(function (item, idx) {
      var color = palette.series[idx % palette.series.length];
      var rawLen = (item.count / total) * circumference;
      var arcLen = Math.max(0.5, rawLen - gap);
      var targetOffset = -offset;
      offset += rawLen;

      var circle = svgEl('circle', {
        cx: 90,
        cy: 90,
        r: radius,
        'stroke-width': strokeW,
        stroke: color,
        'stroke-dasharray': arcLen.toFixed(2) + ' ' + circumference.toFixed(2),
        'stroke-dashoffset': reduce ? targetOffset.toFixed(2) : (targetOffset + arcLen).toFixed(2),
        transform: 'rotate(-90 90 90)',
        class: 'agro-donut-seg',
        tabindex: '0',
        role: 'graphics-symbol',
        'aria-label': item.label + ': ' + item.count + ' scans (' + fmtPct(item.count, total) + ')'
      });

      if (!reduce) {
        requestAnimationFrame(function () {
          requestAnimationFrame(function () {
            circle.setAttribute('stroke-dashoffset', targetOffset.toFixed(2));
          });
        });
      }

      var rowBtn = el('button', 'agro-legend-row');
      rowBtn.type = 'button';
      var left = el('span', 'agro-legend-left');
      var swatch = el('span', 'agro-legend-swatch');
      swatch.style.backgroundColor = color;
      left.appendChild(swatch);
      left.appendChild(el('span', 'agro-legend-name', item.label));

      var stats = el('span', 'agro-legend-stats');
      stats.appendChild(el('span', 'agro-legend-count', String(item.count)));
      stats.appendChild(el('span', 'agro-legend-pct', fmtPct(item.count, total)));

      rowBtn.appendChild(left);
      rowBtn.appendChild(stats);

      var tipRows = [
        { color: color, label: 'Screenings', value: String(item.count) },
        { color: color, label: 'Share', value: ((item.count / total) * 100).toFixed(1) + '%' }
      ];

      function onEnter(evt) {
        setActive(idx);
        tooltip.show(evt, item.label, tipRows);
      }
      function onFocus() {
        setActive(idx);
        tooltip.show(rowBtn, item.label, tipRows);
      }
      function onLeave() {
        setActive(null);
        tooltip.hide();
      }

      circle.addEventListener('mouseenter', onEnter);
      circle.addEventListener('mousemove', tooltip.move);
      circle.addEventListener('mouseleave', onLeave);
      circle.addEventListener('focus', function () {
        setActive(idx);
        tooltip.show(circle, item.label, tipRows);
      });
      circle.addEventListener('blur', onLeave);

      rowBtn.addEventListener('mouseenter', onEnter);
      rowBtn.addEventListener('mousemove', tooltip.move);
      rowBtn.addEventListener('mouseleave', onLeave);
      rowBtn.addEventListener('focus', onFocus);
      rowBtn.addEventListener('blur', onLeave);

      svg.appendChild(circle);
      arcs.push(circle);
      rows.push(rowBtn);
      legend.appendChild(rowBtn);
    });

    wrap.appendChild(svg);
    wrap.appendChild(center);
    layout.appendChild(wrap);
    layout.appendChild(legend);
    mount.appendChild(layout);
  }

  /* ------------------------------------------------------------------------
     2. Ranked Horizontal Bars (#chartFertilizerBars, #chartCropMix, #chartSoilMix)
     ------------------------------------------------------------------------ */
  function renderRankedBars(mount, items, total, opts, palette, tooltip, skipAnim) {
    if (!mount) return;
    if (!Array.isArray(items) || !items.length || !total || total <= 0) return;

    mount.replaceChildren();
    var options = opts || {};
    var tone = options.tone === 'leaf' ? 'leaf' : 'soil';
    var barColor = options.color || (tone === 'leaf' ? palette.leaf : palette.soil);
    var unitLabel = options.unitLabel || 'records';
    var reduce = skipAnim || prefersReducedMotion();

    var list = el('div', 'agro-rank-list');
    var fills = [];

    items.forEach(function (item, idx) {
      var share = (item.count / total) * 100;
      var targetWidth = item.count > 0 ? Math.max(4, Math.min(100, share)) : 0;
      var fillColor = options.useSeriesColors
        ? palette.series[idx % palette.series.length]
        : barColor;

      var row = el('div', 'agro-rank-row');
      row.setAttribute('tabindex', '0');
      row.setAttribute('role', 'group');
      row.setAttribute('aria-label', item.label + ': ' + item.count + ' ' + unitLabel + ' (' + fmtPct(item.count, total) + ')');

      var head = el('div', 'agro-rank-head');
      head.appendChild(el('span', 'agro-rank-label', item.label));

      var meta = el('span', 'agro-rank-meta');
      meta.appendChild(el('strong', '', String(item.count)));
      meta.appendChild(el('span', '', fmtPct(item.count, total)));
      head.appendChild(meta);

      var track = el('div', 'agro-rank-track');
      var fill = el('div', tone === 'leaf' ? 'agro-rank-fill is-leaf' : 'agro-rank-fill');
      fill.style.backgroundColor = fillColor;
      fill.style.width = reduce ? targetWidth.toFixed(1) + '%' : '0%';
      track.appendChild(fill);

      var tipRows = [
        { color: fillColor, label: 'Count', value: item.count + ' ' + unitLabel },
        { color: fillColor, label: 'Share', value: share.toFixed(1) + '%' }
      ];

      row.addEventListener('mouseenter', function (evt) {
        tooltip.show(evt, item.label, tipRows);
      });
      row.addEventListener('mousemove', tooltip.move);
      row.addEventListener('mouseleave', tooltip.hide);
      row.addEventListener('focus', function () {
        tooltip.show(row, item.label, tipRows);
      });
      row.addEventListener('blur', tooltip.hide);

      row.appendChild(head);
      row.appendChild(track);
      list.appendChild(row);
      fills.push({ el: fill, width: targetWidth.toFixed(1) + '%' });
    });

    mount.appendChild(list);

    if (!reduce) {
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          fills.forEach(function (f) {
            f.el.style.width = f.width;
          });
        });
      });
    }
  }

  /* ------------------------------------------------------------------------
     3. Segmented Distribution Bar (#chartConfidenceSplit, #chartSoilSafetySplit)
     ------------------------------------------------------------------------ */
  function renderSegmentedBar(mount, segments, total, statsLine, opts, tooltip, skipAnim) {
    if (!mount) return;
    if (!Array.isArray(segments) || !segments.length || !total || total <= 0) return;

    mount.replaceChildren();
    var options = opts || {};
    var colorMap = options.colorMap || {};
    var reduce = skipAnim || prefersReducedMotion();

    var wrap = el('div', 'agro-seg-wrap');
    var bar = el('div', 'agro-seg-bar');
    bar.setAttribute('role', 'img');
    bar.setAttribute('aria-label', options.ariaLabel || 'Segmented distribution chart');

    var legend = el('div', 'agro-seg-legend');
    var sliceEls = [];
    var tiles = [];

    function highlight(activeKey) {
      sliceEls.forEach(function (s) {
        s.el.classList.toggle('is-dimmed', Boolean(activeKey && s.key !== activeKey));
      });
      tiles.forEach(function (t) {
        t.el.classList.toggle('is-active', Boolean(activeKey && t.key === activeKey));
      });
    }

    segments.forEach(function (seg) {
      var color = colorMap[seg.key] || '#9ca3af';
      var share = (seg.count / total) * 100;
      var tipRows = [
        { color: color, label: 'Count', value: String(seg.count) },
        { color: color, label: 'Share', value: share.toFixed(1) + '%' }
      ];

      if (seg.count > 0) {
        var slice = el('button', 'agro-seg-slice');
        slice.type = 'button';
        slice.style.backgroundColor = color;
        slice.style.width = reduce ? share.toFixed(2) + '%' : '0%';
        slice.setAttribute('aria-label', seg.label + ': ' + seg.count + ' (' + fmtPct(seg.count, total) + ')');

        slice.addEventListener('mouseenter', function (evt) {
          highlight(seg.key);
          tooltip.show(evt, seg.label, tipRows);
        });
        slice.addEventListener('mousemove', tooltip.move);
        slice.addEventListener('mouseleave', function () {
          highlight(null);
          tooltip.hide();
        });
        slice.addEventListener('focus', function () {
          highlight(seg.key);
          tooltip.show(slice, seg.label, tipRows);
        });
        slice.addEventListener('blur', function () {
          highlight(null);
          tooltip.hide();
        });

        bar.appendChild(slice);
        sliceEls.push({ key: seg.key, el: slice, width: share.toFixed(2) + '%' });
      }

      var tile = el('button', 'agro-seg-tile');
      tile.type = 'button';
      var head = el('span', 'agro-seg-tile-head');
      var dot = el('span', 'agro-tooltip-dot');
      dot.style.backgroundColor = color;
      head.appendChild(dot);
      head.appendChild(el('span', 'agro-seg-tile-label', seg.label));

      var valWrap = el('span', 'agro-seg-tile-val', String(seg.count));
      valWrap.appendChild(el('span', 'agro-seg-tile-pct', fmtPct(seg.count, total)));

      tile.appendChild(head);
      tile.appendChild(valWrap);

      tile.addEventListener('mouseenter', function (evt) {
        highlight(seg.key);
        tooltip.show(evt, seg.label, tipRows);
      });
      tile.addEventListener('mousemove', tooltip.move);
      tile.addEventListener('mouseleave', function () {
        highlight(null);
        tooltip.hide();
      });
      tile.addEventListener('focus', function () {
        highlight(seg.key);
        tooltip.show(tile, seg.label, tipRows);
      });
      tile.addEventListener('blur', function () {
        highlight(null);
        tooltip.hide();
      });

      legend.appendChild(tile);
      tiles.push({ key: seg.key, el: tile });
    });

    wrap.appendChild(bar);
    wrap.appendChild(legend);

    if (Array.isArray(statsLine) && statsLine.length) {
      var strip = el('div', 'agro-stat-micro-strip');
      statsLine.forEach(function (pair) {
        var item = el('span', 'agro-stat-micro-item', pair.label);
        item.appendChild(el('strong', '', pair.value));
        strip.appendChild(item);
      });
      wrap.appendChild(strip);
    }

    mount.appendChild(wrap);

    if (!reduce) {
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          sliceEls.forEach(function (s) {
            s.el.style.width = s.width;
          });
        });
      });
    }
  }

  /* ------------------------------------------------------------------------
     4. Activity Trend Grouped Bar Chart (#chartActivityTrend)
     ------------------------------------------------------------------------ */
  function renderActivityTrend(mount, trend, palette, tooltip, skipAnim) {
    if (!mount) return;
    if (!Array.isArray(trend) || !trend.length) return;

    mount.replaceChildren();

    var width = 640;
    var height = 230;
    var padLeft = 36;
    var padRight = 18;
    var padTop = 18;
    var padBottom = 36;
    var plotW = width - padLeft - padRight;
    var plotH = height - padTop - padBottom;
    var baseY = padTop + plotH;

    var rawMax = 0;
    trend.forEach(function (pt) {
      rawMax = Math.max(rawMax, Number(pt.disease || 0), Number(pt.fertilizer || 0));
    });
    var maxY = Math.max(2, Math.ceil(rawMax));
    if (maxY % 2 !== 0) maxY += 1;

    var wrap = el('div', 'agro-trend-wrap');
    var svg = svgEl('svg', {
      viewBox: '0 0 ' + width + ' ' + height,
      preserveAspectRatio: 'xMidYMid meet',
      class: 'agro-trend-svg',
      role: 'img',
      'aria-label': 'Activity trend grouped bar chart by recorded date'
    });

    // Horizontal integer gridlines: 0, mid, maxY
    [0, maxY / 2, maxY].forEach(function (tick) {
      var y = baseY - (tick / maxY) * plotH;
      svg.appendChild(
        svgEl('line', {
          x1: padLeft,
          y1: y.toFixed(1),
          x2: width - padRight,
          y2: y.toFixed(1),
          class: tick === 0 ? 'agro-trend-baseline' : 'agro-trend-gridline'
        })
      );
      var lbl = svgEl('text', {
        x: padLeft - 8,
        y: (y + 4).toFixed(1),
        'text-anchor': 'end',
        class: 'agro-trend-axis-label'
      });
      lbl.textContent = String(Math.round(tick));
      svg.appendChild(lbl);
    });

    var slotW = plotW / trend.length;
    var pairGap = 6;
    var barW = Math.min(26, Math.max(8, (slotW * 0.56 - pairGap) / 2));
    var reduce = skipAnim || prefersReducedMotion();
    var animatedBars = [];

    function barPath(x, y, w, h, r) {
      if (h <= 0) return '';
      var rr = Math.min(r, w / 2, h);
      return (
        'M ' + x.toFixed(1) + ' ' + (y + h).toFixed(1) +
        ' L ' + x.toFixed(1) + ' ' + (y + rr).toFixed(1) +
        ' Q ' + x.toFixed(1) + ' ' + y.toFixed(1) + ' ' + (x + rr).toFixed(1) + ' ' + y.toFixed(1) +
        ' L ' + (x + w - rr).toFixed(1) + ' ' + y.toFixed(1) +
        ' Q ' + (x + w).toFixed(1) + ' ' + y.toFixed(1) + ' ' + (x + w).toFixed(1) + ' ' + (y + rr).toFixed(1) +
        ' L ' + (x + w).toFixed(1) + ' ' + (y + h).toFixed(1) +
        ' Z'
      );
    }

    trend.forEach(function (pt, idx) {
      var dVal = Math.max(0, Number(pt.disease || 0));
      var fVal = Math.max(0, Number(pt.fertilizer || 0));
      var tVal = Math.max(0, Number(pt.total || dVal + fVal));

      var slotX = padLeft + idx * slotW;
      var centerX = slotX + slotW / 2;
      var bandPad = Math.min(slotW * 0.42, 64);

      var group = svgEl('g', { class: 'agro-trend-group' });

      group.appendChild(
        svgEl('rect', {
          x: (centerX - bandPad).toFixed(1),
          y: padTop,
          width: (bandPad * 2).toFixed(1),
          height: plotH,
          rx: 6,
          class: 'agro-trend-band'
        })
      );

      var totalPairW = barW * 2 + pairGap;
      var leafX = centerX - totalPairW / 2;
      var soilX = leafX + barW + pairGap;

      var leafH = (dVal / maxY) * plotH;
      var soilH = (fVal / maxY) * plotH;

      if (leafH > 0) {
        var leafPath = svgEl('path', {
          d: barPath(leafX, baseY - leafH, barW, leafH, 5),
          class: reduce ? 'agro-trend-bar-leaf' : 'agro-trend-bar-leaf is-entering'
        });
        group.appendChild(leafPath);
        if (!reduce) animatedBars.push(leafPath);
      }

      if (soilH > 0) {
        var soilPath = svgEl('path', {
          d: barPath(soilX, baseY - soilH, barW, soilH, 5),
          class: reduce ? 'agro-trend-bar-soil' : 'agro-trend-bar-soil is-entering'
        });
        group.appendChild(soilPath);
        if (!reduce) animatedBars.push(soilPath);
      }

      var xLabel = svgEl('text', {
        x: centerX.toFixed(1),
        y: baseY + 22,
        'text-anchor': 'middle',
        class: 'agro-trend-axis-label'
      });
      xLabel.textContent = pt.label || pt.date || '';
      group.appendChild(xLabel);

      var hit = svgEl('rect', {
        x: slotX.toFixed(1),
        y: padTop,
        width: slotW.toFixed(1),
        height: plotH + padBottom,
        class: 'agro-trend-hit',
        tabindex: '0',
        role: 'graphics-symbol',
        'aria-label': (pt.label || pt.date) + ': ' + dVal + ' leaf screenings, ' + fVal + ' soil advisories'
      });

      var tipRows = [
        { color: palette.leaf, label: 'Leaf Screenings', value: String(dVal) },
        { color: palette.soil, label: 'Soil Advisories', value: String(fVal) },
        { color: palette.neutral, label: 'Total Checks', value: String(tVal) }
      ];

      hit.addEventListener('mouseenter', function (evt) {
        tooltip.show(evt, pt.label || pt.date || 'Activity', tipRows);
      });
      hit.addEventListener('mousemove', tooltip.move);
      hit.addEventListener('mouseleave', tooltip.hide);
      hit.addEventListener('focus', function () {
        tooltip.show(hit, pt.label || pt.date || 'Activity', tipRows);
      });
      hit.addEventListener('blur', tooltip.hide);

      group.appendChild(hit);
      svg.appendChild(group);
    });

    wrap.appendChild(svg);

    var legend = el('div', 'agro-trend-legend mt-2');
    [
      { color: palette.leaf, label: 'Leaf Screenings' },
      { color: palette.soil, label: 'Soil Advisories' }
    ].forEach(function (entry) {
      var item = el('span', 'agro-legend-item');
      var dot = el('span', 'agro-legend-dot');
      dot.style.backgroundColor = entry.color;
      item.appendChild(dot);
      item.appendChild(el('span', '', entry.label));
      legend.appendChild(item);
    });
    wrap.appendChild(legend);
    mount.appendChild(wrap);

    if (!reduce && animatedBars.length) {
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          animatedBars.forEach(function (b) {
            b.classList.remove('is-entering');
          });
        });
      });
    }
  }

  /* ------------------------------------------------------------------------
     Bootstrap & Live Theme Observer
     ------------------------------------------------------------------------ */
  function initDashboardCharts() {
    var dataEl = document.getElementById('dashboardChartData');
    if (!dataEl) return;

    var chartData;
    try {
      chartData = JSON.parse(dataEl.textContent || '{}');
    } catch (_err) {
      return;
    }
    if (!chartData || typeof chartData !== 'object') return;

    var tooltip = createTooltipController();

    function renderAll(skipAnim) {
      var palette = readPalette();
      var totals = chartData.totals || { disease: 0, fertilizer: 0, combined: 0 };
      var confStats = chartData.confidence_stats || {};
      var phStats = chartData.soil_ph_stats || {};

      try {
        renderLeafDonut(
          document.getElementById('chartLeafDonut'),
          chartData,
          palette,
          tooltip,
          skipAnim
        );
        renderRankedBars(
          document.getElementById('chartFertilizerBars'),
          chartData.fertilizer_categories || [],
          Number(totals.fertilizer || 0),
          { tone: 'soil', unitLabel: 'checks' },
          palette,
          tooltip,
          skipAnim
        );
        renderRankedBars(
          document.getElementById('chartCropMix'),
          chartData.crop_breakdown || [],
          Number(totals.fertilizer || 0),
          { tone: 'leaf', useSeriesColors: true, unitLabel: 'checks' },
          palette,
          tooltip,
          skipAnim
        );
        renderRankedBars(
          document.getElementById('chartSoilMix'),
          chartData.soil_breakdown || [],
          Number(totals.fertilizer || 0),
          { tone: 'soil', useSeriesColors: true, unitLabel: 'checks' },
          palette,
          tooltip,
          skipAnim
        );
        renderSegmentedBar(
          document.getElementById('chartConfidenceSplit'),
          confStats.buckets || [],
          Number(totals.disease || 0),
          [
            { label: 'Min', value: Number(confStats.min || 0).toFixed(1) + '%' },
            { label: 'Avg', value: Number(confStats.avg || 0).toFixed(1) + '%' },
            { label: 'Max', value: Number(confStats.max || 0).toFixed(1) + '%' }
          ],
          {
            ariaLabel: 'Leaf screening confidence breakdown',
            colorMap: {
              high: palette.good,
              moderate: palette.warn,
              low: palette.danger
            }
          },
          tooltip,
          skipAnim
        );
        renderSegmentedBar(
          document.getElementById('chartSoilSafetySplit'),
          phStats.zones || [],
          Number(totals.fertilizer || 0),
          [
            { label: 'Min pH', value: Number(phStats.min || 0).toFixed(1) },
            { label: 'Avg pH', value: Number(phStats.avg || 0).toFixed(1) },
            { label: 'Max pH', value: Number(phStats.max || 0).toFixed(1) }
          ],
          {
            ariaLabel: 'Soil pH safety zone breakdown',
            colorMap: {
              optimal: palette.good,
              acidic: palette.warn,
              alkaline: palette.danger
            }
          },
          tooltip,
          skipAnim
        );
        renderActivityTrend(
          document.getElementById('chartActivityTrend'),
          chartData.activity_trend || [],
          palette,
          tooltip,
          skipAnim
        );
      } catch (_err) {
        // Degrade gracefully without crashing page scripts.
      }
    }

    renderAll(false);

    if (typeof window.MutationObserver === 'function') {
      var observer = new MutationObserver(function () {
        tooltip.hide();
        renderAll(true);
      });
      observer.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ['data-theme']
      });
    }

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') tooltip.hide();
    });
    window.addEventListener('scroll', tooltip.hide, { passive: true });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initDashboardCharts);
  } else {
    initDashboardCharts();
  }
})();
