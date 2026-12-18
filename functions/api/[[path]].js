// 🛋️ 핀룸 — Cloudflare Pages Functions API (D1)
// 라우트: /api/*  (functions/api/[[path]].js)
// 로컬 검증은 local_server.py(SQLite)의 동일 계약 구현으로 수행한다.

const SITE_URL = 'https://room.1yeol.com';
const ADSENSE_CLIENT = 'ca-pub-3132562341790872';
// 애드센스 3슬롯 — room.1yeol.com 전용 (2026-12-18 발급, 위치·형식 분리).
// top 6830285465 디스플레이 / mid 9805125139 인아티클 / bottom 5181006926 멀티플렉스
const ADSENSE_ENABLED = true;
const ADSENSE_SLOTS = { top: '6830285465', mid: '9805125139', bottom: '5181006926' };

const CATEGORY_LABELS = {
  desk: '데스크셋업',
  studio: '자취방',
  living: '거실',
  kitchen: '홈바/주방',
  bedroom: '침실',
  camping: '캠핑',
};
const CATEGORY_KEYS = Object.keys(CATEGORY_LABELS);
const REPORT_REASONS = ['spam', 'abuse', 'ad', 'other'];
const BAD_WORDS = [
  '시발', '씨발', '병신', '개새끼', '꺼져', '좆', '미친년', '미친놈',
  'fuck', 'shit', 'bitch', '카지노', '바카라', '토토사이트', '도박사이트',
  '불법대출', '성인광고', '비아그라',
];
const BAD_PATTERNS = [
  /https?:\/\//i,
  /www\./i,
  /t\.me\//i,
  /open\.kakao\.com/i,
  /(카톡|텔레그램|오픈채팅)\s*(문의|주소|아이디)/i,
];
const VOTER_RE = /^[A-Za-z0-9_-]{8,64}$/;
const PASSWORD_RE = /^\d{4}$/;
const IMAGE_DATA_RE = /^data:image\/(webp|jpeg|jpg|png);base64,([A-Za-z0-9+/]+={0,2})$/;
const MAX_IMAGE_BYTES = 450 * 1024;
const MAX_ROOM_BODY = 720000;

const COUPANG_API_HOST = 'api-gateway.coupang.com';
const COUPANG_SEARCH_PATH = '/v2/providers/affiliate_open_api/apis/openapi/v1/products/search';
const COUPANG_DEEPLINK_PATH = '/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink';
const COUPANG_CACHE_TTL_MS = 7 * 24 * 3600 * 1000;

const ADMIN_COOKIE = 'room_admin';
const ADMIN_SESSION_TTL = 60 * 60 * 12; // 12시간

const FALLBACK_PRODUCTS = [
  { name: '코지 린넨 3인용 패브릭 소파', brand: '리빙홈', price: 289000, emoji: '🛋️', keywords: '소파 거실 패브릭 린넨' },
  { name: '라운드 오크 원목 커피 테이블', brand: '우드하우스', price: 129000, emoji: '🪵', keywords: '테이블 커피 거실 원목 협탁' },
  { name: '북유럽 원목 삼각대 플로어 스탠드', brand: '무드하우스', price: 89000, emoji: '💡', keywords: '조명 스탠드 램프 플로어 거실' },
  { name: '워시드 린넨 차렵이불세트 퀸', brand: '슬립홈', price: 89000, emoji: '🛏️', keywords: '침실 침대 이불 침구 린넨' },
  { name: '라탄 원목 침대 프레임 Q', brand: '라탄하우스', price: 239000, emoji: '🛏️', keywords: '침실 침대 프레임 라탄 원목' },
  { name: '원형 LED 간접조명 벽거울', brand: '미러데이', price: 45000, emoji: '🪞', keywords: '거울 화장대 침실 조명' },
  { name: '27인치 QHD 모니터', brand: '비전전자', price: 199000, emoji: '🖥️', keywords: '모니터 데스크 게이밍 컴퓨터' },
  { name: '텐키리스 기계식 키보드 화이트', brand: '키크래프트', price: 59000, emoji: '⌨️', keywords: '키보드 데스크 기계식' },
  { name: '메쉬 게이밍 의자', brand: '체어랩', price: 179000, emoji: '🪑', keywords: '의자 게임 게이밍 사무 의자' },
  { name: '페그보드 데스크 정리 보드', brand: '살림템', price: 34000, emoji: '📌', keywords: '데스크 정리 페그보드 보드' },
  { name: '반자동 에스프레소 커피머신', brand: '하우스가전', price: 289000, emoji: '☕', keywords: '커피 머신 홈카페 주방' },
  { name: '우드 바 스툴 2개 세트', brand: '우드하우스', price: 89000, emoji: '🪑', keywords: '홈바 주방 스툴 의자' },
  { name: '화이트 2도어 미니 냉장고', brand: '하우스가전', price: 219000, emoji: '🧊', keywords: '냉장고 자취 원룸 주방' },
  { name: '원목 2인 식탁 세트', brand: '우드하우스', price: 129000, emoji: '🪑', keywords: '식탁 주방 원룸 테이블' },
  { name: '캠핑 LED 랜턴 충전식', brand: '캠프라인', price: 29000, emoji: '🏮', keywords: '캠핑 랜턴 조명' },
  { name: '경량 접이식 캠핑 코트', brand: '캠프라인', price: 109000, emoji: '🛏️', keywords: '캠핑 코트 침대 차박' },
  { name: '대형 캔버스 타프 5x5', brand: '캠프라인', price: 129000, emoji: '⛺', keywords: '캠핑 타프 텐트 차박' },
  { name: '몬스테라 알보 중형 화분 세트', brand: '그린리프', price: 32900, emoji: '🪴', keywords: '식물 화분 플랜트 인테리어' },
];

const JSON_HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
};

const ROOM_SELECT = `
SELECT r.*,
  (SELECT COUNT(*) FROM likes l WHERE l.room_id = r.id) AS like_count,
  (SELECT COUNT(*) FROM comments c WHERE c.room_id = r.id AND c.is_hidden = 0) AS comment_count,
  (SELECT COUNT(*) FROM pins p WHERE p.room_id = r.id) AS pin_count,
  (SELECT COUNT(*) FROM click_events e JOIN pins p ON p.id = e.pin_id WHERE p.room_id = r.id) AS click_count
FROM rooms r
`;

const PIN_SELECT = `
SELECT p.*, (SELECT COUNT(*) FROM click_events e WHERE e.pin_id = p.id) AS clicks
FROM pins p
`;

function json(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: JSON_HEADERS });
}

function jsonError(status, code, message, extra = {}) {
  return json({ ok: false, error: code, message, ...extra }, status);
}

function utcNow() {
  return new Date().toISOString();
}

function utcIsoBefore(seconds) {
  return new Date(Date.now() - seconds * 1000).toISOString();
}

// KST(UTC+9) 기준 날짜 문자열 YYYY-MM-DD
function kstDateString(offsetDays = 0) {
  const t = Date.now() + 9 * 3600 * 1000 - offsetDays * 86400 * 1000;
  return new Date(t).toISOString().slice(0, 10);
}

function kstDaysBack(n) {
  const out = [];
  for (let i = n - 1; i >= 0; i -= 1) out.push(kstDateString(i));
  return out;
}

function categoryLabel(key) {
  return CATEGORY_LABELS[key] || key;
}

async function dbAll(env, sql, params = []) {
  const stmt = env.DB.prepare(sql);
  const bound = params.length ? stmt.bind(...params) : stmt;
  const result = await bound.all();
  return result.results || [];
}

async function dbFirst(env, sql, params = []) {
  const stmt = env.DB.prepare(sql);
  const bound = params.length ? stmt.bind(...params) : stmt;
  return await bound.first();
}

async function dbRun(env, sql, params = []) {
  const stmt = env.DB.prepare(sql);
  const bound = params.length ? stmt.bind(...params) : stmt;
  return await bound.run();
}

function placeholders(n) {
  return Array.from({ length: n }, () => '?').join(',');
}

async function hashPassword(password, salt) {
  const bytes = new TextEncoder().encode(`${salt}:${password}`);
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
}

function randomSalt() {
  const bytes = crypto.getRandomValues(new Uint8Array(8));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

function cleanLine(value, maxLen, minLen = 0) {
  if (typeof value !== 'string') return null;
  const text = value.replace(/\s+/g, ' ').trim();
  if (text.length < minLen || text.length > maxLen) return null;
  return text;
}

function cleanMemo(value, maxLen) {
  if (value === null || value === undefined) return '';
  if (typeof value !== 'string') return null;
  let text = value.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  text = text.split('\n').map((line) => line.replace(/[ \t]+/g, ' ').trim()).join('\n');
  text = text.replace(/\n{3,}/g, '\n\n').trim();
  if (text.length > maxLen) return null;
  return text;
}

function textIsBanned(...values) {
  const joined = values.filter(Boolean).join('\n').toLowerCase();
  if (BAD_WORDS.some((word) => joined.includes(word.toLowerCase()))) return true;
  return BAD_PATTERNS.some((re) => re.test(joined));
}

function validVoter(value) {
  if (typeof value === 'string' && VOTER_RE.test(value.trim())) return value.trim();
  return null;
}

async function clientKey(request, voter) {
  const ip = request.headers.get('CF-Connecting-IP') || 'local';
  const raw = `${ip}|${voter || '-'}`;
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(raw));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('').slice(0, 32);
}

async function checkRate(env, key, action, limit, windowSec) {
  const row = await dbFirst(
    env,
    'SELECT COUNT(*) AS n FROM rate_events WHERE client_key = ? AND action = ? AND created_at >= ?',
    [key, action, utcIsoBefore(windowSec)],
  );
  return Number(row ? row.n : 0) < limit;
}

async function recordRate(env, key, action) {
  await dbRun(env, 'INSERT INTO rate_events (client_key, action, created_at) VALUES (?, ?, ?)', [key, action, utcNow()]);
}

async function checkTurnstile(request, env, body) {
  if (!env.TURNSTILE_SECRET_KEY) return null;
  const token = typeof body.turnstileToken === 'string' ? body.turnstileToken.trim() : '';
  if (!token) return jsonError(400, 'turnstile_failed', '자동 등록 방지 인증을 완료해 주세요.');
  const verifyUrl = env.TURNSTILE_VERIFY_URL || 'https://challenges.cloudflare.com/turnstile/v0/siteverify';
  try {
    const form = new URLSearchParams();
    form.set('secret', env.TURNSTILE_SECRET_KEY);
    form.set('response', token);
    form.set('remoteip', request.headers.get('CF-Connecting-IP') || '');
    const res = await fetch(verifyUrl, { method: 'POST', body: form });
    const data = await res.json();
    if (!data || !data.success) {
      return jsonError(400, 'turnstile_failed', '자동 등록 방지 인증에 실패했어요. 다시 시도해 주세요.');
    }
  } catch (err) {
    return jsonError(503, 'turnstile_unavailable', '자동 등록 방지 확인에 실패했어요. 잠시 후 다시 시도해 주세요.');
  }
  return null;
}

async function passwordMatches(row, password) {
  if (typeof password !== 'string' || !PASSWORD_RE.test(password)) return false;
  if (row.password_hash === 'seed-account-disabled') return false;
  const hash = await hashPassword(password, row.password_salt);
  return hash === row.password_hash;
}

// ───────────────────────────── 쿠팡 파트너스 API ─────────────────────────────

function coupangDatetime(date = new Date()) {
  const p = (n) => String(n).padStart(2, '0');
  const y = String(date.getUTCFullYear()).slice(2);
  return `${y}${p(date.getUTCMonth() + 1)}${p(date.getUTCDate())}T${p(date.getUTCHours())}${p(date.getUTCMinutes())}${p(date.getUTCSeconds())}Z`;
}

async function hmacSha256Hex(secret, message) {
  const key = await crypto.subtle.importKey(
    'raw', new TextEncoder().encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign'],
  );
  const sig = await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(message));
  return Array.from(new Uint8Array(sig), (b) => b.toString(16).padStart(2, '0')).join('');
}

function coupangSigningMessage(signedDate, method, pathWithQuery) {
  // 쿠팡 파트너스 OPEN API 서명 메시지 = signed-date + method + path + query ('?' 구분자 없음)
  const qIndex = pathWithQuery.indexOf('?');
  const pathname = qIndex === -1 ? pathWithQuery : pathWithQuery.slice(0, qIndex);
  const query = qIndex === -1 ? '' : pathWithQuery.slice(qIndex + 1);
  return `${signedDate}${method}${pathname}${query}`;
}

async function coupangAuthHeader(accessKey, secretKey, method, pathWithQuery, signedDate) {
  const signature = await hmacSha256Hex(secretKey, coupangSigningMessage(signedDate, method, pathWithQuery));
  return `CEA algorithm=HmacSHA256, access-key=${accessKey}, signed-date=${signedDate}, signature=${signature}`;
}

function coupangSearchUrl(productName) {
  return `https://www.coupang.com/np/search?q=${encodeURIComponent(productName)}`;
}

function fallbackSearch(query, limit) {
  const tokens = query.toLowerCase().split(/\s+/).filter(Boolean);
  const scored = [];
  FALLBACK_PRODUCTS.forEach((item, idx) => {
    const hay = `${item.name} ${item.keywords} ${item.brand}`.toLowerCase();
    const score = tokens.reduce((n, t) => n + (hay.includes(t) ? 1 : 0), 0);
    if (score > 0) scored.push({ score, idx, item });
  });
  scored.sort((a, b) => (b.score - a.score) || (a.idx - b.idx));
  const items = scored.slice(0, limit).map(({ item, idx }) => ({
    productId: `fallback-${idx + 1}`,
    productName: item.name,
    brand: item.brand,
    price: item.price,
    imageUrl: '',
    emoji: item.emoji,
    coupangUrl: coupangSearchUrl(item.name),
  }));
  if (!items.length) {
    items.push({
      productId: 'fallback-query',
      productName: query,
      brand: '쿠팡 검색',
      price: 0,
      imageUrl: '',
      emoji: '🔎',
      coupangUrl: coupangSearchUrl(query),
    });
  }
  return {
    ok: true,
    source: 'fallback',
    query,
    items,
    note: '쿠팡 파트너스 API 키가 설정되지 않아 예시 상품을 보여드려요. 상품명·가격·쿠팡 링크를 직접 입력해도 돼요.',
  };
}

async function coupangHttp(env, method, pathWithQuery, bodyText = null) {
  const base = env.COUPANG_API_BASE || `https://${COUPANG_API_HOST}`;
  const signedDate = coupangDatetime();
  const auth = await coupangAuthHeader(
    env.COUPANG_ACCESS_KEY, env.COUPANG_SECRET_KEY, method, pathWithQuery, signedDate,
  );
  const headers = { Authorization: auth, Accept: 'application/json' };
  if (bodyText !== null) headers['Content-Type'] = 'application/json';
  const res = await fetch(`${base.replace(/\/$/, '')}${pathWithQuery}`, {
    method, headers, body: bodyText === null ? undefined : bodyText,
  });
  if (!res.ok) throw new Error(`coupang http ${res.status}`);
  return await res.json();
}

async function coupangSearchLive(env, query, limit) {
  const cacheKey = `search:${limit}:${query.toLowerCase()}`;
  const cached = await dbFirst(
    env, 'SELECT payload FROM coupang_cache WHERE cache_key = ? AND expires_at > ?', [cacheKey, utcNow()],
  );
  if (cached) {
    try {
      return { ...JSON.parse(cached.payload), cached: true };
    } catch (err) {
      // 손상된 캐시는 무시하고 새로 조회
    }
  }
  if (!env.COUPANG_ACCESS_KEY || !env.COUPANG_SECRET_KEY) {
    return { ...fallbackSearch(query, limit), cached: false };
  }
  try {
    const qs = new URLSearchParams({ keyword: query, limit: String(limit) }).toString();
    const path = `${COUPANG_SEARCH_PATH}?${qs}`;
    const data = await coupangHttp(env, 'GET', path);
    if (!data || String(data.rCode) !== '0') throw new Error(`coupang rCode=${data ? data.rCode : 'invalid'}`);
    const products = ((data.data && data.data.productData) || []).filter((p) => p && typeof p === 'object').slice(0, limit);

    const links = {};
    const urls = products.map((p) => p.productUrl).filter(Boolean);
    if (urls.length) {
      try {
        const dl = await coupangHttp(env, 'POST', COUPANG_DEEPLINK_PATH, JSON.stringify({ coupangUrls: urls }));
        let dlData = dl && dl.data;
        if (dlData && !Array.isArray(dlData)) dlData = [dlData];
        (dlData || []).forEach((entry) => {
          if (entry && entry.originalUrl) links[entry.originalUrl] = entry.shortenUrl || entry.landingUrl || '';
        });
      } catch (err) {
        // 딥링크 실패해도 검색 결과는 살린다
      }
    }

    const items = products.map((p) => {
      const original = p.productUrl || '';
      return {
        productId: String(p.productId || ''),
        productName: p.productName || '',
        brand: p.brandName || (p.isRocket ? '로켓배송' : ''),
        price: Number(p.productPrice || 0),
        imageUrl: p.productImage || '',
        emoji: '🛍️',
        coupangUrl: links[original] || original || coupangSearchUrl(p.productName || query),
      };
    });
    const payload = { ok: true, source: 'coupang', query, items, cached: false };
    const expires = new Date(Date.now() + COUPANG_CACHE_TTL_MS).toISOString();
    await dbRun(
      env,
      `INSERT INTO coupang_cache (cache_key, payload, source, created_at, expires_at) VALUES (?, ?, 'coupang', ?, ?)
       ON CONFLICT(cache_key) DO UPDATE SET payload = excluded.payload, source = excluded.source,
       created_at = excluded.created_at, expires_at = excluded.expires_at`,
      [cacheKey, JSON.stringify(payload), utcNow(), expires],
    );
    return payload;
  } catch (err) {
    return { ...fallbackSearch(query, limit), cached: false };
  }
}

// ───────────────────────────── 검증 ─────────────────────────────

function validCoupangUrl(value) {
  if (typeof value !== 'string') return null;
  const url = value.trim();
  if (url.length < 12 || url.length > 500) return null;
  const m = /^https?:\/\/([^/?#\s]+)(?:[/?#]\S*)?$/i.exec(url);
  if (!m) return null;
  const authority = m[1];
  if (authority.indexOf('@') !== -1) return null; // user:pass@host 금지
  const host = authority.split(':')[0].toLowerCase();
  if (host !== 'coupang.com' && !host.endsWith('.coupang.com')) return null;
  return url;
}

function validImageData(value) {
  if (typeof value !== 'string' || value.length > 640000) return null;
  const m = IMAGE_DATA_RE.exec(value);
  if (!m) return null;
  const b64 = m[2];
  const pad = b64.endsWith('==') ? 2 : (b64.endsWith('=') ? 1 : 0);
  const bytes = Math.floor((b64.length * 3) / 4) - pad;
  if (bytes < 100 || bytes > MAX_IMAGE_BYTES) return null;
  let head;
  try {
    head = atob(b64.slice(0, 16));
  } catch (err) {
    return null;
  }
  const code = (i) => head.charCodeAt(i);
  const isWebp = head.slice(0, 4) === 'RIFF' && head.slice(8, 12) === 'WEBP';
  const isJpeg = code(0) === 0xff && code(1) === 0xd8 && code(2) === 0xff;
  const isPng = code(0) === 0x89 && head.slice(1, 4) === 'PNG';
  if (!isWebp && !isJpeg && !isPng) return null;
  return value;
}

function validCoord(value) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return null;
  const v = Math.round(value * 10) / 10;
  if (v < 2 || v > 98) return null;
  return v;
}

function validateRoomPayload(body) {
  const errors = {};
  const title = cleanLine(body.title, 40, 4);
  if (title === null) errors.title = '룸 제목은 4~40자로 적어 주세요.';
  const category = body.category;
  if (!CATEGORY_KEYS.includes(category)) errors.category = '카테고리를 골라 주세요.';
  const description = cleanMemo(body.description, 140);
  if (description === null) errors.description = '한줄 소개는 140자 이하로 적어 주세요.';
  const authorNick = cleanLine(body.authorNick, 16, 2);
  if (authorNick === null) errors.authorNick = '닉네임은 2~16자로 적어 주세요.';
  const password = body.password;
  if (typeof password !== 'string' || !PASSWORD_RE.test(password)) errors.password = '숫자 4자리 비밀번호를 입력해 주세요.';
  const imageData = validImageData(body.imageData);
  if (imageData === null) errors.imageData = '사진을 다시 선택해 주세요. (WebP/JPEG/PNG, 450KB 이하)';

  const pins = [];
  if (!Array.isArray(body.pins) || body.pins.length < 1 || body.pins.length > 8) {
    errors.pins = '사진 위에 핀을 1~8개 찍어 주세요.';
  } else {
    body.pins.forEach((item, i) => {
      const label = `pins[${i}]`;
      if (!item || typeof item !== 'object' || Array.isArray(item)) {
        errors[label] = '핀 정보가 올바르지 않아요.';
        return;
      }
      const name = cleanLine(item.productName, 80, 1);
      const brand = cleanLine(item.brand || '', 30, 0);
      const price = Number.isInteger(item.price) && item.price >= 0 && item.price <= 99999999 ? item.price : null;
      const x = validCoord(item.x);
      const y = validCoord(item.y);
      const url = validCoupangUrl(item.coupangUrl);
      const emoji = cleanLine(item.emoji || '🛋️', 8, 1) || '🛋️';
      let img = item.imageUrl || '';
      if (typeof img !== 'string' || img.length > 500 || (img && !/^https?:\/\//i.test(img))) img = '';
      const bad = [];
      if (name === null) bad.push('상품명');
      if (brand === null) bad.push('브랜드');
      if (price === null) bad.push('가격');
      if (url === null) bad.push('쿠팡 URL');
      if (x === null || y === null) bad.push('핀 위치');
      if (bad.length) {
        errors[label] = `${bad.join('·')}을(를) 확인해 주세요.`;
        return;
      }
      pins.push({ productName: name, brand, price, coupangUrl: url, imageUrl: img, emoji, x, y });
    });
  }

  if (!Object.keys(errors).length && textIsBanned(
    title, description, authorNick, ...pins.map((p) => p.productName), ...pins.map((p) => p.brand),
  )) {
    return { code: 'banned_word', errors: { content: '광고·비속어·링크는 등록할 수 없어요.' }, data: null, message: '광고·비속어·링크는 등록할 수 없어요.' };
  }
  if (Object.keys(errors).length) {
    return { code: 'validation', errors, data: null, message: Object.values(errors)[0] };
  }
  return {
    code: 'ok', errors: null, message: '',
    data: { title, category, description: description || '', authorNick, password, imageData, pins },
  };
}

function validateComment(body) {
  const text = cleanLine(body.body, 120, 2);
  if (text === null) return { code: 'validation', message: '댓글은 2~120자로 적어 주세요.' };
  const nick = cleanLine(body.authorNick || '익명', 12, 1);
  if (nick === null) return { code: 'validation', message: '닉네임은 1~12자로 적어 주세요.' };
  const password = body.password;
  if (typeof password !== 'string' || !PASSWORD_RE.test(password)) return { code: 'validation', message: '숫자 4자리 비밀번호를 입력해 주세요.' };
  if (textIsBanned(text, nick)) return { code: 'banned_word', message: '광고·비속어·링크는 등록할 수 없어요.' };
  return { code: 'ok', data: { body: text, authorNick: nick, password } };
}

function getVoter(request, url, body) {
  return validVoter(request.headers.get('X-Voter-Id'))
    || validVoter(url.searchParams.get('vid'))
    || (body ? validVoter(body.voterId) : null);
}

async function readBody(request, maxLen = 30000) {
  try {
    const text = await request.text();
    if (!text) return { ok: true, data: {} };
    if (text.length > maxLen) return { ok: false, response: jsonError(413, 'too_large', '요청이 너무 커요.') };
    const data = JSON.parse(text);
    if (!data || typeof data !== 'object' || Array.isArray(data)) {
      return { ok: false, response: jsonError(400, 'invalid_json', '요청 형식이 올바르지 않아요.') };
    }
    return { ok: true, data };
  } catch (err) {
    return { ok: false, response: jsonError(400, 'invalid_json', '요청 형식이 올바르지 않아요.') };
  }
}

// ───────────────────────────── 조회 헬퍼 ─────────────────────────────

function pinJson(row) {
  return {
    id: Number(row.id),
    roomId: Number(row.room_id),
    productName: row.product_name,
    brand: row.brand,
    price: Number(row.price || 0),
    coupangUrl: row.coupang_url,
    imageUrl: row.image_url || '',
    emoji: row.emoji || '🛋️',
    x: Math.round(Number(row.x_pct) * 10) / 10,
    y: Math.round(Number(row.y_pct) * 10) / 10,
    clicks: Number(row.clicks || 0),
    createdAt: row.created_at,
  };
}

function commentJson(row) {
  return {
    id: Number(row.id),
    roomId: Number(row.room_id),
    body: row.body,
    authorNick: row.author_nick,
    createdAt: row.created_at,
  };
}

function roomImageUrl(row) {
  if (row.image_url) return row.image_url;
  if (row.image_data) return `/api/rooms/${row.id}/image`;
  return '';
}

function roomObj(row, pins = [], myLike = false) {
  return {
    id: Number(row.id),
    type: row.type,
    title: row.title,
    category: row.category,
    categoryLabel: categoryLabel(row.category),
    description: row.description || '',
    imageUrl: roomImageUrl(row),
    authorNick: row.author_nick,
    status: row.status,
    createdAt: row.created_at,
    likeCount: Number(row.like_count || 0),
    commentCount: Number(row.comment_count || 0),
    pinCount: Number(row.pin_count || 0),
    clickCount: Number(row.click_count || 0),
    myLike,
    pins,
  };
}

async function pinsMap(env, roomIds) {
  const map = {};
  roomIds.forEach((id) => { map[id] = []; });
  if (!roomIds.length) return map;
  const rows = await dbAll(
    env, `${PIN_SELECT} WHERE p.room_id IN (${placeholders(roomIds.length)}) ORDER BY p.id ASC`, roomIds,
  );
  rows.forEach((row) => {
    const bucket = map[row.room_id] || (map[row.room_id] = []);
    bucket.push(pinJson(row));
  });
  return map;
}

async function myLikesSet(env, voterId, roomIds) {
  const set = new Set();
  if (!voterId || !roomIds.length) return set;
  const rows = await dbAll(
    env,
    `SELECT room_id FROM likes WHERE voter_key = ? AND room_id IN (${placeholders(roomIds.length)})`,
    [voterId, ...roomIds],
  );
  rows.forEach((r) => set.add(Number(r.room_id)));
  return set;
}

async function fetchRoomRow(env, rid) {
  return await dbFirst(env, `${ROOM_SELECT} WHERE r.id = ? AND r.status = 'active'`, [rid]);
}

async function fetchRoomList(env, category = 'all', sort = 'hot', voterId = null, limit = 60) {
  const where = ["r.status = 'active'"];
  const params = [];
  if (category && category !== 'all') {
    where.push('r.category = ?');
    params.push(category);
  }
  const order = sort === 'new'
    ? 'r.created_at DESC, r.id DESC'
    : '(click_count + like_count * 3 + comment_count * 5) DESC, r.created_at DESC, r.id DESC';
  const lim = Math.max(1, Math.min(Number(limit) || 60, 60));
  const rows = await dbAll(
    env, `${ROOM_SELECT} WHERE ${where.join(' AND ')} ORDER BY ${order} LIMIT ?`, [...params, lim],
  );
  const ids = rows.map((r) => Number(r.id));
  const pins = await pinsMap(env, ids);
  const mine = await myLikesSet(env, voterId, ids);
  return rows.map((r) => roomObj(r, pins[r.id] || [], mine.has(Number(r.id))));
}

async function fetchRoomDetail(env, rid, voterId = null) {
  const row = await fetchRoomRow(env, rid);
  if (!row) return null;
  const pins = (await pinsMap(env, [rid]))[rid] || [];
  const mine = await myLikesSet(env, voterId, [rid]);
  const obj = roomObj(row, pins, mine.has(rid));
  const comments = await dbAll(
    env, 'SELECT * FROM comments WHERE room_id = ? AND is_hidden = 0 ORDER BY created_at DESC, id DESC', [rid],
  );
  obj.comments = comments.map(commentJson);
  return obj;
}

async function publicStats(env) {
  const row = await dbFirst(
    env,
    `SELECT
      (SELECT COUNT(*) FROM rooms WHERE status = 'active') AS room_count,
      (SELECT COUNT(*) FROM pins p JOIN rooms r ON r.id = p.room_id WHERE r.status = 'active') AS pin_count,
      (SELECT COUNT(*) FROM click_events e JOIN rooms r ON r.id = e.room_id WHERE r.status = 'active') AS click_count,
      (SELECT COUNT(*) FROM likes l JOIN rooms r ON r.id = l.room_id WHERE r.status = 'active') AS like_count,
      (SELECT COUNT(*) FROM comments c JOIN rooms r ON r.id = c.room_id WHERE r.status = 'active' AND c.is_hidden = 0) AS comment_count`,
  );
  return {
    roomCount: Number(row.room_count),
    pinCount: Number(row.pin_count),
    clickCount: Number(row.click_count),
    likeCount: Number(row.like_count),
    commentCount: Number(row.comment_count),
  };
}

// ───────────────────────────── 관리자(/admin) ─────────────────────────────

function b64urlEncodeBytes(bytes) {
  let bin = '';
  for (let i = 0; i < bytes.length; i += 1) bin += String.fromCharCode(bytes[i]);
  return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function b64urlDecodeBytes(text) {
  const s = String(text).replace(/-/g, '+').replace(/_/g, '/');
  const pad = s.length % 4 ? '='.repeat(4 - (s.length % 4)) : '';
  const bin = atob(s + pad);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) out[i] = bin.charCodeAt(i);
  return out;
}

function constantTimeEqual(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) diff |= a[i] ^ b[i];
  return diff === 0;
}

async function adminSessionKey(env) {
  const raw = new TextEncoder().encode(`${env.ADMIN_USERNAME}|${env.ADMIN_PASSWORD}|room-admin-session-v1`);
  return crypto.subtle.importKey('raw', raw, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
}

async function createAdminToken(env) {
  const now = Math.floor(Date.now() / 1000);
  const payload = b64urlEncodeBytes(new TextEncoder().encode(JSON.stringify({
    v: 1, sub: 'admin', iat: now, exp: now + ADMIN_SESSION_TTL,
  })));
  const sig = await crypto.subtle.sign('HMAC', await adminSessionKey(env), new TextEncoder().encode(payload));
  return `${payload}.${b64urlEncodeBytes(new Uint8Array(sig))}`;
}

async function verifyAdminToken(env, token) {
  if (typeof token !== 'string' || !token) return null;
  const parts = token.split('.');
  if (parts.length !== 2) return null;
  const [payload, sig] = parts;
  let given;
  try {
    given = b64urlDecodeBytes(sig);
  } catch (err) {
    return null;
  }
  const expected = new Uint8Array(
    await crypto.subtle.sign('HMAC', await adminSessionKey(env), new TextEncoder().encode(payload)),
  );
  if (!constantTimeEqual(expected, given)) return null;
  try {
    const data = JSON.parse(new TextDecoder().decode(b64urlDecodeBytes(payload)));
    if (!data || data.sub !== 'admin') return null;
    if (!Number.isFinite(data.exp) || data.exp * 1000 <= Date.now()) return null;
    return data;
  } catch (err) {
    return null;
  }
}

function adminConfigured(env) {
  return typeof env.ADMIN_USERNAME === 'string' && env.ADMIN_USERNAME.trim().length >= 3
    && typeof env.ADMIN_PASSWORD === 'string' && env.ADMIN_PASSWORD.length >= 8;
}

async function adminCredentialsMatch(env, username, password) {
  if (!adminConfigured(env)) return false;
  if (typeof username !== 'string' || typeof password !== 'string') return false;
  const user = username.trim();
  if (!user || !password) return false;
  const enc = new TextEncoder();
  const [u1, u2, p1, p2] = await Promise.all([
    crypto.subtle.digest('SHA-256', enc.encode(`admin-user:${user}`)),
    crypto.subtle.digest('SHA-256', enc.encode(`admin-user:${env.ADMIN_USERNAME.trim()}`)),
    crypto.subtle.digest('SHA-256', enc.encode(`admin-pass:${password}`)),
    crypto.subtle.digest('SHA-256', enc.encode(`admin-pass:${env.ADMIN_PASSWORD}`)),
  ]);
  return constantTimeEqual(new Uint8Array(u1), new Uint8Array(u2))
    && constantTimeEqual(new Uint8Array(p1), new Uint8Array(p2));
}

function parseCookies(header) {
  const out = {};
  if (!header) return out;
  header.split(';').forEach((part) => {
    const idx = part.indexOf('=');
    if (idx < 0) return;
    const key = part.slice(0, idx).trim();
    if (!key || key in out) return;
    out[key] = part.slice(idx + 1).trim();
  });
  return out;
}

function adminSetCookie(request, token, maxAge) {
  const url = new URL(request.url);
  const secure = url.protocol === 'https:' || request.headers.get('X-Forwarded-Proto') === 'https';
  const parts = [
    `${ADMIN_COOKIE}=${token}`, 'Path=/', 'HttpOnly', 'SameSite=Strict', `Max-Age=${maxAge}`,
  ];
  if (secure) parts.push('Secure');
  return parts.join('; ');
}

async function adminSession(request, env) {
  const token = parseCookies(request.headers.get('Cookie'))[ADMIN_COOKIE];
  return await verifyAdminToken(env, token);
}

function adminRoomObj(row) {
  return {
    id: Number(row.id),
    type: row.type,
    title: row.title,
    category: row.category,
    categoryLabel: categoryLabel(row.category),
    description: row.description || '',
    imageUrl: roomImageUrl(row),
    authorNick: row.author_nick,
    status: row.status,
    createdAt: row.created_at,
    likeCount: Number(row.like_count || 0),
    commentCount: Number(row.comment_count || 0),
    pinCount: Number(row.pin_count || 0),
    clickCount: Number(row.click_count || 0),
  };
}

function adminCommentObj(row) {
  return {
    id: Number(row.id),
    roomId: Number(row.room_id),
    roomTitle: row.r_title || '',
    roomStatus: row.r_status || 'active',
    body: row.body,
    authorNick: row.author_nick,
    isHidden: Number(row.is_hidden) === 1,
    reportCount: Number(row.report_count || 0),
    createdAt: row.created_at,
  };
}

async function adminLogin(request, env) {
  if (!adminConfigured(env)) {
    return jsonError(503, 'admin_not_configured', '관리자 계정(아이디·비밀번호)이 아직 설정되지 않았어요.');
  }
  const parsed = await readBody(request);
  if (!parsed.ok) return parsed.response;
  const username = parsed.data.username;
  const password = parsed.data.password;
  if (typeof username !== 'string' || !username.trim() || typeof password !== 'string' || !password) {
    return jsonError(400, 'validation', '아이디와 비밀번호를 모두 입력해 주세요.');
  }
  const key = await clientKey(request, 'admin-login');
  if (!(await checkRate(env, key, 'admin_login', 10, 600))) {
    return jsonError(429, 'rate_limited', '로그인 시도가 너무 많아요. 10분 뒤에 다시 시도해 주세요.');
  }
  if (!(await adminCredentialsMatch(env, username, password))) {
    await recordRate(env, key, 'admin_login');
    return jsonError(401, 'wrong_credentials', '아이디 또는 비밀번호가 맞지 않아요.');
  }
  const token = await createAdminToken(env);
  const res = json({ ok: true, authenticated: true, message: '로그인했어요.' });
  res.headers.set('Set-Cookie', adminSetCookie(request, token, ADMIN_SESSION_TTL));
  return res;
}

async function adminLogout(request) {
  const res = json({ ok: true, authenticated: false, message: '로그아웃했어요.' });
  res.headers.set('Set-Cookie', adminSetCookie(request, '', 0));
  return res;
}

async function adminOverview(env) {
  const today = kstDateString(0);
  const days = kstDaysBack(7);
  const weekStart = days[0];
  const row = await dbFirst(
    env,
    `SELECT
      (SELECT COUNT(*) FROM rooms WHERE status = 'active') AS room_count,
      (SELECT COUNT(*) FROM rooms WHERE status = 'active' AND type = 'official') AS official_count,
      (SELECT COUNT(*) FROM rooms WHERE status = 'active' AND type = 'user') AS user_count,
      (SELECT COUNT(*) FROM rooms WHERE status = 'hidden') AS hidden_room_count,
      (SELECT COUNT(*) FROM rooms WHERE status = 'deleted') AS deleted_room_count,
      (SELECT COUNT(*) FROM pins p JOIN rooms r ON r.id = p.room_id WHERE r.status = 'active') AS pin_count,
      (SELECT COUNT(*) FROM click_events e JOIN rooms r ON r.id = e.room_id WHERE r.status = 'active') AS total_clicks,
      (SELECT COUNT(*) FROM click_events e JOIN rooms r ON r.id = e.room_id
         WHERE r.status = 'active' AND e.click_date = ?) AS today_clicks,
      (SELECT COUNT(*) FROM click_events e JOIN rooms r ON r.id = e.room_id
         WHERE r.status = 'active' AND e.click_date >= ?) AS week_clicks,
      (SELECT COUNT(*) FROM likes l JOIN rooms r ON r.id = l.room_id WHERE r.status = 'active') AS like_count,
      (SELECT COUNT(*) FROM comments c JOIN rooms r ON r.id = c.room_id
         WHERE r.status = 'active' AND c.is_hidden = 0) AS comment_count,
      (SELECT COUNT(*) FROM comments WHERE is_hidden = 1) AS hidden_comment_count,
      (SELECT COUNT(*) FROM reports WHERE status = 'open') AS open_report_count`,
    [today, weekStart],
  );
  const stats = {
    roomCount: Number(row.room_count),
    officialRoomCount: Number(row.official_count),
    userRoomCount: Number(row.user_count),
    hiddenRoomCount: Number(row.hidden_room_count),
    deletedRoomCount: Number(row.deleted_room_count),
    pinCount: Number(row.pin_count),
    totalClicks: Number(row.total_clicks),
    todayClicks: Number(row.today_clicks),
    weekClicks: Number(row.week_clicks),
    likeCount: Number(row.like_count),
    commentCount: Number(row.comment_count),
    hiddenCommentCount: Number(row.hidden_comment_count),
    openReportCount: Number(row.open_report_count),
  };

  const countRows = await dbAll(
    env,
    `SELECT e.click_date AS click_date, COUNT(*) AS n
     FROM click_events e JOIN rooms r ON r.id = e.room_id
     WHERE r.status = 'active' AND e.click_date >= ? GROUP BY e.click_date`,
    [weekStart],
  );
  const counts = {};
  countRows.forEach((r) => { counts[r.click_date] = Number(r.n); });
  const trend = days.map((d) => ({ date: d, label: d.slice(5), clicks: counts[d] || 0 }));

  const topRoomRows = await dbAll(
    env,
    `${ROOM_SELECT} WHERE r.status = 'active'
     ORDER BY (click_count + like_count * 3 + comment_count * 5) DESC, r.id ASC LIMIT 10`,
  );
  const topRooms = topRoomRows.map((r) => ({
    id: Number(r.id), title: r.title, type: r.type, categoryLabel: categoryLabel(r.category),
    imageUrl: roomImageUrl(r), clicks: Number(r.click_count || 0), likes: Number(r.like_count || 0),
    comments: Number(r.comment_count || 0), pins: Number(r.pin_count || 0),
  }));

  const topPinRows = await dbAll(
    env,
    `SELECT p.id, p.room_id, p.product_name, p.brand, p.price, p.emoji,
       r.title AS room_title, COUNT(e.id) AS clicks
     FROM pins p JOIN rooms r ON r.id = p.room_id LEFT JOIN click_events e ON e.pin_id = p.id
     WHERE r.status = 'active'
     GROUP BY p.id ORDER BY clicks DESC, p.id ASC LIMIT 10`,
  );
  const topPins = topPinRows.map((p) => ({
    pinId: Number(p.id), roomId: Number(p.room_id), roomTitle: p.room_title,
    productName: p.product_name, brand: p.brand, price: Number(p.price || 0),
    emoji: p.emoji || '🛋️', clicks: Number(p.clicks || 0),
  }));
  return { stats, trend, topRooms, topPins };
}

async function adminRooms(env, url) {
  const rtype = url.searchParams.get('type') || 'all';
  if (!['all', 'official', 'user'].includes(rtype)) {
    return jsonError(400, 'invalid_type', '룸 유형 필터가 올바르지 않아요.');
  }
  const status = url.searchParams.get('status') || 'all';
  if (!['all', 'active', 'hidden', 'deleted'].includes(status)) {
    return jsonError(400, 'invalid_status', '룸 상태 필터가 올바르지 않아요.');
  }
  const params = [];
  let where = '1 = 1';
  if (rtype !== 'all') {
    where += ' AND r.type = ?';
    params.push(rtype);
  }
  if (status !== 'all') {
    where += ' AND r.status = ?';
    params.push(status);
  }
  const rows = await dbAll(
    env, `${ROOM_SELECT} WHERE ${where} ORDER BY r.created_at DESC, r.id DESC LIMIT 200`, params,
  );
  const totalRow = await dbFirst(env, `SELECT COUNT(*) AS n FROM rooms r WHERE ${where}`, params);
  return { type: rtype, status, rooms: rows.map(adminRoomObj), total: Number(totalRow.n) };
}

async function setRoomStatus(env, rid, next) {
  const row = await dbFirst(env, 'SELECT id, status FROM rooms WHERE id = ?', [rid]);
  if (!row) return jsonError(404, 'not_found', '룸을 찾을 수 없어요.');
  if (next !== 'deleted' && row.status === 'deleted') {
    return jsonError(409, 'already_deleted', '삭제된 룸은 되살릴 수 없어요.');
  }
  await dbRun(env, 'UPDATE rooms SET status = ?, updated_at = ? WHERE id = ?', [next, utcNow(), rid]);
  const messages = { active: '룸을 다시 공개했어요.', hidden: '룸을 숨겼어요.', deleted: '룸을 삭제했어요.' };
  return json({ ok: true, id: rid, status: next, message: messages[next] });
}

async function adminComments(env, url) {
  const status = url.searchParams.get('status') || 'all';
  if (!['all', 'visible', 'hidden'].includes(status)) {
    return jsonError(400, 'invalid_status', '댓글 상태 필터가 올바르지 않아요.');
  }
  let where = '1 = 1';
  const params = [];
  if (status === 'visible') where += ' AND c.is_hidden = 0';
  if (status === 'hidden') where += ' AND c.is_hidden = 1';
  const roomId = Number(url.searchParams.get('roomId') || 0);
  if (roomId > 0) {
    where += ' AND c.room_id = ?';
    params.push(roomId);
  }
  const rows = await dbAll(
    env,
    `SELECT c.*, r.title AS r_title, r.status AS r_status,
       (SELECT COUNT(*) FROM reports rp WHERE rp.comment_id = c.id) AS report_count
     FROM comments c JOIN rooms r ON r.id = c.room_id
     WHERE ${where} ORDER BY c.created_at DESC, c.id DESC LIMIT 200`,
    params,
  );
  const totalRow = await dbFirst(
    env, `SELECT COUNT(*) AS n FROM comments c JOIN rooms r ON r.id = c.room_id WHERE ${where}`, params,
  );
  return { status, comments: rows.map(adminCommentObj), total: Number(totalRow.n) };
}

async function setCommentHidden(env, cid, hidden) {
  const row = await dbFirst(env, 'SELECT id FROM comments WHERE id = ?', [cid]);
  if (!row) return jsonError(404, 'not_found', '댓글을 찾을 수 없어요.');
  await dbRun(env, 'UPDATE comments SET is_hidden = ? WHERE id = ?', [hidden ? 1 : 0, cid]);
  return json({ ok: true, id: cid, isHidden: hidden, message: hidden ? '댓글을 숨겼어요.' : '댓글을 다시 공개했어요.' });
}

async function deleteAdminComment(env, cid) {
  const row = await dbFirst(env, 'SELECT id FROM comments WHERE id = ?', [cid]);
  if (!row) return jsonError(404, 'not_found', '댓글을 찾을 수 없어요.');
  await dbRun(env, 'DELETE FROM comments WHERE id = ?', [cid]);
  return json({ ok: true, id: cid, deleted: true, message: '댓글을 삭제했어요.' });
}

async function handleAdmin(request, env, url, path, method) {
  if (method === 'POST' && path === '/api/admin/login') return await adminLogin(request, env);
  if (method === 'POST' && path === '/api/admin/logout') return await adminLogout(request);

  const session = await adminSession(request, env);
  if (!session) return jsonError(401, 'unauthorized', '관리자 로그인이 필요해요.');

  if (method === 'GET' && path === '/api/admin/me') {
    return json({ ok: true, authenticated: true, expiresAt: new Date(session.exp * 1000).toISOString() });
  }
  if (method === 'GET' && path === '/api/admin/overview') {
    return json({ ok: true, ...(await adminOverview(env)) });
  }
  if (method === 'GET' && path === '/api/admin/rooms') {
    return json({ ok: true, ...(await adminRooms(env, url)) });
  }
  let m = path.match(/^\/api\/admin\/rooms\/(\d+)\/(hide|restore)$/);
  if (m && method === 'POST') {
    return await setRoomStatus(env, Number(m[1]), m[2] === 'hide' ? 'hidden' : 'active');
  }
  m = path.match(/^\/api\/admin\/rooms\/(\d+)$/);
  if (m && method === 'DELETE') return await setRoomStatus(env, Number(m[1]), 'deleted');

  if (method === 'GET' && path === '/api/admin/comments') {
    return json({ ok: true, ...(await adminComments(env, url)) });
  }
  m = path.match(/^\/api\/admin\/comments\/(\d+)\/(hide|restore)$/);
  if (m && method === 'POST') return await setCommentHidden(env, Number(m[1]), m[2] === 'hide');
  m = path.match(/^\/api\/admin\/comments\/(\d+)$/);
  if (m && method === 'DELETE') return await deleteAdminComment(env, Number(m[1]));

  return jsonError(404, 'not_found', '없는 관리자 API 주소예요.');
}

// ───────────────────────────── GET ─────────────────────────────

async function handleGet(request, env, url, path) {
  const voter = getVoter(request, url, null);

  if (path === '/api/health') {
    await dbFirst(env, 'SELECT 1 AS ok');
    return json({ ok: true, db: 'ok', runtime: 'cloudflare-pages-d1' });
  }

  if (path === '/api/config') {
    return json({
      ok: true,
      siteUrl: SITE_URL,
      turnstileEnabled: !!env.TURNSTILE_SECRET_KEY,
      turnstileSiteKey: env.TURNSTILE_SITE_KEY || '',
      adsense: {
        client: ADSENSE_CLIENT,
        enabled: ADSENSE_ENABLED,
        slots: ADSENSE_SLOTS,
      },
      coupangConfigured: !!(env.COUPANG_ACCESS_KEY && env.COUPANG_SECRET_KEY),
      categories: CATEGORY_KEYS.map((key) => ({ key, label: CATEGORY_LABELS[key] })),
    });
  }

  if (path === '/api/rooms') {
    const category = url.searchParams.get('category') || 'all';
    if (!['all', ...CATEGORY_KEYS].includes(category)) {
      return jsonError(400, 'invalid_category', '없는 카테고리예요.');
    }
    const sort = url.searchParams.get('sort') || 'hot';
    if (!['hot', 'new'].includes(sort)) {
      return jsonError(400, 'invalid_sort', '정렬 기준이 올바르지 않아요.');
    }
    const limit = Number(url.searchParams.get('limit') || 60);
    const rooms = await fetchRoomList(env, category, sort, voter, limit);
    return json({ ok: true, rooms, stats: await publicStats(env), category, sort });
  }

  let m = path.match(/^\/api\/rooms\/(\d+)$/);
  if (m) {
    const room = await fetchRoomDetail(env, Number(m[1]), voter);
    if (!room) return jsonError(404, 'not_found', '룸을 찾을 수 없어요. 삭제되었을 수 있어요.');
    return json({ ok: true, room });
  }

  m = path.match(/^\/api\/rooms\/(\d+)\/image$/);
  if (m) {
    const row = await dbFirst(env, "SELECT image_data FROM rooms WHERE id = ? AND status = 'active'", [Number(m[1])]);
    if (!row || !row.image_data) return jsonError(404, 'not_found', '룸 사진을 찾을 수 없어요.');
    const data = /^data:image\/(webp|jpeg|jpg|png);base64,(.+)$/.exec(row.image_data);
    if (!data) return jsonError(404, 'not_found', '룸 사진을 찾을 수 없어요.');
    let bin;
    try {
      bin = atob(data[2]);
    } catch (err) {
      return jsonError(404, 'not_found', '룸 사진을 찾을 수 없어요.');
    }
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i += 1) bytes[i] = bin.charCodeAt(i);
    const mime = data[1] === 'png' ? 'image/png' : (data[1] === 'webp' ? 'image/webp' : 'image/jpeg');
    return new Response(bytes, {
      status: 200,
      headers: { 'Content-Type': mime, 'Cache-Control': 'public, max-age=86400', 'X-Content-Type-Options': 'nosniff' },
    });
  }

  if (path === '/api/coupang-search') {
    const query = cleanLine(url.searchParams.get('q') || '', 60, 1);
    if (query === null) return jsonError(400, 'validation', '검색어를 1~60자로 입력해 주세요.');
    let limit = Number(url.searchParams.get('limit') || 6);
    if (!Number.isFinite(limit)) limit = 6;
    limit = Math.max(1, Math.min(limit, 10));
    return json(await coupangSearchLive(env, query, limit));
  }

  return jsonError(404, 'not_found', '없는 API 주소예요.');
}

// ───────────────────────────── 쓰기 핸들러 ─────────────────────────────

async function createRoom(request, env, url) {
  const parsed = await readBody(request, MAX_ROOM_BODY);
  if (!parsed.ok) return parsed.response;
  const body = parsed.data;
  if (body.website) return jsonError(400, 'spam', '등록할 수 없는 요청이에요.');

  const checked = validateRoomPayload(body);
  if (checked.code !== 'ok') return jsonError(400, checked.code, checked.message, { fields: checked.errors });
  const data = checked.data;

  const voter = getVoter(request, url, body);
  const key = await clientKey(request, voter);
  if (!(await checkRate(env, key, 'room', 3, 600))) {
    return jsonError(429, 'rate_limited', '룸은 10분에 3개까지 올릴 수 있어요. 잠시 후 다시 시도해 주세요.');
  }
  const turnstileError = await checkTurnstile(request, env, body);
  if (turnstileError) return turnstileError;

  const salt = randomSalt();
  const passwordHash = await hashPassword(data.password, salt);
  const now = utcNow();
  const result = await dbRun(
    env,
    `INSERT INTO rooms (type, title, category, description, image_url, image_data, author_nick,
       password_hash, password_salt, status, created_at, updated_at)
     VALUES ('user', ?, ?, ?, '', ?, ?, ?, ?, 'active', ?, ?)`,
    [data.title, data.category, data.description, data.imageData, data.authorNick, passwordHash, salt, now, now],
  );
  const rid = result.meta && result.meta.last_row_id;
  for (const pin of data.pins) {
    await dbRun(
      env,
      `INSERT INTO pins (room_id, product_name, brand, price, coupang_url, image_url, emoji, x_pct, y_pct, created_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [rid, pin.productName, pin.brand, pin.price, pin.coupangUrl, pin.imageUrl, pin.emoji, pin.x, pin.y, now],
    );
  }
  await recordRate(env, key, 'room');
  const room = await fetchRoomDetail(env, rid, voter);
  return json({ ok: true, id: Number(rid), room, message: '룸을 올렸어요! 핀을 눌러 상품을 확인해 보세요.' }, 201);
}

async function likeRoom(request, env, url, rid) {
  const parsed = await readBody(request);
  if (!parsed.ok) return parsed.response;
  const voter = getVoter(request, url, parsed.data);
  if (!voter) return jsonError(400, 'invalid_voter', '참여 식별자를 확인할 수 없어요. 새로고침 후 다시 시도해 주세요.');
  if (!(await fetchRoomRow(env, rid))) return jsonError(404, 'not_found', '룸을 찾을 수 없어요. 삭제되었을 수 있어요.');
  const existing = await dbFirst(env, 'SELECT 1 AS x FROM likes WHERE room_id = ? AND voter_key = ?', [rid, voter]);
  if (existing) {
    const count = await dbFirst(env, 'SELECT COUNT(*) AS n FROM likes WHERE room_id = ?', [rid]);
    return json({ ok: false, error: 'already_liked', message: '이미 좋아요를 눌렀어요.', likeCount: Number(count.n), myLike: true }, 409);
  }
  try {
    await dbRun(env, 'INSERT INTO likes (room_id, voter_key, created_at) VALUES (?, ?, ?)', [rid, voter, utcNow()]);
  } catch (err) {
    if (String(err && err.message).includes('UNIQUE') || String(err && err.message).includes('PRIMARY')) {
      const count = await dbFirst(env, 'SELECT COUNT(*) AS n FROM likes WHERE room_id = ?', [rid]);
      return json({ ok: false, error: 'already_liked', message: '이미 좋아요를 눌렀어요.', likeCount: Number(count.n), myLike: true }, 409);
    }
    throw err;
  }
  const count = await dbFirst(env, 'SELECT COUNT(*) AS n FROM likes WHERE room_id = ?', [rid]);
  return json({ ok: true, added: true, likeCount: Number(count.n), myLike: true }, 201);
}

async function createComment(request, env, url, rid) {
  const parsed = await readBody(request);
  if (!parsed.ok) return parsed.response;
  const body = parsed.data;
  if (body.website) return jsonError(400, 'spam', '등록할 수 없는 요청이에요.');
  if (!(await fetchRoomRow(env, rid))) return jsonError(404, 'not_found', '룸을 찾을 수 없어요. 삭제되었을 수 있어요.');
  const checked = validateComment(body);
  if (checked.code !== 'ok') return jsonError(400, checked.code, checked.message);

  const voter = getVoter(request, url, body);
  const key = await clientKey(request, voter);
  if (!(await checkRate(env, key, 'comment', 5, 60))) {
    return jsonError(429, 'rate_limited', '댓글은 1분에 5개까지 쓸 수 있어요. 잠시 후 다시 시도해 주세요.');
  }
  const turnstileError = await checkTurnstile(request, env, body);
  if (turnstileError) return turnstileError;

  const data = checked.data;
  const salt = randomSalt();
  const passwordHash = await hashPassword(data.password, salt);
  const now = utcNow();
  const result = await dbRun(
    env,
    'INSERT INTO comments (room_id, body, author_nick, password_hash, password_salt, is_hidden, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)',
    [rid, data.body, data.authorNick, passwordHash, salt, now],
  );
  const cid = result.meta && result.meta.last_row_id;
  await recordRate(env, key, 'comment');
  const row = await dbFirst(env, 'SELECT * FROM comments WHERE id = ?', [cid]);
  const count = await dbFirst(env, 'SELECT COUNT(*) AS n FROM comments WHERE room_id = ? AND is_hidden = 0', [rid]);
  return json({ ok: true, comment: commentJson(row), commentCount: Number(count.n), message: '댓글을 남겼어요!' }, 201);
}

async function deleteComment(request, env, cid) {
  const parsed = await readBody(request);
  if (!parsed.ok) return parsed.response;
  const row = await dbFirst(env, 'SELECT * FROM comments WHERE id = ?', [cid]);
  if (!row) return jsonError(404, 'not_found', '댓글을 찾을 수 없어요.');
  if (!(await passwordMatches(row, parsed.data.password))) return jsonError(403, 'wrong_password', '비밀번호가 맞지 않아요.');
  await dbRun(env, 'DELETE FROM comments WHERE id = ?', [cid]);
  const count = await dbFirst(env, 'SELECT COUNT(*) AS n FROM comments WHERE room_id = ? AND is_hidden = 0', [row.room_id]);
  return json({ ok: true, deleted: true, commentCount: Number(count.n), message: '댓글을 삭제했어요.' });
}

async function reportComment(request, env, url, cid) {
  const parsed = await readBody(request);
  if (!parsed.ok) return parsed.response;
  const body = parsed.data;
  const voter = getVoter(request, url, body);
  if (!voter) return jsonError(400, 'invalid_voter', '참여 식별자를 확인할 수 없어요.');
  let reason = body.reason;
  const idx = body.reasonIndex;
  if (Number.isInteger(idx) && idx >= 0 && idx < REPORT_REASONS.length) reason = REPORT_REASONS[idx];
  if (!REPORT_REASONS.includes(reason)) return jsonError(400, 'validation', '신고 사유를 골라 주세요.');
  const crow = await dbFirst(
    env,
    'SELECT c.*, r.status AS r_status FROM comments c JOIN rooms r ON r.id = c.room_id WHERE c.id = ?',
    [cid],
  );
  if (!crow || crow.r_status !== 'active') return jsonError(404, 'not_found', '댓글을 찾을 수 없어요.');
  const key = await clientKey(request, voter);
  if (!(await checkRate(env, key, 'report', 5, 600))) return jsonError(429, 'rate_limited', '신고는 10분에 5건까지 접수할 수 있어요.');
  try {
    await dbRun(
      env,
      "INSERT INTO reports (comment_id, room_id, reason, reporter_key, status, created_at) VALUES (?, ?, ?, ?, 'open', ?)",
      [cid, crow.room_id, reason, voter, utcNow()],
    );
  } catch (err) {
    if (String(err && err.message).includes('UNIQUE')) {
      return json({ ok: false, error: 'already_reported', message: '이미 신고한 댓글이에요.' }, 409);
    }
    throw err;
  }
  await recordRate(env, key, 'report');
  return json({ ok: true, message: '신고를 접수했어요. 검토 후 조치할게요.' }, 201);
}

async function clickPin(request, env, url, pid) {
  const row = await dbFirst(
    env, 'SELECT p.*, r.status AS r_status FROM pins p JOIN rooms r ON r.id = p.room_id WHERE p.id = ?', [pid],
  );
  if (!row || row.r_status !== 'active') return jsonError(404, 'not_found', '상품 핀을 찾을 수 없어요.');
  const voter = getVoter(request, url, null);
  const key = await clientKey(request, voter);
  if (!(await checkRate(env, key, 'click', 300, 60))) {
    return jsonError(429, 'rate_limited', '잠시 후 다시 시도해 주세요.');
  }
  const today = kstDateString(0);
  await dbRun(
    env, 'INSERT INTO click_events (pin_id, room_id, click_date, created_at) VALUES (?, ?, ?, ?)',
    [pid, row.room_id, today, utcNow()],
  );
  await recordRate(env, key, 'click');
  const count = await dbFirst(env, 'SELECT COUNT(*) AS n FROM click_events WHERE pin_id = ?', [pid]);
  return json({
    ok: true, pinId: pid, roomId: Number(row.room_id), clickDate: today,
    clicks: Number(count.n), clickUrl: row.coupang_url,
  });
}

// ───────────────────────────── 엔트리 ─────────────────────────────

export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const path = url.pathname.replace(/\/+$/, '') || '/';
  const method = request.method.toUpperCase();

  if (!env.DB) {
    return jsonError(500, 'db_not_configured', 'D1 데이터베이스 연결이 아직 설정되지 않았어요.');
  }
  try {
    if (method === 'OPTIONS') {
      return new Response(null, {
        status: 204,
        headers: { 'Access-Control-Allow-Methods': 'GET,POST,DELETE,OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type,X-Voter-Id' },
      });
    }
    if (path === '/api/admin' || path.startsWith('/api/admin/')) {
      return await handleAdmin(request, env, url, path, method);
    }
    if (method === 'GET') return await handleGet(request, env, url, path);

    if (method === 'POST' && path === '/api/rooms') return await createRoom(request, env, url);

    let m = path.match(/^\/api\/rooms\/(\d+)\/(like|comments)$/);
    if (m && method === 'POST') {
      const rid = Number(m[1]);
      if (m[2] === 'like') return await likeRoom(request, env, url, rid);
      return await createComment(request, env, url, rid);
    }

    m = path.match(/^\/api\/comments\/(\d+)(\/report)?$/);
    if (m) {
      const cid = Number(m[1]);
      if (m[2] === '/report' && method === 'POST') return await reportComment(request, env, url, cid);
      if (!m[2] && method === 'DELETE') return await deleteComment(request, env, cid);
    }

    m = path.match(/^\/api\/pins\/(\d+)\/click$/);
    if (m && method === 'POST') return await clickPin(request, env, url, Number(m[1]));

    return jsonError(404, 'not_found', '없는 API 주소예요.');
  } catch (err) {
    console.error('pinroom api error', err && err.stack ? err.stack : err);
    return jsonError(500, 'server_error', '서버에서 문제가 생겼어요. 잠시 후 다시 시도해 주세요.');
  }
}
