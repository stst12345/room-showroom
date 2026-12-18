/* 🛋️ 핀룸 관리자 (/admin) */
(function () {
  'use strict';

  var state = {
    tab: 'dashboard',
    roomType: 'all',
    roomStatus: 'all',
    commentStatus: 'all',
  };

  function $(sel) { return document.querySelector(sel); }
  function $$(sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); }
  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function fmtNum(n) { return Number(n || 0).toLocaleString('ko-KR'); }
  function fmtPrice(n) { return Number(n || 0).toLocaleString('ko-KR') + '원'; }
  function fmtDate(iso) { return iso ? String(iso).slice(0, 10) : ''; }

  var toastTimer = null;
  function toast(message) {
    var el = $('#admin-toast');
    el.textContent = message;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.hidden = true; }, 2600);
  }

  function api(path, options) {
    options = options || {};
    var init = { method: options.method || 'GET', headers: { 'Accept': 'application/json' }, credentials: 'same-origin' };
    if (options.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body);
    }
    return fetch(path, init).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        return { status: res.status, data: data };
      });
    });
  }

  function showLogin() {
    $('#app-view').hidden = true;
    $('#login-view').hidden = false;
  }

  function showApp() {
    $('#login-view').hidden = true;
    $('#app-view').hidden = false;
  }

  function handleAuth(res) {
    if (res.status === 401) {
      showLogin();
      var le = $('#login-error');
      le.textContent = '로그인이 필요해요.';
      le.hidden = false;
      return false;
    }
    return true;
  }

  // ───────────── 로그인 ─────────────

  function submitLogin(e) {
    e.preventDefault();
    var errEl = $('#login-error');
    errEl.hidden = true;
    var username = $('#admin-username').value.trim();
    var password = $('#admin-password').value;
    if (!username || !password) { errEl.textContent = '아이디와 비밀번호를 모두 입력해 주세요.'; errEl.hidden = false; return; }
    var btn = $('#login-btn');
    btn.disabled = true;
    api('/api/admin/login', { method: 'POST', body: { username: username, password: password } }).then(function (res) {
      btn.disabled = false;
      if (res.status === 200 && res.data.ok) {
        $('#admin-password').value = '';
        showApp();
        toast('로그인했어요.');
        loadOverview();
      } else {
        errEl.textContent = (res.data && res.data.message) || '아이디 또는 비밀번호가 맞지 않아요.';
        errEl.hidden = false;
      }
    }).catch(function () {
      btn.disabled = false;
      errEl.textContent = '네트워크 연결을 확인해 주세요.';
      errEl.hidden = false;
    });
  }

  function logout() {
    api('/api/admin/logout', { method: 'POST', body: {} }).then(function () {
      showLogin();
      toast('로그아웃했어요.');
    });
  }

  // ───────────── 탭 ─────────────

  function switchTab(tab) {
    state.tab = tab;
    $$('.admin-tab').forEach(function (btn) { btn.classList.toggle('active', btn.getAttribute('data-tab') === tab); });
    $$('.admin-tab-panel').forEach(function (panel) { panel.hidden = panel.id !== ('tab-' + tab); });
    if (tab === 'dashboard') loadOverview();
    if (tab === 'rooms') loadAdminRooms();
    if (tab === 'comments') loadAdminComments();
  }

  // ───────────── 통계 대시보드 ─────────────

  function statCard(label, value, sub, highlight) {
    return '<div class="stat-card' + (highlight ? ' highlight' : '') + '">' +
      '<span class="stat-label">' + esc(label) + '</span>' +
      '<span class="stat-value">' + esc(value) + '</span>' +
      '<span class="stat-sub">' + esc(sub) + '</span>' +
      '</div>';
  }

  function renderStats(s) {
    var cards = [
      statCard('총 룸', fmtNum(s.roomCount), '공식 ' + s.officialRoomCount + ' · 유저 ' + s.userRoomCount),
      statCard('총 + 핀', fmtNum(s.pinCount), '상품 핀 개수'),
      statCard('누적 핀 클릭', fmtNum(s.totalClicks), '쿠팡 이동 기록', true),
      statCard('오늘 핀 클릭', fmtNum(s.todayClicks), 'KST 오늘'),
      statCard('7일 핀 클릭', fmtNum(s.weekClicks), '최근 7일 합계'),
      statCard('총 좋아요', fmtNum(s.likeCount), '하트 누적'),
      statCard('총 댓글', fmtNum(s.commentCount), '숨김 ' + s.hiddenCommentCount + ' · 미처리 신고 ' + s.openReportCount),
      statCard('관리 대기', fmtNum(s.hiddenRoomCount + s.deletedRoomCount), '숨김 룸 ' + s.hiddenRoomCount + ' · 삭제 룸 ' + s.deletedRoomCount),
    ];
    $('#stat-cards').innerHTML = cards.join('');
  }

  function renderTrend(trend) {
    var max = 1;
    var sum = 0;
    trend.forEach(function (d) { max = Math.max(max, d.clicks); sum += d.clicks; });
    var avg = trend.length ? Math.round(sum / trend.length) : 0;
    $('#trend-summary').textContent = '7일 합계 ' + fmtNum(sum) + ' · 하루 평균 ' + fmtNum(avg);
    $('#trend-chart').innerHTML = trend.map(function (d, i) {
      var pct = Math.max(2, Math.round((d.clicks / max) * 100));
      var today = i === trend.length - 1 ? ' is-today' : '';
      return '<div class="trend-col' + today + '" data-date="' + esc(d.date) + '" data-clicks="' + d.clicks + '">' +
        '<span class="trend-value">' + fmtNum(d.clicks) + '</span>' +
        '<div class="trend-bar-track"><div class="trend-bar" style="height:' + pct + '%"></div></div>' +
        '<span class="trend-label">' + esc(d.label) + (today ? ' (오늘)' : '') + '</span>' +
        '</div>';
    }).join('');
  }

  function renderTopRooms(rows) {
    var wrap = $('#top-rooms');
    if (!rows.length) { wrap.innerHTML = '<div class="empty">아직 룸이 없어요.</div>'; return; }
    wrap.innerHTML = rows.map(function (r, i) {
      return '<div class="rank-row" data-room-id="' + r.id + '">' +
        '<span class="rank-no">' + (i + 1) + '</span>' +
        '<img class="rank-thumb" src="' + esc(r.imageUrl) + '" alt="" loading="lazy">' +
        '<div class="rank-main">' +
          '<span class="rank-title">' + esc(r.title) + '</span>' +
          '<span class="rank-sub">' + esc(r.categoryLabel) + ' · ' + (r.type === 'user' ? '유저 룸' : '공식 룸') +
            ' · ♥ ' + fmtNum(r.likes) + ' · 💬 ' + fmtNum(r.comments) + '</span>' +
        '</div>' +
        '<div class="rank-metric"><b>' + fmtNum(r.clicks) + '</b><span>클릭</span></div>' +
        '</div>';
    }).join('');
  }

  function renderTopPins(rows) {
    var wrap = $('#top-pins');
    if (!rows.length) { wrap.innerHTML = '<div class="empty">아직 핀이 없어요.</div>'; return; }
    wrap.innerHTML = rows.map(function (p, i) {
      return '<div class="rank-row" data-pin-id="' + p.pinId + '" data-room-id="' + p.roomId + '">' +
        '<span class="rank-no">' + (i + 1) + '</span>' +
        '<span class="rank-emoji" aria-hidden="true">' + esc(p.emoji || '🛋️') + '</span>' +
        '<div class="rank-main">' +
          '<span class="rank-title">' + esc(p.productName) + '</span>' +
          '<span class="rank-sub">' + esc(p.roomTitle) + (p.brand ? ' · ' + esc(p.brand) : '') +
            (p.price > 0 ? ' · ' + fmtPrice(p.price) : '') + '</span>' +
        '</div>' +
        '<div class="rank-metric"><b>' + fmtNum(p.clicks) + '</b><span>클릭</span></div>' +
        '</div>';
    }).join('');
  }

  function loadOverview() {
    return api('/api/admin/overview').then(function (res) {
      if (!handleAuth(res)) return;
      if (res.status !== 200 || !res.data.ok) { toast('통계를 불러오지 못했어요.'); return; }
      renderStats(res.data.stats);
      renderTrend(res.data.trend || []);
      renderTopRooms(res.data.topRooms || []);
      renderTopPins(res.data.topPins || []);
    }).catch(function () { toast('네트워크 연결을 확인해 주세요.'); });
  }

  // ───────────── 룸 관리 ─────────────

  function loadAdminRooms() {
    var qs = '?type=' + encodeURIComponent(state.roomType) + '&status=' + encodeURIComponent(state.roomStatus);
    return api('/api/admin/rooms' + qs).then(function (res) {
      if (!handleAuth(res)) return;
      if (res.status !== 200 || !res.data.ok) { toast('룸 목록을 불러오지 못했어요.'); return; }
      var rooms = res.data.rooms || [];
      $('#room-count').textContent = '총 ' + res.data.total + '개';
      var wrap = $('#admin-rooms');
      if (!rooms.length) { wrap.innerHTML = '<div class="empty">조건에 맞는 룸이 없어요.</div>'; return; }
      wrap.innerHTML = rooms.map(function (r) {
        var actions = '';
        if (r.status === 'active') actions += '<button type="button" class="act-btn" data-room-act="hide" data-id="' + r.id + '">숨김</button>';
        if (r.status === 'hidden') actions += '<button type="button" class="act-btn" data-room-act="restore" data-id="' + r.id + '">복구</button>';
        if (r.status !== 'deleted') actions += '<button type="button" class="act-btn danger" data-room-act="delete" data-id="' + r.id + '">삭제</button>';
        return '<div class="admin-item is-' + esc(r.status) + '" data-room-id="' + r.id + '">' +
          '<img class="item-thumb" src="' + esc(r.imageUrl) + '" alt="" loading="lazy">' +
          '<div class="item-main">' +
            '<span class="item-title">' + esc(r.title) +
              '<span class="badge ' + (r.type === 'user' ? 'user' : 'official') + '">' + (r.type === 'user' ? '유저 룸' : '공식 룸') + '</span>' +
              '<span class="badge ' + esc(r.status) + '">' + ({ active: '공개', hidden: '숨김', deleted: '삭제' }[r.status] || r.status) + '</span>' +
            '</span>' +
            '<span class="item-sub">' + esc(r.categoryLabel) + ' · @' + esc(r.authorNick) + ' · ' + fmtDate(r.createdAt) + '</span>' +
            '<span class="item-meta"><span>♥ ' + fmtNum(r.likeCount) + '</span><span>💬 ' + fmtNum(r.commentCount) + '</span>' +
              '<span>🖱 ' + fmtNum(r.clickCount) + '</span><span>+ 핀 ' + fmtNum(r.pinCount) + '</span></span>' +
          '</div>' +
          '<div class="item-actions">' + actions + '</div>' +
          '</div>';
      }).join('');
    }).catch(function () { toast('네트워크 연결을 확인해 주세요.'); });
  }

  function handleRoomAction(btn) {
    var act = btn.getAttribute('data-room-act');
    var id = Number(btn.getAttribute('data-id'));
    if (act === 'delete' && !window.confirm('이 룸을 삭제할까요? 삭제한 룸은 되살릴 수 없어요.')) return;
    var req;
    if (act === 'delete') req = api('/api/admin/rooms/' + id, { method: 'DELETE' });
    else req = api('/api/admin/rooms/' + id + '/' + act, { method: 'POST', body: {} });
    req.then(function (res) {
      if (!handleAuth(res)) return;
      if (res.status === 200 && res.data.ok) {
        toast(res.data.message || '처리했어요.');
        loadAdminRooms();
        loadOverview();
      } else {
        toast((res.data && res.data.message) || '처리하지 못했어요.');
      }
    }).catch(function () { toast('네트워크 연결을 확인해 주세요.'); });
  }

  // ───────────── 댓글 관리 ─────────────

  function loadAdminComments() {
    var qs = '?status=' + encodeURIComponent(state.commentStatus);
    return api('/api/admin/comments' + qs).then(function (res) {
      if (!handleAuth(res)) return;
      if (res.status !== 200 || !res.data.ok) { toast('댓글 목록을 불러오지 못했어요.'); return; }
      var comments = res.data.comments || [];
      $('#comment-count').textContent = '총 ' + res.data.total + '개';
      var wrap = $('#admin-comments');
      if (!comments.length) { wrap.innerHTML = '<div class="empty">조건에 맞는 댓글이 없어요.</div>'; return; }
      wrap.innerHTML = comments.map(function (c) {
        var actions = c.isHidden
          ? '<button type="button" class="act-btn" data-comment-act="restore" data-id="' + c.id + '">복구</button>'
          : '<button type="button" class="act-btn" data-comment-act="hide" data-id="' + c.id + '">숨김</button>';
        actions += '<button type="button" class="act-btn danger" data-comment-act="delete" data-id="' + c.id + '">삭제</button>';
        return '<div class="admin-item' + (c.isHidden ? ' is-hidden' : '') + '" data-comment-id="' + c.id + '">' +
          '<div class="item-main">' +
            '<span class="item-title">' + esc(c.authorNick) +
              (c.isHidden ? '<span class="badge hidden">숨김</span>' : '<span class="badge active">공개</span>') +
              (c.reportCount > 0 ? '<span class="badge report">신고 ' + c.reportCount + '</span>' : '') +
            '</span>' +
            '<span class="comment-body-text">' + esc(c.body) + '</span>' +
            '<span class="item-sub">' + esc(c.roomTitle) + ' (룸 #' + c.roomId + ') · ' + fmtDate(c.createdAt) + '</span>' +
          '</div>' +
          '<div class="item-actions">' + actions + '</div>' +
          '</div>';
      }).join('');
    }).catch(function () { toast('네트워크 연결을 확인해 주세요.'); });
  }

  function handleCommentAction(btn) {
    var act = btn.getAttribute('data-comment-act');
    var id = Number(btn.getAttribute('data-id'));
    if (act === 'delete' && !window.confirm('이 댓글을 삭제할까요?')) return;
    var req;
    if (act === 'delete') req = api('/api/admin/comments/' + id, { method: 'DELETE' });
    else req = api('/api/admin/comments/' + id + '/' + act, { method: 'POST', body: {} });
    req.then(function (res) {
      if (!handleAuth(res)) return;
      if (res.status === 200 && res.data.ok) {
        toast(res.data.message || '처리했어요.');
        loadAdminComments();
        loadOverview();
      } else {
        toast((res.data && res.data.message) || '처리하지 못했어요.');
      }
    }).catch(function () { toast('네트워크 연결을 확인해 주세요.'); });
  }

  // ───────────── 이벤트 ─────────────

  function bind() {
    $('#login-form').addEventListener('submit', submitLogin);
    $('#logout-btn').addEventListener('click', logout);
    $('#refresh-btn').addEventListener('click', function () { loadOverview(); toast('통계를 새로 불러왔어요.'); });
    $$('.admin-tab').forEach(function (btn) {
      btn.addEventListener('click', function () { switchTab(btn.getAttribute('data-tab')); });
    });
    $('#room-type-chips').addEventListener('click', function (e) {
      var chip = e.target.closest('.chip');
      if (!chip) return;
      state.roomType = chip.getAttribute('data-type');
      $$('#room-type-chips .chip').forEach(function (c) { c.classList.toggle('active', c === chip); });
      loadAdminRooms();
    });
    $('#room-status-select').addEventListener('change', function (e) {
      state.roomStatus = e.target.value;
      loadAdminRooms();
    });
    $('#comment-status-chips').addEventListener('click', function (e) {
      var chip = e.target.closest('.chip');
      if (!chip) return;
      state.commentStatus = chip.getAttribute('data-status');
      $$('#comment-status-chips .chip').forEach(function (c) { c.classList.toggle('active', c === chip); });
      loadAdminComments();
    });
    $('#admin-rooms').addEventListener('click', function (e) {
      var btn = e.target.closest('[data-room-act]');
      if (btn) handleRoomAction(btn);
    });
    $('#admin-comments').addEventListener('click', function (e) {
      var btn = e.target.closest('[data-comment-act]');
      if (btn) handleCommentAction(btn);
    });
  }

  function init() {
    bind();
    api('/api/admin/me').then(function (res) {
      if (res.status === 200 && res.data.ok) {
        showApp();
        loadOverview();
      } else {
        showLogin();
      }
    }).catch(function () { showLogin(); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
