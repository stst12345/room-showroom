#!/usr/bin/env python3
"""🛋️ 핀룸 실제 Chromium UI 종단 테스트 + 프리뷰 스크린샷.

실행:
    LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_ui.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import threading
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from local_server import create_server  # noqa: E402

SHOTS = ROOT / "screenshots"
PREVIEW_DIR = ROOT.parents[1] / "attachments" / "2026-12-18"
PREVIEW_ROOM = PREVIEW_DIR / "room-showroom-preview.png"
PREVIEW_ADMIN = PREVIEW_DIR / "room-admin-preview.png"
ADMIN_USER = "fly9496"
ADMIN_PW = "local-admin-test-pw"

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


AD_URL_MARKERS = (
    "googlesyndication.com",
    "doubleclick.net",
    "googleadservices.com",
    "adservice.google.com",
    "fundingchoicesmessages.google.com",
)


def block_requests(context):
    """광고·실제 쿠팡 요청 없이 결정적으로 테스트한다."""
    def handler(route):
        url = route.request.url
        if any(marker in url for marker in AD_URL_MARKERS):
            route.abort()
            return
        if "coupang.com" in url:
            route.fulfill(status=200, content_type="text/html; charset=utf-8",
                          body="<!doctype html><html><head><title>coupang stub</title></head><body><h1>coupang stub</h1></body></html>")
            return
        route.continue_()
    context.route("**/*", handler)


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=8) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def wait_toast(page, text, timeout=6000, sel=".toast, #admin-toast"):
    page.locator(sel, has_text=text).first.wait_for(timeout=timeout, state="visible")


def box_in_viewport(box, vw, vh, tol=1.5):
    return (box is not None and box["x"] >= -tol and box["y"] >= -tol
            and box["x"] + box["width"] <= vw + tol and box["y"] + box["height"] <= vh + tol)


def create_upload_png(path: pathlib.Path):
    img = Image.new("RGB", (1600, 1200), (236, 224, 208))
    px = img.load()
    for y in range(0, 1200, 4):
        for x in range(0, 1600, 4):
            px[x, y] = ((x * 255) // 1600, (y * 255) // 1200, 180)
    img.save(path, "PNG")


def main():
    SHOTS.mkdir(exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    tmp_png = ROOT / "tmp" / "ui-upload-test.png"
    tmp_png.parent.mkdir(exist_ok=True)
    create_upload_png(tmp_png)

    db = pathlib.Path(tempfile.mktemp(suffix=".db", prefix="room-ui-"))
    srv = create_server(0, db, fresh=True, turnstile_secret="", turnstile_site_key="",
                        admin_username=ADMIN_USER, admin_password=ADMIN_PW)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    errors: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ══════════════════════════ DESKTOP 1440 ══════════════════════════
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="ko-KR", timezone_id="Asia/Seoul")
            block_requests(ctx)
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base, wait_until="domcontentloaded")
            page.wait_for_function("document.querySelectorAll('.room-card').length === 16", timeout=12000)

            print("\n[1. 문서 · SEO · 첫 화면 (데스크톱 1440)]")
            check_true("제목에 핀룸", "핀룸" in page.title(), page.title())
            check("h1 1개", page.locator("h1").count(), 1)
            check("meta description 1개", page.locator('meta[name="description"]').count(), 1)
            check_true("meta description 내용", len(page.get_attribute('meta[name="description"]', "content") or "") > 30)
            check("canonical", page.get_attribute('link[rel="canonical"]', "href"), "https://room.1yeol.com/")
            check("og:image", page.get_attribute('meta[property="og:image"]', "content"), "https://room.1yeol.com/og-image.png")
            ld_types = page.evaluate("""() => {
              const out = [];
              document.querySelectorAll('script[type="application/ld+json"]').forEach(s => {
                const j = JSON.parse(s.textContent);
                (j['@graph'] || [j]).forEach(x => out.push(x['@type']));
              });
              return out;
            }""")
            check_true("JSON-LD WebSite·CollectionPage", "WebSite" in ld_types and "CollectionPage" in ld_types, str(ld_types))
            disclosure = "이 사이트는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
            check("상단 대가성 문구", page.locator("#top-disclosure").inner_text().strip(), disclosure)
            check("하단 대가성 문구", page.locator("#bottom-disclosure").inner_text().strip(), disclosure)
            check("카테고리 칩 7개", page.locator("#category-chips .chip").count(), 7)
            check("히어로 통계 4개", page.locator("#hero-stats .stat-pill").count(), 4)
            check_true("히어로 통계 룸 16", "16" in page.locator("#hero-stats").inner_text())
            check("피드 카드 16개", page.locator(".room-card").count(), 16)
            check("광고 슬롯 3개", page.locator(".ad-slot").count(), 3)
            slots = page.evaluate("() => Array.from(document.querySelectorAll('.ad-slot')).map(e => e.dataset.slot)")
            check("광고 슬롯 순서", slots, ["top", "mid", "bottom"])
            live_slots = page.evaluate("() => Array.from(document.querySelectorAll('.ad-slot .adsbygoogle')).map(e => e.dataset.adSlot)")
            check("피드 광고 ins 2개(상단·하단)", live_slots, ["6830285465", "5181006926"])
            check("중간 광고 ins는 숨김 뷰에서 대기", page.locator(".ad-slot.ad-mid .adsbygoogle").count(), 0)
            check_true("상단·하단 광고 활성화(ads-enabled)", page.locator(".ad-slot.ad-top.ads-enabled").count() == 1 and page.locator(".ad-slot.ad-bottom.ads-enabled").count() == 1)
            check_true("상단 placeholder 숨김(활성화)", not page.locator(".ad-slot.ad-top .ad-placeholder").is_visible())
            check("adsense 로더 스크립트 1개(테스트 차단)", page.locator('script[src*="googlesyndication"]').count(), 1)
            check("광고 로더 차단 시 adsbygoogle-status 0", page.evaluate("document.querySelectorAll('ins.adsbygoogle[data-adsbygoogle-status]').length"), 0)
            ad_display = page.evaluate("() => getComputedStyle(document.querySelector('.ad-slot.ad-top .adsbygoogle')).display")
            check("adsbygoogle 표시(enabled)", ad_display, "block")
            # 16장 이미지 실제 로드 확인
            loaded = page.evaluate("""async () => {
              const srcs = Array.from(document.querySelectorAll('.room-card img')).map(i => i.getAttribute('src'));
              const results = await Promise.all(srcs.map(s => new Promise(res => {
                const im = new Image(); im.onload = () => res(im.naturalWidth); im.onerror = () => res(0); im.src = s;
              })));
              return { count: results.length, allLoaded: results.every(w => w > 0), min: Math.min(...results) };
            }""")
            check("룸 사진 16장", loaded["count"], 16)
            check_true("룸 사진 16장 모두 실제 로드", loaded["allLoaded"], f"min width {loaded['min']}")
            check_true("룸 카드 핀 도트 존재", page.locator(".room-card .pin-dot").count() >= 70, str(page.locator(".room-card .pin-dot").count()))

            print("\n[2. 피드 + 핀 팝오버 (열기·닫기·가장자리 보정)]")
            first_card = page.locator(".room-card").first
            first_card.locator(".pin-dot").first.click()
            pop = page.locator("#pin-popover")
            pop.wait_for(state="visible", timeout=5000)
            check_true("팝오버 상품명 표시", len(pop.locator("#popover-name").inner_text()) > 1, pop.locator("#popover-name").inner_text())
            check_true("팝오버 브랜드/태그 표시", len(pop.locator("#popover-brand").inner_text()) > 1, pop.locator("#popover-brand").inner_text())
            check_true("팝오버 가격 표시(~원)", pop.locator("#popover-price").inner_text().endswith("원"), pop.locator("#popover-price").inner_text())
            check_true("팝오버 썸네일(이모지 타일)", len(pop.locator("#popover-thumb").inner_text().strip()) > 0 or pop.locator("#popover-thumb img").count() > 0)
            check_true("팝오버 CTA '쿠팡에서 보기 >'", "쿠팡에서 보기" in pop.locator("#popover-cta").inner_text() and ">" in pop.locator("#popover-cta").inner_text())
            check_true("팝오버 CTA href 쿠팡", (pop.locator("#popover-cta").get_attribute("href") or "").startswith("https://www.coupang.com/"))
            check_true("팝오버 CTA rel=sponsored", "sponsored" in (pop.locator("#popover-cta").get_attribute("rel") or ""))
            check("비슷한 무드 안내 문구", pop.locator(".similar-title").inner_text().strip(), "비슷한 무드의 추천 상품")
            check_true("비슷한 무드 추천 상품 1+", pop.locator(".similar-item").count() >= 1, str(pop.locator(".similar-item").count()))
            check_true("팝오버가 화면 안에 있음", box_in_viewport(pop.bounding_box(), 1440, 1000), str(pop.bounding_box()))
            check_true("팝오버 placement 지정(top/bottom)", pop.get_attribute("data-placement") in ("top", "bottom"), str(pop.get_attribute("data-placement")))
            check_true("핀 활성 표시", "active" in (first_card.locator(".pin-dot").first.get_attribute("class") or ""))
            # 비슷한 상품 클릭 → 다른 핀 팝오버로 전환
            old_name = pop.locator("#popover-name").inner_text()
            pop.locator(".similar-item").first.click()
            page.wait_for_function("document.querySelector('#popover-name').textContent.length > 0")
            new_name = pop.locator("#popover-name").inner_text()
            check_true("비슷한 상품 클릭 → 다른 핀 팝오버", new_name != old_name, f"{old_name} → {new_name}")
            # 닫기 버튼
            pop.locator("#popover-close").click()
            pop.wait_for(state="hidden", timeout=3000)
            check_true("닫기 버튼으로 팝오버 닫힘", pop.is_hidden())
            check("닫으면 active 해제", page.locator(".pin-dot.active").count(), 0)
            # ESC
            first_card.locator(".pin-dot").first.click()
            pop.wait_for(state="visible")
            page.keyboard.press("Escape")
            pop.wait_for(state="hidden", timeout=3000)
            check_true("Esc로 팝오버 닫힘", True)
            # 바깥 클릭
            first_card.locator(".pin-dot").first.click()
            pop.wait_for(state="visible")
            page.locator("h1").click()
            pop.wait_for(state="hidden", timeout=3000)
            check_true("바깥 클릭으로 팝오버 닫힘", True)
            # 오른쪽 가장자리 카드의 오른쪽 핀 → 팝오버 좌우 보정
            page.locator(".room-card").nth(3).scroll_into_view_if_needed()
            edge_dot = page.evaluate("""() => {
              const card = document.querySelectorAll('.room-card')[3];
              const dots = Array.from(card.querySelectorAll('.pin-dot'));
              dots.sort((a, b) => parseFloat(b.style.left) - parseFloat(a.style.left));
              return Array.from(card.querySelectorAll('.pin-dot')).indexOf(dots[0]);
            }""")
            page.locator(".room-card").nth(3).locator(".pin-dot").nth(edge_dot).click()
            pop.wait_for(state="visible")
            ebox = pop.bounding_box()
            check_true("가장자리 핀 팝오버 좌우 보정(화면 밖 X)", box_in_viewport(ebox, 1440, 1000), str(ebox))
            check_true("가장자리 팝오버 오른쪽 여백 유지", ebox["x"] + ebox["width"] <= 1440 and ebox["x"] >= 0, f"right={ebox['x'] + ebox['width']:.0f}")
            page.keyboard.press("Escape")

            print("\n[3. 룸 상세 + 핀 팝오버 + 좋아요]")
            first_title = first_card.locator(".card-title").inner_text()
            first_card.locator(".card-title").click()
            page.locator("#room-view").wait_for(state="visible", timeout=6000)
            page.wait_for_function("document.querySelector('#room-title').textContent.length > 0")
            check("룸 제목 일치", page.locator("#room-title").inner_text(), first_title)
            check_true("룸 상세 URL ?room=", "?room=" in page.url, page.url)
            check("h1 여전히 1개", page.locator("h1").count(), 1)
            check_true("룸 사진 로드", page.evaluate("() => { const i = document.querySelector('#room-image'); return i.complete && i.naturalWidth > 0; }"))
            room_pin_count = page.locator("#room-pins-layer .pin-dot").count()
            check_true("룸 상세 핀 도트 3개 이상", room_pin_count >= 3, str(room_pin_count))
            check("룸 상세 통계 '핀' 수 = 실제 핀 도트 수", page.locator("#room-pin-count").inner_text(), str(room_pin_count))
            check_true("룸 상세 통계 '핀' 0 아님", page.locator("#room-pin-count").inner_text() != "0", page.locator("#room-pin-count").inner_text())
            check_true("룸 상세 중간 인아티클 광고 visible", page.locator(".ad-slot.ad-mid").is_visible())
            check_true("중간 광고 활성화(ads-enabled)", page.locator(".ad-slot.ad-mid.ads-enabled").count() == 1 and not page.locator(".ad-slot.ad-mid .ad-placeholder").is_visible())
            check("룸 상세에서 중간 광고 ins 복원", page.evaluate("() => { const i=document.querySelector('.ad-slot.ad-mid .adsbygoogle'); return i ? i.dataset.adSlot : null; }"), "9805125139")
            check_true("룸 상세 핀 칩 수 = 핀 수", page.locator("#room-pin-chips .pin-chip").count() == room_pin_count)
            # 핀 도트 클릭 → 팝오버
            page.locator("#room-pins-layer .pin-dot").first.click()
            pop.wait_for(state="visible")
            check_true("룸 상세에서 팝오버 열림", pop.is_visible())
            check_true("룸 상세 팝오버 화면 안", box_in_viewport(pop.bounding_box(), 1440, 1000))
            pop.locator("#popover-close").click()
            # 핀 칩 클릭 → 팝오버
            page.locator("#room-pin-chips .pin-chip").nth(1).click()
            pop.wait_for(state="visible")
            check_true("핀 칩 클릭으로 팝오버 열림", pop.is_visible())
            page.keyboard.press("Escape")
            # 좋아요
            like_before = int(page.locator("#like-count").inner_text())
            page.locator("#like-btn").click()
            page.wait_for_function(f"document.querySelector('#like-count').textContent === '{like_before + 1}'", timeout=5000)
            check("좋아요 +1", int(page.locator("#like-count").inner_text()), like_before + 1)
            check_true("좋아요 버튼 liked 상태", "liked" in (page.locator("#like-btn").get_attribute("class") or ""))
            check("좋아요 aria-pressed", page.locator("#like-btn").get_attribute("aria-pressed"), "true")
            check("좋아요 ♥ 표시", page.locator("#like-btn .heart").inner_text(), "♥")
            check("좋아요 후에도 통계 핀 수 유지", page.locator("#room-pin-count").inner_text(), str(room_pin_count))
            page.locator("#like-btn").click()
            wait_toast(page, "이미 좋아요를 눌렀어요")
            check("중복 좋아요 수 유지", int(page.locator("#like-count").inner_text()), like_before + 1)

            print("\n[4. 댓글 작성 · 삭제(4자리 비번) · 신고]")
            c_before = page.locator("#comment-list .comment-item").count()
            check_true("시드 댓글 표시", c_before >= 2, str(c_before))
            page.fill("#cf-nick", "플레이테스터")
            page.fill("#cf-pw", "2468")
            page.fill("#cf-body", "핀 위치가 딱 맞네요! 저장해요")
            page.click("#cf-submit")
            page.wait_for_function(f"document.querySelectorAll('#comment-list .comment-item').length === {c_before + 1}", timeout=6000)
            check("댓글 추가", page.locator("#comment-list .comment-item").count(), c_before + 1)
            check_true("댓글 본문 표시", "핀 위치가 딱 맞네요! 저장해요" in page.locator("#comment-list .comment-item").first.inner_text())
            check("댓글 수 배지", page.locator("#comments-count").inner_text(), str(c_before + 1))
            # 잘못된 비번 삭제
            page.locator("#comment-list .comment-item").first.locator('[data-act="delete"]').click()
            inline = page.locator("#comment-list .comment-item").first.locator(".comment-inline")
            inline.locator("input").fill("0000")
            inline.locator("[data-delete-confirm]").click()
            wait_toast(page, "비밀번호가 맞지 않아요")
            check("잘못된 비번 삭제 차단", page.locator("#comment-list .comment-item").count(), c_before + 1)
            # 올바른 비번 삭제
            inline.locator("input").fill("2468")
            inline.locator("[data-delete-confirm]").click()
            wait_toast(page, "댓글을 삭제했어요")
            page.wait_for_function(f"document.querySelectorAll('#comment-list .comment-item').length === {c_before}", timeout=5000)
            check("올바른 비번 삭제", page.locator("#comment-list .comment-item").count(), c_before)
            # 신고
            page.locator("#comment-list .comment-item").first.locator('[data-act="report"]').click()
            inline2 = page.locator("#comment-list .comment-item").first.locator(".comment-inline")
            inline2.locator('[data-report-reason="spam"]').click()
            wait_toast(page, "신고를 접수했어요")
            check_true("댓글 신고 접수", True)

            print("\n[5. 쿠팡 CTA 클릭 → D1 클릭 기록 + 새 탭 이동]")
            room_id = int(page.evaluate("() => new URLSearchParams(location.search).get('room')"))
            room_before = get_json(f"{base}/api/rooms/{room_id}")[1]["room"]
            pin_before = room_before["pins"][0]
            page.locator("#room-pins-layer .pin-dot").first.click()
            pop.wait_for(state="visible")
            with page.expect_popup(timeout=8000) as popup_info:
                pop.locator("#popover-cta").click()
            popup = popup_info.value
            popup.wait_for_url("**coupang.com**", timeout=8000)
            check_true("새 탭 쿠팡 링크 이동", "coupang.com" in popup.url, popup.url[:80])
            check("새 탭 URL = 핀 쿠팡 링크", popup.url, pin_before["coupangUrl"])
            popup.close()
            page.wait_for_function(f"document.querySelector('#popover-clicks').textContent.includes('{pin_before['clicks'] + 1}')", timeout=6000)
            room_after = get_json(f"{base}/api/rooms/{room_id}")[1]["room"]
            check("D1 핀 클릭 +1", room_after["pins"][0]["clicks"], pin_before["clicks"] + 1)
            check("D1 룸 클릭 +1", room_after["clickCount"], room_before["clickCount"] + 1)
            check_true("팝오버 클릭 수 갱신", f"{pin_before['clicks'] + 1}번 클릭" in page.locator("#popover-clicks").inner_text(), page.locator("#popover-clicks").inner_text())
            page.keyboard.press("Escape")

            # 뒤로가기 → 피드
            page.locator("#back-btn").click()
            page.locator("#feed-view").wait_for(state="visible", timeout=4000)
            check_true("뒤로가기 시 ?room 제거", "?room=" not in page.url, page.url)

            print("\n[6. 내 방 올리기 (canvas WebP 압축 → 클릭 핀 → 게시)]")
            page.locator("#open-upload-feed").click()
            page.locator("#upload-modal").wait_for(state="visible")
            page.set_input_files("#upload-file", str(tmp_png))
            page.wait_for_function("() => { const i = document.querySelector('#upload-preview'); return !i.hidden && i.src.startsWith('data:image/webp'); }", timeout=15000)
            info = page.locator("#upload-file-info").inner_text()
            check_true("사진 자동 압축 안내", "자동 압축 완료" in info and "1280×960" in info, info)
            kb = page.evaluate("""() => {
              const b64 = document.querySelector('#upload-preview').src.split(',')[1];
              return Math.round(b64.length * 3 / 4 / 1024);
            }""")
            check_true("WebP 압축 용량 400KB 이하", kb <= 400, f"{kb}KB")
            stage_box = page.locator("#upload-stage").bounding_box()
            # 첫 핀: 스테이지 30%, 40% 지점 클릭
            page.mouse.click(stage_box["x"] + stage_box["width"] * 0.30, stage_box["y"] + stage_box["height"] * 0.40)
            page.locator("#upload-pending-dot").wait_for(state="visible", timeout=3000)
            check_true("사진 클릭 → + 핀 위치 표시", "핀 위치" in page.locator("#pin-editor-hint").inner_text(), page.locator("#pin-editor-hint").inner_text()[:40])
            # 쿠팡 상품 검색 (폴백) → 결과 클릭 → 폼 자동 채움
            page.fill("#pin-search", "소파")
            page.click("#pin-search-btn")
            page.locator("#pin-search-results .pin-result").first.wait_for(state="visible", timeout=6000)
            check_true("상품 검색 폴백 결과", page.locator("#pin-search-results .pin-result").count() >= 1, str(page.locator("#pin-search-results .pin-result").count()))
            check_true("폴백 안내 문구 표시", "예시 상품" in page.locator("#pin-search-results").inner_text())
            page.locator("#pin-search-results .pin-result").first.click()
            check_true("검색 결과 → 상품명 채움", len(page.input_value("#pin-name")) > 1, page.input_value("#pin-name"))
            check_true("검색 결과 → 가격 채움", len(page.input_value("#pin-price")) > 0, page.input_value("#pin-price"))
            check_true("검색 결과 → 쿠팡 URL 채움", page.input_value("#pin-url").startswith("https://www.coupang.com/"), page.input_value("#pin-url")[:40])
            page.click("#pin-add-btn")
            page.wait_for_function("document.querySelectorAll('#upload-pin-list .upload-pin-item').length === 1", timeout=4000)
            check("핀 1개 추가", page.locator("#upload-pin-list .upload-pin-item").count(), 1)
            check("업로드 스테이지 핀 도트 1개", page.locator("#upload-pins-layer .upload-pin-dot").count(), 1)
            # 두 번째 핀: 직접 입력 (70%, 60%)
            page.mouse.click(stage_box["x"] + stage_box["width"] * 0.70, stage_box["y"] + stage_box["height"] * 0.60)
            page.locator("#upload-pending-dot").wait_for(state="visible")
            page.fill("#pin-name", "테스트 LED 스탠드")
            page.fill("#pin-brand", "테스트브랜드")
            page.fill("#pin-price", "29900")
            page.fill("#pin-url", "https://www.coupang.com/vp/products/987654321")
            page.fill("#pin-emoji", "💡")
            page.click("#pin-add-btn")
            page.wait_for_function("document.querySelectorAll('#upload-pin-list .upload-pin-item').length === 2", timeout=4000)
            check("핀 2개 추가(직접 입력)", page.locator("#upload-pin-list .upload-pin-item").count(), 2)
            # 잘못된 URL은 거부
            page.mouse.click(stage_box["x"] + stage_box["width"] * 0.5, stage_box["y"] + stage_box["height"] * 0.5)
            page.fill("#pin-name", "잘못된 URL 상품")
            page.fill("#pin-price", "1000")
            page.fill("#pin-url", "https://example.com/item/1")
            page.click("#pin-add-btn")
            check_true("비쿠팡 URL 핀 추가 거부", "쿠팡 URL" in page.locator("#pin-editor-hint").inner_text(), page.locator("#pin-editor-hint").inner_text())
            check("핀 수 유지 2", page.locator("#upload-pin-list .upload-pin-item").count(), 2)
            # 룸 정보 입력 후 게시
            page.fill("#upload-title-input", "내 자취방 테스트 코너")
            page.select_option("#upload-category", "desk")
            page.fill("#upload-nick", "테스트유저")
            page.fill("#upload-pw", "1357")
            page.fill("#upload-desc", "테스트용 업로드 룸입니다")
            page.click("#upload-submit")
            page.wait_for_function("document.querySelector('#upload-modal').hidden === true", timeout=12000)
            page.locator("#room-view").wait_for(state="visible", timeout=6000)
            page.wait_for_function("document.querySelector('#room-title').textContent === '내 자취방 테스트 코너'", timeout=6000)
            check("업로드 후 룸 상세 열림", page.locator("#room-title").inner_text(), "내 자취방 테스트 코너")
            check_true("유저 룸 배지", "유저가 올린 룸" in page.locator("#room-type").inner_text(), page.locator("#room-type").inner_text())
            check("유저 룸 핀 도트 2개", page.locator("#room-pins-layer .pin-dot").count(), 2)
            check_true("유저 룸 이미지 /api/rooms/:id/image", "/api/rooms/" in page.locator("#room-image").get_attribute("src"))
            page.wait_for_function("() => { const i = document.querySelector('#room-image'); return i.complete && i.naturalWidth > 0; }", timeout=6000)
            check_true("유저 룸 이미지 실제 로드", page.evaluate("() => document.querySelector('#room-image').naturalWidth") > 0)
            check_true("유저 룸 핀 칩에 직접 입력 상품", "테스트 LED 스탠드" in page.locator("#room-pin-chips").inner_text())
            new_room_id = int(page.evaluate("() => new URLSearchParams(location.search).get('room')"))
            check("새 유저 룸 id 17", new_room_id, 17)
            s_img, hdr = None, None
            with urllib.request.urlopen(f"{base}/api/rooms/{new_room_id}/image", timeout=8) as resp:
                s_img = resp.status
                hdr = resp.headers.get("Content-Type")
                img_bytes = resp.read()
            check("유저 이미지 200", s_img, 200)
            check("유저 이미지 Content-Type webp", hdr, "image/webp")
            check_true("유저 이미지 WebP 매직", img_bytes[:4] == b"RIFF" and img_bytes[8:12] == b"WEBP", f"{len(img_bytes)//1024}KB")
            # 업로드한 유저 룸에 좋아요 + 댓글 (관리 테스트용 데이터)
            page.locator("#like-btn").click()
            page.wait_for_function("document.querySelector('#like-count').textContent === '1'", timeout=5000)
            page.fill("#cf-nick", "댓글테스터")
            page.fill("#cf-pw", "9999")
            page.fill("#cf-body", "유저 룸 첫 댓글이에요")
            page.click("#cf-submit")
            page.wait_for_function("document.querySelectorAll('#comment-list .comment-item').length === 1", timeout=6000)
            # 피드로 돌아가면 17개
            page.locator("#back-btn").click()
            page.wait_for_function("document.querySelectorAll('.room-card').length === 17", timeout=8000)
            check("피드 17개(유저 룸 포함)", page.locator(".room-card").count(), 17)
            user_card = page.locator(".room-card", has_text="내 자취방 테스트 코너")
            check("유저 룸 카드 노출", user_card.count(), 1)
            check_true("유저 룸 카드 '유저 룸' 배지", "유저 룸" in user_card.inner_text())
            check_true("유저 룸 카드 이미지 로드", user_card.locator("img").evaluate("i => i.complete && i.naturalWidth > 0"))

            print("\n[7. 프리뷰 스크린샷 — 룸 + 핀 팝오버]")
            page.goto(base + "?room=1", wait_until="domcontentloaded")
            page.locator("#room-view").wait_for(state="visible", timeout=8000)
            page.wait_for_function("() => { const i = document.querySelector('#room-image'); return i.complete && i.naturalWidth > 0; }", timeout=8000)
            page.wait_for_timeout(300)
            # 소파 핀(2번째 핀) 팝오버 열기
            page.locator("#room-pins-layer .pin-dot").nth(1).click()
            pop.wait_for(state="visible")
            page.wait_for_timeout(400)
            page.screenshot(path=str(PREVIEW_ROOM), full_page=False)
            page.screenshot(path=str(SHOTS / "01-desktop-room-popover.png"), full_page=False)
            check_true("프리뷰 room-showroom-preview.png 저장", PREVIEW_ROOM.exists() and PREVIEW_ROOM.stat().st_size > 30000, f"{PREVIEW_ROOM.stat().st_size//1024}KB")
            page.keyboard.press("Escape")

            # ══════════════════════════ ADMIN UI ══════════════════════════
            print("\n[8. /admin 로그인 · 통계 대시보드]")
            admin = ctx.new_page()
            admin.on("pageerror", lambda e: errors.append("admin: " + str(e)))
            admin.goto(base + "/admin", wait_until="domcontentloaded")
            admin.locator("#login-view").wait_for(state="visible", timeout=6000)
            check_true("관리자 noindex meta", 'noindex,nofollow,noarchive,nosnippet' in (admin.get_attribute('meta[name="robots"]', "content") or ""))
            admin.fill("#admin-username", ADMIN_USER)
            admin.fill("#admin-password", "wrong-password")
            admin.click("#login-btn")
            admin.locator("#login-error").wait_for(state="visible", timeout=5000)
            check_true("틀린 비번 로그인 오류", "맞지 않아요" in admin.locator("#login-error").inner_text(), admin.locator("#login-error").inner_text())
            admin.fill("#admin-password", ADMIN_PW)
            admin.click("#login-btn")
            admin.locator("#app-view").wait_for(state="visible", timeout=6000)
            admin.wait_for_function("document.querySelectorAll('#stat-cards .stat-card').length === 8", timeout=6000)
            check("통계 카드 8개", admin.locator("#stat-cards .stat-card").count(), 8)
            api_stats = admin.evaluate("() => fetch('/api/admin/overview').then(r => r.json())")
            st = api_stats["stats"]
            cards_text = admin.locator("#stat-cards").inner_text()
            check_true("총 룸 17 (공식 16·유저 1) 표시", f"{st['roomCount']}" in cards_text and f"공식 {st['officialRoomCount']} · 유저 {st['userRoomCount']}" in cards_text, f"room {st['roomCount']}")
            check("API 총 룸 17", st["roomCount"], 17)
            check("API 공식 16 / 유저 1", (st["officialRoomCount"], st["userRoomCount"]), (16, 1))
            check("API 총 핀 80", st["pinCount"], 80)
            check("API 누적 클릭 1765", st["totalClicks"], 1765)
            check_true("대시보드 누적 클릭 표시", f"{st['totalClicks']:,}" in cards_text, str(st["totalClicks"]))
            check_true("대시보드 오늘 클릭 표시", f"{st['todayClicks']:,}" in cards_text and st["todayClicks"] > 424, f"today={st['todayClicks']}")
            check_true("대시보드 좋아요·댓글 표시", f"{st['likeCount']:,}" in cards_text and f"{st['commentCount']:,}" in cards_text)
            # 7일 클릭 추이 차트
            cols = admin.locator("#trend-chart .trend-col")
            check("7일 추이 컬럼 7개", cols.count(), 7)
            trend_dates = admin.evaluate("() => Array.from(document.querySelectorAll('#trend-chart .trend-col')).map(c => c.dataset.date)")
            check("추이 마지막 = 오늘", trend_dates[-1], api_stats["trend"][-1]["date"])
            check("추이 일자 연속 7일", len(set(trend_dates)), 7)
            trend_sum = admin.evaluate("() => Array.from(document.querySelectorAll('#trend-chart .trend-col')).reduce((n, c) => n + Number(c.dataset.clicks), 0)")
            check("추이 합계 = API 7일 클릭", trend_sum, st["weekClicks"])
            heights = admin.evaluate("() => Array.from(document.querySelectorAll('#trend-chart .trend-bar')).map(b => b.style.height)")
            check_true("추이 막대 높이 스타일 7개", len(heights) == 7 and all(h.endswith('%') for h in heights), str(heights[:3]))
            check_true("오늘 막대 강조", "is-today" in (cols.last.get_attribute("class") or ""))
            # 인기 룸 TOP 10 / 클릭 많은 상품 핀 TOP 10
            check("인기 룸 TOP 10 행 10개", admin.locator("#top-rooms .rank-row").count(), 10)
            check("클릭 많은 상품 핀 TOP 10 행 10개", admin.locator("#top-pins .rank-row").count(), 10)
            top_room_first = admin.locator("#top-rooms .rank-row").first.inner_text()
            check_true("인기 룸 1위 제목", api_stats["topRooms"][0]["title"] in top_room_first, top_room_first.replace("\n", " ")[:60])
            top_pin_first = admin.locator("#top-pins .rank-row").first.inner_text()
            check_true("클릭 핀 1위 상품명", api_stats["topPins"][0]["productName"] in top_pin_first, top_pin_first.replace("\n", " ")[:60])
            check_true("클릭 핀 1위 방 제목", api_stats["topPins"][0]["roomTitle"] in top_pin_first)
            check("클릭 핀 1위 클릭수", api_stats["topPins"][0]["clicks"], 58)
            check_true("핀 TOP에 방·상품·클릭수 모두", all(len(r.inner_text()) > 10 for r in admin.locator("#top-pins .rank-row").all()))
            admin.locator("#admin-toast").wait_for(state="hidden", timeout=5000)  # 로그인 토스트가 사라진 뒤 캡처
            admin.screenshot(path=str(PREVIEW_ADMIN), full_page=False)
            admin.screenshot(path=str(SHOTS / "02-admin-dashboard.png"), full_page=False)
            check_true("프리뷰 room-admin-preview.png 저장", PREVIEW_ADMIN.exists() and PREVIEW_ADMIN.stat().st_size > 30000, f"{PREVIEW_ADMIN.stat().st_size//1024}KB")

            print("\n[9. /admin 관리 탭 — 유저 룸 · 댓글 숨김/복구/삭제]")
            admin.locator('[data-tab="rooms"]').click()
            admin.locator("#tab-rooms").wait_for(state="visible")
            admin.wait_for_function("document.querySelectorAll('#admin-rooms .admin-item').length === 17", timeout=6000)
            check("관리 룸 목록 17개", admin.locator("#admin-rooms .admin-item").count(), 17)
            admin.locator('#room-type-chips .chip[data-type="user"]').click()
            admin.wait_for_function("document.querySelectorAll('#admin-rooms .admin-item').length === 1", timeout=5000)
            check("유저 룸 필터 1개", admin.locator("#admin-rooms .admin-item").count(), 1)
            check_true("유저 룸 제목 표시", "내 자취방 테스트 코너" in admin.locator("#admin-rooms .admin-item").inner_text())
            admin.locator('#admin-rooms [data-room-act="hide"]').click()
            wait_toast(admin, "숨겼어요", sel="#admin-toast")
            admin.wait_for_function("document.querySelectorAll('#admin-rooms .admin-item.is-hidden').length === 1", timeout=5000)
            check_true("유저 룸 숨김 배지", "숨김" in admin.locator("#admin-rooms .admin-item").inner_text())
            try:
                get_json(f"{base}/api/rooms/{new_room_id}")
                hidden_public = 200
            except urllib.error.HTTPError as e:
                hidden_public = e.code
            check("숨긴 유저 룸 공개 API 404", hidden_public, 404)
            admin.locator('#admin-rooms [data-room-act="restore"]').click()
            wait_toast(admin, "다시 공개했어요", sel="#admin-toast")
            admin.wait_for_function("document.querySelectorAll('#admin-rooms .admin-item.is-active').length === 1", timeout=5000)
            check_true("유저 룸 복구", "공개" in admin.locator("#admin-rooms .admin-item").inner_text())
            # 삭제 (confirm 대화상자 수락)
            admin.once("dialog", lambda d: d.accept())
            admin.locator('#admin-rooms [data-room-act="delete"]').click()
            wait_toast(admin, "삭제했어요", sel="#admin-toast")
            admin.wait_for_function("document.querySelectorAll('#admin-rooms .admin-item.is-deleted').length === 1", timeout=5000)
            check_true("유저 룸 삭제", "삭제" in admin.locator("#admin-rooms .admin-item").inner_text())
            try:
                get_json(f"{base}/api/rooms/{new_room_id}")
                deleted_public = 200
            except urllib.error.HTTPError as e:
                deleted_public = e.code
            check("삭제 유저 룸 공개 API 404", deleted_public, 404)

            admin.locator('[data-tab="comments"]').click()
            admin.locator("#tab-comments").wait_for(state="visible")
            admin.wait_for_function("document.querySelectorAll('#admin-comments .admin-item').length >= 37", timeout=6000)
            c_total = admin.locator("#admin-comments .admin-item").count()
            check_true("관리 댓글 목록 37개(시드 36+유저 룸 댓글 1)", c_total == 37, str(c_total))
            first_cmt = admin.locator("#admin-comments .admin-item").first
            target_cmt_id = int(first_cmt.get_attribute("data-comment-id"))
            first_cmt.locator('[data-comment-act="hide"]').click()
            wait_toast(admin, "댓글을 숨겼어요", sel="#admin-toast")
            admin.wait_for_function(f"document.querySelector('#admin-comments .admin-item[data-comment-id=\"{target_cmt_id}\"]').classList.contains('is-hidden')", timeout=5000)
            hidden_state = admin.evaluate("""async (cid) => {
              const items = Array.from(document.querySelectorAll('#admin-comments .admin-item'));
              return items.find(i => Number(i.dataset.commentId) === cid).innerText;
            }""", target_cmt_id)
            check_true("댓글 숨김 배지", "숨김" in hidden_state)
            admin.locator('#comment-status-chips .chip[data-status="hidden"]').click()
            admin.wait_for_function("document.querySelectorAll('#admin-comments .admin-item').length === 1", timeout=5000)
            check("숨김 댓글 필터 1개", admin.locator("#admin-comments .admin-item").count(), 1)
            admin.locator('#admin-comments [data-comment-act="restore"]').click()
            wait_toast(admin, "다시 공개했어요", sel="#admin-toast")
            admin.wait_for_function("document.querySelectorAll('#admin-comments .admin-item').length === 0", timeout=5000)
            check("복구 후 숨김 필터 0개", admin.locator("#admin-comments .admin-item").count(), 0)
            admin.locator('#comment-status-chips .chip[data-status="all"]').click()
            admin.wait_for_function(f"document.querySelectorAll('#admin-comments .admin-item').length === {c_total}", timeout=5000)
            admin.once("dialog", lambda d: d.accept())
            admin.locator(f'#admin-comments .admin-item[data-comment-id="{target_cmt_id}"] [data-comment-act="delete"]').click()
            wait_toast(admin, "댓글을 삭제했어요", sel="#admin-toast")
            admin.wait_for_function(f"document.querySelectorAll('#admin-comments .admin-item').length === {c_total - 1}", timeout=5000)
            check("댓글 삭제 후 36개", admin.locator("#admin-comments .admin-item").count(), c_total - 1)
            # 로그아웃
            admin.locator("#logout-btn").click()
            admin.locator("#login-view").wait_for(state="visible", timeout=5000)
            check_true("로그아웃 → 로그인 화면", admin.locator("#login-view").is_visible())
            admin.close()

            # ══════════════════════════ MOBILE 390 ══════════════════════════
            print("\n[10. 모바일 390×844 — 핀 터치·팝오버·가로 넘침]")
            mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                                       has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul")
            block_requests(mctx)
            mpage = mctx.new_page()
            mpage.on("pageerror", lambda e: errors.append("mobile: " + str(e)))
            mpage.goto(base, wait_until="domcontentloaded")
            mpage.wait_for_function("document.querySelectorAll('.room-card').length === 16", timeout=10000)
            check_true("모바일 가로 넘침 없음(피드)", mpage.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"),
                       str(mpage.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")))
            mdot = mpage.locator(".room-card").first.locator(".pin-dot").first
            mbox = mdot.bounding_box()
            check_true("모바일 핀 터치 크기 34px 이상", mbox["width"] >= 34 and mbox["height"] >= 34, f"{mbox['width']:.0f}x{mbox['height']:.0f}")
            mdot.tap()
            mpop = mpage.locator("#pin-popover")
            mpop.wait_for(state="visible", timeout=5000)
            mpage.wait_for_timeout(250)  # popIn 애니메이션 종료 후 측정
            m_pop_box = mpop.bounding_box()
            check_true("모바일 팝오버 화면 안", box_in_viewport(m_pop_box, 390, 844), str(m_pop_box))
            check_true("모바일 팝오버 폭 390 이하", m_pop_box["width"] <= 390, f"{m_pop_box['width']:.0f}")
            check_true("모바일 팝오버 닫기 버튼 36px", mpop.locator("#popover-close").bounding_box()["width"] >= 36)
            mpop.locator("#popover-close").tap()
            mpop.wait_for(state="hidden", timeout=3000)
            check_true("모바일 닫기 버튼 탭 동작", mpop.is_hidden())
            # 모바일 룸 상세 + 핀 탭
            mpage.locator(".room-card").first.locator(".card-title").tap()
            mpage.locator("#room-view").wait_for(state="visible", timeout=6000)
            mpage.wait_for_function("document.querySelector('#room-title').textContent.length > 0")
            check("모바일 룸 상세 통계 '핀' 수 = 실제 핀 도트 수", mpage.locator("#room-pin-count").inner_text(), str(mpage.locator("#room-pins-layer .pin-dot").count()))
            check_true("모바일 룸 상세 가로 넘침 없음", mpage.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"),
                       str(mpage.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")))
            mpage.locator("#room-pins-layer .pin-dot").first.tap()
            mpop.wait_for(state="visible", timeout=5000)
            m_box2 = mpop.bounding_box()
            check_true("모바일 룸 상세 팝오버 화면 안", box_in_viewport(m_box2, 390, 844), str(m_box2))
            check_true("모바일 팝오버 CTA 보임", mpop.locator("#popover-cta").is_visible())
            mpage.locator("#room-desc").tap()
            mpop.wait_for(state="hidden", timeout=3000)
            check_true("모바일 바깥 탭으로 닫힘", mpop.is_hidden())
            # 모바일 댓글 폼·좋아요
            check_true("모바일 좋아요 버튼 보임", mpage.locator("#like-btn").is_visible())
            mpage.locator("#comment-form").scroll_into_view_if_needed()
            mpage.fill("#cf-nick", "모바일러")
            mpage.fill("#cf-pw", "7777")
            mpage.fill("#cf-body", "모바일에서 댓글 씁니다")
            mpage.locator("#cf-submit").tap()
            mpage.wait_for_function("document.querySelector('#comment-list').textContent.includes('모바일에서 댓글 씁니다')", timeout=6000)
            check_true("모바일 댓글 작성", "모바일에서 댓글 씁니다" in mpage.locator("#comment-list").inner_text())
            mpage.screenshot(path=str(SHOTS / "03-mobile-room.png"), full_page=False)
            # 모바일 내 방 올리기 모달
            mpage.locator("#back-btn").tap()
            mpage.locator("#feed-view").wait_for(state="visible", timeout=4000)
            mpage.locator("#open-upload-feed").tap()
            mpage.locator("#upload-modal").wait_for(state="visible")
            check_true("모바일 업로드 모달 가로 넘침 없음", mpage.evaluate("() => document.querySelector('#upload-modal .modal-panel').scrollWidth <= window.innerWidth + 1"),
                       str(mpage.evaluate("() => [document.querySelector('#upload-modal .modal-panel').scrollWidth, window.innerWidth]")))
            mpage.locator("#upload-modal .modal-close").tap()
            mctx.close()

            print("\n[11. JS 페이지 오류 없음]")
            check_true("pageerror 0건", len(errors) == 0, "; ".join(errors[:3]))

            ctx.close()
            browser.close()
    finally:
        srv.shutdown()
        try:
            tmp_png.unlink()
        except OSError:
            pass

    print(f"\n{'='*52}\n총 {passes + len(fails)}건 — PASS {passes} / FAIL {len(fails)}")
    if fails:
        print("실패:", ", ".join(fails))
        sys.exit(1)


if __name__ == "__main__":
    main()
