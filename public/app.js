/* 🛋️ 핀룸 — room.1yeol.com 프런트엔드 */
(function () {
  'use strict';

  var state = {
    config: null,
    rooms: [],
    stats: null,
    category: 'all',
    sort: 'hot',
    currentRoom: null,
    popover: null,
    voter: '',
    turnstile: { uploadWidget: null, commentWidget: null, uploadToken: '', commentToken: '', loaded: false },
    upload: {
      imageData: '',
      imageWidth: 0,
      imageHeight: 0,
      pins: [],
      pending: null,
      searchItems: [],
      selected: null,
      submitting: false,
    },
  };

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function fmtPrice(n) {
    var num = Number(n) || 0;
    return num.toLocaleString('ko-KR') + '원';
  }

  function fmtDate(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    return (d.getMonth() + 1) + '.' + String(d.getDate()).padStart(2, '0');
  }

  var toastTimer = null;
  function toast(message) {
    var el = $('#toast');
    el.textContent = message;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.hidden = true; }, 2600);
  }

  function getVoterId() {
    var key = 'pinroom_vid';
    var existing = null;
    try { existing = localStorage.getItem(key); } catch (e) { /* ignore */ }
    if (existing && /^[A-Za-z0-9_-]{8,64}$/.test(existing)) return existing;
    var rnd = '';
    try {
      var arr = new Uint8Array(12);
      crypto.getRandomValues(arr);
      rnd = Array.prototype.map.call(arr, function (b) { return ('0' + b.toString(16)).slice(-2); }).join('');
    } catch (e) {
      rnd = String(Date.now()) + Math.random().toString(16).slice(2, 12);
    }
    var id = 'v-' + rnd;
    try { localStorage.setItem(key, id); } catch (e) { /* ignore */ }
    return id;
  }

  function api(path, options) {
    options = options || {};
    var headers = { 'Accept': 'application/json' };
    if (state.voter) headers['X-Voter-Id'] = state.voter;
    var init = { method: options.method || 'GET', headers: headers };
    if (options.body !== undefined) {
      headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body);
    }
    return fetch(path, init).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        return { status: res.status, data: data };
      });
    });
  }

  function errText(result, fallback) {
    var d = result && result.data;
    if (!d) return fallback || '요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.';
    if (d.message) return d.message;
    return fallback || '요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.';
  }

  // ───────────────────────── 설정 · 애드센스 · Turnstile ─────────────────────────

  function loadConfig() {
    return api('/api/config').then(function (res) {
      if (res.status === 200 && res.data.ok) {
        state.config = res.data;
        applyConfig();
      }
    }).catch(function () { /* 오프라인 등 */ });
  }

  function applyConfig() {
    var cfg = state.config || {};
    var ads = cfg.adsense || {};
    var slots = ads.slots || {};
    $$('.ad-slot').forEach(function (slotEl) {
      var key = slotEl.getAttribute('data-slot');
      var ins = $('.adsbygoogle', slotEl);
      var slotId = slotIdOf(slots[key]);
      if (ins && slotId) ins.setAttribute('data-ad-slot', slotId);
      var on = !!(ads.enabled && slotId && /^\d{6,}$/.test(slotId) && !/^0+$/.test(slotId));
      slotEl.classList.toggle('ads-enabled', on);
      slotEl.classList.toggle('ads-off', !on);
      if (on) {
        if (slotEl.offsetParent === null) parkAdIns(slotEl);
        else activateAd(slotEl);
      }
    });
    if (ads.enabled && ads.client) {
      loadAdsenseScript(ads.client);
      initTurnstileWidgets();
    } else {
      initTurnstileWidgets();
    }
  }

  function slotIdOf(slot) {
    if (!slot) return '';
    if (typeof slot === 'string') return slot;
    return slot.id || '';
  }

  // 숨겨진 뷰(룸 상세)의 광고 ins는 DOM에서 잠시 떼어 둔다.
  // adsbygoogle.push({})는 DOM 순서상 다음 미처리 <ins>를 처리하므로, 숨겨진 ins가
  // 앞에 있으면 뒤 슬롯(하단 멀티플렉스)이 밀리고 폭 0 오류가 난다.
  var parkedAdIns = {};

  function parkAdIns(slotEl) {
    var key = slotEl.getAttribute('data-slot');
    if (parkedAdIns[key]) return;
    var ins = $('.adsbygoogle', slotEl);
    if (ins && ins.parentNode) {
      parkedAdIns[key] = ins;
      ins.parentNode.removeChild(ins);
    }
  }

  function restoreAdIns(slotEl) {
    var key = slotEl.getAttribute('data-slot');
    var ins = parkedAdIns[key];
    if (ins && !ins.parentNode) {
      var ph = $('.ad-placeholder', slotEl);
      if (ph) slotEl.insertBefore(ins, ph); else slotEl.appendChild(ins);
    }
  }

  function activateAd(slotEl) {
    if (!slotEl || slotEl.getAttribute('data-ad-activated') === '1') return;
    if (!slotEl.classList.contains('ads-enabled')) return;
    restoreAdIns(slotEl);
    // 화면에 보이지 않는 슬롯은 보여질 때까지 요청하지 않는다.
    if (slotEl.offsetParent === null) return;
    slotEl.setAttribute('data-ad-activated', '1');
    try {
      (window.adsbygoogle = window.adsbygoogle || []).push({});
    } catch (e) { /* 광고 로더 미준비 시 조용히 무시 */ }
  }

  function activateVisibleAds() {
    $$('.ad-slot.ads-enabled').forEach(activateAd);
  }

  function loadAdsenseScript(client) {
    if (document.querySelector('script[src*="adsbygoogle.js"]')) return;
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + encodeURIComponent(client);
    s.crossOrigin = 'anonymous';
    document.head.appendChild(s);
  }

  function initTurnstileWidgets() {
    var cfg = state.config || {};
    if (!cfg.turnstileEnabled || !cfg.turnstileSiteKey || state.turnstile.loaded) return;
    if (window.turnstile && window.turnstile.render) {
      renderTurnstile();
      return;
    }
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
    s.onload = renderTurnstile;
    document.head.appendChild(s);
  }

  function renderTurnstile() {
    if (state.turnstile.loaded || !window.turnstile) return;
    state.turnstile.loaded = true;
    try {
      state.turnstile.uploadWidget = window.turnstile.render('#upload-turnstile', {
        sitekey: state.config.turnstileSiteKey,
        callback: function (token) { state.turnstile.uploadToken = token; },
        'expired-callback': function () { state.turnstile.uploadToken = ''; },
        'error-callback': function () { state.turnstile.uploadToken = ''; },
      });
      state.turnstile.commentWidget = window.turnstile.render('#comment-turnstile', {
        sitekey: state.config.turnstileSiteKey,
        callback: function (token) { state.turnstile.commentToken = token; },
        'expired-callback': function () { state.turnstile.commentToken = ''; },
        'error-callback': function () { state.turnstile.commentToken = ''; },
      });
    } catch (e) { /* 위젯 렌더 실패 시 서버가 토큰 부재로 안내한다 */ }
  }

  // ───────────────────────── 피드 ─────────────────────────

  function loadRooms() {
    var qs = '?category=' + encodeURIComponent(state.category) + '&sort=' + encodeURIComponent(state.sort) + '&limit=60';
    return api('/api/rooms' + qs).then(function (res) {
      if (res.status !== 200 || !res.data.ok) {
        toast(errText(res, '룸 목록을 불러오지 못했어요.'));
        return;
      }
      state.rooms = res.data.rooms || [];
      state.stats = res.data.stats || null;
      renderFeed();
      renderHeroStats();
    }).catch(function () {
      toast('네트워크 연결을 확인해 주세요.');
    });
  }

  function renderHeroStats() {
    var el = $('#hero-stats');
    if (!el || !state.stats) return;
    var s = state.stats;
    el.innerHTML =
      '<span class="stat-pill">무드 룸 <b>' + s.roomCount + '</b></span>' +
      '<span class="stat-pill">상품 핀 <b>' + s.pinCount + '</b></span>' +
      '<span class="stat-pill">누적 핀 클릭 <b>' + Number(s.clickCount).toLocaleString('ko-KR') + '</b></span>' +
      '<span class="stat-pill">좋아요 <b>' + Number(s.likeCount).toLocaleString('ko-KR') + '</b></span>';
  }

  function pinsMarkup(room, dotsClass) {
    return (room.pins || []).map(function (pin) {
      return '<button type="button" class="pin-dot ' + (dotsClass || '') + '" data-pin-id="' + pin.id + '" data-room-id="' + room.id + '"' +
        ' style="left:' + Number(pin.x) + '%;top:' + Number(pin.y) + '%"' +
        ' aria-label="' + esc(pin.productName) + ' 상품 카드 보기">+</button>';
    }).join('');
  }

  function cardMarkup(room) {
    var typeBadge = room.type === 'user' ? '<span class="media-type user">유저 룸</span>' : '';
    return '' +
      '<article class="room-card" data-room-id="' + room.id + '" tabindex="0" aria-label="' + esc(room.title) + ' 룸 열기">' +
        '<div class="card-media">' +
          '<img src="' + esc(room.imageUrl) + '" alt="' + esc(room.title) + ' 인테리어 사진" loading="lazy">' +
          typeBadge +
          pinsMarkup(room, 'pulse') +
          '<span class="media-badge">+ 핀 ' + room.pinCount + '개</span>' +
        '</div>' +
        '<div class="card-body">' +
          '<div class="card-top-row">' +
            '<span class="cat-badge ' + esc(room.category) + '">' + esc(room.categoryLabel) + '</span>' +
          '</div>' +
          '<h3 class="card-title">' + esc(room.title) + '</h3>' +
          '<p class="card-desc">' + esc(room.description) + '</p>' +
          '<div class="card-meta" data-room-meta="' + room.id + '">' +
            '<span class="' + (room.myLike ? 'meta-liked' : '') + '">♥ ' + room.likeCount + '</span>' +
            '<span>💬 ' + room.commentCount + '</span>' +
            '<span>🖱 ' + Number(room.clickCount).toLocaleString('ko-KR') + '</span>' +
          '</div>' +
        '</div>' +
      '</article>';
  }

  function renderFeed() {
    var feed = $('#feed');
    var empty = $('#feed-empty');
    if (!state.rooms.length) {
      feed.innerHTML = '';
      empty.hidden = false;
      return;
    }
    empty.hidden = true;
    feed.innerHTML = state.rooms.map(cardMarkup).join('');
  }

  function updateRoomCounters(room) {
    // 피드 카드/ 룸 상세의 좋아요·댓글·클릭 수를 화면에서 갱신
    var meta = document.querySelector('[data-room-meta="' + room.id + '"]');
    if (meta) {
      meta.innerHTML =
        '<span class="' + (room.myLike ? 'meta-liked' : '') + '">♥ ' + room.likeCount + '</span>' +
        '<span>💬 ' + room.commentCount + '</span>' +
        '<span>🖱 ' + Number(room.clickCount).toLocaleString('ko-KR') + '</span>';
    }
    if (state.currentRoom && state.currentRoom.id === room.id) {
      $('#like-count').textContent = String(room.likeCount);
      $('#room-comment-count').textContent = String(room.commentCount);
      var pinCount = Array.isArray(room.pins) ? room.pins.length : Number(room.pinCount || 0);
      $('#room-pin-count').textContent = String(pinCount);
      $('#room-click-count').textContent = Number(room.clickCount).toLocaleString('ko-KR');
      var likeBtn = $('#like-btn');
      likeBtn.classList.toggle('liked', !!room.myLike);
      likeBtn.setAttribute('aria-pressed', room.myLike ? 'true' : 'false');
      $('.heart', likeBtn).textContent = room.myLike ? '♥' : '♡';
      $('.like-label', likeBtn).textContent = room.myLike ? '좋아요 완료' : '좋아요';
    }
  }

  function findRoom(id) {
    for (var i = 0; i < state.rooms.length; i += 1) {
      if (Number(state.rooms[i].id) === Number(id)) return state.rooms[i];
    }
    if (state.currentRoom && Number(state.currentRoom.id) === Number(id)) return state.currentRoom;
    return null;
  }

  // ───────────────────────── 룸 상세 ─────────────────────────

  function showFeed(push) {
    closePopover();
    $('#room-view').hidden = true;
    $('#feed-view').hidden = false;
    state.currentRoom = null;
    if (push && location.search) history.pushState({}, '', location.pathname);
    window.scrollTo({ top: 0, behavior: 'auto' });
  }

  function openRoom(id, options) {
    options = options || {};
    closePopover();
    return api('/api/rooms/' + id).then(function (res) {
      if (res.status !== 200 || !res.data.ok) {
        toast(errText(res, '룸을 찾을 수 없어요.'));
        if (options.push !== false) showFeed(true);
        return;
      }
      state.currentRoom = res.data.room;
      renderRoom(state.currentRoom);
      $('#feed-view').hidden = true;
      $('#room-view').hidden = false;
      activateVisibleAds();
      if (options.push !== false) {
        history.pushState({ room: state.currentRoom.id }, '', '?room=' + state.currentRoom.id);
      }
      window.scrollTo({ top: 0, behavior: 'auto' });
    }).catch(function () {
      toast('네트워크 연결을 확인해 주세요.');
    });
  }

  function renderRoom(room) {
    var img = $('#room-image');
    img.src = room.imageUrl;
    img.alt = room.title + ' 인테리어 사진';
    $('#room-pins-layer').innerHTML = pinsMarkup(room, '');
    $('#room-category').textContent = room.categoryLabel;
    $('#room-category').className = 'cat-badge ' + room.category;
    var typeEl = $('#room-type');
    typeEl.textContent = room.type === 'user' ? '유저가 올린 룸' : '핀룸 공식 룸';
    typeEl.className = 'type-badge' + (room.type === 'user' ? ' user' : '');
    $('#room-title').textContent = room.title;
    $('#room-desc').textContent = room.description || '한줄 소개가 아직 없어요.';
    $('#room-author').textContent = 'by ' + room.authorNick + ' · ' + fmtDate(room.createdAt) + ' 공개';
    updateRoomCounters(room);
    renderPinChips(room);
    renderComments(room);
    renderRelated(room);
  }

  function renderPinChips(room) {
    var wrap = $('#room-pin-chips');
    if (!room.pins || !room.pins.length) {
      wrap.innerHTML = '<span class="hint">아직 핀이 없어요.</span>';
      return;
    }
    wrap.innerHTML = room.pins.map(function (pin) {
      return '<button type="button" class="pin-chip" data-pin-id="' + pin.id + '">' +
        '<span class="chip-emoji" aria-hidden="true">' + esc(pin.emoji || '🛋️') + '</span>' +
        '<span class="chip-name">' + esc(pin.productName) + '</span>' +
        (pin.price > 0 ? '<span class="chip-price">' + fmtPrice(pin.price) + '</span>' : '') +
        '</button>';
    }).join('');
  }

  function renderRelated(room) {
    var wrap = $('#related-rooms');
    var pool = state.rooms.filter(function (r) { return Number(r.id) !== Number(room.id) && r.category === room.category; });
    if (pool.length < 4) {
      state.rooms.forEach(function (r) {
        if (pool.length >= 4) return;
        if (Number(r.id) === Number(room.id)) return;
        if (pool.some(function (x) { return x.id === r.id; })) return;
        pool.push(r);
      });
    }
    pool = pool.slice(0, 4);
    if (!pool.length) {
      wrap.innerHTML = '<span class="hint">비슷한 룸이 아직 없어요.</span>';
      return;
    }
    wrap.innerHTML = pool.map(function (r) {
      return '<button type="button" class="related-card" data-room-id="' + r.id + '">' +
        '<img src="' + esc(r.imageUrl) + '" alt="' + esc(r.title) + '" loading="lazy">' +
        '<div class="related-body"><strong>' + esc(r.title) + '</strong><span>' + esc(r.categoryLabel) + ' · 핀 ' + r.pinCount + '개</span></div>' +
        '</button>';
    }).join('');
  }

  function likeCurrentRoom() {
    var room = state.currentRoom;
    if (!room) return;
    api('/api/rooms/' + room.id + '/like', { method: 'POST', body: { voterId: state.voter } }).then(function (res) {
      if (res.data && typeof res.data.likeCount === 'number') {
        room.likeCount = res.data.likeCount;
        room.myLike = true;
        var listRoom = findRoom(room.id);
        if (listRoom && listRoom !== room) { listRoom.likeCount = res.data.likeCount; listRoom.myLike = true; }
        updateRoomCounters(room);
      }
      if (res.status === 201) toast('좋아요를 눌렀어요 ♥');
      else if (res.status === 409) toast('이미 좋아요를 눌렀어요.');
      else toast(errText(res, '좋아요를 누르지 못했어요.'));
    }).catch(function () { toast('네트워크 연결을 확인해 주세요.'); });
  }

  // ───────────────────────── 댓글 ─────────────────────────

  function renderComments(room) {
    var list = $('#comment-list');
    var comments = room.comments || [];
    $('#comments-count').textContent = String(comments.length);
    $('#room-comment-count').textContent = String(comments.length);
    if (!comments.length) {
      list.innerHTML = '<li class="comment-empty">아직 댓글이 없어요. 첫 한줄 댓글을 남겨 보세요!</li>';
      return;
    }
    list.innerHTML = comments.map(function (c) {
      return '<li class="comment-item" data-comment-id="' + c.id + '">' +
        '<div class="comment-top"><span class="comment-nick">' + esc(c.authorNick) + '</span><span>' + fmtDate(c.createdAt) + '</span></div>' +
        '<p class="comment-body">' + esc(c.body) + '</p>' +
        '<div class="comment-actions">' +
          '<button type="button" class="comment-action-btn" data-act="report" data-cid="' + c.id + '">신고</button>' +
          '<button type="button" class="comment-action-btn" data-act="delete" data-cid="' + c.id + '">삭제</button>' +
        '</div>' +
        '<div class="comment-inline" data-inline="' + c.id + '" hidden></div>' +
      '</li>';
    }).join('');
  }

  function inlineBox(cid) {
    return document.querySelector('.comment-inline[data-inline="' + cid + '"]');
  }

  function closeAllInline() {
    $$('.comment-inline').forEach(function (el) { el.hidden = true; el.innerHTML = ''; });
  }

  function handleCommentListClick(e) {
    var btn = e.target.closest('.comment-action-btn');
    if (btn) {
      var cid = Number(btn.getAttribute('data-cid'));
      var act = btn.getAttribute('data-act');
      var box = inlineBox(cid);
      if (!box) return;
      var wasOpen = !box.hidden && box.getAttribute('data-mode') === act;
      closeAllInline();
      if (wasOpen) return;
      box.setAttribute('data-mode', act);
      box.hidden = false;
      if (act === 'report') {
        box.innerHTML = '<span class="hint">신고 사유:</span>' +
          '<button type="button" class="mini-btn" data-report-reason="spam" data-cid="' + cid + '">광고·스팸</button>' +
          '<button type="button" class="mini-btn" data-report-reason="abuse" data-cid="' + cid + '">욕설·비방</button>' +
          '<button type="button" class="mini-btn" data-report-reason="other" data-cid="' + cid + '">기타</button>';
      } else {
        box.innerHTML = '<input type="password" inputmode="numeric" maxlength="4" placeholder="비밀번호 4자리" aria-label="댓글 삭제 비밀번호">' +
          '<button type="button" class="mini-btn" data-delete-confirm="' + cid + '">삭제 확인</button>' +
          '<button type="button" class="mini-btn" data-inline-cancel="1">취소</button>';
      }
      return;
    }
    var reasonBtn = e.target.closest('[data-report-reason]');
    if (reasonBtn) {
      var rcid = Number(reasonBtn.getAttribute('data-cid'));
      var reason = reasonBtn.getAttribute('data-report-reason');
      api('/api/comments/' + rcid + '/report', { method: 'POST', body: { reason: reason, voterId: state.voter } }).then(function (res) {
        if (res.status === 201) {
          toast('신고를 접수했어요. 검토 후 조치할게요.');
          closeAllInline();
        } else if (res.status === 409) {
          toast('이미 신고한 댓글이에요.');
          closeAllInline();
        } else {
          toast(errText(res, '신고를 접수하지 못했어요.'));
        }
      }).catch(function () { toast('네트워크 연결을 확인해 주세요.'); });
      return;
    }
    var delBtn = e.target.closest('[data-delete-confirm]');
    if (delBtn) {
      var dcid = Number(delBtn.getAttribute('data-delete-confirm'));
      var box2 = inlineBox(dcid);
      var pwInput = box2 ? $('input', box2) : null;
      var password = pwInput ? pwInput.value.trim() : '';
      if (!/^\d{4}$/.test(password)) { toast('숫자 4자리 비밀번호를 입력해 주세요.'); return; }
      api('/api/comments/' + dcid, { method: 'DELETE', body: { password: password } }).then(function (res) {
        if (res.status === 200 && res.data.ok) {
          var room = state.currentRoom;
          if (room) {
            room.comments = (room.comments || []).filter(function (c) { return Number(c.id) !== dcid; });
            room.commentCount = res.data.commentCount;
            renderComments(room);
            updateRoomCounters(room);
            var listRoom = findRoom(room.id);
            if (listRoom && listRoom !== room) { listRoom.commentCount = res.data.commentCount; updateRoomCounters(listRoom); }
          }
          toast('댓글을 삭제했어요.');
        } else if (res.status === 403) {
          toast('비밀번호가 맞지 않아요.');
        } else {
          toast(errText(res, '댓글을 삭제하지 못했어요.'));
        }
      }).catch(function () { toast('네트워크 연결을 확인해 주세요.'); });
      return;
    }
    if (e.target.closest('[data-inline-cancel]')) closeAllInline();
  }

  function submitComment(e) {
    e.preventDefault();
    var room = state.currentRoom;
    if (!room) return;
    var errEl = $('#cf-error');
    errEl.hidden = true;
    var nick = $('#cf-nick').value.trim();
    var pw = $('#cf-pw').value.trim();
    var body = $('#cf-body').value.trim();
    var website = $('#cf-website').value;
    var message = '';
    if (body.length < 2 || body.length > 120) message = '댓글은 2~120자로 적어 주세요.';
    else if (nick.length < 1 || nick.length > 12) message = '닉네임은 1~12자로 적어 주세요.';
    else if (!/^\d{4}$/.test(pw)) message = '숫자 4자리 비밀번호를 입력해 주세요.';
    if (message) { errEl.textContent = message; errEl.hidden = false; return; }

    var btn = $('#cf-submit');
    btn.disabled = true;
    api('/api/rooms/' + room.id + '/comments', {
      method: 'POST',
      body: {
        body: body, authorNick: nick, password: pw, website: website,
        voterId: state.voter, turnstileToken: state.turnstile.commentToken || '',
      },
    }).then(function (res) {
      btn.disabled = false;
      if (res.status === 201 && res.data.ok) {
        room.comments = [res.data.comment].concat(room.comments || []);
        room.commentCount = res.data.commentCount;
        renderComments(room);
        updateRoomCounters(room);
        var listRoom = findRoom(room.id);
        if (listRoom && listRoom !== room) { listRoom.commentCount = res.data.commentCount; updateRoomCounters(listRoom); }
        $('#cf-body').value = '';
        $('#cf-error').hidden = true;
        if (window.turnstile && state.turnstile.commentWidget !== null) {
          try { window.turnstile.reset(state.turnstile.commentWidget); } catch (err) { /* ignore */ }
          state.turnstile.commentToken = '';
        }
        toast('댓글을 남겼어요!');
      } else {
        errEl.textContent = errText(res, '댓글을 남기지 못했어요.');
        errEl.hidden = false;
      }
    }).catch(function () {
      btn.disabled = false;
      errEl.textContent = '네트워크 연결을 확인해 주세요.';
      errEl.hidden = false;
    });
  }

  // ───────────────────────── + 핀 팝오버 ─────────────────────────

  function openPopover(pin, room, anchorEl) {
    closePopover();
    var pop = $('#pin-popover');
    var thumb = $('#popover-thumb');
    if (pin.imageUrl) {
      thumb.innerHTML = '<img src="' + esc(pin.imageUrl) + '" alt="' + esc(pin.productName) + '" loading="lazy">';
    } else {
      thumb.textContent = pin.emoji || '🛋️';
    }
    $('#popover-brand').textContent = pin.brand || '추천 상품';
    $('#popover-name').textContent = pin.productName;
    $('#popover-price').textContent = pin.price > 0 ? fmtPrice(pin.price) : '가격은 쿠팡에서 확인';
    var cta = $('#popover-cta');
    cta.href = pin.coupangUrl;
    cta.setAttribute('data-pin-id', pin.id);
    $('#popover-clicks').textContent = '지금까지 ' + pin.clicks + '번 클릭됐어요';
    $('#popover-open-room').setAttribute('data-room-id', room.id);

    var sims = (room.pins || []).filter(function (p) { return Number(p.id) !== Number(pin.id); }).slice(0, 2);
    var simWrap = $('#popover-similar');
    if (sims.length) {
      simWrap.innerHTML = sims.map(function (p) {
        return '<button type="button" class="similar-item" data-similar-pin="' + p.id + '" data-similar-room="' + room.id + '">' +
          '<span class="sim-emoji" aria-hidden="true">' + esc(p.emoji || '🛋️') + '</span>' +
          '<span class="sim-name">' + esc(p.productName) + '</span>' +
          (p.price > 0 ? '<span class="sim-price">' + fmtPrice(p.price) + '</span>' : '') +
          '</button>';
      }).join('');
    } else {
      simWrap.innerHTML = '<span class="hint">이 룸의 다른 상품 핀도 구경해 보세요.</span>';
    }

    pop.hidden = false;
    state.popover = { pin: pin, room: room, anchorEl: anchorEl };
    if (anchorEl) anchorEl.classList.add('active');
    positionPopover();
  }

  function positionPopover() {
    var pop = $('#pin-popover');
    var ctx = state.popover;
    if (!ctx || !ctx.anchorEl || pop.hidden) return;
    var rect = ctx.anchorEl.getBoundingClientRect();
    var vw = document.documentElement.clientWidth || window.innerWidth;
    var vh = document.documentElement.clientHeight || window.innerHeight;
    var gap = 16;
    // 크기 측정(숨김 해제 상태)
    var pw = pop.offsetWidth || 310;
    var ph = pop.offsetHeight || 260;

    var placement = 'top';
    var top = rect.top - ph - gap;
    if (top < 8) {
      placement = 'bottom';
      top = rect.bottom + gap;
    }
    if (placement === 'bottom' && top + ph > vh - 8) {
      var spaceTop = rect.top - gap - 8;
      var spaceBottom = vh - rect.bottom - gap - 8;
      if (spaceTop >= spaceBottom) {
        placement = 'top';
        top = rect.top - ph - gap;
      } else {
        placement = 'bottom';
        top = rect.bottom + gap;
      }
    }
    // 위/아래 자동 보정 후에도 화면 밖이면 안쪽으로 클램프
    top = Math.max(8, Math.min(top, Math.max(8, vh - ph - 8)));

    // 좌/우 자동 보정: 사진·화면 가장자리에서 잘리지 않게
    var left = rect.left + rect.width / 2 - pw / 2;
    left = Math.max(8, Math.min(left, Math.max(8, vw - pw - 8)));

    pop.style.left = Math.round(left) + 'px';
    pop.style.top = Math.round(top) + 'px';
    pop.setAttribute('data-placement', placement);
  }

  function closePopover() {
    var pop = $('#pin-popover');
    if (pop) pop.hidden = true;
    if (state.popover && state.popover.anchorEl) state.popover.anchorEl.classList.remove('active');
    state.popover = null;
  }

  function recordPinClick(pin) {
    return api('/api/pins/' + pin.id + '/click', { method: 'POST', body: { voterId: state.voter } }).then(function (res) {
      if (res.status === 200 && res.data.ok) {
        pin.clicks = res.data.clicks;
        if (state.popover && Number(state.popover.pin.id) === Number(pin.id)) {
          $('#popover-clicks').textContent = '지금까지 ' + pin.clicks + '번 클릭됐어요';
        }
        var room = findRoom(pin.roomId);
        if (room) {
          room.clickCount = Number(room.clickCount || 0) + 1;
          updateRoomCounters(room);
        }
        return res.data.clickUrl || pin.coupangUrl;
      }
      return pin.coupangUrl;
    }).catch(function () { return pin.coupangUrl; });
  }

  function handleCtaClick(e) {
    e.preventDefault();
    if (!state.popover) return;
    var pin = state.popover.pin;
    var url = pin.coupangUrl;
    var win = null;
    try {
      win = window.open('', '_blank');
      if (win) win.opener = null;
    } catch (err) { win = null; }
    recordPinClick(pin).then(function (finalUrl) {
      var target = finalUrl || url;
      if (win && !win.closed) win.location.href = target;
      else window.location.href = target;
      toast('쿠팡으로 이동했어요. 핀 클릭이 기록됐어요!');
    });
  }

  function openSimilarPin(pinId, roomId) {
    var room = state.popover ? state.popover.room : findRoom(roomId);
    var currentRoom = state.currentRoom;
    if (currentRoom && Number(currentRoom.id) === Number(roomId)) room = currentRoom;
    if (!room) return;
    var pin = null;
    (room.pins || []).forEach(function (p) { if (Number(p.id) === Number(pinId)) pin = p; });
    if (!pin) return;
    var anchor = document.querySelector('#room-view:not([hidden]) .pin-dot[data-pin-id="' + pinId + '"]') ||
      document.querySelector('#feed .pin-dot[data-pin-id="' + pinId + '"]');
    if (anchor) {
      openPopover(pin, room, anchor);
    } else {
      closePopover();
      openRoom(room.id);
    }
  }

  // ───────────────────────── 내 방 올리기 ─────────────────────────

  function resetUpload() {
    state.upload = { imageData: '', imageWidth: 0, imageHeight: 0, pins: [], pending: null, searchItems: [], selected: null, submitting: false };
    state.turnstile.uploadToken = '';
    if (window.turnstile && state.turnstile.uploadWidget !== null) {
      try { window.turnstile.reset(state.turnstile.uploadWidget); } catch (e) { /* ignore */ }
    }
    $('#upload-file').value = '';
    $('#upload-preview').hidden = true;
    $('#upload-preview').removeAttribute('src');
    $('#upload-empty').hidden = false;
    $('#upload-file-info').textContent = 'JPG·PNG·WebP / 자동 리사이즈 후 최대 450KB';
    ['pin-name', 'pin-brand', 'pin-price', 'pin-url', 'pin-emoji', 'upload-title-input', 'upload-nick', 'upload-pw', 'upload-desc'].forEach(function (id) {
      $('#' + id).value = '';
    });
    $('#pin-emoji').value = '';
    $('#upload-category').value = 'desk';
    $('#upload-website').value = '';
    $('#upload-error').hidden = true;
    $('#pin-search').value = '';
    $('#pin-search-results').innerHTML = '';
    $('#pin-editor-hint').textContent = '사진 위를 클릭하면 핀 위치가 정해져요.';
    renderUploadPins();
    syncUploadForm();
  }

  function openUploadModal() {
    closePopover();
    resetUpload();
    $('#upload-modal').hidden = false;
    document.body.style.overflow = 'hidden';
    setTimeout(positionPopoverNoop, 0);
  }

  function positionPopoverNoop() {}

  function closeUploadModal() {
    $('#upload-modal').hidden = true;
    document.body.style.overflow = '';
  }

  function dataUrlBytes(dataUrl) {
    var idx = dataUrl.indexOf(',');
    if (idx < 0) return 0;
    var b64 = dataUrl.slice(idx + 1);
    var pad = b64.endsWith('==') ? 2 : (b64.endsWith('=') ? 1 : 0);
    return Math.floor((b64.length * 3) / 4) - pad;
  }

  function loadImageFile(file) {
    return new Promise(function (resolve, reject) {
      var url = URL.createObjectURL(file);
      var img = new Image();
      img.onload = function () { URL.revokeObjectURL(url); resolve(img); };
      img.onerror = function () { URL.revokeObjectURL(url); reject(new Error('이미지를 읽을 수 없어요.')); };
      img.src = url;
    });
  }

  // 브라우저 <canvas>로 자동 리사이즈 + WebP 압축 → D1 저장(무료 구조)
  function compressImage(file) {
    return loadImageFile(file).then(function (img) {
      var naturalW = img.naturalWidth || img.width;
      var naturalH = img.naturalHeight || img.height;
      if (!naturalW || !naturalH) throw new Error('이미지 크기를 확인할 수 없어요.');
      var scale = Math.min(1, 1280 / Math.max(naturalW, naturalH));
      var w = Math.max(1, Math.round(naturalW * scale));
      var h = Math.max(1, Math.round(naturalH * scale));
      var canvas = document.createElement('canvas');
      var ctx = canvas.getContext('2d');
      var qualities = [0.82, 0.72, 0.62, 0.52, 0.42];
      for (var attempt = 0; attempt < 8; attempt += 1) {
        canvas.width = w;
        canvas.height = h;
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(0, 0, w, h);
        ctx.drawImage(img, 0, 0, w, h);
        var q = qualities[Math.min(attempt, qualities.length - 1)];
        var dataUrl = canvas.toDataURL('image/webp', q);
        if (dataUrl.indexOf('data:image/webp') !== 0) dataUrl = canvas.toDataURL('image/jpeg', q);
        var bytes = dataUrlBytes(dataUrl);
        if (bytes <= 400 * 1024) {
          return { dataUrl: dataUrl, width: w, height: h, bytes: bytes };
        }
        w = Math.max(1, Math.round(w * 0.82));
        h = Math.max(1, Math.round(h * 0.82));
        if (w < 160 || h < 120) break;
      }
      throw new Error('사진을 450KB 이하로 압축하지 못했어요. 더 작은 사진을 골라 주세요.');
    });
  }

  function handleUploadFileChange(e) {
    var file = e.target.files && e.target.files[0];
    if (!file) return;
    if (!/^image\//.test(file.type)) { toast('이미지 파일만 올릴 수 있어요.'); return; }
    var info = $('#upload-file-info');
    info.textContent = '사진을 압축하는 중…';
    compressImage(file).then(function (result) {
      state.upload.imageData = result.dataUrl;
      state.upload.imageWidth = result.width;
      state.upload.imageHeight = result.height;
      state.upload.pins = [];
      state.upload.pending = null;
      var preview = $('#upload-preview');
      preview.src = result.dataUrl;
      preview.hidden = false;
      $('#upload-empty').hidden = true;
      info.textContent = file.name + ' → ' + result.width + '×' + result.height + ' · ' + Math.round(result.bytes / 1024) + 'KB (자동 압축 완료)';
      renderUploadPins();
      toast('사진이 준비됐어요. 사진 위를 눌러 + 핀을 찍어 보세요!');
    }).catch(function (err) {
      info.textContent = err && err.message ? err.message : '사진을 처리하지 못했어요.';
      toast('사진을 처리하지 못했어요. 다른 사진으로 시도해 주세요.');
    });
  }

  function handleUploadStageClick(e) {
    if (!state.upload.imageData) { toast('먼저 사진을 선택해 주세요.'); return; }
    if (e.target.closest('.upload-pin-dot-remove')) return;
    var stage = $('#upload-stage');
    var rect = stage.getBoundingClientRect();
    var x = ((e.clientX - rect.left) / rect.width) * 100;
    var y = ((e.clientY - rect.top) / rect.height) * 100;
    x = Math.round(Math.max(2, Math.min(98, x)) * 10) / 10;
    y = Math.round(Math.max(2, Math.min(98, y)) * 10) / 10;
    state.upload.pending = { x: x, y: y };
    renderUploadPins();
    $('#pin-editor-hint').textContent = '핀 위치: (' + x + '%, ' + y + '%) — 상품을 검색하거나 직접 입력하고 "이 핀 추가"를 누르세요.';
  }

  function renderUploadPins() {
    var layer = $('#upload-pins-layer');
    if (!layer) return;
    var html = '';
    state.upload.pins.forEach(function (pin, idx) {
      html += '<button type="button" class="pin-dot upload-pin-dot" data-idx="' + idx + '" style="left:' + pin.x + '%;top:' + pin.y + '%" title="' + esc(pin.productName) + '">' + (idx + 1) + '</button>';
    });
    if (state.upload.pending) {
      html += '<span class="pin-dot pending" id="upload-pending-dot" style="left:' + state.upload.pending.x + '%;top:' + state.upload.pending.y + '%">+</span>';
    }
    layer.innerHTML = html;

    var list = $('#upload-pin-list');
    if (!state.upload.pins.length) {
      list.innerHTML = '';
    } else {
      list.innerHTML = state.upload.pins.map(function (pin, idx) {
        return '<li class="upload-pin-item">' +
          '<span class="upi-emoji" aria-hidden="true">' + esc(pin.emoji || '🛋️') + '</span>' +
          '<span class="upi-name">' + (idx + 1) + '. ' + esc(pin.productName) + '</span>' +
          '<span class="upi-price">' + (pin.price > 0 ? fmtPrice(pin.price) : '가격 미입력') + '</span>' +
          '<button type="button" class="upi-remove" data-remove-pin="' + idx + '">삭제</button>' +
          '</li>';
      }).join('');
    }
    syncUploadForm();
  }

  function syncUploadForm() {
    // 선택한 핀의 위치로 폼 유지 (별도 상태 없음)
  }

  function handleUploadPinListClick(e) {
    var btn = e.target.closest('[data-remove-pin]');
    if (!btn) return;
    var idx = Number(btn.getAttribute('data-remove-pin'));
    state.upload.pins.splice(idx, 1);
    renderUploadPins();
  }

  function searchCoupangProducts() {
    var q = $('#pin-search').value.trim();
    if (!q) { toast('검색어를 입력해 주세요.'); return; }
    var results = $('#pin-search-results');
    results.innerHTML = '<span class="hint">검색 중…</span>';
    api('/api/coupang-search?q=' + encodeURIComponent(q) + '&limit=6').then(function (res) {
      if (res.status !== 200 || !res.data.ok) {
        results.innerHTML = '<span class="hint">' + esc(errText(res, '상품을 검색하지 못했어요.')) + '</span>';
        return;
      }
      state.upload.searchItems = res.data.items || [];
      var html = '';
      if (res.data.note) html += '<p class="hint">' + esc(res.data.note) + '</p>';
      if (!state.upload.searchItems.length) html += '<span class="hint">검색 결과가 없어요. 상품명·가격·쿠팡 링크를 직접 입력해 주세요.</span>';
      html += state.upload.searchItems.map(function (item, idx) {
        var thumb = item.imageUrl ? '<img src="' + esc(item.imageUrl) + '" alt="">' : esc(item.emoji || '🛍️');
        return '<button type="button" class="pin-result" data-result-idx="' + idx + '">' +
          '<span class="res-thumb">' + thumb + '</span>' +
          '<span class="res-info"><span class="res-name">' + esc(item.productName) + '</span>' +
          '<span class="res-meta">' + esc(item.brand || '쿠팡') + (item.price > 0 ? ' · ' + fmtPrice(item.price) : '') + '</span></span>' +
          '</button>';
      }).join('');
      results.innerHTML = html;
    }).catch(function () {
      results.innerHTML = '<span class="hint">네트워크 연결을 확인해 주세요.</span>';
    });
  }

  function handleSearchResultClick(e) {
    var btn = e.target.closest('[data-result-idx]');
    if (!btn) return;
    var idx = Number(btn.getAttribute('data-result-idx'));
    var item = state.upload.searchItems[idx];
    if (!item) return;
    state.upload.selected = item;
    $('#pin-name').value = item.productName || '';
    $('#pin-brand').value = item.brand || '';
    $('#pin-price').value = item.price ? String(item.price) : '';
    $('#pin-url').value = item.coupangUrl || '';
    $('#pin-emoji').value = item.emoji || '🛍️';
    $$('.pin-result').forEach(function (el) { el.classList.remove('selected'); });
    btn.classList.add('selected');
    toast('상품 정보를 채웠어요. "이 핀 추가"를 누르세요.');
  }

  function addUploadPin() {
    var hint = $('#pin-editor-hint');
    var pending = state.upload.pending;
    if (!pending) {
      hint.textContent = '먼저 사진 위를 클릭해 핀 위치를 정해 주세요.';
      toast('사진 위를 먼저 클릭해 주세요.');
      return;
    }
    if (state.upload.pins.length >= 8) {
      hint.textContent = '핀은 룸당 최대 8개까지 찍을 수 있어요.';
      return;
    }
    var name = $('#pin-name').value.trim();
    var brand = $('#pin-brand').value.trim();
    var priceStr = $('#pin-price').value.trim();
    var url = $('#pin-url').value.trim();
    var emoji = $('#pin-emoji').value.trim() || '🛋️';
    var price = priceStr === '' ? 0 : Number(priceStr);
    if (!name) { hint.textContent = '상품명을 입력해 주세요.'; return; }
    if (!Number.isInteger(price) || price < 0 || price > 99999999) { hint.textContent = '가격은 0 이상의 숫자로 입력해 주세요.'; return; }
    var validUrl = false;
    try {
      var parsed = new URL(url);
      validUrl = (parsed.protocol === 'http:' || parsed.protocol === 'https:') &&
        (parsed.hostname === 'coupang.com' || parsed.hostname.endsWith('.coupang.com'));
    } catch (err) { validUrl = false; }
    if (!validUrl) { hint.textContent = '쿠팡 URL(https://www.coupang.com/...)을 입력해 주세요.'; return; }
    if (!/^https?:\/\//.test(url)) { hint.textContent = '쿠팡 URL 형식을 확인해 주세요.'; return; }

    var selected = state.upload.selected;
    state.upload.pins.push({
      productName: name, brand: brand, price: price, coupangUrl: url,
      emoji: emoji, imageUrl: selected && selected.coupangUrl === url ? (selected.imageUrl || '') : '',
      x: pending.x, y: pending.y,
    });
    state.upload.pending = null;
    state.upload.selected = null;
    ['pin-name', 'pin-brand', 'pin-price', 'pin-url', 'pin-emoji'].forEach(function (id) { $('#' + id).value = ''; });
    $('#pin-search-results').innerHTML = '';
    $('#pin-search').value = '';
    hint.textContent = '핀을 추가했어요. 사진 위 다른 곳을 눌러 핀을 더 찍거나, 아래에서 룸 정보를 입력하세요.';
    renderUploadPins();
    toast('핀을 추가했어요! (' + state.upload.pins.length + '개)');
  }

  function submitUpload() {
    if (state.upload.submitting) return;
    var errEl = $('#upload-error');
    errEl.hidden = true;
    var title = $('#upload-title-input').value.trim();
    var nick = $('#upload-nick').value.trim();
    var pw = $('#upload-pw').value.trim();
    var desc = $('#upload-desc').value.trim();
    var category = $('#upload-category').value;
    var message = '';
    if (!state.upload.imageData) message = '1단계: 방 사진을 먼저 선택해 주세요.';
    else if (!state.upload.pins.length) message = '2단계: 사진 위에 상품 핀을 1개 이상 찍어 주세요.';
    else if (title.length < 4 || title.length > 40) message = '제목은 4~40자로 적어 주세요.';
    else if (nick.length < 2 || nick.length > 16) message = '닉네임은 2~16자로 적어 주세요.';
    else if (!/^\d{4}$/.test(pw)) message = '수정·삭제 비밀번호는 숫자 4자리로 정해 주세요.';
    else if (desc.length > 140) message = '한줄 소개는 140자 이하로 적어 주세요.';
    if (message) { errEl.textContent = message; errEl.hidden = false; errEl.scrollIntoView({ block: 'center' }); return; }

    var btn = $('#upload-submit');
    btn.disabled = true;
    btn.textContent = '올리는 중…';
    state.upload.submitting = true;
    api('/api/rooms', {
      method: 'POST',
      body: {
        title: title, category: category, description: desc, authorNick: nick, password: pw,
        imageData: state.upload.imageData, pins: state.upload.pins,
        website: $('#upload-website').value, voterId: state.voter,
        turnstileToken: state.turnstile.uploadToken || '',
      },
    }).then(function (res) {
      btn.disabled = false;
      btn.textContent = '룸 게시하기';
      state.upload.submitting = false;
      if (res.status === 201 && res.data.ok) {
        closeUploadModal();
        toast(res.data.message || '룸을 올렸어요!');
        return loadRooms().then(function () { return openRoom(res.data.id); });
      }
      errEl.textContent = errText(res, '룸을 올리지 못했어요.');
      errEl.hidden = false;
      errEl.scrollIntoView({ block: 'center' });
    }).catch(function () {
      btn.disabled = false;
      btn.textContent = '룸 게시하기';
      state.upload.submitting = false;
      errEl.textContent = '네트워크 연결을 확인해 주세요.';
      errEl.hidden = false;
    });
  }

  // ───────────────────────── 이벤트 연결 ─────────────────────────

  function bindEvents() {
    // 카테고리 칩
    $('#category-chips').addEventListener('click', function (e) {
      var chip = e.target.closest('.chip');
      if (!chip) return;
      state.category = chip.getAttribute('data-category');
      $$('.chip', $('#category-chips')).forEach(function (c) {
        var on = c === chip;
        c.classList.toggle('active', on);
        c.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      closePopover();
      loadRooms();
    });
    $('#sort-select').addEventListener('change', function (e) {
      state.sort = e.target.value === 'new' ? 'new' : 'hot';
      closePopover();
      loadRooms();
    });

    // 피드: 핀 클릭 → 팝오버, 카드 클릭 → 룸 상세
    $('#feed').addEventListener('click', function (e) {
      var dot = e.target.closest('.pin-dot');
      if (dot) {
        e.stopPropagation();
        var room = findRoom(Number(dot.getAttribute('data-room-id')));
        if (!room) return;
        var pin = null;
        (room.pins || []).forEach(function (p) { if (Number(p.id) === Number(dot.getAttribute('data-pin-id'))) pin = p; });
        if (pin) openPopover(pin, room, dot);
        return;
      }
      var card = e.target.closest('.room-card');
      if (card) openRoom(Number(card.getAttribute('data-room-id')));
    });
    $('#feed').addEventListener('keydown', function (e) {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      var card = e.target.closest('.room-card');
      if (!card || e.target !== card) return;
      e.preventDefault();
      openRoom(Number(card.getAttribute('data-room-id')));
    });

    // 룸 상세: 핀 도트·핀 칩·관련 룸·뒤로가기·좋아요
    $('#room-pins-layer').addEventListener('click', function (e) {
      var dot = e.target.closest('.pin-dot');
      if (!dot || !state.currentRoom) return;
      e.stopPropagation();
      var room = state.currentRoom;
      var pin = null;
      (room.pins || []).forEach(function (p) { if (Number(p.id) === Number(dot.getAttribute('data-pin-id'))) pin = p; });
      if (pin) openPopover(pin, room, dot);
    });
    $('#room-pin-chips').addEventListener('click', function (e) {
      var chip = e.target.closest('.pin-chip');
      if (!chip || !state.currentRoom) return;
      var pinId = Number(chip.getAttribute('data-pin-id'));
      var dot = document.querySelector('#room-pins-layer .pin-dot[data-pin-id="' + pinId + '"]');
      var pin = null;
      (state.currentRoom.pins || []).forEach(function (p) { if (Number(p.id) === pinId) pin = p; });
      if (pin && dot) openPopover(pin, state.currentRoom, dot);
    });
    $('#related-rooms').addEventListener('click', function (e) {
      var card = e.target.closest('.related-card');
      if (card) openRoom(Number(card.getAttribute('data-room-id')));
    });
    $('#back-btn').addEventListener('click', function () { showFeed(true); });
    $('#brand-link').addEventListener('click', function (e) { e.preventDefault(); showFeed(true); });
    $('#nav-feed').addEventListener('click', function () { showFeed(true); });
    $('#like-btn').addEventListener('click', likeCurrentRoom);

    // 댓글
    $('#comment-form').addEventListener('submit', submitComment);
    $('#comment-list').addEventListener('click', handleCommentListClick);

    // 팝오버
    $('#popover-close').addEventListener('click', closePopover);
    $('#popover-cta').addEventListener('click', handleCtaClick);
    $('#popover-similar').addEventListener('click', function (e) {
      var btn = e.target.closest('[data-similar-pin]');
      if (!btn) return;
      e.stopPropagation();
      openSimilarPin(Number(btn.getAttribute('data-similar-pin')), Number(btn.getAttribute('data-similar-room')));
    });
    $('#popover-open-room').addEventListener('click', function () {
      if (!state.popover) return;
      var rid = state.popover.room.id;
      closePopover();
      openRoom(rid);
    });
    document.addEventListener('click', function (e) {
      if (!state.popover) return;
      if (e.target.closest('#pin-popover')) return;
      if (e.target.closest('.pin-dot')) return;
      if (e.target.closest('.pin-chip')) return;
      closePopover();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      if (state.popover) { closePopover(); return; }
      if (!$('#upload-modal').hidden) closeUploadModal();
    });
    window.addEventListener('resize', positionPopover);
    window.addEventListener('scroll', function () {
      if (state.popover) positionPopover();
    }, true);

    // 내 방 올리기 모달
    ['open-upload-top', 'open-upload-feed', 'footer-upload'].forEach(function (id) {
      var el = $('#' + id);
      if (el) el.addEventListener('click', openUploadModal);
    });
    $$('[data-close-modal]').forEach(function (el) { el.addEventListener('click', closeUploadModal); });
    $('#upload-file').addEventListener('change', handleUploadFileChange);
    $('#upload-stage').addEventListener('click', handleUploadStageClick);
    $('#upload-pin-list').addEventListener('click', handleUploadPinListClick);
    $('#pin-search-btn').addEventListener('click', searchCoupangProducts);
    $('#pin-search').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); searchCoupangProducts(); }
    });
    $('#pin-search-results').addEventListener('click', handleSearchResultClick);
    $('#pin-add-btn').addEventListener('click', addUploadPin);
    $('#upload-submit').addEventListener('click', submitUpload);

    window.addEventListener('popstate', function () {
      var params = new URLSearchParams(location.search);
      var roomId = Number(params.get('room') || 0);
      if (roomId > 0) openRoom(roomId, { push: false });
      else showFeed(false);
    });
  }

  function init() {
    state.voter = getVoterId();
    bindEvents();
    loadConfig().then(function () {
      return loadRooms();
    }).then(function () {
      var params = new URLSearchParams(location.search);
      var roomParam = params.get('room');
      if (roomParam && /^\d+$/.test(roomParam)) openRoom(Number(roomParam), { push: false });
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
