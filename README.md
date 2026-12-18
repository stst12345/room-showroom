# 🛋️ 핀룸 (room.1yeol.com) — 인테리어 `+` 핀 쇼룸

오늘의집 `+` 핀 인터랙션에서 착안한 **인테리어 사진 핀 쇼룸 + 쿠팡 파트너스 + 애드센스(3슬롯 placeholder)** 웹서비스.
사진 위 파란 `+` 를 누르면 상품 카드 팝오버가 뜨고, `쿠팡에서 보기 >` 클릭 시 D1에 클릭 이벤트를 기록한 뒤 쿠팡 링크로 이동한다.

> 현재 상태: **라이브 배포 완료 (2026-12-18)** — https://room.1yeol.com · GitHub `stst12345/room-showroom` · Cloudflare Pages `room-showroom` · D1 `room-showroom-db` · Turnstile · 쿠팡 파트너스 OPEN API · 애드센스 3슬롯 · 서치콘솔 제출. 상세: `work/deploy-log-2026-12-18-room-showroom.md`

## 폴더 구조

```
work/room-showroom/
├─ functions/api/[[path]].js   # Cloudflare Pages Functions API (D1, HMAC 관리자 세션, 쿠팡 파트너스 API)
├─ public/
│  ├─ index.html / style.css / app.js      # 피드 · 룸 상세 · + 핀 팝오버 · 내 방 올리기 · 댓글
│  ├─ admin.html / admin.css / admin.js    # /admin 통계 대시보드 · 룸/댓글 관리
│  ├─ privacy.html · robots.txt · sitemap.xml · ads.txt · og-image.png · _headers
│  └─ assets/rooms/room-01.webp … room-16.webp   # 시드 룸 사진 16장(AI 생성, 로컬 번들)
├─ local_server.py             # 로컬 D1/SQLite 에뮬레이션 + API 서버 (Functions와 동일 계약)
├─ schema.sql                  # D1 스키마
├─ seed.sql                    # 시드 (공식 룸 16 · 핀 78 · 클릭 1,764 · 좋아요 573 · 댓글 36)
├─ tools/build_seed.py         # 시드 빌더 (python3 tools/build_seed.py)
├─ tools/make_og.py            # og-image.png 생성
├─ tests/test_api.py           # API 단위 + 왕복 + 쿠팡 연동 스텁 서버 (183건)
├─ tests/test_functions_js.py  # QuickJS JS 문법·헬퍼·정적 패리티 (183건)
├─ tests/test_ui.py            # Playwright Chromium UI 1440/390 (149건) + 프리뷰 캡처
├─ wrangler.toml               # Pages / D1 바인딩 / vars (database_id는 배포 시 교체)
└─ screenshots/                # 테스트 스크린샷
```

## 로컬 실행

```bash
cd work/room-showroom
python3 local_server.py --port 8788 --fresh
# http://127.0.0.1:8788         (피드)
# http://127.0.0.1:8788/admin   (관리자 — ADMIN_USERNAME/ADMIN_PASSWORD 환경변수 설정 필요)
# 로컬 수동 확인 예:
#   ADMIN_USERNAME=fly9496 ADMIN_PASSWORD=local-admin-test-pw python3 local_server.py --port 8788 --fresh
```

로컬에서 `TURNSTILE_SECRET_KEY` 환경변수가 있으면 Turnstile 검증이 켜진다(테스트는 `turnstile_secret=""`로 끄고 실행).
`COUPANG_ACCESS_KEY`·`COUPANG_SECRET_KEY` 가 없으면 `/api/coupang-search` 는 내장 폴백 카탈로그를 반환한다.

## 테스트

```bash
python3 tests/test_api.py
python3 tests/test_functions_js.py
LD_LIBRARY_PATH=/workspace/.libs/usr/lib/x86_64-linux-gnu python3 tests/test_ui.py
```

- `test_api.py` (183 PASS): 시드 검증, 룸/핀/클릭/좋아요/댓글/신고/업로드 검증, 관리자 인증·통계·숨김/복구/삭제,
  쿠팡 파트너스 **HMAC 서명·딥링크·7일 캐시**(로컬 스텁 서버로 실제 요청 헤더/서명 검증), 실패 시 폴백.
- `test_functions_js.py` (183 PASS): QuickJS 문법 검사, Functions 헬퍼(검증·쿠팡 서명 메시지·폴백·KST 날짜),
  로컬 서버↔Functions 라우트 패리티, SEO·광고 placeholder·접근성 요소 정적 검사.
- `test_ui.py` (149 PASS): 데스크톱 1440 + 모바일 390 — 피드 16개·이미지 16장 실제 로드, `+` 핀 팝오버(열기/닫기/Esc/바깥 클릭/가장자리 보정),
  비슷한 무드 추천, 룸 상세, 좋아요, 댓글 작성·4자리 비번 삭제·신고, 쿠팡 CTA 클릭 → D1 클릭 기록 + 새 탭 이동,
  내 방 업로드(canvas WebP 압축 → 클릭 핀 → 검색/직접 입력 → 게시 → 17번 룸), `/admin` 로그인·통계·차트·TOP10·룸/댓글 관리, 모바일 가로 넘침/터치 크기.

프리뷰 캡처(테스트가 저장):
`attachments/2026-12-18/room-showroom-preview.png`, `attachments/2026-12-18/room-admin-preview.png`

## API 요약

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/health`, `/api/config` | 상태 · 설정(turnstile, adsense enabled:true slots 3개, categories, coupangConfigured) |
| GET | `/api/rooms?category=&sort=&limit=` | 활성 룸 목록 + 핀 + 통계 |
| GET | `/api/rooms/:id` | 룸 상세(댓글 포함) |
| GET | `/api/rooms/:id/image` | 유저 업로드 사진(D1 base64 → WebP/JPEG/PNG) |
| GET | `/api/coupang-search?q=&limit=` | 쿠팡 파트너스 상품 검색 + 딥링크 + D1 7일 캐시(키 미설정 시 폴백) |
| POST | `/api/rooms` | 유저 룸 업로드 (닉네임·4자리 비번·Turnstile·이미지 data URL·핀 1~8개) |
| POST | `/api/rooms/:id/like` | 좋아요(방문자 1회) |
| POST | `/api/rooms/:id/comments` | 한줄 댓글 (Turnstile) |
| DELETE | `/api/comments/:id` | 댓글 삭제 (4자리 비번) |
| POST | `/api/comments/:id/report` | 댓글 신고 |
| POST | `/api/pins/:id/click` | 핀 클릭 기록(날짜·룸·핀) → `clickUrl` 반환 |
| POST | `/api/admin/login` · `logout` | HMAC 서명 HttpOnly(`room_admin`, SameSite=Strict) 쿠키 |
| GET | `/api/admin/overview` | 통계: 총 룸(공식/유저)·핀·누적/오늘/7일 클릭·좋아요·댓글, 7일 추이, 인기 룸 TOP10, 클릭 핀 TOP10 |
| GET/POST/DELETE | `/api/admin/rooms`, `/:id/hide|restore`, `/:id` | 유저 룸 숨김/복구/삭제 |
| GET/POST/DELETE | `/api/admin/comments`, `/:id/hide|restore`, `/:id` | 댓글 숨김/복구/삭제 |

### 쿠팡 파트너스 연동 메모
- 서명: `Authorization: CEA algorithm=HmacSHA256, access-key=..., signed-date=yyMMdd'T'HHmmss'Z', signature=HMAC_SHA256(secret, signedDate + method + path + query)` — `?` 구분자는 넣지 않는다(실 API가 `Invalid signature`로 거부). 응답 `rCode`는 문자열 `"0"`이 정상.
- 검색: `GET https://api-gateway.coupang.com/v2/providers/affiliate_open_api/apis/openapi/v1/products/search?keyword=&limit=`
- 딥링크: `POST .../openapi/v1/deeplink {"coupangUrls":[...]}` → `shortenUrl`을 핀 링크로 사용
- 결과는 D1 `coupang_cache`에 7일 캐싱, 실패/키 미설정 시 폴백 카탈로그(쿠팡 검색 URL) 반환
- 시드 핀의 `coupang_url`은 실제 쿠팡 검색 URL이며, 키를 설정하면 유저가 검색해 추가하는 핀은 파트너스 딥링크가 된다.

## 광고·SEO
- 애드센스 3슬롯은 **실슬롯**이다(`ADSENSE_ENABLED = true`): 상단 `6830285465`(`room_상단_디스플레이`) · 중간 인아티클 `9805125139`(`room_중간_인아티클`) · 하단 멀티플렉스 `5181006926`(`room_하단_멀티플렉스`). `public/index.html`의 `<ins>` 3곳과 정적 `adsbygoogle.js` 로더, `functions/api/[[path]].js`·`local_server.py`의 `/api/config`가 같은 ID를 돌려준다.
- `public/app.js`의 `activateAd`가 화면에 보이는 슬롯을 활성화하고 `push({})`한다. 숨겨진 뷰(룸 상세)의 중간 `<ins>`는 피드에서 `parkAdIns`로 잠시 떼어 두고 상세를 열 때 복원한다(adsbygoogle.push는 DOM 순서상 다음 미처리 ins를 처리하므로 순서 정렬).
- 위치: 상단 디스플레이(헤더 아래) · 룸 상세 아래 중간 인아티클 · 하단 멀티플렉스(푸터 위) — 모두 사진 바깥이며 팝오버(z-index 120)와 겹치지 않는다.
- 대가성 문구: 상단 바 + 하단 푸터에 `이 사이트는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.` 표시.
- `<h1>` 1개, meta/OG/Twitter/JSON-LD, canonical, `sitemap.xml`(홈 + 룸 16), `robots.txt`(/admin 차단), `ads.txt`(pub-3132562341790872), `privacy.html`.

## 배포 절차 (2026-12-18 완료)
1. GitHub `stst12345`에 공개 저장소 `room-showroom` 생성·푸시.
2. Cloudflare: `room-showroom-db` D1 생성 → `database_id` `55a1ff25-0636-4849-8fe1-a6f588f468f8` 반영, `schema.sql`·`seed.sql` 원격 적용.
3. room.1yeol.com 전용 Turnstile 위젯 발급(사이트키 `0x4AAAAAAG1pyB0jbIA6NuI2`).
4. Pages 프로젝트 `room-showroom` 연결(출력 `public`), production secrets `ADMIN_PASSWORD`·`TURNSTILE_SECRET_KEY`·`COUPANG_ACCESS_KEY`·`COUPANG_SECRET_KEY` 등록.
5. 커스텀 도메인 `room.1yeol.com` + DNS CNAME → `room-showroom.pages.dev` (프록시 켜짐) → HTTP 200·SSL active.
6. 애드센스 3슬롯 반영·라이브 검증 → 서치콘솔 sitemap 제출·색인 요청.

## 라이선스·출처 메모
- 시드 룸 사진 16장은 `images` 명령으로 생성한 AI 이미지로 로컬 번들(`public/assets/rooms/*.webp`, 각 42~262KB)이다.
- 시드 상품 썸네일은 외부 이미지 의존 없이 이모지 타일로 표시하며, 쿠팡 검색 API 결과에는 실제 상품 이미지 URL(`productImage`)을 사용한다.
