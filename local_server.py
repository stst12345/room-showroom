#!/usr/bin/env python3
"""🛋️ 핀룸 로컬 D1/SQLite 에뮬레이션 + API 서버.

Cloudflare Pages Functions(`functions/api/[[path]].js`)와 같은 엔드포인트·응답 계약을
로컬 SQLite에서 그대로 구현한다. 실제 API 왕복·브라우저 UI 테스트에 사용한다.

실행:
    python3 local_server.py --port 8788 --fresh
    python3 local_server.py --db /tmp/room-test.db --fresh
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import pathlib
import re
import secrets
import sqlite3
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
DEFAULT_DB = ROOT / "local.db"
SITE_URL = "https://room.1yeol.com"
ADSENSE_CLIENT = "ca-pub-3132562341790872"
# 애드센스 3슬롯 — room.1yeol.com 전용 (2026-12-18 발급, 위치·형식 분리).
# top 6830285465 디스플레이 / mid 9805125139 인아티클 / bottom 5181006926 멀티플렉스
ADSENSE_ENABLED = True
ADSENSE_SLOTS = {"top": "6830285465", "mid": "9805125139", "bottom": "5181006926"}

CATEGORY_LABELS = {
    "desk": "데스크셋업",
    "studio": "자취방",
    "living": "거실",
    "kitchen": "홈바/주방",
    "bedroom": "침실",
    "camping": "캠핑",
}
CATEGORY_KEYS = tuple(CATEGORY_LABELS)
REPORT_REASONS = ("spam", "abuse", "ad", "other")
BAD_WORDS = (
    "시발", "씨발", "병신", "개새끼", "꺼져", "좆", "미친년", "미친놈",
    "fuck", "shit", "bitch", "카지노", "바카라", "토토사이트", "도박사이트",
    "불법대출", "성인광고", "비아그라",
)
BAD_PATTERNS = (
    re.compile(r"https?://", re.I),
    re.compile(r"www\.", re.I),
    re.compile(r"t\.me/", re.I),
    re.compile(r"open\.kakao\.com", re.I),
    re.compile(r"(카톡|텔레그램|오픈채팅)\s*(문의|주소|아이디)", re.I),
)
VOTER_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
PASSWORD_RE = re.compile(r"^\d{4}$")
IMAGE_DATA_RE = re.compile(r"^data:image/(webp|jpeg|jpg|png);base64,([A-Za-z0-9+/]+={0,2})$")
MAX_IMAGE_BYTES = 450 * 1024
MAX_ROOM_BODY = 720_000

COUPANG_API_HOST = "api-gateway.coupang.com"
COUPANG_SEARCH_PATH = "/v2/providers/affiliate_open_api/apis/openapi/v1/products/search"
COUPANG_DEEPLINK_PATH = "/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"
COUPANG_CACHE_TTL_SEC = 7 * 24 * 3600

ADMIN_COOKIE = "room_admin"
ADMIN_SESSION_TTL = 60 * 60 * 12  # 12시간

KST = timezone(timedelta(hours=9))

# 로컬·키 미설정 환경에서 쓰는 안전한 상품 검색 폴백 카탈로그
FALLBACK_PRODUCTS = [
    {"name": "코지 린넨 3인용 패브릭 소파", "brand": "리빙홈", "price": 289000, "emoji": "🛋️", "keywords": "소파 거실 패브릭 린넨"},
    {"name": "라운드 오크 원목 커피 테이블", "brand": "우드하우스", "price": 129000, "emoji": "🪵", "keywords": "테이블 커피 거실 원목 협탁"},
    {"name": "북유럽 원목 삼각대 플로어 스탠드", "brand": "무드하우스", "price": 89000, "emoji": "💡", "keywords": "조명 스탠드 램프 플로어 거실"},
    {"name": "워시드 린넨 차렵이불세트 퀸", "brand": "슬립홈", "price": 89000, "emoji": "🛏️", "keywords": "침실 침대 이불 침구 린넨"},
    {"name": "라탄 원목 침대 프레임 Q", "brand": "라탄하우스", "price": 239000, "emoji": "🛏️", "keywords": "침실 침대 프레임 라탄 원목"},
    {"name": "원형 LED 간접조명 벽거울", "brand": "미러데이", "price": 45000, "emoji": "🪞", "keywords": "거울 화장대 침실 조명"},
    {"name": "27인치 QHD 모니터", "brand": "비전전자", "price": 199000, "emoji": "🖥️", "keywords": "모니터 데스크 게이밍 컴퓨터"},
    {"name": "텐키리스 기계식 키보드 화이트", "brand": "키크래프트", "price": 59000, "emoji": "⌨️", "keywords": "키보드 데스크 기계식"},
    {"name": "메쉬 게이밍 의자", "brand": "체어랩", "price": 179000, "emoji": "🪑", "keywords": "의자 게임 게이밍 사무 의자"},
    {"name": "페그보드 데스크 정리 보드", "brand": "살림템", "price": 34000, "emoji": "📌", "keywords": "데스크 정리 페그보드 보드"},
    {"name": "반자동 에스프레소 커피머신", "brand": "하우스가전", "price": 289000, "emoji": "☕", "keywords": "커피 머신 홈카페 주방"},
    {"name": "우드 바 스툴 2개 세트", "brand": "우드하우스", "price": 89000, "emoji": "🪑", "keywords": "홈바 주방 스툴 의자"},
    {"name": "화이트 2도어 미니 냉장고", "brand": "하우스가전", "price": 219000, "emoji": "🧊", "keywords": "냉장고 자취 원룸 주방"},
    {"name": "원목 2인 식탁 세트", "brand": "우드하우스", "price": 129000, "emoji": "🪑", "keywords": "식탁 주방 원룸 테이블"},
    {"name": "캠핑 LED 랜턴 충전식", "brand": "캠프라인", "price": 29000, "emoji": "🏮", "keywords": "캠핑 랜턴 조명"},
    {"name": "경량 접이식 캠핑 코트", "brand": "캠프라인", "price": 109000, "emoji": "🛏️", "keywords": "캠핑 코트 침대 차박"},
    {"name": "대형 캔버스 타프 5x5", "brand": "캠프라인", "price": 129000, "emoji": "⛺", "keywords": "캠핑 타프 텐트 차박"},
    {"name": "몬스테라 알보 중형 화분 세트", "brand": "그린리프", "price": 32900, "emoji": "🪴", "keywords": "식물 화분 플랜트 인테리어"},
]


# ───────────────────────────── 공통 유틸 ─────────────────────────────

def utc_now() -> str:
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def utc_iso_before(seconds: int) -> str:
    dt = datetime.now(timezone.utc) - timedelta(seconds=seconds)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def kst_today() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d")


def kst_days_back(n: int) -> list[str]:
    today = datetime.now(KST).date()
    return [(today - timedelta(days=n - 1 - i)).isoformat() for i in range(n)]


def json_dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{password}".encode("utf-8")).hexdigest()


def new_password(password: str) -> tuple[str, str]:
    salt = secrets.token_hex(8)
    return hash_password(password, salt), salt


def clean_line(value, max_len: int, min_len: int = 0) -> str | None:
    if not isinstance(value, str):
        return None
    text = re.sub(r"\s+", " ", value).strip()
    if len(text) < min_len or len(text) > max_len:
        return None
    return text


def clean_memo(value, max_len: int) -> str | None:
    if value is None:
        return ""
    if not isinstance(value, str):
        return None
    text = value.replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > max_len:
        return None
    return text


def text_is_banned(*values: str | None) -> bool:
    joined = "\n".join(v for v in values if v).lower()
    if any(word.lower() in joined for word in BAD_WORDS):
        return True
    return any(p.search(joined) for p in BAD_PATTERNS)


def valid_voter(value) -> str | None:
    if isinstance(value, str) and VOTER_RE.match(value.strip()):
        return value.strip()
    return None


def category_label(key: str) -> str:
    return CATEGORY_LABELS.get(key, key)


# ───────────────────────────── 쿠팡 파트너스 API ─────────────────────────────

def coupang_datetime(dt: datetime | None = None) -> str:
    """Coupang Open API signed-date: yyMMdd'T'HHmmss'Z' (UTC)."""
    dt = dt or datetime.now(timezone.utc)
    return dt.strftime("%y%m%dT%H%M%SZ")


def coupang_auth_header(access_key: str, secret_key: str, method: str, path_with_query: str, signed_date: str) -> str:
    # 쿠팡 파트너스 OPEN API 서명 메시지 = signed-date + method + path + query ('?' 구분자 없음)
    pathname, _sep, query = path_with_query.partition("?")
    message = f"{signed_date}{method}{pathname}{query}"
    signature = hmac.new(secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()
    return (
        f"CEA algorithm=HmacSHA256, access-key={access_key}, "
        f"signed-date={signed_date}, signature={signature}"
    )


def coupang_search_url(product_name: str) -> str:
    return "https://www.coupang.com/np/search?q=" + urllib.parse.quote(product_name)


def fallback_search(query: str, limit: int) -> dict:
    tokens = [t for t in query.lower().split() if t]
    scored = []
    for idx, item in enumerate(FALLBACK_PRODUCTS):
        hay = (item["name"] + " " + item["keywords"] + " " + item["brand"]).lower()
        score = sum(1 for t in tokens if t in hay)
        if score > 0:
            scored.append((score, -idx, item))
    scored.sort(reverse=True)
    items = []
    for score, _neg, item in scored[:limit]:
        items.append({
            "productId": f"fallback-{FALLBACK_PRODUCTS.index(item) + 1}",
            "productName": item["name"],
            "brand": item["brand"],
            "price": item["price"],
            "imageUrl": "",
            "emoji": item["emoji"],
            "coupangUrl": coupang_search_url(item["name"]),
        })
    if not items:
        items.append({
            "productId": "fallback-query",
            "productName": query,
            "brand": "쿠팡 검색",
            "price": 0,
            "imageUrl": "",
            "emoji": "🔎",
            "coupangUrl": coupang_search_url(query),
        })
    return {
        "ok": True,
        "source": "fallback",
        "query": query,
        "items": items,
        "note": "쿠팡 파트너스 API 키가 설정되지 않아 예시 상품을 보여드려요. 상품명·가격·쿠팡 링크를 직접 입력해도 돼요.",
    }


def _coupang_http(server, method: str, path_with_query: str, body: bytes | None = None) -> dict:
    signed_date = coupang_datetime()
    auth = coupang_auth_header(server.coupang_access_key, server.coupang_secret_key, method, path_with_query, signed_date)
    headers = {"Authorization": auth, "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    url = server.coupang_api_base.rstrip("/") + path_with_query
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=6) as resp:
        return json.loads(resp.read().decode("utf-8"))


def coupang_search_live(server, conn, query: str, limit: int) -> dict:
    """실제 쿠팡 상품 검색 + 파트너스 딥링크 + D1 7일 캐시."""
    now = utc_now()
    cache_key = f"search:{limit}:{query.lower()}"
    row = conn.execute(
        "SELECT payload FROM coupang_cache WHERE cache_key = ? AND expires_at > ?", (cache_key, now)
    ).fetchone()
    if row:
        payload = json.loads(row["payload"])
        payload["cached"] = True
        return payload

    if not (server.coupang_access_key and server.coupang_secret_key):
        result = fallback_search(query, limit)
        result["cached"] = False
        return result

    try:
        qs = urllib.parse.urlencode({"keyword": query, "limit": limit})
        path = f"{COUPANG_SEARCH_PATH}?{qs}"
        data = _coupang_http(server, "GET", path)
        if not isinstance(data, dict) or str(data.get("rCode")) != "0":
            raise ValueError(f"coupang rCode={data.get('rCode') if isinstance(data, dict) else 'invalid'}")
        products = ((data.get("data") or {}).get("productData")) or []
        products = [p for p in products if isinstance(p, dict)][:limit]

        # 파트너스 딥링크 일괄 생성
        links: dict[str, str] = {}
        urls = [p.get("productUrl") for p in products if p.get("productUrl")]
        if urls:
            try:
                dl_body = json.dumps({"coupangUrls": urls}).encode("utf-8")
                dl = _coupang_http(server, "POST", COUPANG_DEEPLINK_PATH, dl_body)
                dl_data = dl.get("data") if isinstance(dl, dict) else None
                if isinstance(dl_data, dict):
                    dl_data = [dl_data]
                for entry in dl_data or []:
                    if isinstance(entry, dict) and entry.get("originalUrl"):
                        links[entry["originalUrl"]] = entry.get("shortenUrl") or entry.get("landingUrl") or ""
            except Exception as exc:  # 딥링크 실패해도 검색 결과는 살린다
                print("[coupang] deeplink failed:", exc)

        items = []
        for p in products:
            original = p.get("productUrl") or ""
            brand = p.get("brandName") or ("로켓배송" if p.get("isRocket") else "")
            items.append({
                "productId": str(p.get("productId") or ""),
                "productName": p.get("productName") or "",
                "brand": brand,
                "price": int(p.get("productPrice") or 0),
                "imageUrl": p.get("productImage") or "",
                "emoji": "🛍️",
                "coupangUrl": links.get(original) or original or coupang_search_url(p.get("productName") or query),
            })
        payload = {"ok": True, "source": "coupang", "query": query, "items": items, "cached": False}
        expires = (datetime.now(timezone.utc) + timedelta(seconds=COUPANG_CACHE_TTL_SEC)).strftime(
            "%Y-%m-%dT%H:%M:%S.000Z"
        )
        conn.execute(
            "INSERT INTO coupang_cache (cache_key, payload, source, created_at, expires_at) VALUES (?, ?, 'coupang', ?, ?) "
            "ON CONFLICT(cache_key) DO UPDATE SET payload = excluded.payload, source = excluded.source, "
            "created_at = excluded.created_at, expires_at = excluded.expires_at",
            (cache_key, json_dumps(payload), now, expires),
        )
        conn.commit()
        return payload
    except Exception as exc:
        print("[coupang] search failed, using fallback:", exc)
        result = fallback_search(query, limit)
        result["cached"] = False
        return result


# ───────────────────────────── 관리자 세션 ─────────────────────────────

def admin_configured(username: str, password: str) -> bool:
    return bool(username and len(username.strip()) >= 3 and password and len(password) >= 8)


def admin_password_matches(username: str, password: str, given_user, given_pass) -> bool:
    if not admin_configured(username, password):
        return False
    if not isinstance(given_user, str) or not isinstance(given_pass, str):
        return False
    given_user = given_user.strip()
    if not given_user or not given_pass:
        return False
    user_ok = hmac.compare_digest(
        hashlib.sha256(f"admin-user:{given_user}".encode("utf-8")).digest(),
        hashlib.sha256(f"admin-user:{username.strip()}".encode("utf-8")).digest(),
    )
    pass_ok = hmac.compare_digest(
        hashlib.sha256(f"admin-pass:{given_pass}".encode("utf-8")).digest(),
        hashlib.sha256(f"admin-pass:{password}".encode("utf-8")).digest(),
    )
    return user_ok and pass_ok


def b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def b64url_decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def admin_session_key(username: str, password: str) -> bytes:
    return f"{username}|{password}|room-admin-session-v1".encode("utf-8")


def create_admin_token(username: str, password: str) -> str:
    now = int(datetime.now(timezone.utc).timestamp())
    payload = b64url_encode(json.dumps(
        {"v": 1, "sub": "admin", "iat": now, "exp": now + ADMIN_SESSION_TTL},
        separators=(",", ":"),
    ).encode("utf-8"))
    sig = hmac.new(admin_session_key(username, password), payload.encode("ascii"), hashlib.sha256).digest()
    return f"{payload}.{b64url_encode(sig)}"


def verify_admin_token(username: str, password: str, token) -> dict | None:
    if not isinstance(token, str) or token.count(".") != 1:
        return None
    payload, sig = token.split(".")
    try:
        given = b64url_decode(sig)
    except Exception:
        return None
    expected = hmac.new(admin_session_key(username, password), payload.encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(expected, given):
        return None
    try:
        data = json.loads(b64url_decode(payload).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict) or data.get("sub") != "admin":
        return None
    exp = data.get("exp")
    if not isinstance(exp, (int, float)) or exp <= datetime.now(timezone.utc).timestamp():
        return None
    return data


def parse_cookies(header: str | None) -> dict[str, str]:
    out: dict[str, str] = {}
    if not header:
        return out
    for part in header.split(";"):
        idx = part.find("=")
        if idx < 0:
            continue
        key = part[:idx].strip()
        if not key or key in out:
            continue
        out[key] = part[idx + 1:].strip()
    return out


def like_term(value: str) -> str:
    escaped = re.sub(r"([\\%_])", r"\\\1", str(value))
    return f"%{escaped}%"


# ───────────────────────────── DB 초기화 ─────────────────────────────

def init_db(db_path: pathlib.Path, fresh: bool = False) -> None:
    if fresh and db_path.exists():
        db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        conn.executescript((ROOT / "seed.sql").read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()


# ───────────────────────────── 조회 헬퍼 ─────────────────────────────

ROOM_SELECT = """
SELECT r.*,
  (SELECT COUNT(*) FROM likes l WHERE l.room_id = r.id) AS like_count,
  (SELECT COUNT(*) FROM comments c WHERE c.room_id = r.id AND c.is_hidden = 0) AS comment_count,
  (SELECT COUNT(*) FROM pins p WHERE p.room_id = r.id) AS pin_count,
  (SELECT COUNT(*) FROM click_events e JOIN pins p ON p.id = e.pin_id WHERE p.room_id = r.id) AS click_count
FROM rooms r
"""

PIN_SELECT = """
SELECT p.*, (SELECT COUNT(*) FROM click_events e WHERE e.pin_id = p.id) AS clicks
FROM pins p
"""


def pin_json(row) -> dict:
    return {
        "id": row["id"],
        "roomId": row["room_id"],
        "productName": row["product_name"],
        "brand": row["brand"],
        "price": int(row["price"] or 0),
        "coupangUrl": row["coupang_url"],
        "imageUrl": row["image_url"] or "",
        "emoji": row["emoji"] or "🛋️",
        "x": round(float(row["x_pct"]), 1),
        "y": round(float(row["y_pct"]), 1),
        "clicks": int(row["clicks"] or 0),
        "createdAt": row["created_at"],
    }


def comment_json(row) -> dict:
    return {
        "id": row["id"],
        "roomId": row["room_id"],
        "body": row["body"],
        "authorNick": row["author_nick"],
        "createdAt": row["created_at"],
    }


def room_image_url(row) -> str:
    if row["image_url"]:
        return row["image_url"]
    if row["image_data"]:
        return f"/api/rooms/{row['id']}/image"
    return ""


def room_obj(row, pins: list[dict], my_like: bool = False) -> dict:
    return {
        "id": row["id"],
        "type": row["type"],
        "title": row["title"],
        "category": row["category"],
        "categoryLabel": category_label(row["category"]),
        "description": row["description"] or "",
        "imageUrl": room_image_url(row),
        "authorNick": row["author_nick"],
        "status": row["status"],
        "createdAt": row["created_at"],
        "likeCount": int(row["like_count"] or 0),
        "commentCount": int(row["comment_count"] or 0),
        "pinCount": int(row["pin_count"] or 0),
        "clickCount": int(row["click_count"] or 0),
        "myLike": my_like,
        "pins": pins,
    }


def pins_map(conn, room_ids: list[int]) -> dict[int, list[dict]]:
    result: dict[int, list[dict]] = {rid: [] for rid in room_ids}
    if not room_ids:
        return result
    placeholders = ",".join("?" for _ in room_ids)
    rows = conn.execute(
        f"{PIN_SELECT} WHERE p.room_id IN ({placeholders}) ORDER BY p.id ASC", room_ids
    ).fetchall()
    for row in rows:
        result.setdefault(row["room_id"], []).append(pin_json(row))
    return result


def my_likes_set(conn, voter_id: str | None, room_ids: list[int]) -> set[int]:
    if not voter_id or not room_ids:
        return set()
    placeholders = ",".join("?" for _ in room_ids)
    rows = conn.execute(
        f"SELECT room_id FROM likes WHERE voter_key = ? AND room_id IN ({placeholders})",
        [voter_id, *room_ids],
    ).fetchall()
    return {r["room_id"] for r in rows}


def fetch_room_row(conn, rid: int):
    return conn.execute(ROOM_SELECT + " WHERE r.id = ? AND r.status = 'active'", (rid,)).fetchone()


def fetch_room_list(conn, category: str = "all", sort: str = "hot", voter_id: str | None = None,
                    limit: int = 60) -> list[dict]:
    where = ["r.status = 'active'"]
    params: list = []
    if category and category != "all":
        where.append("r.category = ?")
        params.append(category)
    if sort == "new":
        order = "r.created_at DESC, r.id DESC"
    else:
        order = "(click_count + like_count * 3 + comment_count * 5) DESC, r.created_at DESC, r.id DESC"
    sql = ROOM_SELECT + " WHERE " + " AND ".join(where) + f" ORDER BY {order} LIMIT ?"
    rows = conn.execute(sql, [*params, max(1, min(limit, 60))]).fetchall()
    ids = [r["id"] for r in rows]
    pins = pins_map(conn, ids)
    mine = my_likes_set(conn, voter_id, ids)
    return [room_obj(r, pins.get(r["id"], []), r["id"] in mine) for r in rows]


def fetch_room_detail(conn, rid: int, voter_id: str | None = None) -> dict | None:
    row = fetch_room_row(conn, rid)
    if not row:
        return None
    pins = pins_map(conn, [rid]).get(rid, [])
    mine = my_likes_set(conn, voter_id, [rid])
    obj = room_obj(row, pins, rid in mine)
    comments = conn.execute(
        "SELECT * FROM comments WHERE room_id = ? AND is_hidden = 0 ORDER BY created_at DESC, id DESC",
        (rid,),
    ).fetchall()
    obj["comments"] = [comment_json(c) for c in comments]
    return obj


def public_stats(conn) -> dict:
    row = conn.execute(
        """
        SELECT
          (SELECT COUNT(*) FROM rooms WHERE status = 'active') AS room_count,
          (SELECT COUNT(*) FROM pins p JOIN rooms r ON r.id = p.room_id WHERE r.status = 'active') AS pin_count,
          (SELECT COUNT(*) FROM click_events e JOIN rooms r ON r.id = e.room_id WHERE r.status = 'active') AS click_count,
          (SELECT COUNT(*) FROM likes l JOIN rooms r ON r.id = l.room_id WHERE r.status = 'active') AS like_count,
          (SELECT COUNT(*) FROM comments c JOIN rooms r ON r.id = c.room_id WHERE r.status = 'active' AND c.is_hidden = 0) AS comment_count
        """
    ).fetchone()
    return {
        "roomCount": int(row["room_count"]),
        "pinCount": int(row["pin_count"]),
        "clickCount": int(row["click_count"]),
        "likeCount": int(row["like_count"]),
        "commentCount": int(row["comment_count"]),
    }


# ───────────────────────────── 검증 ─────────────────────────────

def _num(value, lo: float, hi: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    v = round(float(value), 1)
    if v < lo or v > hi:
        return None
    return v


def _valid_coupang_url(value) -> str | None:
    if not isinstance(value, str):
        return None
    url = value.strip()
    if len(url) < 12 or len(url) > 500:
        return None
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https"):
        return None
    host = (parsed.hostname or "").lower()
    if host != "coupang.com" and not host.endswith(".coupang.com"):
        return None
    if parsed.username or parsed.password:
        return None
    return url


def _valid_image_data(value) -> str | None:
    if not isinstance(value, str) or len(value) > 640_000:
        return None
    m = IMAGE_DATA_RE.match(value)
    if not m:
        return None
    try:
        raw = base64.b64decode(m.group(2), validate=True)
    except Exception:
        return None
    if len(raw) < 100 or len(raw) > MAX_IMAGE_BYTES:
        return None
    # 매직 바이트 확인
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return value
    if raw[:3] == b"\xff\xd8\xff":
        return value
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return value
    return None


def validate_room_payload(body: dict) -> tuple[str, dict, dict, str]:
    errors: dict[str, str] = {}
    title = clean_line(body.get("title"), 40, 4)
    if title is None:
        errors["title"] = "룸 제목은 4~40자로 적어 주세요."
    category = body.get("category")
    if category not in CATEGORY_KEYS:
        errors["category"] = "카테고리를 골라 주세요."
    description = clean_memo(body.get("description"), 140)
    if description is None:
        errors["description"] = "한줄 소개는 140자 이하로 적어 주세요."
    author_nick = clean_line(body.get("authorNick"), 16, 2)
    if author_nick is None:
        errors["authorNick"] = "닉네임은 2~16자로 적어 주세요."
    password = body.get("password")
    if not isinstance(password, str) or not PASSWORD_RE.fullmatch(password):
        errors["password"] = "숫자 4자리 비밀번호를 입력해 주세요."
    image_data = _valid_image_data(body.get("imageData"))
    if image_data is None:
        errors["imageData"] = "사진을 다시 선택해 주세요. (WebP/JPEG/PNG, 450KB 이하)"

    raw_pins = body.get("pins")
    pins: list[dict] = []
    if not isinstance(raw_pins, list) or not (1 <= len(raw_pins) <= 8):
        errors["pins"] = "사진 위에 핀을 1~8개 찍어 주세요."
    else:
        for i, item in enumerate(raw_pins):
            label = f"pins[{i}]"
            if not isinstance(item, dict):
                errors[label] = "핀 정보가 올바르지 않아요."
                continue
            name = clean_line(item.get("productName"), 80, 1)
            brand = clean_line(item.get("brand") or "", 30, 0)
            price_raw = item.get("price")
            price = None
            if isinstance(price_raw, int) and not isinstance(price_raw, bool) and 0 <= price_raw <= 99_999_999:
                price = price_raw
            x = _num(item.get("x"), 2, 98)
            y = _num(item.get("y"), 2, 98)
            url = _valid_coupang_url(item.get("coupangUrl"))
            emoji = clean_line(item.get("emoji") or "🛋️", 8, 1) or "🛋️"
            img = item.get("imageUrl") or ""
            if not isinstance(img, str) or len(img) > 500 or (img and not img.startswith(("http://", "https://"))):
                img = ""
            pin_errors = []
            if name is None:
                pin_errors.append("상품명")
            if brand is None:
                pin_errors.append("브랜드")
            if price is None:
                pin_errors.append("가격")
            if url is None:
                pin_errors.append("쿠팡 URL")
            if x is None or y is None:
                pin_errors.append("핀 위치")
            if pin_errors:
                errors[label] = "·".join(pin_errors) + "을(를) 확인해 주세요."
                continue
            pins.append({
                "productName": name, "brand": brand, "price": price, "coupangUrl": url,
                "imageUrl": img, "emoji": emoji, "x": x, "y": y,
            })

    if not errors and text_is_banned(
        title, description, author_nick, *[p["productName"] for p in pins], *[p["brand"] for p in pins]
    ):
        errors["content"] = "광고·비속어·링크는 등록할 수 없어요."
        return "banned_word", errors, {}, "광고·비속어·링크는 등록할 수 없어요."
    if errors:
        return "validation", errors, {}, next(iter(errors.values()))
    return "ok", {}, {
        "title": title, "category": category, "description": description or "",
        "authorNick": author_nick, "password": password, "imageData": image_data, "pins": pins,
    }, ""


def validate_comment(body: dict) -> tuple[str, dict, str]:
    text = clean_line(body.get("body"), 120, 2)
    if text is None:
        return "validation", {}, "댓글은 2~120자로 적어 주세요."
    nick = clean_line(body.get("authorNick") or "익명", 12, 1)
    if nick is None:
        return "validation", {}, "닉네임은 1~12자로 적어 주세요."
    password = body.get("password")
    if not isinstance(password, str) or not PASSWORD_RE.fullmatch(password):
        return "validation", {}, "숫자 4자리 비밀번호를 입력해 주세요."
    if text_is_banned(text, nick):
        return "banned_word", {}, "광고·비속어·링크는 등록할 수 없어요."
    return "ok", {"body": text, "authorNick": nick, "password": password}, ""


def admin_room_obj(row) -> dict:
    return {
        "id": row["id"],
        "type": row["type"],
        "title": row["title"],
        "category": row["category"],
        "categoryLabel": category_label(row["category"]),
        "description": row["description"] or "",
        "imageUrl": room_image_url(row),
        "authorNick": row["author_nick"],
        "status": row["status"],
        "createdAt": row["created_at"],
        "likeCount": int(row["like_count"] or 0),
        "commentCount": int(row["comment_count"] or 0),
        "pinCount": int(row["pin_count"] or 0),
        "clickCount": int(row["click_count"] or 0),
    }


def admin_comment_obj(row) -> dict:
    return {
        "id": row["id"],
        "roomId": row["room_id"],
        "roomTitle": row["r_title"] or "",
        "roomStatus": row["r_status"] or "active",
        "body": row["body"],
        "authorNick": row["author_nick"],
        "isHidden": int(row["is_hidden"]) == 1,
        "reportCount": int(row["report_count"] or 0),
        "createdAt": row["created_at"],
    }


# ───────────────────────────── HTTP 핸들러 ─────────────────────────────

class RoomServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, addr, handler, db_path: pathlib.Path, public_dir: pathlib.Path,
                 turnstile_secret: str | None = None, turnstile_site_key: str | None = None,
                 quiet: bool = True, admin_username: str | None = None,
                 admin_password: str | None = None,
                 coupang_access_key: str | None = None, coupang_secret_key: str | None = None,
                 coupang_api_base: str | None = None):
        self.db_path = db_path
        self.public_dir = public_dir
        self.turnstile_secret = os.environ.get("TURNSTILE_SECRET_KEY", "") if turnstile_secret is None else turnstile_secret
        self.turnstile_site_key = os.environ.get("TURNSTILE_SITE_KEY", "") if turnstile_site_key is None else turnstile_site_key
        self.admin_username = os.environ.get("ADMIN_USERNAME", "") if admin_username is None else admin_username
        self.admin_password = os.environ.get("ADMIN_PASSWORD", "") if admin_password is None else admin_password
        self.coupang_access_key = os.environ.get("COUPANG_ACCESS_KEY", "") if coupang_access_key is None else coupang_access_key
        self.coupang_secret_key = os.environ.get("COUPANG_SECRET_KEY", "") if coupang_secret_key is None else coupang_secret_key
        self.coupang_api_base = os.environ.get("COUPANG_API_BASE", f"https://{COUPANG_API_HOST}") if coupang_api_base is None else coupang_api_base
        self.quiet = quiet
        super().__init__(addr, handler)


class Handler(SimpleHTTPRequestHandler):
    server_version = "RoomShowroomLocal/1.0"

    def __init__(self, *args, public_dir: str | None = None, **kwargs):
        self._public_dir = public_dir
        super().__init__(*args, **kwargs)

    def translate_path(self, path):
        root = pathlib.Path(self._public_dir or self.server.public_dir).resolve()
        rel = urllib.parse.unquote(urllib.parse.urlsplit(path).path).lstrip("/")
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            return str(root / "index.html")
        if target.is_dir():
            target = target / "index.html"
        return str(target)

    def log_message(self, fmt, *args):
        if not getattr(self.server, "quiet", True):
            super().log_message(fmt, *args)

    # ── 공통 ──
    def conn(self):
        c = sqlite3.connect(self.server.db_path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        return c

    def send_json(self, status: int, payload: dict, headers: dict | None = None):
        data = json_dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def error_json(self, status: int, code: str, message: str, **extra):
        self.send_json(status, {"ok": False, "error": code, "message": message, **extra})

    def read_json(self, max_len: int = 30000) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > max_len:
            self.error_json(413, "too_large", "요청이 너무 커요.")
            return None
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.error_json(400, "invalid_json", "요청 형식이 올바르지 않아요.")
            return None
        if not isinstance(body, dict):
            self.error_json(400, "invalid_json", "요청 형식이 올바르지 않아요.")
            return None
        return body

    def voter_header(self) -> str | None:
        return valid_voter(self.headers.get("X-Voter-Id"))

    def voter_from_query(self) -> str | None:
        qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        return valid_voter((qs.get("vid") or [None])[0])

    def client_key(self, voter: str | None) -> str:
        ip = self.headers.get("CF-Connecting-IP") or self.client_address[0]
        raw = f"{ip}|{voter or '-'}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]

    def check_rate(self, conn, client_key: str, action: str, limit: int, window_sec: int) -> bool:
        cutoff = utc_iso_before(window_sec)
        n = conn.execute(
            "SELECT COUNT(*) FROM rate_events WHERE client_key = ? AND action = ? AND created_at >= ?",
            (client_key, action, cutoff),
        ).fetchone()[0]
        return int(n) < limit

    def record_rate(self, conn, client_key: str, action: str):
        conn.execute(
            "INSERT INTO rate_events (client_key, action, created_at) VALUES (?, ?, ?)",
            (client_key, action, utc_now()),
        )

    def verify_turnstile(self, body: dict) -> bool:
        secret = self.server.turnstile_secret
        if not secret:
            return True
        token = body.get("turnstileToken")
        if not isinstance(token, str) or not token.strip():
            self.error_json(400, "turnstile_failed", "자동 등록 방지 인증을 완료해 주세요.")
            return False
        payload = urllib.parse.urlencode({
            "secret": secret,
            "response": token.strip(),
            "remoteip": self.headers.get("CF-Connecting-IP") or self.client_address[0],
        }).encode("utf-8")
        verify_url = os.environ.get("TURNSTILE_VERIFY_URL", "https://challenges.cloudflare.com/turnstile/v0/siteverify")
        try:
            req = urllib.request.Request(verify_url, data=payload, method="POST")
            with urllib.request.urlopen(req, timeout=5) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except Exception:
            self.error_json(503, "turnstile_unavailable", "자동 등록 방지 확인에 실패했어요. 잠시 후 다시 시도해 주세요.")
            return False
        if not result.get("success"):
            self.error_json(400, "turnstile_failed", "자동 등록 방지 인증에 실패했어요. 다시 시도해 주세요.")
            return False
        return True

    def check_password(self, row, password) -> bool:
        if not isinstance(password, str) or not PASSWORD_RE.fullmatch(password):
            return False
        if row["password_hash"] == "seed-account-disabled":
            return False
        return secrets.compare_digest(row["password_hash"], hash_password(password, row["password_salt"]))

    # ── 관리자 ──
    def admin_cookie_header(self, token: str, max_age: int) -> str:
        secure = self.headers.get("X-Forwarded-Proto") == "https"
        parts = [f"{ADMIN_COOKIE}={token}", "Path=/", "HttpOnly", "SameSite=Strict", f"Max-Age={max_age}"]
        if secure:
            parts.append("Secure")
        return "; ".join(parts)

    def admin_session(self) -> dict | None:
        token = parse_cookies(self.headers.get("Cookie")).get(ADMIN_COOKIE)
        return verify_admin_token(self.server.admin_username, self.server.admin_password, token)

    def handle_admin(self, method: str, path: str):
        if method == "POST" and path == "/api/admin/login":
            return self.admin_login()
        if method == "POST" and path == "/api/admin/logout":
            return self.send_json(
                200,
                {"ok": True, "authenticated": False, "message": "로그아웃했어요."},
                headers={"Set-Cookie": self.admin_cookie_header("", 0)},
            )
        session = self.admin_session()
        if not session:
            return self.error_json(401, "unauthorized", "관리자 로그인이 필요해요.")

        qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        conn = self.conn()
        try:
            if method == "GET" and path == "/api/admin/me":
                expires = datetime.fromtimestamp(session["exp"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                return self.send_json(200, {"ok": True, "authenticated": True, "expiresAt": expires})
            if method == "GET" and path == "/api/admin/overview":
                return self.send_json(200, {"ok": True, **self.admin_overview(conn)})
            if method == "GET" and path == "/api/admin/rooms":
                return self.admin_rooms(conn, qs)
            m = re.fullmatch(r"/api/admin/rooms/(\d+)/(hide|restore)", path)
            if m and method == "POST":
                return self.admin_set_room_status(conn, int(m.group(1)), "hidden" if m.group(2) == "hide" else "active")
            m = re.fullmatch(r"/api/admin/rooms/(\d+)", path)
            if m and method == "DELETE":
                return self.admin_set_room_status(conn, int(m.group(1)), "deleted")
            if method == "GET" and path == "/api/admin/comments":
                return self.admin_comments(conn, qs)
            m = re.fullmatch(r"/api/admin/comments/(\d+)/(hide|restore)", path)
            if m and method == "POST":
                return self.admin_set_comment_hidden(conn, int(m.group(1)), m.group(2) == "hide")
            m = re.fullmatch(r"/api/admin/comments/(\d+)", path)
            if m and method == "DELETE":
                return self.admin_delete_comment(conn, int(m.group(1)))
            return self.error_json(404, "not_found", "없는 관리자 API 주소예요.")
        finally:
            conn.close()

    def admin_login(self):
        username, password = self.server.admin_username, self.server.admin_password
        if not admin_configured(username, password):
            return self.error_json(503, "admin_not_configured", "관리자 계정(아이디·비밀번호)이 아직 설정되지 않았어요.")
        body = self.read_json()
        if body is None:
            return
        given_user, given_pass = body.get("username"), body.get("password")
        if not isinstance(given_user, str) or not given_user.strip() or not isinstance(given_pass, str) or not given_pass:
            return self.error_json(400, "validation", "아이디와 비밀번호를 모두 입력해 주세요.")
        ckey = self.client_key("admin-login")
        conn = self.conn()
        try:
            if not self.check_rate(conn, ckey, "admin_login", 10, 600):
                return self.error_json(429, "rate_limited", "로그인 시도가 너무 많아요. 10분 뒤에 다시 시도해 주세요.")
            if not admin_password_matches(username, password, given_user, given_pass):
                self.record_rate(conn, ckey, "admin_login")
                conn.commit()
                return self.error_json(401, "wrong_credentials", "아이디 또는 비밀번호가 맞지 않아요.")
        finally:
            conn.close()
        token = create_admin_token(username, password)
        return self.send_json(
            200,
            {"ok": True, "authenticated": True, "message": "로그인했어요."},
            headers={"Set-Cookie": self.admin_cookie_header(token, ADMIN_SESSION_TTL)},
        )

    def admin_overview(self, conn) -> dict:
        today = kst_today()
        days = kst_days_back(7)
        week_start = days[0]
        row = conn.execute(
            """
            SELECT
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
              (SELECT COUNT(*) FROM reports WHERE status = 'open') AS open_report_count
            """,
            (today, week_start),
        ).fetchone()
        stats = {
            "roomCount": int(row["room_count"]),
            "officialRoomCount": int(row["official_count"]),
            "userRoomCount": int(row["user_count"]),
            "hiddenRoomCount": int(row["hidden_room_count"]),
            "deletedRoomCount": int(row["deleted_room_count"]),
            "pinCount": int(row["pin_count"]),
            "totalClicks": int(row["total_clicks"]),
            "todayClicks": int(row["today_clicks"]),
            "weekClicks": int(row["week_clicks"]),
            "likeCount": int(row["like_count"]),
            "commentCount": int(row["comment_count"]),
            "hiddenCommentCount": int(row["hidden_comment_count"]),
            "openReportCount": int(row["open_report_count"]),
        }

        # 7일 클릭 추이
        counts = {
            r["click_date"]: int(r["n"])
            for r in conn.execute(
                "SELECT e.click_date, COUNT(*) AS n FROM click_events e JOIN rooms r ON r.id = e.room_id "
                "WHERE r.status = 'active' AND e.click_date >= ? GROUP BY e.click_date",
                (week_start,),
            ).fetchall()
        }
        trend = [{"date": d, "label": d[5:], "clicks": counts.get(d, 0)} for d in days]

        # 인기 룸 TOP 10
        top_room_rows = conn.execute(
            ROOM_SELECT + " WHERE r.status = 'active' "
            "ORDER BY (click_count + like_count * 3 + comment_count * 5) DESC, r.id ASC LIMIT 10"
        ).fetchall()
        top_rooms = [
            {
                "id": r["id"], "title": r["title"], "type": r["type"], "categoryLabel": category_label(r["category"]),
                "imageUrl": room_image_url(r), "clicks": int(r["click_count"] or 0), "likes": int(r["like_count"] or 0),
                "comments": int(r["comment_count"] or 0), "pins": int(r["pin_count"] or 0),
            }
            for r in top_room_rows
        ]

        # 클릭 많은 상품 핀 TOP 10
        top_pin_rows = conn.execute(
            """
            SELECT p.id, p.room_id, p.product_name, p.brand, p.price, p.emoji,
                   r.title AS room_title, COUNT(e.id) AS clicks
            FROM pins p
            JOIN rooms r ON r.id = p.room_id
            LEFT JOIN click_events e ON e.pin_id = p.id
            WHERE r.status = 'active'
            GROUP BY p.id
            ORDER BY clicks DESC, p.id ASC
            LIMIT 10
            """
        ).fetchall()
        top_pins = [
            {
                "pinId": p["id"], "roomId": p["room_id"], "roomTitle": p["room_title"],
                "productName": p["product_name"], "brand": p["brand"], "price": int(p["price"] or 0),
                "emoji": p["emoji"] or "🛋️", "clicks": int(p["clicks"] or 0),
            }
            for p in top_pin_rows
        ]
        return {"stats": stats, "trend": trend, "topRooms": top_rooms, "topPins": top_pins}

    def admin_rooms(self, conn, qs):
        rtype = (qs.get("type") or ["all"])[0]
        if rtype not in ("all", "official", "user"):
            return self.error_json(400, "invalid_type", "룸 유형 필터가 올바르지 않아요.")
        status = (qs.get("status") or ["all"])[0]
        if status not in ("all", "active", "hidden", "deleted"):
            return self.error_json(400, "invalid_status", "룸 상태 필터가 올바르지 않아요.")
        params: list = []
        where = "1 = 1"
        if rtype != "all":
            where += " AND r.type = ?"
            params.append(rtype)
        if status != "all":
            where += " AND r.status = ?"
            params.append(status)
        rows = conn.execute(
            ROOM_SELECT + f" WHERE {where} ORDER BY r.created_at DESC, r.id DESC LIMIT 200", params
        ).fetchall()
        total = conn.execute(f"SELECT COUNT(*) FROM rooms r WHERE {where}", params).fetchone()[0]
        return self.send_json(200, {
            "ok": True, "type": rtype, "status": status,
            "rooms": [admin_room_obj(r) for r in rows], "total": int(total),
        })

    def admin_set_room_status(self, conn, rid: int, next_status: str):
        row = conn.execute("SELECT id, status FROM rooms WHERE id = ?", (rid,)).fetchone()
        if not row:
            return self.error_json(404, "not_found", "룸을 찾을 수 없어요.")
        if next_status != "deleted" and row["status"] == "deleted":
            return self.error_json(409, "already_deleted", "삭제된 룸은 되살릴 수 없어요.")
        conn.execute("UPDATE rooms SET status = ?, updated_at = ? WHERE id = ?", (next_status, utc_now(), rid))
        conn.commit()
        messages = {"active": "룸을 다시 공개했어요.", "hidden": "룸을 숨겼어요.", "deleted": "룸을 삭제했어요."}
        return self.send_json(200, {"ok": True, "id": rid, "status": next_status, "message": messages[next_status]})

    def admin_comments(self, conn, qs):
        status = (qs.get("status") or ["all"])[0]
        if status not in ("all", "visible", "hidden"):
            return self.error_json(400, "invalid_status", "댓글 상태 필터가 올바르지 않아요.")
        where = "1 = 1"
        params: list = []
        if status == "visible":
            where += " AND c.is_hidden = 0"
        if status == "hidden":
            where += " AND c.is_hidden = 1"
        try:
            room_id = int((qs.get("roomId") or ["0"])[0])
        except ValueError:
            room_id = 0
        if room_id > 0:
            where += " AND c.room_id = ?"
            params.append(room_id)
        rows = conn.execute(
            f"""
            SELECT c.*, r.title AS r_title, r.status AS r_status,
              (SELECT COUNT(*) FROM reports rp WHERE rp.comment_id = c.id) AS report_count
            FROM comments c JOIN rooms r ON r.id = c.room_id
            WHERE {where}
            ORDER BY c.created_at DESC, c.id DESC LIMIT 200
            """,
            params,
        ).fetchall()
        total = conn.execute(
            f"SELECT COUNT(*) FROM comments c JOIN rooms r ON r.id = c.room_id WHERE {where}", params
        ).fetchone()[0]
        return self.send_json(200, {
            "ok": True, "status": status,
            "comments": [admin_comment_obj(r) for r in rows], "total": int(total),
        })

    def admin_set_comment_hidden(self, conn, cid: int, hidden: bool):
        row = conn.execute("SELECT id FROM comments WHERE id = ?", (cid,)).fetchone()
        if not row:
            return self.error_json(404, "not_found", "댓글을 찾을 수 없어요.")
        conn.execute("UPDATE comments SET is_hidden = ? WHERE id = ?", (1 if hidden else 0, cid))
        conn.commit()
        return self.send_json(200, {
            "ok": True, "id": cid, "isHidden": hidden,
            "message": "댓글을 숨겼어요." if hidden else "댓글을 다시 공개했어요.",
        })

    def admin_delete_comment(self, conn, cid: int):
        row = conn.execute("SELECT id FROM comments WHERE id = ?", (cid,)).fetchone()
        if not row:
            return self.error_json(404, "not_found", "댓글을 찾을 수 없어요.")
        conn.execute("DELETE FROM comments WHERE id = ?", (cid,))
        conn.commit()
        return self.send_json(200, {"ok": True, "id": cid, "deleted": True, "message": "댓글을 삭제했어요."})

    # ── GET ──
    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith("/api/"):
            return self.handle_api_get(path)
        if path in ("/admin", "/admin/"):
            self.path = "/admin.html"
        if path == "/privacy":
            self.path = "/privacy.html"
        return super().do_GET()

    def do_HEAD(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith("/api/"):
            self.send_response(405)
            self.end_headers()
            return
        return super().do_HEAD()

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith("/api/"):
            return self.handle_api_write("POST", path)
        self.error_json(404, "not_found", "요청한 주소를 찾을 수 없어요.")

    def do_DELETE(self):
        path = urllib.parse.urlsplit(self.path).path
        if path.startswith("/api/"):
            return self.handle_api_write("DELETE", path)
        self.error_json(404, "not_found", "요청한 주소를 찾을 수 없어요.")

    def handle_api_get(self, path: str):
        if path == "/api/admin" or path.startswith("/api/admin/"):
            return self.handle_admin("GET", path)
        qs = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        voter = self.voter_header() or self.voter_from_query()
        conn = self.conn()
        try:
            if path == "/api/health":
                conn.execute("SELECT 1").fetchone()
                return self.send_json(200, {"ok": True, "db": "ok", "runtime": "python-sqlite-local"})
            if path == "/api/config":
                return self.send_json(200, {
                    "ok": True,
                    "siteUrl": SITE_URL,
                    "turnstileEnabled": bool(self.server.turnstile_secret),
                    "turnstileSiteKey": self.server.turnstile_site_key,
                    "adsense": {
                        "client": ADSENSE_CLIENT,
                        "enabled": ADSENSE_ENABLED,
                        "slots": ADSENSE_SLOTS,
                    },
                    "coupangConfigured": bool(self.server.coupang_access_key and self.server.coupang_secret_key),
                    "categories": [{"key": k, "label": CATEGORY_LABELS[k]} for k in CATEGORY_KEYS],
                })
            if path == "/api/rooms":
                category = (qs.get("category") or ["all"])[0]
                if category not in ("all", *CATEGORY_KEYS):
                    return self.error_json(400, "invalid_category", "없는 카테고리예요.")
                sort = (qs.get("sort") or ["hot"])[0]
                if sort not in ("hot", "new"):
                    return self.error_json(400, "invalid_sort", "정렬 기준이 올바르지 않아요.")
                try:
                    limit = int((qs.get("limit") or ["60"])[0])
                except ValueError:
                    limit = 60
                rooms = fetch_room_list(conn, category, sort, voter, limit)
                return self.send_json(200, {
                    "ok": True, "rooms": rooms, "stats": public_stats(conn), "category": category, "sort": sort,
                })
            m = re.fullmatch(r"/api/rooms/(\d+)", path)
            if m:
                room = fetch_room_detail(conn, int(m.group(1)), voter)
                if not room:
                    return self.error_json(404, "not_found", "룸을 찾을 수 없어요. 삭제되었을 수 있어요.")
                return self.send_json(200, {"ok": True, "room": room})
            m = re.fullmatch(r"/api/rooms/(\d+)/image", path)
            if m:
                return self.serve_room_image(conn, int(m.group(1)))
            if path == "/api/coupang-search":
                query = clean_line((qs.get("q") or [""])[0], 60, 1)
                if query is None:
                    return self.error_json(400, "validation", "검색어를 1~60자로 입력해 주세요.")
                try:
                    limit = int((qs.get("limit") or ["6"])[0])
                except ValueError:
                    limit = 6
                limit = max(1, min(limit, 10))
                result = coupang_search_live(self.server, conn, query, limit)
                return self.send_json(200, result)
            return self.error_json(404, "not_found", "없는 API 주소예요.")
        finally:
            conn.close()

    def serve_room_image(self, conn, rid: int):
        row = conn.execute("SELECT image_data FROM rooms WHERE id = ? AND status = 'active'", (rid,)).fetchone()
        if not row or not row["image_data"]:
            return self.error_json(404, "not_found", "룸 사진을 찾을 수 없어요.")
        m = IMAGE_DATA_RE.match(row["image_data"])
        if not m:
            return self.error_json(404, "not_found", "룸 사진을 찾을 수 없어요.")
        raw = base64.b64decode(m.group(2))
        mime = {"webp": "image/webp", "jpeg": "image/jpeg", "jpg": "image/jpeg", "png": "image/png"}[m.group(1)]
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    # ── API write router ──
    def handle_api_write(self, method: str, path: str):
        if path.startswith("/api/admin/") or path == "/api/admin":
            return self.handle_admin(method, path)
        conn = self.conn()
        try:
            if method == "POST" and path == "/api/rooms":
                return self.create_room(conn)
            let = re.fullmatch(r"/api/rooms/(\d+)/(like|comments)", path)
            if let and method == "POST":
                rid = int(let.group(1))
                if let.group(2) == "like":
                    return self.like_room(conn, rid)
                return self.create_comment(conn, rid)
            m = re.fullmatch(r"/api/comments/(\d+)(/report)?", path)
            if m:
                cid = int(m.group(1))
                if m.group(2) and method == "POST":
                    return self.report_comment(conn, cid)
                if not m.group(2) and method == "DELETE":
                    return self.delete_comment(conn, cid)
            m = re.fullmatch(r"/api/pins/(\d+)/click", path)
            if m and method == "POST":
                return self.click_pin(conn, int(m.group(1)))
            return self.error_json(404, "not_found", "없는 API 주소예요.")
        finally:
            conn.close()

    def create_room(self, conn):
        body = self.read_json(MAX_ROOM_BODY)
        if body is None:
            return
        if body.get("website"):
            return self.error_json(400, "spam", "등록할 수 없는 요청이에요.")
        code, errors, data, message = validate_room_payload(body)
        if code != "ok":
            return self.error_json(400, code, message, fields=errors)
        voter = self.voter_header() or valid_voter(body.get("voterId"))
        ckey = self.client_key(voter)
        if not self.check_rate(conn, ckey, "room", 3, 600):
            return self.error_json(429, "rate_limited", "룸은 10분에 3개까지 올릴 수 있어요. 잠시 후 다시 시도해 주세요.")
        if not self.verify_turnstile(body):
            return
        pw_hash, pw_salt = new_password(data["password"])
        now = utc_now()
        cur = conn.execute(
            """INSERT INTO rooms (type, title, category, description, image_url, image_data, author_nick,
                 password_hash, password_salt, status, created_at, updated_at)
               VALUES ('user', ?, ?, ?, '', ?, ?, ?, ?, 'active', ?, ?)""",
            (data["title"], data["category"], data["description"], data["imageData"], data["authorNick"],
             pw_hash, pw_salt, now, now),
        )
        rid = cur.lastrowid
        for pin in data["pins"]:
            conn.execute(
                """INSERT INTO pins (room_id, product_name, brand, price, coupang_url, image_url, emoji,
                     x_pct, y_pct, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (rid, pin["productName"], pin["brand"], pin["price"], pin["coupangUrl"], pin["imageUrl"],
                 pin["emoji"], pin["x"], pin["y"], now),
            )
        self.record_rate(conn, ckey, "room")
        conn.commit()
        room = fetch_room_detail(conn, rid, voter)
        return self.send_json(201, {
            "ok": True, "id": rid, "room": room, "message": "룸을 올렸어요! 핀을 눌러 상품을 확인해 보세요.",
        })

    def like_room(self, conn, rid: int):
        voter = self.voter_header()
        body = self.read_json()
        if body is None:
            return
        voter = voter or valid_voter(body.get("voterId"))
        if not voter:
            return self.error_json(400, "invalid_voter", "참여 식별자를 확인할 수 없어요. 새로고침 후 다시 시도해 주세요.")
        row = fetch_room_row(conn, rid)
        if not row:
            return self.error_json(404, "not_found", "룸을 찾을 수 없어요. 삭제되었을 수 있어요.")
        existing = conn.execute("SELECT 1 FROM likes WHERE room_id = ? AND voter_key = ?", (rid, voter)).fetchone()
        if existing:
            count = conn.execute("SELECT COUNT(*) FROM likes WHERE room_id = ?", (rid,)).fetchone()[0]
            return self.send_json(409, {"ok": False, "error": "already_liked", "message": "이미 좋아요를 눌렀어요.",
                                        "likeCount": int(count), "myLike": True})
        conn.execute("INSERT INTO likes (room_id, voter_key, created_at) VALUES (?, ?, ?)", (rid, voter, utc_now()))
        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM likes WHERE room_id = ?", (rid,)).fetchone()[0]
        return self.send_json(201, {"ok": True, "added": True, "likeCount": int(count), "myLike": True})

    def create_comment(self, conn, rid: int):
        body = self.read_json()
        if body is None:
            return
        if body.get("website"):
            return self.error_json(400, "spam", "등록할 수 없는 요청이에요.")
        if not fetch_room_row(conn, rid):
            return self.error_json(404, "not_found", "룸을 찾을 수 없어요. 삭제되었을 수 있어요.")
        code, data, message = validate_comment(body)
        if code != "ok":
            return self.error_json(400, code, message)
        voter = self.voter_header() or valid_voter(body.get("voterId"))
        ckey = self.client_key(voter)
        if not self.check_rate(conn, ckey, "comment", 5, 60):
            return self.error_json(429, "rate_limited", "댓글은 1분에 5개까지 쓸 수 있어요. 잠시 후 다시 시도해 주세요.")
        if not self.verify_turnstile(body):
            return
        pw_hash, pw_salt = new_password(data["password"])
        now = utc_now()
        cur = conn.execute(
            "INSERT INTO comments (room_id, body, author_nick, password_hash, password_salt, is_hidden, created_at) "
            "VALUES (?, ?, ?, ?, ?, 0, ?)",
            (rid, data["body"], data["authorNick"], pw_hash, pw_salt, now),
        )
        self.record_rate(conn, ckey, "comment")
        conn.commit()
        row = conn.execute("SELECT * FROM comments WHERE id = ?", (cur.lastrowid,)).fetchone()
        count = conn.execute("SELECT COUNT(*) FROM comments WHERE room_id = ? AND is_hidden = 0", (rid,)).fetchone()[0]
        return self.send_json(201, {
            "ok": True, "comment": comment_json(row), "commentCount": int(count), "message": "댓글을 남겼어요!",
        })

    def delete_comment(self, conn, cid: int):
        body = self.read_json()
        if body is None:
            return
        row = conn.execute("SELECT * FROM comments WHERE id = ?", (cid,)).fetchone()
        if not row:
            return self.error_json(404, "not_found", "댓글을 찾을 수 없어요.")
        if not self.check_password(row, body.get("password")):
            return self.error_json(403, "wrong_password", "비밀번호가 맞지 않아요.")
        conn.execute("DELETE FROM comments WHERE id = ?", (cid,))
        conn.commit()
        count = conn.execute(
            "SELECT COUNT(*) FROM comments WHERE room_id = ? AND is_hidden = 0", (row["room_id"],)
        ).fetchone()[0]
        return self.send_json(200, {"ok": True, "deleted": True, "commentCount": int(count), "message": "댓글을 삭제했어요."})

    def report_comment(self, conn, cid: int):
        body = self.read_json()
        if body is None:
            return
        voter = self.voter_header() or valid_voter(body.get("voterId"))
        if not voter:
            return self.error_json(400, "invalid_voter", "참여 식별자를 확인할 수 없어요.")
        idx = body.get("reasonIndex")
        reason = body.get("reason")
        if isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(REPORT_REASONS):
            reason = REPORT_REASONS[idx]
        if reason not in REPORT_REASONS:
            return self.error_json(400, "validation", "신고 사유를 골라 주세요.")
        crow = conn.execute("SELECT c.*, r.status AS r_status FROM comments c JOIN rooms r ON r.id = c.room_id WHERE c.id = ?", (cid,)).fetchone()
        if not crow or crow["r_status"] != "active":
            return self.error_json(404, "not_found", "댓글을 찾을 수 없어요.")
        ckey = self.client_key(voter)
        if not self.check_rate(conn, ckey, "report", 5, 600):
            return self.error_json(429, "rate_limited", "신고는 10분에 5건까지 접수할 수 있어요.")
        try:
            conn.execute(
                "INSERT INTO reports (comment_id, room_id, reason, reporter_key, status, created_at) "
                "VALUES (?, ?, ?, ?, 'open', ?)",
                (cid, crow["room_id"], reason, voter, utc_now()),
            )
        except sqlite3.IntegrityError:
            return self.send_json(409, {"ok": False, "error": "already_reported", "message": "이미 신고한 댓글이에요."})
        self.record_rate(conn, ckey, "report")
        conn.commit()
        return self.send_json(201, {"ok": True, "message": "신고를 접수했어요. 검토 후 조치할게요."})

    def click_pin(self, conn, pid: int):
        row = conn.execute(
            "SELECT p.*, r.status AS r_status FROM pins p JOIN rooms r ON r.id = p.room_id WHERE p.id = ?", (pid,)
        ).fetchone()
        if not row or row["r_status"] != "active":
            return self.error_json(404, "not_found", "상품 핀을 찾을 수 없어요.")
        ckey = self.client_key(self.voter_header())
        if not self.check_rate(conn, ckey, "click", 300, 60):
            return self.error_json(429, "rate_limited", "잠시 후 다시 시도해 주세요.")
        today = kst_today()
        now = utc_now()
        conn.execute(
            "INSERT INTO click_events (pin_id, room_id, click_date, created_at) VALUES (?, ?, ?, ?)",
            (pid, row["room_id"], today, now),
        )
        self.record_rate(conn, ckey, "click")
        conn.commit()
        clicks = conn.execute("SELECT COUNT(*) FROM click_events WHERE pin_id = ?", (pid,)).fetchone()[0]
        return self.send_json(200, {
            "ok": True, "pinId": pid, "roomId": row["room_id"], "clickDate": today,
            "clicks": int(clicks), "clickUrl": row["coupang_url"],
        })

    # ── HEAD/정적 파일 (부가: /api 외 GET은 SimpleHTTPRequestHandler) ──


def create_server(port: int, db_path: pathlib.Path, fresh: bool = False, public_dir: pathlib.Path | None = None,
                  quiet: bool = True, **kwargs):
    init_db(db_path, fresh=fresh)
    srv = RoomServer(("127.0.0.1", port), Handler, db_path=db_path, public_dir=public_dir or PUBLIC, quiet=quiet, **kwargs)
    return srv


def main():
    parser = argparse.ArgumentParser(description="핀룸 로컬 서버")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    srv = create_server(args.port, pathlib.Path(args.db), fresh=args.fresh, quiet=not args.verbose)
    print(f"🛋️ 핀룸 로컬 서버: http://127.0.0.1:{args.port} (db={args.db})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
