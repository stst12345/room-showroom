#!/usr/bin/env python3
"""Cloudflare Functions JS 문법·공통 로직·정적 패리티 검사 (Node 없이 QuickJS 사용).

실행: python3 tests/test_functions_js.py
"""
from __future__ import annotations

import base64
import io
import json
import pathlib
import re
import sys

import quickjs
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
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


def jsval(ctx, expr):
    return ctx.eval(f"JSON.stringify({expr})")


def parse_json(s):
    return json.loads(s)


def sample_image_data_url() -> str:
    img = Image.new("RGB", (640, 480), (120, 160, 255))
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=80)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def main():
    api_src = (ROOT / "functions/api/[[path]].js").read_text(encoding="utf-8")
    app_src = (ROOT / "public/app.js").read_text(encoding="utf-8")
    html_src = (ROOT / "public/index.html").read_text(encoding="utf-8")
    admin_js = (ROOT / "public/admin.js").read_text(encoding="utf-8")
    admin_html = (ROOT / "public/admin.html").read_text(encoding="utf-8")
    admin_css = (ROOT / "public/admin.css").read_text(encoding="utf-8")
    style_css = (ROOT / "public/style.css").read_text(encoding="utf-8")
    py_src = (ROOT / "local_server.py").read_text(encoding="utf-8")
    privacy = (ROOT / "public/privacy.html").read_text(encoding="utf-8")
    wrangler = (ROOT / "wrangler.toml").read_text(encoding="utf-8")
    seed_sql = (ROOT / "seed.sql").read_text(encoding="utf-8")

    print("\n[1. JS 문법 검사 — QuickJS]")
    ctx = quickjs.Context()
    for name, src in [("app.js", app_src), ("admin.js", admin_js), ("functions/api/[[path]].js", api_src)]:
        cleaned = re.sub(r"^export\s+", "", src, flags=re.M)
        try:
            ctx.eval("(function(){ 'use strict';\n" + cleaned + "\n})")
            check_true(f"{name} 문법", True)
        except Exception as e:
            check_true(f"{name} 문법", False, str(e))

    print("\n[2. Functions 공통 검증 헬퍼]")
    fctx = quickjs.Context()
    # QuickJS에는 atob이 없으므로 순수 JS base64 디코더를 주입한다 (validImageData 매직바이트 검사용)
    fctx.eval("""
      var __B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
      function atob(input) {
        var s = String(input).replace(/[^A-Za-z0-9+/=]/g, '');
        var out = '', i = 0;
        while (i < s.length) {
          var c1 = __B64.indexOf(s.charAt(i++));
          var c2 = __B64.indexOf(s.charAt(i++));
          var ch3 = s.charAt(i++);
          var ch4 = s.charAt(i++);
          var c3 = ch3 === '=' ? -1 : __B64.indexOf(ch3);
          var c4 = ch4 === '=' ? -1 : __B64.indexOf(ch4);
          if (c1 < 0 || c2 < 0) break;
          out += String.fromCharCode((c1 << 2) | (c2 >> 4));
          if (c3 >= 0) out += String.fromCharCode(((c2 & 15) << 4) | (c3 >> 2));
          if (c4 >= 0) out += String.fromCharCode(((c3 & 3) << 6) | c4);
        }
        return out;
      }
    """)
    fn_src = re.sub(r"^export\s+", "", api_src, flags=re.M)
    exports = (
        "pct: null, cleanLine, cleanMemo, textIsBanned, validVoter, validateRoomPayload, validateComment, "
        "categoryLabel, CATEGORY_KEYS, CATEGORY_LABELS, constantTimeEqual, parseCookies, adminConfigured, "
        "validCoupangUrl, validImageData, validCoord, coupangDatetime, coupangSigningMessage, coupangSearchUrl, "
        "fallbackSearch, kstDateString, kstDaysBack, ADSENSE_ENABLED, ADSENSE_SLOTS, ADMIN_COOKIE, COUPANG_SEARCH_PATH, "
        "COUPANG_DEEPLINK_PATH, MAX_IMAGE_BYTES, adminSetCookie, roomImageUrl"
    )
    wrapped = "(function(){\n" + fn_src + "\nreturn { " + exports + " };\n})()"
    try:
        fctx.eval("var P = " + wrapped + ";")
        check("cleanLine 공백 정리", jsval(fctx, "P.cleanLine('  a   b  ', 10)"), '"a b"')
        check("cleanLine 길이 초과 null", jsval(fctx, "P.cleanLine('abcdef', 3)"), "null")
        check("cleanLine 최소 길이", jsval(fctx, "P.cleanLine(' ab ', 10, 3)"), "null")
        check("cleanMemo 줄바꿈 정리", jsval(fctx, "P.cleanMemo(' a \\n\\n\\n b ', 10)"), '"a\\n\\nb"')
        check("cleanMemo 빈 값", jsval(fctx, "P.cleanMemo(null, 10)"), '""')
        check("금칙어 탐지", jsval(fctx, "P.textIsBanned('이건 시발')"), "true")
        check("링크 탐지", jsval(fctx, "P.textIsBanned('https://spam.example')"), "true")
        check("정상 문장 통과", jsval(fctx, "P.textIsBanned('원목 협탁과 패브릭 소파를 비교했어요')"), "false")
        check("voter UUID 허용", jsval(fctx, "P.validVoter('123e4567-e89b-12d3-a456-426614174000')"), '"123e4567-e89b-12d3-a456-426614174000"')
        check("voter 짧은 값 거부", jsval(fctx, "P.validVoter('short')"), "null")
        check("카테고리 라벨 kitchen", jsval(fctx, "P.categoryLabel('kitchen')"), '"홈바/주방"')
        check("카테고리 라벨 camping", jsval(fctx, "P.categoryLabel('camping')"), '"캠핑"')
        check("카테고리 키 6개", jsval(fctx, "P.CATEGORY_KEYS.length"), "6")
        check("ADSENSE_ENABLED true(live)", jsval(fctx, "P.ADSENSE_ENABLED"), "true")
        check("ADSENSE_SLOTS 3개(실슬롯)", parse_json(jsval(fctx, "P.ADSENSE_SLOTS")), {"top": "6830285465", "mid": "9805125139", "bottom": "5181006926"})
        check("ADMIN_COOKIE room_admin", jsval(fctx, "P.ADMIN_COOKIE"), '"room_admin"')
        check("MAX_IMAGE_BYTES 450KB", jsval(fctx, "P.MAX_IMAGE_BYTES"), str(450 * 1024))

        # 좌표
        check("validCoord 정상", jsval(fctx, "P.validCoord(33.33)"), "33.3")
        check("validCoord 범위 밖 null", jsval(fctx, "P.validCoord(120)"), "null")
        check("validCoord 문자 null", jsval(fctx, "P.validCoord('30')"), "null")

        # 쿠팡 URL
        check("쿠팡 URL 허용", jsval(fctx, "P.validCoupangUrl('https://www.coupang.com/vp/products/123')"), '"https://www.coupang.com/vp/products/123"')
        check("쿠팡 단축링크 허용", jsval(fctx, "P.validCoupangUrl('https://link.coupang.com/a/abc123')"), '"https://link.coupang.com/a/abc123"')
        check("비쿠팡 도메인 거부", jsval(fctx, "P.validCoupangUrl('https://evilcoupang.com/x')"), "null")
        check("http 아니면 거부", jsval(fctx, "P.validCoupangUrl('javascript:alert(1)')"), "null")
        check("coupang.com.evil 거부", jsval(fctx, "P.validCoupangUrl('https://coupang.com.evil.example/x')"), "null")

        # 이미지 data URL
        img_url = sample_image_data_url()
        js_img = json.dumps(img_url)
        check("validImageData WebP 통과", parse_json(jsval(fctx, f"(P.validImageData({js_img}) || '').slice(0, 22)")), "data:image/webp;base64")
        check("validImageData 잘못된 mime", jsval(fctx, "P.validImageData('data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=')"), "null")
        check("validImageData 매직바이트 불일치", jsval(fctx, "P.validImageData('data:image/png;base64," + base64.b64encode(b"A" * 200).decode() + "')"), "null")

        # validateRoomPayload
        valid_payload = {
            "title": "내 자취방 데스크 코너",
            "category": "desk",
            "description": "작은 책상 하나로 만든 코너",
            "authorNick": "자취왕",
            "password": "1234",
            "imageData": img_url,
            "pins": [
                {"productName": "원목 1단 협탁", "brand": "우드하우스", "price": 59000,
                 "coupangUrl": "https://www.coupang.com/vp/products/1234567890", "emoji": "🪵", "x": 30.0, "y": 40.0},
                {"productName": "LED 데스크 스탠드", "brand": "무드하우스", "price": 29900,
                 "coupangUrl": "https://link.coupang.com/a/xyz", "imageUrl": "https://img.example/a.jpg", "emoji": "💡", "x": 70.5, "y": 55.5},
            ],
        }
        jp = json.dumps(json.dumps(valid_payload, ensure_ascii=False))
        check("validateRoomPayload 정상", parse_json(jsval(fctx, f"P.validateRoomPayload(JSON.parse({jp})).code")), "ok")
        check("정규화 핀 2개", parse_json(jsval(fctx, f"P.validateRoomPayload(JSON.parse({jp})).data.pins.length")), 2)
        check("정규화 pin x", parse_json(jsval(fctx, f"P.validateRoomPayload(JSON.parse({jp})).data.pins[1].x")), 70.5)

        bad_url = json.loads(json.dumps(valid_payload))
        bad_url["pins"][0]["coupangUrl"] = "https://evil.example.com/item"
        check("비쿠팡 URL 거부", parse_json(jsval(fctx, "P.validateRoomPayload(JSON.parse(" + json.dumps(json.dumps(bad_url, ensure_ascii=False)) + ")).code")), "validation")
        check("비쿠팡 URL 필드 오류", parse_json(jsval(fctx, "P.validateRoomPayload(JSON.parse(" + json.dumps(json.dumps(bad_url, ensure_ascii=False)) + ")).errors['pins[0]'] !== undefined")), True)
        no_pins = json.loads(json.dumps(valid_payload))
        no_pins["pins"] = []
        check("핀 0개 거부", parse_json(jsval(fctx, "P.validateRoomPayload(JSON.parse(" + json.dumps(json.dumps(no_pins, ensure_ascii=False)) + ")).code")), "validation")
        bad_pw = json.loads(json.dumps(valid_payload))
        bad_pw["password"] = "12ab"
        check("비밀번호 형식 오류", parse_json(jsval(fctx, "P.validateRoomPayload(JSON.parse(" + json.dumps(json.dumps(bad_pw, ensure_ascii=False)) + ")).code")), "validation")
        check("비밀번호 오류 필드 메시지", parse_json(jsval(fctx, "P.validateRoomPayload(JSON.parse(" + json.dumps(json.dumps(bad_pw, ensure_ascii=False)) + ")).errors.password")), "숫자 4자리 비밀번호를 입력해 주세요.")
        banned = json.loads(json.dumps(valid_payload))
        banned["title"] = "시발 광고 룸입니다"
        check("금칙어 룸 차단", parse_json(jsval(fctx, "P.validateRoomPayload(JSON.parse(" + json.dumps(json.dumps(banned, ensure_ascii=False)) + ")).code")), "banned_word")

        check("validateComment 정상", parse_json(jsval(fctx, 'P.validateComment({"body":"핀 위치가 딱이에요","authorNick":"구경꾼","password":"4321"}).code')), "ok")
        check("validateComment 짧음", parse_json(jsval(fctx, 'P.validateComment({"body":"ㅇ","authorNick":"a","password":"1111"}).code')), "validation")
        check("validateComment 금칙어", parse_json(jsval(fctx, 'P.validateComment({"body":"시발 그냥 이게 낫지","authorNick":"a","password":"1111"}).code')), "banned_word")
        check("validateComment 비번 오류", parse_json(jsval(fctx, 'P.validateComment({"body":"정상 댓글이에요","authorNick":"a","password":"11"}).code')), "validation")

        check("constantTimeEqual 같음", jsval(fctx, "P.constantTimeEqual(new Uint8Array([1,2,3]), new Uint8Array([1,2,3]))"), "true")
        check("constantTimeEqual 다름", jsval(fctx, "P.constantTimeEqual(new Uint8Array([1,2,3]), new Uint8Array([1,2,4]))"), "false")
        check("constantTimeEqual 길이 다름", jsval(fctx, "P.constantTimeEqual(new Uint8Array([1,2]), new Uint8Array([1,2,3]))"), "false")
        check("parseCookies 분해", parse_json(jsval(fctx, "P.parseCookies('a=1; room_admin=abc.def; b=2')")),
              {"a": "1", "room_admin": "abc.def", "b": "2"})
        check("parseCookies 빈 값", parse_json(jsval(fctx, "P.parseCookies('')")), {})
        check("adminConfigured 정상", jsval(fctx, "P.adminConfigured({ADMIN_USERNAME:'fly9496', ADMIN_PASSWORD:'12345678'})"), "true")
        check("adminConfigured 짧은 비번 거부", jsval(fctx, "P.adminConfigured({ADMIN_USERNAME:'fly9496', ADMIN_PASSWORD:'1234'})"), "false")
        check("adminConfigured 아이디 없음 거부", jsval(fctx, "P.adminConfigured({ADMIN_USERNAME:'', ADMIN_PASSWORD:'12345678'})"), "false")

        # 쿠팡 서명·검색 헬퍼
        check("coupangDatetime UTC 형식", jsval(fctx, "P.coupangDatetime(new Date(Date.UTC(2026, 11, 18, 8, 30, 0)))"), '"261218T083000Z"')
        check("coupangSigningMessage 형식(? 제거)", jsval(fctx, "P.coupangSigningMessage('261218T083000Z', 'GET', '/v2/x?keyword=a')"), '"261218T083000ZGET/v2/xkeyword=a"')
        check("COUPANG_SEARCH_PATH", jsval(fctx, "P.COUPANG_SEARCH_PATH"), '"/v2/providers/affiliate_open_api/apis/openapi/v1/products/search"')
        check("COUPANG_DEEPLINK_PATH", jsval(fctx, "P.COUPANG_DEEPLINK_PATH"), '"/v2/providers/affiliate_open_api/apis/openapi/v1/deeplink"')
        check("coupangSearchUrl 인코딩", jsval(fctx, "P.coupangSearchUrl('원목 협탁').startsWith('https://www.coupang.com/np/search?q=%EC%9B%90%EB%AA%A9%20%ED%98%91%ED%83%81')"), "true")
        fb = parse_json(jsval(fctx, "P.fallbackSearch('소파', 3)"))
        check("fallbackSearch source", fb.get("source"), "fallback")
        check_true("fallbackSearch 소파 매칭", len(fb["items"]) >= 1 and "소파" in fb["items"][0]["productName"])
        fb2 = parse_json(jsval(fctx, "P.fallbackSearch('없는상품zzz', 2)"))
        check("fallbackSearch 합성 검색", fb2["items"][0]["productName"], "없는상품zzz")
        check("fallbackSearch source fallback", fb2.get("source"), "fallback")
        from datetime import datetime, timedelta, timezone
        kst = timezone(timedelta(hours=9))
        today = datetime.now(kst).strftime("%Y-%m-%d")
        check("kstDateString(0) 오늘(KST)", parse_json(jsval(fctx, "P.kstDateString(0)")), today)
        check("kstDaysBack(7) 길이", parse_json(jsval(fctx, "P.kstDaysBack(7).length")), 7)
        check("kstDaysBack 마지막=오늘", parse_json(jsval(fctx, "P.kstDaysBack(7)[6]")), today)
        check("roomImageUrl 공식", jsval(fctx, "P.roomImageUrl({id:1, image_url:'/assets/rooms/room-01.webp', image_data:''})"), '"/assets/rooms/room-01.webp"')
        check("roomImageUrl 유저", jsval(fctx, "P.roomImageUrl({id:17, image_url:'', image_data:'x'})"), '"/api/rooms/17/image"')
    except Exception as e:
        check_true("Functions 헬퍼 실행", False, str(e))

    print("\n[3. HTML·CSS·정적 패리티]")
    required = [
        "/api/health", "/api/config", "/api/rooms", "/api/coupang-search",
        "/click", "/api/admin/login", "/api/admin/logout", "/api/admin/me",
        "/api/admin/overview", "/api/admin/rooms", "/api/admin/comments",
        "ca-pub-3132562341790872", "6830285465", "9805125139", "5181006926",
        "COUPANG_ACCESS_KEY", "COUPANG_SECRET_KEY", "coupang_cache", "room.1yeol.com",
        "turnstile_failed", "ADMIN_USERNAME",
    ]
    for token in required:
        check_true(f"JS Functions에 {token}", token in api_src)
        check_true(f"local_server.py에 {token}", token in py_src)
    check_true("JS route rooms/:id", r"\/api\/rooms\/(\d+)" in api_src)
    check_true("JS route pins/:id/click", r"\/api\/pins\/(\d+)\/click" in api_src)
    check_true("Python route pins/:id/click", '/api/pins/' in py_src)
    check_true("JS route comments/:id", r"\/api\/comments\/(\d+)" in api_src)
    check_true("JS route coupang-search", "/api/coupang-search" in api_src)
    check_true("JS ADSENSE_ENABLED = true", "const ADSENSE_ENABLED = true;" in api_src)
    check_true("Python ADSENSE_ENABLED = True", "ADSENSE_ENABLED = True" in py_src)
    check_true("JS config adsense enabled 가드", "enabled: ADSENSE_ENABLED" in api_src)
    check_true("Python config adsense enabled 가드", '"enabled": ADSENSE_ENABLED' in py_src)

    # index.html
    check("index.html h1 1개", len(re.findall(r"<h1[\s>]", html_src)), 1)
    check("disclosure 문구 정확히 2회(상단·하단)", html_src.count("이 사이트는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."), 2)
    check_true("index.html meta description", 'name="description"' in html_src)
    check_true("index.html canonical", 'rel="canonical" href="https://room.1yeol.com/"' in html_src)
    check_true("index.html OG 이미지", 'property="og:image" content="https://room.1yeol.com/og-image.png"' in html_src)
    check_true("index.html JSON-LD WebSite", '"@type": "WebSite"' in html_src)
    check_true("index.html 3 ad slots(실슬롯)", all(f'data-ad-slot="{s}"' in html_src for s in ["6830285465", "9805125139", "5181006926"]))
    check("index.html ad-slot 섹션 3개", len(re.findall(r'class="ad-slot ', html_src)), 3)
    check_true("index.html 광고가 사진 밖(메인 밖 상단·하단)", html_src.index('ad-slot ad-top') < html_src.index('<main') and html_src.index('ad-slot ad-bottom') > html_src.index('</main>'))
    check_true("index.html adsense 로더 스크립트", "googlesyndication.com/pagead/js/adsbygoogle.js" in html_src and "data-adsense" not in html_src)
    check_true("index.html google-adsense-account 메타", 'name="google-adsense-account" content="ca-pub-3132562341790872"' in html_src)
    check_true("app.js 애드센스 enabled 가드 로드", "ads.enabled" in app_src and "loadAdsenseScript" in app_src and "applyConfig" in app_src)
    check_true("app.js 광고 활성화 가드(activateAd)", "function activateAd" in app_src and "window.adsbygoogle || []).push({})" in app_src and "slotIdOf" in app_src)
    check_true("app.js 숨김 광고 ins 대기(parkAdIns/restoreAdIns)", "function parkAdIns" in app_src and "function restoreAdIns" in app_src)
    check_true("style.css ads-enabled 시 실광고 표시", ".ad-slot.ads-enabled .adsbygoogle { display: block !important; }" in style_css and ".ad-slot.ads-enabled .ad-placeholder { display: none; }" in style_css)
    check_true("index.html 카테고리 칩 7개(전체+6)", len(re.findall(r'class="chip[^"]*" data-category=', html_src)) == 7 and 'data-category="camping"' in html_src)
    check_true("index.html 팝오버 비슷한 무드 문구", "비슷한 무드의 추천 상품" in html_src)
    check_true("index.html 쿠팡에서 보기 CTA", "쿠팡에서 보기" in html_src)
    check_true("index.html 팝오버은 sponsored", 'rel="sponsored noopener"' in html_src)
    check_true("index.html 업로드 모달 요소", all(x in html_src for x in ['id="upload-file"', 'id="upload-stage"', 'id="pin-search"', 'id="pin-add-btn"', 'id="upload-submit"', 'id="upload-website"', 'id="upload-turnstile"']))
    check_true("index.html 댓글 폼 요소", all(x in html_src for x in ['id="comment-form"', 'id="cf-nick"', 'id="cf-pw"', 'id="cf-body"', 'id="cf-website"', 'id="comment-turnstile"']))
    check_true("index.html Turnstile 컨테이너 2개", html_src.count('id="comment-turnstile"') == 1 and html_src.count('id="upload-turnstile"') == 1)
    check_true("index.html 광고 없는 admin·privacy 링크", '/privacy.html' in html_src)
    check_true("app.js 팝오버 위치 보정 함수", "function positionPopover" in app_src and "getBoundingClientRect" in app_src and "data-placement" in app_src or "setAttribute('data-placement'" in app_src)
    check_true("app.js 핀 클릭 API 기록", "/click" in app_src and "recordPinClick" in app_src and "window.open" in app_src)
    check_true("app.js canvas WebP 압축", "canvas.toDataURL('image/webp'" in app_src and "compressImage" in app_src and "1280" in app_src)
    check_true("app.js ESC·닫기 동작", "Escape" in app_src and "popover-close" in app_src and "closePopover" in app_src)
    check_true("app.js 룸 상세 통계 핀 수 갱신(#room-pin-count)", "#room-pin-count" in app_src and "room.pins.length" in app_src and "room.pinCount" in app_src)
    check_true("app.js Turnstile 토큰 전송", "turnstileToken" in app_src and "challenges.cloudflare.com/turnstile" in app_src)
    check_true("app.js 허니팟 전송", "upload-website" in app_src and "cf-website" in app_src)
    check_true("style.css 모바일 핀 34px 터치", re.search(r"@media \(max-width: 640px\)[\s\S]*?\.pin-dot \{ width: 34px; height: 34px;", style_css) is not None)
    check_true("style.css 팝오버 max-width 계산", "max-width: calc(100vw - 16px)" in style_css)

    # privacy / robots / sitemap / ads / headers
    check_true("privacy.html AdSense·Turnstile·쿠팡 파트너스 고지", all(x in privacy for x in ["AdSense", "Turnstile", "쿠팡 파트너스"]))
    check_true("privacy.html disclosure 문구", "이 사이트는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다." in privacy)
    check_true("privacy.html canonical", "https://room.1yeol.com/privacy.html" in privacy)
    robots = (ROOT / "public/robots.txt").read_text(encoding="utf-8")
    check_true("robots.txt /admin 차단", "Disallow: /admin" in robots)
    check_true("robots.txt sitemap", "Sitemap: https://room.1yeol.com/sitemap.xml" in robots)
    sitemap = (ROOT / "public/sitemap.xml").read_text(encoding="utf-8")
    check("sitemap URL 17개(홈+룸16)", sitemap.count("<url>"), 17)
    check_true("sitemap 홈 포함", "<loc>https://room.1yeol.com/</loc>" in sitemap)
    check_true("sitemap 룸 16 포함", all(f"https://room.1yeol.com/?room={i}" in sitemap for i in range(1, 17)))
    ads = (ROOT / "public/ads.txt").read_text(encoding="utf-8")
    check_true("ads.txt pub-3132562341790872", "google.com, pub-3132562341790872, DIRECT" in ads)
    headers = (ROOT / "public/_headers").read_text(encoding="utf-8")
    check_true("_headers assets 캐시", "/assets/*" in headers and "immutable" in headers)
    check_true("_headers admin noindex", "X-Robots-Tag: noindex" in headers)

    # wrangler
    check_true("wrangler.toml D1 binding DB", 'binding = "DB"' in wrangler)
    check_true("wrangler.toml database room-showroom-db", 'database_name = "room-showroom-db"' in wrangler)
    check_true("wrangler.toml ADMIN_USERNAME fly9496", 'ADMIN_USERNAME = "fly9496"' in wrangler)
    check_true("wrangler.toml 비밀번호·시크릿 없음", "ADMIN_PASSWORD =" not in wrangler and "COUPANG_SECRET_KEY =" not in wrangler and "TURNSTILE_SECRET_KEY =" not in wrangler and "COUPANG_ACCESS_KEY =" not in wrangler)
    check_true("pages_build_output_dir public", 'pages_build_output_dir = "public"' in wrangler)

    # admin
    check_true("admin.html noindex,nofollow", 'content="noindex,nofollow,noarchive,nosnippet"' in admin_html)
    check_true("admin.html 애드센스 미포함", "adsbygoogle" not in admin_html and "googlesyndication" not in admin_html)
    check_true("admin.html 아이디·비밀번호 입력", 'id="admin-username"' in admin_html and 'id="admin-password"' in admin_html and 'type="password"' in admin_html)
    check_true("admin.html 탭 3개", all(f'data-tab="{t}"' in admin_html for t in ["dashboard", "rooms", "comments"]))
    check_true("admin.html 통계·차트·TOP 컨테이너", all(x in admin_html for x in ['id="stat-cards"', 'id="trend-chart"', 'id="top-rooms"', 'id="top-pins"', 'id="admin-rooms"', 'id="admin-comments"']))
    check_true("admin.js 로그인·로그아웃 API", "/api/admin/login" in admin_js and "/api/admin/logout" in admin_js)
    check_true("admin.js 401 → 로그인 화면", "res.status === 401" in admin_js and "showLogin" in admin_js)
    check_true("admin.js 통계·관리 API", all(x in admin_js for x in ["/api/admin/overview", "/api/admin/rooms", "/api/admin/comments", "trend-col", "topRooms", "topPins"]))
    check_true("admin.js 숨김·복구·삭제 동작", all(k in admin_js for k in ['data-room-act="hide"', 'data-room-act="restore"', 'data-room-act="delete"', "data-comment-act", "'delete'", "DELETE"]))
    check_true("admin.css 존재", len(admin_css) > 2000 and ".login-card" in admin_css and ".stat-card" in admin_css and ".trend-bar" in admin_css)
    check_true("admin 정적 파일에 비밀번호 없음", "local-admin-test-pw" not in admin_js and "local-admin-test-pw" not in admin_html)

    # seed · 자산
    room_rows = [l for l in seed_sql.splitlines() if l.startswith("INSERT OR IGNORE INTO rooms")]
    pin_rows = [l for l in seed_sql.splitlines() if l.startswith("INSERT OR IGNORE INTO pins")]
    click_rows = [l for l in seed_sql.splitlines() if l.startswith("INSERT OR IGNORE INTO click_events")]
    like_rows = [l for l in seed_sql.splitlines() if l.startswith("INSERT OR IGNORE INTO likes")]
    comment_rows = [l for l in seed_sql.splitlines() if l.startswith("INSERT OR IGNORE INTO comments")]
    check("seed 공식 룸 16", len(room_rows), 16)
    check("seed 핀 78", len(pin_rows), 78)
    check("seed 클릭 이벤트 1764", len(click_rows), 1764)
    check("seed 좋아요 573", len(like_rows), 573)
    check("seed 댓글 36", len(comment_rows), 36)
    check_true("모든 공식 룸 'official'", all(", 'official', " in l for l in room_rows))
    images = sorted((ROOT / "public/assets/rooms").glob("room-*.webp"))
    check("룸 이미지 16장 로컬 번들", len(images), 16)
    check_true("룸 이미지 모두 20KB+", all(p.stat().st_size > 20000 for p in images), f"min {min(p.stat().st_size for p in images)//1024}KB")
    check_true("seed 이미지 경로 전부 존재", all((ROOT / "public" / f"/assets/rooms/room-{i:02d}.webp".lstrip("/")).exists() for i in range(1, 17)))
    check_true("og-image.png 존재", (ROOT / "public/og-image.png").exists() and (ROOT / "public/og-image.png").stat().st_size > 50000)
    check_true("seed.sql 금칙어 없음", "시발" not in seed_sql)

    print(f"\n{'='*52}\n총 {passes + len(fails)}건 — PASS {passes} / FAIL {len(fails)}")
    if fails:
        print("실패:", ", ".join(fails))
        sys.exit(1)


if __name__ == "__main__":
    main()
