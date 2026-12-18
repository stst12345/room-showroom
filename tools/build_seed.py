#!/usr/bin/env python3
"""🛋️ 핀룸 시드 데이터 빌더 — 초기 씨앗 룸 16개 + 핀 + 클릭/좋아요/댓글 시드 → seed.sql

실행: python3 tools/build_seed.py
"""
from __future__ import annotations

import pathlib
import urllib.parse
from datetime import date, datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "seed.sql"

KST = timezone(timedelta(hours=9))
TODAY = date(2026, 12, 18)  # 시드 기준일 (KST)
DAYS = [TODAY - timedelta(days=6 - i) for i in range(7)]  # 12-12 .. 12-18
DAY_WEIGHTS = [2, 2, 3, 3, 4, 5, 6]


def coupang_search(name: str) -> str:
    return "https://www.coupang.com/np/search?q=" + urllib.parse.quote(name)


def sql_str(v: str) -> str:
    return "'" + str(v).replace("'", "''") + "'"


ROOMS = [
    {
        "title": "햇살 드는 베이지 거실",
        "category": "living",
        "description": "창가 햇살이 가득 드는 베이지 톤 거실. 패브릭 소파와 원목 테이블만으로도 충분히 아늑해요.",
        "image": "/assets/rooms/room-01.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-08T01:20:00.000Z",
        "likes": 46,
        "comments": [
            ("소파좋아", "이 소파 색감 진짜 따뜻해 보여요. 커버 갈아 끼우기 편한가요?"),
            ("햇살많은집", "저 플로어램프 위치 그대로 따라했어요 ㅋㅋ 방이 두 배로 아늑해짐"),
            ("이사준비중", "몬스테라랑 베이지 소파 조합 반칙이네요. 저장해갑니다."),
        ],
        "pins": [
            ("북유럽 원목 삼각대 플로어 스탠드", "무드하우스", 89000, "💡", 5.0, 33.0, 34),
            ("코지 린넨 3인용 패브릭 소파", "리빙홈", 289000, "🛋️", 38.0, 58.0, 52),
            ("라운드 오크 원목 커피 테이블", "우드하우스", 129000, "🪵", 50.0, 72.0, 27),
            ("몬스테라 알보 중형 화분 세트", "그린리프", 32900, "🪴", 67.0, 48.0, 21),
            ("5단 오픈 원목 책장", "우드하우스", 158000, "📚", 86.0, 58.0, 14),
        ],
    },
    {
        "title": "딥그린 벨벳 소파 미니멀 거실",
        "category": "living",
        "description": "짙은 그린 소파 하나로 포인트를 준 미니멀 거실. 밤에 아크등만 켜면 영화관 분위기.",
        "image": "/assets/rooms/room-02.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-09T04:10:00.000Z",
        "likes": 39,
        "comments": [
            ("그린러버", "벨벳 소파에 먼지 잘 안 붙나요? 관리가 걱정돼서요."),
            ("야식금지", "저 조명 켜두고 TV 보면 진짜 카페 같겠다…"),
        ],
        "pins": [
            ("아크 골드 플로어 램프", "무드하우스", 118000, "💡", 18.0, 30.0, 31),
            ("딥그린 벨벳 3인용 소파", "리빙홈", 329000, "🛋️", 32.0, 62.0, 58),
            ("로우 월넛 스퀘어 좌식 테이블", "우드하우스", 98000, "🪵", 50.0, 70.0, 18),
            ("60인치 4K UHD 스마트 TV", "비전전자", 590000, "📺", 85.0, 40.0, 23),
            ("월넛 LED TV 거실장 1800", "우드하우스", 249000, "📺", 87.0, 66.0, 16),
            ("자카드 크림 대형 러그 200x300", "홈텍스", 79000, "🧶", 52.0, 80.0, 12),
        ],
    },
    {
        "title": "미드센추리 코냑 가죽 거실",
        "category": "living",
        "description": "코냑빛 가죽 소파와 브라스 조명, 갤러리 월로 완성한 미드센추리 무드.",
        "image": "/assets/rooms/room-03.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-10T02:40:00.000Z",
        "likes": 33,
        "comments": [
            ("가죽소파파", "가죽 소파 첫 장만인데 관리 팁 있으면 알려주세요!"),
            ("갤러리월", "액자 크기 조합이 딱 교과서 같아요. 몇 호 액자가 섞여 있나요?"),
            ("라탄덕후", "저 암체어 어디서 파는지 궁금했어요 + 눌렀더니 바로 나오네요"),
        ],
        "pins": [
            ("코냑 브라운 천연가죽 3인 소파", "리빙홈", 549000, "🛋️", 50.0, 60.0, 44),
            ("앤티크 브라스 트라이포드 스탠드", "빈티지룸", 79000, "💡", 17.0, 42.0, 19),
            ("라탄 위커 암체어 카페의자", "라탄하우스", 89000, "🪑", 82.0, 65.0, 26),
            ("올리브 나무 인테리어 화분", "그린리프", 45000, "🪴", 5.0, 42.0, 15),
            ("원목 프레임 갤러리 액자 세트", "아트프레임", 24900, "🖼️", 56.0, 25.0, 11),
        ],
    },
    {
        "title": "화이트 린넨 침실",
        "category": "bedroom",
        "description": "화이트 린넨 침구와 오크 협탁으로 정돈한 호텔 같은 침실.",
        "image": "/assets/rooms/room-04.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-11T00:55:00.000Z",
        "likes": 41,
        "comments": [
            ("숙면원해", "린넨 이불 세탁기 돌려도 되나요? 냄새 없이 관리하는 법 궁금해요."),
            ("오크러버", "협탁이랑 침대 프레임 색이 딱 맞네요. 세트인가요?"),
        ],
        "pins": [
            ("워시드 린넨 차렵이불세트 퀸", "슬립홈", 89000, "🛏️", 55.0, 62.0, 37),
            ("오크 원목 1단 협탁", "우드하우스", 59000, "🗄️", 12.0, 60.0, 22),
            ("무드 테이블 램프", "무드하우스", 39000, "💡", 12.0, 45.0, 29),
            ("추상화 대형 캔버스 액자", "아트프레임", 49000, "🖼️", 50.0, 20.0, 13),
            ("베이지 니트 소파 담요", "홈텍스", 19900, "🧶", 45.0, 80.0, 9),
        ],
    },
    {
        "title": "작은 오피스텔 원룸 침실",
        "category": "bedroom",
        "description": "좁아도 깔끔하게, 화이트·오크 톤으로 맞춘 작은 침실.",
        "image": "/assets/rooms/room-05.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-11T06:30:00.000Z",
        "likes": 28,
        "comments": [
            ("자취3년차", "이 정도면 원룸도 충분히 꾸밀 수 있네요. 벽선반은 따로 안 달았나요?"),
            ("미러미러", "원형 거울 조명 은은해서 화장할 때 좋겠어요."),
        ],
        "pins": [
            ("싱글 슈퍼싱글 침대 프레임", "슬립홈", 179000, "🛏️", 66.0, 62.0, 24),
            ("플로팅 원목 협탁", "우드하우스", 42000, "🗄️", 52.0, 54.0, 15),
            ("원형 LED 간접조명 벽거울", "미러데이", 45000, "🪞", 14.0, 32.0, 21),
            ("4단 서랍장 화이트 오크", "리빙홈", 119000, "🗄️", 14.0, 62.0, 12),
            ("접이식 빨래 바구니", "살림템", 14900, "🧺", 30.0, 66.0, 7),
        ],
    },
    {
        "title": "보헤미안 라탄 침실",
        "category": "bedroom",
        "description": "라탄 헤드보드와 마크라메, 행잉 플랜트로 완성한 보헤미안 스타일 침실.",
        "image": "/assets/rooms/room-06.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-12T03:15:00.000Z",
        "likes": 35,
        "comments": [
            ("보헤미안", "마크라메 직접 달았는데 생각보다 쉽더라고요!"),
            ("식물집사", "행잉 플랜트는 물 주기 어떻게 하세요? 흘러내릴까 봐 걱정돼요."),
            ("테라코타", "협탁 무드등 색감이 너무 예뻐요."),
        ],
        "pins": [
            ("라탄 원목 침대 프레임 Q", "라탄하우스", 239000, "🛏️", 55.0, 58.0, 33),
            ("마크라메 월행잉", "보헴홈", 29000, "🪢", 65.0, 20.0, 26),
            ("행잉 플랜트 세라믹 화분", "그린리프", 18900, "🪴", 12.0, 25.0, 19),
            ("테라코타 무드등 협탁 스탠드", "무드하우스", 32000, "💡", 88.0, 55.0, 17),
            ("라탄 소파 바구니", "라탄하우스", 24000, "🧺", 92.0, 72.0, 8),
        ],
    },
    {
        "title": "미니멀 화이트 데스크셋업",
        "category": "desk",
        "description": "화이트와 오크만으로 맞춘 깔끔한 재택 데스크셋업.",
        "image": "/assets/rooms/room-07.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-13T01:05:00.000Z",
        "likes": 52,
        "comments": [
            ("재택러", "모니터암 없이 이 배치 가능한가요? 책상 깊이가 궁금해요."),
            ("키보드병", "화이트 텐키리스 키보드 저거 소리 조용한가요?"),
            ("책상정리", "페그보드 하나로 책상이 절반은 깔끔해 보이네요."),
        ],
        "pins": [
            ("27인치 QHD 모니터", "비전전자", 199000, "🖥️", 48.0, 44.0, 49),
            ("텐키리스 기계식 키보드 화이트", "키크래프트", 59000, "⌨️", 55.0, 58.0, 38),
            ("LED 데스크 스탠드", "무드하우스", 29900, "💡", 70.0, 45.0, 24),
            ("페그보드 데스크 정리 보드", "살림템", 34000, "📌", 56.0, 18.0, 20),
            ("미니 포트 화분", "그린리프", 12000, "🪴", 20.0, 48.0, 11),
        ],
    },
    {
        "title": "RGB 게이밍 데스크셋업",
        "category": "desk",
        "description": "듀얼 모니터와 퍼플·블루 RGB 무드로 채운 게이밍 데스크.",
        "image": "/assets/rooms/room-08.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-13T08:45:00.000Z",
        "likes": 44,
        "comments": [
            ("한판만", "RGB 색감 어떻게 맞추셨어요? 너무 촌스럽지 않게 하는 게 어렵던데."),
            ("헤드셋장인", "헤드셋 스탠드에 조명 들어오는 거 완전 취향이에요."),
        ],
        "pins": [
            ("32인치 커브드 게이밍 모니터", "비전전자", 349000, "🖥️", 50.0, 42.0, 45),
            ("RGB 기계식 게이밍 키보드", "키크래프트", 89000, "⌨️", 55.0, 63.0, 32),
            ("RGB 게이밍 헤드셋 스탠드 세트", "사운드랩", 69000, "🎧", 14.0, 54.0, 22),
            ("게이밍 PC 케이스 미들타워", "피시빌드", 119000, "🖥️", 88.0, 48.0, 18),
            ("메쉬 게이밍 의자", "체어랩", 179000, "🪑", 75.0, 80.0, 16),
        ],
    },
    {
        "title": "아늑한 홈오피스 코너",
        "category": "desk",
        "description": "코르크 보드와 따뜻한 램프가 있는 작은 홈오피스 코너.",
        "image": "/assets/rooms/room-09.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-14T02:25:00.000Z",
        "likes": 37,
        "comments": [
            ("홈오피스", "코르크 보드에 뭐 붙여두면 예쁜지 아이디어 좀 주세요."),
            ("허리튼튼", "저 의자 허리 받침 괜찮은가요? 장시간 앉아도 안 아픈지."),
        ],
        "pins": [
            ("코르크 보드 벽 고정 핀보드", "아트프레임", 22000, "📌", 22.0, 18.0, 15),
            ("모니터 받침대 겸 데스크 선반", "우드하우스", 35000, "🗄️", 37.0, 42.0, 19),
            ("메탈 LED 데스크 램프", "무드하우스", 39000, "💡", 12.0, 33.0, 27),
            ("인체공학 메쉬 사무용 의자", "체어랩", 189000, "🪑", 18.0, 58.0, 23),
            ("노트북 모니터 거치대", "살림템", 29000, "💻", 47.0, 48.0, 12),
        ],
    },
    {
        "title": "대학생 원룸 풀세트",
        "category": "studio",
        "description": "미니 냉장고부터 식탁·침대까지, 자취 시작할 때 필요한 것만 모은 원룸.",
        "image": "/assets/rooms/room-10.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-14T09:10:00.000Z",
        "likes": 31,
        "comments": [
            ("자취시작", "이번에 자취 시작하는데 이 룸 통째로 참고할게요 ㅠㅠ"),
            ("원룸러", "미니 냉장고 소음은 어때요? 원룸은 소리가 바로 들려서요."),
        ],
        "pins": [
            ("화이트 2도어 미니 냉장고", "하우스가전", 219000, "🧊", 40.0, 40.0, 28),
            ("원목 2인 식탁 세트", "우드하우스", 129000, "🪑", 61.0, 58.0, 22),
            ("싱글 침대 매트리스 프레임 세트", "슬립홈", 259000, "🛏️", 86.0, 62.0, 19),
            ("원목 3단 옷장 800", "우드하우스", 189000, "🗄️", 13.0, 35.0, 14),
        ],
    },
    {
        "title": "선샤인 화이트 스튜디오",
        "category": "studio",
        "description": "큰 창으로 햇살이 쏟아지는 화이트 스튜디오. 책장과 러그로 공간을 나눴어요.",
        "image": "/assets/rooms/room-11.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-15T01:35:00.000Z",
        "likes": 29,
        "comments": [
            ("화이트홈", "창문 큰 집 부럽네요… 커튼은 어떤 제품인지 안 나와 있어요?"),
            ("책많은사람", "6단 책장 수납력 좋아 보여요. 벽 고정 필수인가요?"),
        ],
        "pins": [
            ("슬림 스탠드 조명", "무드하우스", 49000, "💡", 7.0, 48.0, 18),
            ("원목 사이드 테이블", "우드하우스", 39000, "🪵", 10.0, 70.0, 12),
            ("화이트 6단 북셸프 책장", "리빙홈", 129000, "📚", 82.0, 42.0, 24),
            ("극세사 샤기 카페트 150", "홈텍스", 39000, "🧶", 55.0, 78.0, 16),
            ("유칼립투스 인테리어 화분", "그린리프", 17900, "🪴", 33.0, 52.0, 10),
        ],
    },
    {
        "title": "빈티지 브릭 로프트",
        "category": "studio",
        "description": "붉은 벽돌 벽과 LP 플레이어, 카멜 가죽 소파가 있는 빈티지 스튜디오.",
        "image": "/assets/rooms/room-12.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-15T08:05:00.000Z",
        "likes": 40,
        "comments": [
            ("LP수집가", "턴테이블 저거 블루투스 스피커도 되나요?"),
            ("벽돌집", "벽돌 벽에 조명 색온도가 딱이에요. 몇 K 전구세요?"),
        ],
        "pins": [
            ("LP 턴테이블 블루투스 스피커", "사운드랩", 199000, "🎵", 13.0, 62.0, 37),
            ("빈티지 카멜 가죽 2인 소파", "빈티지룸", 389000, "🛋️", 50.0, 62.0, 41),
            ("원목 낮은 소파 테이블", "우드하우스", 89000, "🪵", 62.0, 80.0, 16),
            ("린넨 드럼 플로어 램프", "무드하우스", 59000, "💡", 35.0, 45.0, 22),
            ("인도 고무나무 대형 화분", "그린리프", 49000, "🪴", 82.0, 48.0, 13),
        ],
    },
    {
        "title": "홈바 커피 코너",
        "category": "kitchen",
        "description": "에스프레소 머신과 와인잔 수납으로 완성한 우리 집 작은 홈카페.",
        "image": "/assets/rooms/room-13.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-16T02:50:00.000Z",
        "likes": 36,
        "comments": [
            ("홈카페", "커피머신 입문용으로 저거 괜찮을까요? 원두도 같이 추천해 주세요!"),
            ("와인한잔", "와인잔 걸이 선반 저 위치 좋네요. 공간 활용 최고예요."),
        ],
        "pins": [
            ("글라스 행잉 와인잔 와인랙", "키친아트", 32000, "🍷", 25.0, 30.0, 18),
            ("반자동 에스프레소 커피머신", "하우스가전", 289000, "☕", 22.0, 50.0, 43),
            ("우드 바 스툴 2개 세트", "우드하우스", 89000, "🪑", 28.0, 68.0, 25),
            ("글라스 펜던트 주방 조명", "무드하우스", 39000, "💡", 53.0, 20.0, 20),
        ],
    },
    {
        "title": "화이트 미니 주방",
        "category": "kitchen",
        "description": "인덕션과 화이트 가전으로 맞춘 1~2인용 미니 주방.",
        "image": "/assets/rooms/room-14.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-16T09:30:00.000Z",
        "likes": 27,
        "comments": [
            ("혼밥러", "인덕션 프라이팬 코팅 오래가나요? 저렴해서 궁금해요."),
            ("주방정리", "걸이 후크랙 하나로 조리대가 완전히 달라지네요."),
        ],
        "pins": [
            ("1구 인덕션 프라이팬 세트", "키친아트", 45000, "🍳", 32.0, 62.0, 22),
            ("전자레인지 20L 화이트", "하우스가전", 109000, "📦", 78.0, 35.0, 27),
            ("스테인리스 주방 걸이 후크 랙", "살림템", 15900, "🍴", 56.0, 38.0, 14),
            ("2인용 원목 식탁 세트", "우드하우스", 149000, "🪑", 70.0, 72.0, 19),
        ],
    },
    {
        "title": "감성 캠핑 텐트 인테리어",
        "category": "camping",
        "description": "랜턴 불빛 아래 코트와 머그컵, 캠핑도 인테리어처럼.",
        "image": "/assets/rooms/room-15.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-17T01:15:00.000Z",
        "likes": 25,
        "comments": [
            ("캠핑초보", "랜턴 밝기 어느 정도예요? 텐트 안 전체 밝히기엔 부족할까요?"),
            ("코트매니아", "접이식 코트 편해 보여요. 차박용으로도 괜찮을까요?"),
        ],
        "pins": [
            ("캠핑 LED 랜턴 충전식", "캠프라인", 29000, "🏮", 52.0, 16.0, 30),
            ("경량 접이식 캠핑 코트", "캠프라인", 109000, "🛏️", 20.0, 68.0, 21),
            ("휴대용 진공 스테인리스 보온병", "살림템", 24900, "🍶", 53.0, 68.0, 14),
            ("우드 그립 캠핑 머그컵 2P", "캠프라인", 16000, "☕", 60.0, 78.0, 11),
            ("어웨이 접이식 캠핑 체어", "캠프라인", 39000, "🪑", 82.0, 62.0, 18),
        ],
    },
    {
        "title": "골든아워 차박 캠핑",
        "category": "camping",
        "description": "캔버스 타프와 스트링 조명으로 만든 노을 맛집 차박 세팅.",
        "image": "/assets/rooms/room-16.webp",
        "author": "핀룸 에디터",
        "created": "2026-12-17T07:40:00.000Z",
        "likes": 30,
        "comments": [
            ("차박러", "타프 크기 5x5면 SUV 트렁크에도 실리나요?"),
            ("골든아워", "스트링 조명 위치가 포인트네요. 캠핑장 가고 싶다…"),
        ],
        "pins": [
            ("대형 캔버스 타프 5x5", "캠프라인", 129000, "⛺", 55.0, 30.0, 26),
            ("캠핑 아이스 박스 45L", "캠프라인", 79000, "🧊", 14.0, 78.0, 18),
            ("폴딩 우드 캠핑 테이블", "우드하우스", 69000, "🪵", 66.0, 82.0, 22),
            ("무드 캠핑 가스 랜턴", "캠프라인", 39000, "🏮", 58.0, 72.0, 24),
            ("릴렉스 캠핑 체어 2개", "캠프라인", 89000, "🪑", 44.0, 70.0, 16),
        ],
    },
]


def split_clicks(total: int) -> list[int]:
    """7일 가중 분배(과거 → 오늘). 합이 정확히 total."""
    s = sum(DAY_WEIGHTS)
    raw = [total * w / s for w in DAY_WEIGHTS]
    out = [int(x) for x in raw]
    remainder = total - sum(out)
    order = sorted(range(len(raw)), key=lambda i: raw[i] - out[i], reverse=True)
    for i in range(remainder):
        out[order[i % len(out)]] += 1
    return out


def main() -> None:
    lines: list[str] = []
    lines.append("-- 🛋️ 핀룸 시드 데이터 (tools/build_seed.py 자동 생성)")
    lines.append("-- 공식 룸 16개 · 상품 핀 · 7일 클릭 이벤트 · 좋아요 · 댓글 시드")
    lines.append("PRAGMA foreign_keys = ON;")
    lines.append("")

    pin_id = 0
    click_id = 0
    click_total = 0
    pin_count = 0
    like_count = 0
    comment_count = 0
    per_day = {d.isoformat(): 0 for d in DAYS}

    for rid, room in enumerate(ROOMS, start=1):
        lines.append(
            "INSERT OR IGNORE INTO rooms (id, type, title, category, description, image_url, image_data, "
            "author_nick, password_hash, password_salt, status, created_at, updated_at) VALUES ("
            f"{rid}, 'official', {sql_str(room['title'])}, {sql_str(room['category'])}, {sql_str(room['description'])}, "
            f"{sql_str(room['image'])}, '', {sql_str(room['author'])}, 'seed-account-disabled', '', 'active', "
            f"{sql_str(room['created'])}, {sql_str(room['created'])});"
        )

        for i, (name, brand, price, emoji, x, y, clicks) in enumerate(room["pins"]):
            pin_id += 1
            pin_count += 1
            created = room["created"]
            lines.append(
                "INSERT OR IGNORE INTO pins (id, room_id, product_name, brand, price, coupang_url, image_url, emoji, "
                f"x_pct, y_pct, created_at) VALUES ({pin_id}, {rid}, {sql_str(name)}, {sql_str(brand)}, {price}, "
                f"{sql_str(coupang_search(name))}, '', {sql_str(emoji)}, {x}, {y}, {sql_str(created)});"
            )
            clicks = int(clicks)
            dist = split_clicks(clicks)
            for d, n in zip(DAYS, dist):
                for k in range(n):
                    click_id += 1
                    click_total += 1
                    per_day[d.isoformat()] += 1
                    hour = (k * 3 + pin_id) % 8 if d == TODAY else (k * 5 + pin_id) % 20 + 1
                    created_at = f"{d.isoformat()}T{hour:02d}:{(k * 7 + pin_id * 3) % 60:02d}:00.000Z"
                    lines.append(
                        "INSERT OR IGNORE INTO click_events (id, pin_id, room_id, click_date, created_at) VALUES "
                        f"({click_id}, {pin_id}, {rid}, {sql_str(d.isoformat())}, {sql_str(created_at)});"
                    )

        for i in range(int(room["likes"])):
            like_count += 1
            lines.append(
                "INSERT OR IGNORE INTO likes (room_id, voter_key, created_at) VALUES "
                f"({rid}, {sql_str(f'seed-like-{rid:02d}-{i:03d}')}, {sql_str(room['created'])});"
            )

        cmt_base = datetime.fromisoformat(room["created"].replace("Z", "+00:00"))
        for i, (nick, body) in enumerate(room["comments"]):
            comment_count += 1
            ts = (cmt_base + timedelta(hours=5 + i * 9)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            lines.append(
                "INSERT OR IGNORE INTO comments (id, room_id, body, author_nick, password_hash, password_salt, is_hidden, created_at) VALUES "
                f"({comment_count}, {rid}, {sql_str(body)}, {sql_str(nick)}, 'seed-account-disabled', '', 0, {sql_str(ts)});"
            )
        lines.append("")

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"rooms={len(ROOMS)} pins={pin_count} clicks={click_total} likes={like_count} comments={comment_count}")
    print("clicks per day:", per_day)


if __name__ == "__main__":
    main()
