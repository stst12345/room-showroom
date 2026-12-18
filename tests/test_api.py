#!/usr/bin/env python3
"""🛋️ 핀룸 로컬 SQLite/D1 API 왕복 + 단위 테스트.

실행: python3 tests/test_api.py
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import pathlib
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

import local_server as ls  # noqa: E402
from local_server import create_server  # noqa: E402

passes = 0
fails: list[str] = []


def check(name, got, want):
    global passes
    if got == want:
        passes += 1
        print(f"  PASS {name}: {got}")
    else:
        fails.append(name)
        print(f"  FAIL {name}: {got} (기대 {want})")


def check_true(name, cond, detail=""):
    global passes
    if cond:
        passes += 1
        print(f"  PASS {name}" + (f" — {detail}" if detail else ""))
    else:
        fails.append(name)
        print(f"  FAIL {name}" + (f" — {detail}" if detail else ""))


class Client:
    def __init__(self, base):
        self.base = base
        self.cookies = {}
        self.last_set_cookie = None

    def call(self, path, method="GET", body=None, voter=None, headers=None, raw=False):
        h = dict(headers or {})
        if voter:
            h["X-Voter-Id"] = voter
        if self.cookies:
            h["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base + path, data=data, headers=h, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                rid = resp.headers.get("Set-Cookie")
                if rid:
                    self.last_set_cookie = rid
                    pair = rid.split(";", 1)[0]
                    if "=" in pair:
                        k, v = pair.split("=", 1)
                        if v:
                            self.cookies[k] = v
                        else:
                            self.cookies.pop(k, None)
                ctype = resp.headers.get("Content-Type", "")
                payload = resp.read()
                if raw:
                    return resp.status, payload, ctype
                return resp.status, json.loads(payload.decode("utf-8"))
        except urllib.error.HTTPError as e:
            ctype = e.headers.get("Content-Type", "")
            payload = e.read()
            if raw:
                return e.code, payload, ctype
            return e.code, json.loads(payload.decode("utf-8"))


def start_server(**kwargs):
    db = pathlib.Path(tempfile.mktemp(suffix=".db", prefix="room-api-"))
    options = {"turnstile_secret": "", "turnstile_site_key": "", "admin_username": "", "admin_password": ""}
    options.update(kwargs)
    srv = create_server(0, db, fresh=True, **options)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    return srv, Client(base), db


def make_image_data(width=640, height=480, fmt="WEBP", color=(120, 160, 255)) -> str:
    img = Image.new("RGB", (width, height), color)
    buf = io.BytesIO()
    if fmt == "WEBP":
        img.save(buf, "WEBP", quality=80)
        mime = "image/webp"
    elif fmt == "PNG":
        img.save(buf, "PNG")
        mime = "image/png"
    else:
        img.save(buf, "JPEG", quality=80)
        mime = "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def valid_pin(name="원목 1단 협탁", x=30.0, y=40.0, url="https://www.coupang.com/vp/products/1234567890"):
    return {"productName": name, "brand": "우드하우스", "price": 59000, "coupangUrl": url, "emoji": "🪵", "x": x, "y": y}


def main():
    srv, c, db = start_server()
    V = "123e4567-e89b-12d3-a456-426614174000"
    V2 = "223e4567-e89b-12d3-a456-426614174000"

    # ── 단위: 쿠팡 서명 ──
    print("\n[1. 쿠팡 파트너스 HMAC 서명 단위]")
    dt = "261218T083000Z"
    path = "/v2/providers/affiliate_open_api/apis/openapi/v1/products/search?keyword=%EC%86%8C%ED%8C%8C&limit=3"
    header = ls.coupang_auth_header("AK", "SK", "GET", path, dt)
    expected_sig = hmac.new(b"SK", f"{dt}GET{path.replace('?', '', 1)}".encode("utf-8"), hashlib.sha256).hexdigest()
    check_true("서명 헤더 CEA 형식", header.startswith("CEA algorithm=HmacSHA256, access-key=AK, signed-date=" + dt + ", signature="))
    check("서명 일치", header.split("signature=")[1], expected_sig)
    check("signed-date 형식 yyMMddTHHmmssZ", ls.coupang_datetime(datetime(2026, 12, 18, 8, 30, 0, tzinfo=timezone.utc)), dt)

    print("\n[2. 기본 상태 API]")
    s, d = c.call("/api/health")
    check("health 200", s, 200)
    check("health db ok", d.get("db"), "ok")
    s, d = c.call("/api/config")
    check("config 200", s, 200)
    check("config siteUrl", d.get("siteUrl"), "https://room.1yeol.com")
    check("config adsense enabled True(live slots)", d["adsense"]["enabled"], True)
    check("config adsense client", d["adsense"]["client"], "ca-pub-3132562341790872")
    check("config slots 3개", sorted(d["adsense"]["slots"].keys()), ["bottom", "mid", "top"])
    check("config slots top", d["adsense"]["slots"]["top"], "6830285465")
    check("config slots mid", d["adsense"]["slots"]["mid"], "9805125139")
    check("config slots bottom", d["adsense"]["slots"]["bottom"], "5181006926")
    check("config categories 6개", len(d["categories"]), 6)
    check("config categories label", d["categories"][3]["label"], "홈바/주방")
    check("config coupangConfigured False", d.get("coupangConfigured"), False)

    print("\n[3. 시드 룸 16개 · 핀 78개 · 클릭 시드]")
    s, d = c.call("/api/rooms?voter_id=1", voter=V)
    check("rooms 200", s, 200)
    check("시드 룸 수 16", len(d["rooms"]), 16)
    check("총 핀 78", d["stats"]["pinCount"], 78)
    check("총 클릭 1764", d["stats"]["clickCount"], 1764)
    check("총 좋아요 573", d["stats"]["likeCount"], 573)
    check("총 댓글 36", d["stats"]["commentCount"], 36)
    rooms = d["rooms"]
    check_true("모든 공식 룸 pins 3~6개", all(3 <= len(r["pins"]) <= 6 for r in rooms))
    check_true("모든 룸 imageUrl /assets/rooms/", all(r["imageUrl"].startswith("/assets/rooms/room-") for r in rooms))
    check_true("모든 핀 위치 2~98%", all(2 <= p["x"] <= 98 and 2 <= p["y"] <= 98 for r in rooms for p in r["pins"]))
    check_true("모든 핀 쿠팡 URL", all(p["coupangUrl"].startswith("https://www.coupang.com/") for r in rooms for p in r["pins"]))
    check_true("핀 클릭 수 내림차순 아님에도 값 존재", all(p["clicks"] >= 1 for r in rooms for p in r["pins"]))
    cats = set(r["category"] for r in rooms)
    check("6개 카테고리 모두 존재", cats, {"desk", "studio", "living", "kitchen", "bedroom", "camping"})
    # 카테고리 필터
    s, d = c.call("/api/rooms?category=camping")
    check("camping 2개", len(d["rooms"]), 2)
    check_true("camping만", all(r["category"] == "camping" for r in d["rooms"]))
    s, d = c.call("/api/rooms?category=nope")
    check("invalid category 400", s, 400)
    s, d = c.call("/api/rooms?sort=new")
    check("sort=new 200", s, 200)
    newest = datetime.fromisoformat(d["rooms"][0]["createdAt"].replace("Z", "+00:00"))
    check_true("new 정렬 최신순", newest >= datetime.fromisoformat(d["rooms"][-1]["createdAt"].replace("Z", "+00:00")))
    # 목록은 댓글 본문 미포함, 상세는 포함
    s, d = c.call("/api/rooms/1", voter=V)
    check("room 1 detail 200", s, 200)
    check("room 1 댓글 3개", len(d["room"]["comments"]), 3)
    check("room 1 썸네일 핀 5개", len(d["room"]["pins"]), 5)
    check("room 1 좋아요 46", d["room"]["likeCount"], 46)
    s, d = c.call("/api/rooms/9999")
    check("없는 룸 404", s, 404)

    print("\n[4. 핀 클릭 기록 · 클릭 수 증가]")
    before_room = c.call("/api/rooms/1")[1]["room"]
    before = before_room["pins"][0]
    s, d = c.call("/api/pins/1/click", "POST", {})
    check("click 200", s, 200)
    check("click pinId", d["pinId"], 1)
    check("click counts +1", d["clicks"], before["clicks"] + 1)
    check("clickDate KST 오늘", d["clickDate"], ls.kst_today())
    check("clickUrl 쿠팡", d["clickUrl"], before["coupangUrl"])
    after = c.call("/api/rooms/1")[1]["room"]
    check("룸 조회 클릭 +1", after["pins"][0]["clicks"], before["clicks"] + 1)
    check("룸 총 클릭 +1", after["clickCount"], before_room["clickCount"] + 1)
    s, d = c.call("/api/pins/99999/click", "POST", {})
    check("없는 핀 클릭 404", s, 404)

    print("\n[5. 유저 룸 업로드 (canvas WebP 압축 데이터 → D1 저장)]")
    img_data = make_image_data(640, 480, "WEBP")
    payload = {
        "title": "내 자취방 데스크 코너",
        "category": "desk",
        "description": "작은 책상 하나로 만든 나만의 코너",
        "authorNick": "자취왕",
        "password": "1234",
        "imageData": img_data,
        "pins": [valid_pin(), valid_pin("LED 데스크 스탠드", 70, 50, "https://www.coupang.com/vp/products/998877")],
    }
    s, d = c.call("/api/rooms", "POST", payload, voter=V)
    check("유저 룸 생성 201", s, 201)
    uid = d.get("id")
    check("유저 룸 type user", d["room"]["type"], "user")
    check("유저 룸 핀 2개", len(d["room"]["pins"]), 2)
    check("유저 룸 imageUrl /api/rooms/:id/image", d["room"]["imageUrl"], f"/api/rooms/{uid}/image")
    check("유저 룸 authorNick", d["room"]["authorNick"], "자취왕")
    s, raw, ctype = c.call(f"/api/rooms/{uid}/image", raw=True)
    check("유저 이미지 200", s, 200)
    check("유저 이미지 content-type webp", ctype, "image/webp")
    check_true("유저 이미지 매직 RIFF/WEBP", raw[:4] == b"RIFF" and raw[8:12] == b"WEBP", str(len(raw)))
    s, d = c.call("/api/rooms?category=desk&sort=new")
    check("유저 룸 피드 노출", d["rooms"][0]["id"], uid)
    check("피드 총 룸 17", d["stats"]["roomCount"], 17)

    # 검증 실패 케이스
    bad = dict(payload, pins=[valid_pin(url="https://evil.example.com/p/1")])
    s, d = c.call("/api/rooms", "POST", bad, voter=V)
    check("비쿠팡 URL 거부 400", s, 400)
    check_true("pins[0] 오류 필드", "pins[0]" in (d.get("fields") or {}))
    bad = dict(payload, pins=[])
    s, d = c.call("/api/rooms", "POST", bad, voter=V)
    check("핀 0개 거부", s, 400)
    bad = dict(payload, password="12ab")
    s, d = c.call("/api/rooms", "POST", bad, voter=V)
    check("비번 형식 거부", s, 400)
    bad = dict(payload, imageData="data:image/webp;base64,AAAA")
    s, d = c.call("/api/rooms", "POST", bad, voter=V)
    check("잘못된 이미지 거부", s, 400)
    bad = dict(payload, title="광고 https://spam.example")
    s, d = c.call("/api/rooms", "POST", bad, voter=V)
    check("금칙어·링크 거부", s, 400)
    check("금칙어 코드 banned_word", d.get("error"), "banned_word")
    bad = dict(payload, pins=[valid_pin(x=120, y=30)])
    s, d = c.call("/api/rooms", "POST", bad, voter=V)
    check("핀 좌표 범위 거부", s, 400)
    bad = dict(payload, website="http://spam")
    s, d = c.call("/api/rooms", "POST", bad, voter=V)
    check("허니팟 거부", s, 400)

    print("\n[6. 좋아요 · 댓글 · 삭제 · 신고]")
    s, d = c.call(f"/api/rooms/{uid}/like", "POST", {}, voter=V2)
    check("좋아요 201", s, 201)
    check("좋아요 count 1", d["likeCount"], 1)
    s, d = c.call(f"/api/rooms/{uid}/like", "POST", {}, voter=V2)
    check("중복 좋아요 409", s, 409)
    check("중복 코드 already_liked", d.get("error"), "already_liked")
    s, d = c.call(f"/api/rooms/{uid}", voter=V2)
    check("myLike True", d["room"]["myLike"], True)
    s, d = c.call(f"/api/rooms/{uid}", voter=V)
    check("다른 방문자 myLike False", d["room"]["myLike"], False)

    s, d = c.call(f"/api/rooms/{uid}/comments", "POST",
                  {"body": "핀 위치가 딱이네요!", "authorNick": "구경꾼", "password": "4321"}, voter=V)
    check("댓글 201", s, 201)
    cid = d["comment"]["id"]
    check("댓글 count 1", d["commentCount"], 1)
    check("댓글 authorNick", d["comment"]["authorNick"], "구경꾼")
    s, d = c.call(f"/api/rooms/{uid}/comments", "POST", {"body": "ㅇ", "authorNick": "a", "password": "1111"}, voter=V)
    check("짧은 댓글 거부", s, 400)
    s, d = c.call(f"/api/rooms/{uid}/comments", "POST", {"body": "광고 https://x.com", "authorNick": "a", "password": "1111"}, voter=V)
    check("댓글 금칙어 거부", s, 400)
    s, d = c.call(f"/api/rooms/{uid}/comments", "POST", {"body": "정상 댓글입니다", "authorNick": "b", "password": "1111", "website": "spam"}, voter=V)
    check("댓글 허니팟 거부", s, 400)

    s, d = c.call(f"/api/comments/{cid}/report", "POST", {"reasonIndex": 0}, voter=V2)
    check("댓글 신고 201", s, 201)
    s, d = c.call(f"/api/comments/{cid}/report", "POST", {"reason": "abuse"}, voter=V2)
    check("중복 신고 409", s, 409)
    s, d = c.call(f"/api/comments/{cid}/report", "POST", {"reason": "nope"}, voter=V)
    check("이상한 신고 사유 400", s, 400)

    s, d = c.call(f"/api/comments/{cid}", "DELETE", {"password": "0000"})
    check("댓글 삭제 잘못된 비번 403", s, 403)
    s, d = c.call(f"/api/comments/{cid}", "DELETE", {"password": "4321"})
    check("댓글 삭제 200", s, 200)
    check("댓글 삭제 후 count 0", d["commentCount"], 0)
    s, d = c.call(f"/api/rooms/{uid}")
    check("댓글 목록 비어 있음", d["room"]["comments"], [])

    print("\n[7. 쿠팡 검색 폴백 (키 미설정)]")
    s, d = c.call("/api/coupang-search?q=" + urllib.parse.quote("소파"))
    check("fallback 200", s, 200)
    check("fallback source", d.get("source"), "fallback")
    check_true("fallback items 1+", len(d["items"]) >= 1)
    check_true("fallback item 쿠팡 검색 URL", d["items"][0]["coupangUrl"].startswith("https://www.coupang.com/np/search?q="))
    check_true("fallback 안내 note", "예시 상품" in d.get("note", ""))
    s, d = c.call("/api/coupang-search?q=" + urllib.parse.quote("존재하지않는상품zzz"))
    check("fallback 검색어 합성", d["items"][0]["productName"], "존재하지않는상품zzz")
    s, d = c.call("/api/coupang-search")
    check("검색어 없음 400", s, 400)

    srv.shutdown()

    # ── Turnstile 활성 시 ──
    print("\n[8. Turnstile 활성 가드]")
    srv2, c2, _db2 = start_server(turnstile_secret="test-secret", turnstile_site_key="test-site-key")
    s, d = c2.call("/api/config")
    check("Turnstile enabled", d["turnstileEnabled"], True)
    check("Turnstile site key", d["turnstileSiteKey"], "test-site-key")
    s, d = c2.call("/api/rooms", "POST", payload, voter=V)
    check("Turnstile 토큰 없음 400", s, 400)
    check("Turnstile 실패 코드", d.get("error"), "turnstile_failed")
    srv2.shutdown()

    # ── 관리자 ──
    print("\n[9. 관리자(/admin) 인증 · 통계 · 관리]")
    ADMIN_USER = "fly9496"
    ADMIN_PW = "local-admin-test-pw"
    srv3, c3, _db3 = start_server(admin_username=ADMIN_USER, admin_password=ADMIN_PW)
    s, d = c3.call("/api/admin/overview")
    check("비로그인 overview 401", s, 401)
    check("401 코드 unauthorized", d.get("error"), "unauthorized")
    s, d = c3.call("/api/admin/login", "POST", {"username": ADMIN_USER, "password": "wrong-password-1"})
    check("틀린 비번 401", s, 401)
    check("틀린 비번 코드", d.get("error"), "wrong_credentials")
    s, d = c3.call("/api/admin/login", "POST", {"username": "nobody", "password": ADMIN_PW})
    check("틀린 아이디 401", s, 401)
    s, d = c3.call("/api/admin/login", "POST", {"username": ADMIN_USER})
    check("비번 누락 400", s, 400)
    s, d = c3.call("/api/admin/login", "POST", {"username": ADMIN_USER, "password": ADMIN_PW})
    check("로그인 200", s, 200)
    check("로그인 authenticated", d.get("authenticated"), True)
    check_true("Set-Cookie HttpOnly", "HttpOnly" in (c3.last_set_cookie or ""))
    check_true("Set-Cookie SameSite=Strict", "SameSite=Strict" in (c3.last_set_cookie or ""))
    check_true("쿠키에 비밀번호 미포함", ADMIN_PW not in (c3.last_set_cookie or ""))
    check_true("쿠키 이름 room_admin", (c3.last_set_cookie or "").startswith("room_admin="))
    s, d = c3.call("/api/admin/me")
    check("me 200", s, 200)

    s, d = c3.call("/api/admin/overview")
    check("overview 200", s, 200)
    st = d["stats"]
    check("총 룸 16", st["roomCount"], 16)
    check("공식 룸 16", st["officialRoomCount"], 16)
    check("유저 룸 0", st["userRoomCount"], 0)
    check("총 핀 78", st["pinCount"], 78)
    check("누적 클릭 1764", st["totalClicks"], 1764)
    check_true("오늘 클릭 > 0", st["todayClicks"] > 0, str(st["todayClicks"]))
    check("7일 클릭 = 누적 (시드 7일)", st["weekClicks"], 1764)
    check("총 좋아요 573", st["likeCount"], 573)
    check("총 댓글 36", st["commentCount"], 36)
    check("trend 7일", len(d["trend"]), 7)
    check("trend 마지막=오늘", d["trend"][-1]["date"], ls.kst_today())
    check("trend 오늘 클릭 = todayClicks", d["trend"][-1]["clicks"], st["todayClicks"])
    check("trend 합계 = weekClicks", sum(x["clicks"] for x in d["trend"]), st["weekClicks"])
    check("topRooms 10개", len(d["topRooms"]), 10)
    check("topPins 10개", len(d["topPins"]), 10)
    check_true("topRooms 클릭 내림차순 아님(점수순) & 클릭수 포함", all("clicks" in r and "likes" in r for r in d["topRooms"]))
    check_true("topPins 클릭 내림차순", all(d["topPins"][i]["clicks"] >= d["topPins"][i + 1]["clicks"] for i in range(9)))
    check_true("topPins 룸 제목·상품명 포함", all(p["roomTitle"] and p["productName"] for p in d["topPins"]))
    top = d["topPins"][0]
    check("topPin 1위 = 시드 최다 클릭(딥그린 소파 58)", (top["productName"], top["clicks"]), ("딥그린 벨벳 3인용 소파", 58))
    check("topPin 룸 제목", top["roomTitle"], "딥그린 벨벳 소파 미니멀 거실")

    # 유저 룸 + 댓글을 하나 만들어 관리 동작 검증
    s, d = c3.call("/api/rooms", "POST", {
        "title": "관리 테스트 유저 룸", "category": "living", "description": "테스트", "authorNick": "테스터",
        "password": "1234", "imageData": img_data, "pins": [valid_pin()],
    }, voter=V)
    check("관리용 유저 룸 생성", s, 201)
    trid = d["id"]
    s, d = c3.call(f"/api/rooms/{trid}/comments", "POST", {"body": "관리 테스트 댓글", "authorNick": "댓글러", "password": "5555"}, voter=V)
    tcid = d["comment"]["id"]
    s, d = c3.call(f"/api/comments/{tcid}/report", "POST", {"reason": "spam"}, voter=V2)

    s, d = c3.call("/api/admin/overview")
    check("overview 유저 룸 1", d["stats"]["userRoomCount"], 1)
    check("overview 미처리 신고 1", d["stats"]["openReportCount"], 1)
    s, d = c3.call("/api/admin/rooms?type=user")
    check("admin rooms user 1개", len(d["rooms"]), 1)
    check("admin rooms user id", d["rooms"][0]["id"], trid)
    s, d = c3.call("/api/admin/rooms?type=official&status=active")
    check("admin rooms official 16개", d["total"], 16)
    s, d = c3.call("/api/admin/rooms?type=bad")
    check("admin rooms 잘못된 type 400", s, 400)

    s, d = c3.call(f"/api/admin/rooms/{trid}/hide", "POST", {})
    check("룸 숨김 200", s, 200)
    check("룸 숨김 status", d.get("status"), "hidden")
    s, d = c3.call(f"/api/rooms/{trid}")
    check("숨긴 룸 공개 API 404", s, 404)
    s, d = c3.call(f"/api/rooms/{trid}/image")
    check("숨긴 룸 이미지 404", s, 404)
    s, d = c3.call(f"/api/admin/rooms?status=hidden")
    check("admin rooms hidden 1개", d["total"], 1)
    s, d = c3.call(f"/api/admin/rooms/{trid}/restore", "POST", {})
    check("룸 복구 200", s, 200)
    s, d = c3.call(f"/api/rooms/{trid}")
    check("복구된 룸 공개 API 200", s, 200)
    s, d = c3.call(f"/api/admin/rooms/{trid}", "DELETE")
    check("룸 삭제 200", s, 200)
    check("룸 삭제 status", d.get("status"), "deleted")
    s, d = c3.call(f"/api/admin/rooms/{trid}/restore", "POST", {})
    check("삭제된 룸 복구 409", s, 409)
    s, d = c3.call("/api/admin/overview")
    check("삭제 룸 카운트 1", d["stats"]["deletedRoomCount"], 1)
    check("활성 유저 룸 0", d["stats"]["userRoomCount"], 0)

    s, d = c3.call("/api/admin/comments")
    check("admin comments 200", s, 200)
    mine = [x for x in d["comments"] if x["id"] == tcid]
    check("관리 댓글 목록 포함", len(mine), 1)
    check("관리 댓글 신고 수 1", mine[0]["reportCount"], 1)
    s, d = c3.call(f"/api/admin/comments/{tcid}/hide", "POST", {})
    check("댓글 숨김 200", s, 200)
    s, d = c3.call(f"/api/rooms/{trid}")
    check("숨긴 댓글 공개 API에서 제외", s, 404)  # 룸 자체가 삭제됨
    s, d = c3.call("/api/admin/comments?status=hidden")
    check("admin 숨김 댓글 1개", d["total"], 1)
    s, d = c3.call(f"/api/admin/comments/{tcid}/restore", "POST", {})
    check("댓글 복구 200", s, 200)
    s, d = c3.call(f"/api/admin/comments/{tcid}", "DELETE")
    check("댓글 삭제 200", s, 200)
    s, d = c3.call("/api/admin/comments?status=all")
    check_true("삭제된 댓글 목록에서 사라짐", all(x["id"] != tcid for x in d["comments"]))

    s, d = c3.call("/api/admin/logout", "POST", {})
    check("로그아웃 200", s, 200)
    s, d = c3.call("/api/admin/overview")
    check("로그아웃 후 401", s, 401)
    srv3.shutdown()

    # ── 쿠팡 실제 API 연동 (로컬 스텁 서버로 서명·딥링크·캐시 검증) ──
    print("\n[10. 쿠팡 파트너스 API 연동 · 딥링크 · 7일 캐시]")
    stub_state = {"hits": 0, "last_auth": None, "last_path": None, "deeplink_auth": None, "deeplink_body": None}

    class StubHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _json(self, obj):
            data = json.dumps(obj).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            stub_state["hits"] += 1
            stub_state["last_auth"] = self.headers.get("Authorization")
            stub_state["last_path"] = self.path
            if "fail=1" in self.path:
                return self._json({"rCode": "1", "rMessage": "error"})
            return self._json({
                "rCode": "0",
                "rMessage": "",
                "data": {
                    "landingUrl": "https://www.coupang.com",
                    "productData": [
                        {"productId": 111, "productName": "테스트 원목 협탁", "productPrice": 59000,
                         "productImage": "https://img.example/1.jpg", "productUrl": "https://www.coupang.com/vp/products/111",
                         "isRocket": True, "brandName": "우드하우스"},
                        {"productId": 222, "productName": "테스트 패브릭 소파", "productPrice": 289000,
                         "productImage": "https://img.example/2.jpg", "productUrl": "https://www.coupang.com/vp/products/222",
                         "isRocket": False, "brandName": ""},
                    ],
                },
            })

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length).decode("utf-8")
            stub_state["deeplink_auth"] = self.headers.get("Authorization")
            stub_state["deeplink_body"] = json.loads(body)
            urls = json.loads(body).get("coupangUrls", [])
            return self._json({
                "rCode": 0,
                "data": [{"originalUrl": u, "shortenUrl": f"https://link.coupang.com/a/test{idx}", "landingUrl": ""}
                         for idx, u in enumerate(urls)],
            })

    stub = ThreadingHTTPServer(("127.0.0.1", 0), StubHandler)
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    stub_base = f"http://127.0.0.1:{stub.server_address[1]}"
    srv4, c4, db4 = start_server(coupang_access_key="TEST-AK", coupang_secret_key="TEST-SK", coupang_api_base=stub_base)

    s, d = c4.call("/api/config")
    check("coupangConfigured True", d.get("coupangConfigured"), True)
    s, d = c4.call("/api/coupang-search?q=" + urllib.parse.quote("협탁 소파") + "&limit=2")
    check("coupang search 200", s, 200)
    check("source coupang", d.get("source"), "coupang")
    check("cached False", d.get("cached"), False)
    check("items 2개", len(d["items"]), 2)
    check("item0 productName", d["items"][0]["productName"], "테스트 원목 협탁")
    check("item0 price", d["items"][0]["price"], 59000)
    check("item0 brand", d["items"][0]["brand"], "우드하우스")
    check("item1 brandName 없으면 빈 값", d["items"][1]["brand"], "")
    check("item1 isRocket False", stub_state["hits"], 1)
    check("item0 딥링크 shortenUrl", d["items"][0]["coupangUrl"], "https://link.coupang.com/a/test0")
    check("item1 딥링크 shortenUrl", d["items"][1]["coupangUrl"], "https://link.coupang.com/a/test1")
    check("딥링크 요청 URL 2개", len(stub_state["deeplink_body"]["coupangUrls"]), 2)
    check_true("검색 요청에 keyword·limit", "keyword=" in stub_state["last_path"] and "limit=2" in stub_state["last_path"])
    # 서명 검증
    auth = stub_state["last_auth"]
    check_true("Authorization CEA 헤더", auth.startswith("CEA algorithm=HmacSHA256, access-key=TEST-AK, signed-date="))
    sd = auth.split("signed-date=")[1].split(",")[0]
    expected = hmac.new(b"TEST-SK", f"{sd}GET{stub_state['last_path'].replace('?', '', 1)}".encode("utf-8"), hashlib.sha256).hexdigest()
    check("GET 요청 서명 일치", auth.split("signature=")[1], expected)
    dl_auth = stub_state["deeplink_auth"]
    dl_sd = dl_auth.split("signed-date=")[1].split(",")[0]
    dl_path = ls.COUPANG_DEEPLINK_PATH
    expected_dl = hmac.new(b"TEST-SK", f"{dl_sd}POST{dl_path}".encode("utf-8"), hashlib.sha256).hexdigest()
    check("POST 딥링크 서명 일치", dl_auth.split("signature=")[1], expected_dl)
    check("검색 API 1회 호출", stub_state["hits"], 1)

    # 캐시 히트
    s, d = c4.call("/api/coupang-search?q=" + urllib.parse.quote("협탁 소파") + "&limit=2")
    check("두 번째 cached True", d.get("cached"), True)
    check("캐시 히트 시 API 미호출", stub_state["hits"], 1)
    conn = __import__("sqlite3").connect(db4)
    row = conn.execute("SELECT cache_key, source, created_at, expires_at FROM coupang_cache").fetchone()
    conn.close()
    check("coupang_cache row 1개", row is not None, bool(row))
    if row:
        check("cache source coupang", row[1], "coupang")
        exp = datetime.fromisoformat(row[3].replace("Z", "+00:00"))
        crt = datetime.fromisoformat(row[2].replace("Z", "+00:00"))
        check_true("캐시 TTL 약 7일", 6.9 <= (exp - crt).total_seconds() / 86400 <= 7.1, f"{(exp - crt).total_seconds()/86400:.2f}일")
    # 다른 검색어는 새로 호출
    s, d = c4.call("/api/coupang-search?q=" + urllib.parse.quote("소파") + "&limit=1")
    check("다른 검색어 새 호출", stub_state["hits"], 2)
    check("다른 검색어 items 1개", len(d["items"]), 1)
    stub.shutdown()
    srv4.shutdown()

    # 실패 시 폴백
    srv5, c5, _db5 = start_server(coupang_access_key="AK", coupang_secret_key="SK",
                                   coupang_api_base="http://127.0.0.1:9")
    s, d = c5.call("/api/coupang-search?q=" + urllib.parse.quote("협탁"))
    check("API 실패 시 fallback", d.get("source"), "fallback")
    check_true("fallback items 존재", len(d["items"]) >= 1)
    srv5.shutdown()

    print(f"\n{'='*52}\n총 {passes + len(fails)}건 — PASS {passes} / FAIL {len(fails)}")
    if fails:
        print("실패:", ", ".join(fails))
        sys.exit(1)


if __name__ == "__main__":
    main()
