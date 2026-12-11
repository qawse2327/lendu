from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app import app, db
from models import SupplyItem, RequestPost, Trade, ChatMessage, Review, Wishlist, Dispute, User


UPLOAD_DIR = Path(app.root_path) / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def make_placeholder(filename: str, title: str, color: tuple[int, int, int]) -> None:
    path = UPLOAD_DIR / filename
    if path.exists():
        return

    image = Image.new("RGB", (800, 600), color)
    draw = ImageDraw.Draw(image)

    font = None
    font_paths = [
        r"C:\Windows\Fonts\malgun.ttf",
        r"C:\Windows\Fonts\malgunbd.ttf",
        r"C:\Windows\Fonts\gulim.ttc",
    ]
    for font_path in font_paths:
        if Path(font_path).exists():
            try:
                font = ImageFont.truetype(font_path, 40)
                break
            except Exception:
                pass
    if font is None:
        font = ImageFont.load_default()

    draw.rounded_rectangle((35, 35, 765, 565), radius=28, fill=(255, 255, 255), outline=(220, 220, 220), width=4)
    words = title.split()
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] > 650:
            if current:
                lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)

    line_height = 52
    start_y = 300 - (len(lines) - 1) * line_height // 2
    for index, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        text_width = bbox[2] - bbox[0]
        draw.text(((800 - text_width) // 2, start_y + index * line_height), line, fill=(51, 65, 85), font=font)

    image.save(path, format="JPEG", quality=88)


IMAGES = [
    ("management_book.jpg", "경영학원론 교재", (219, 234, 254)),
    ("physics_book.jpg", "일반물리학 교재", (224, 231, 255)),
    ("calculator.jpg", "공학용 계산기", (224, 242, 233)),
    ("camera.jpg", "캐논 미러리스 카메라", (255, 228, 230)),
    ("pointer.jpg", "무선 발표 프리젠터", (254, 243, 199)),
    ("picnic_set.jpg", "캠핑 돗자리 세트", (220, 252, 231)),
    ("suit.jpg", "면접용 정장", (226, 232, 240)),
    ("switch.jpg", "닌텐도 스위치", (254, 226, 226)),
    ("projector.jpg", "미니 빔프로젝터", (224, 231, 255)),
    ("tablet.jpg", "아이패드 에어", (240, 234, 255)),
]

ITEMS = [
    ("경영학원론 (제10판, 박영사)", "김민준", "전공서적", 2000, "경영대 로비", "시험기간 벼락치기용! 필기 약간 있음", "management_book.jpg"),
    ("일반물리학 및 실험 (북스힐)", "이서연", "전공서적", 2000, "공과대 1호관", "전공책 무거우시면 빌려가세요. 깨끗함", "physics_book.jpg"),
    ("카시오 공학용 계산기 fx-570EX", "김민준", "전자기기", 1500, "중앙도서관 1층", "시험 때 잠깐 쓰실 분 대여합니다", "calculator.jpg"),
    ("캐논 EOS M50 미러리스 카메라", "박지훈", "전자기기", 12000, "학생회관", "동아리 촬영용으로 사용하던 거라 상태 좋음", "camera.jpg"),
    ("로지텍 R500 무선 발표용 프리젠터", "이서연", "전자기기", 1000, "백주년기념관", "캡스톤 발표 때 하루 쓰실 분", "pointer.jpg"),
    ("한강/캠퍼스 잔디밭 원터치 돗자리+접이식 테이블", "박지훈", "생활/취미", 4000, "대운동장 스탠드", "캠퍼스 피크닉 세트 대여", "picnic_set.jpg"),
    ("면접용 남성 정장 세트 (자켓+슬랙스, 100/32)", "박지훈", "생활/취미", 10000, "학생회관", "취업 면접용, 세탁 완료", "suit.jpg"),
    ("닌텐도 스위치 + 조이콘 4개 세트", "김민준", "생활/취미", 8000, "기숙사 편의점", "엠티나 동아리방에서 놀기 좋습니다", "switch.jpg"),
    ("LG 미니 빔프로젝터 + 휴대용 스크린", "이서연", "전자기기", 7000, "공대 2호관", "방이나 동아리방 영화 감상용", "projector.jpg"),
    ("아이패드 에어 5세대 + 애플펜슬", "박지훈", "전자기기", 9000, "중앙도서관", "디지털 드로잉/과제용 대여", "tablet.jpg"),
]

REQUESTS = [
    ("내일 오전 10시 공학용 계산기 급하게 구합니다!", "최유진", "전공 시험인데 깜빡했어요ㅠㅠ"),
    ("졸업작품 촬영용 삼각대 3일간 빌려주실 분", "정현우", "상태 상관없이 고정만 잘 되면 됩니다!"),
    ("이번 주말 전공서적 경제학원론(이준구 저) 대여", "최유진", "중간고사 복습용으로 주말만 빌려요"),
    ("면접용 여성 정장 자켓 (90~95) 하루 빌립니다", "최유진", "내일 모레 면접인데 하루만 빌려주세요"),
]

TRADES = [
    ("빌려주세요 요청", "캐논 EOS M50 미러리스 카메라", "박선우", "박지훈", "대여중", 3, "학생회관", 36000, 20000),
    ("빌려주세요 요청", "카시오 공학용 계산기 fx-570EX", "박선우", "김민준", "결제대기", 1, "중앙도서관 1층", 1500, 5000),
    ("빌려드릴게요 요청", "경영학원론 (제10판, 박영사)", "최유진", "김민준", "반납완료", 7, "경영대 로비", 14000, 10000),
    ("빌려드릴게요 요청", "한강/캠퍼스 잔디밭 원터치 돗자리+접이식 테이블", "정현우", "박지훈", "반납완료", 1, "대운동장 스탠드", 4000, 5000),
    ("빌려드릴게요 요청", "LG 미니 빔프로젝터 + 휴대용 스크린", "박선우", "이서연", "반납완료", 2, "공대 2호관", 14000, 15000),
]

CHAT_LINES = [
    (0, "박선우", "안녕하세요! 카메라 대여 가능할까요?"),
    (0, "박지훈", "네 가능합니다! 학생회관에서 뵈어요"),
    (0, "박선우", "수령했습니다 감사합니다!"),
    (1, "박선우", "내일 시험이라 빌리려는데 계산기 작동 잘 되나요?"),
    (1, "김민준", "네 배터리 짱짱합니다! 내일 9시에 도서관 앞에서 뵙죠"),
]

REVIEWS = [
    ("최유진 (한국대학교 인증)", "김민준", "2026.11.28", "경영학원론 (제10판, 박영사)", 5, "약속 시간도 잘 지키고 설명도 친절했습니다.", "친절함,약속준수"),
    ("정현우 (한국대학교 인증)", "김민준", "2026.12.01", "카시오 공학용 계산기 fx-570EX", 4, "상태 좋고 기숙사 앞에서 편하게 거래했어요.", "시간준수,상태좋음"),
    ("박선우 (한국대학교 인증)", "김민준", "2026.12.04", "카시오 공학용 계산기 fx-570EX", 5, "연락이 빠르고 배터리 상태까지 자세히 알려주셨습니다.", "친절함,연락원활"),
    ("박지훈 (한국대학교 인증)", "이서연", "2026.11.30", "일반물리학 및 실험 (북스힐)", 5, "책 상태가 깨끗하고 예약 장소도 정확했습니다.", "상태좋음,약속준수"),
    ("박선우 (한국대학교 인증)", "이서연", "2026.12.02", "LG 미니 빔프로젝터 + 휴대용 스크린", 5, "사용법도 친절히 알려주셔서 바로 사용할 수 있었어요.", "친절함,설명잘함"),
    ("최유진 (한국대학교 인증)", "이서연", "2026.12.06", "로지텍 R500 무선 발표용 프리젠터", 4, "발표 전날 급했는데 잘 빌릴 수 있었습니다.", "도움많음,약속준수"),
    ("박선우 (한국대학교 인증)", "박지훈", "2026.12.03", "캐논 EOS M50 미러리스 카메라", 5, "카메라 상태가 좋고 촬영 전에 사용법도 안내해주셨습니다.", "상태좋음,친절함"),
    ("정현우 (한국대학교 인증)", "박지훈", "2026.12.05", "한강/캠퍼스 잔디밭 원터치 돗자리+접이식 테이블", 5, "세트가 깔끔해서 피크닉에 유용했습니다.", "상태좋음,추천"),
    ("김민준 (한국대학교 인증)", "박지훈", "2026.12.07", "아이패드 에어 5세대 + 애플펜슬", 4, "약속 장소에서 바로 확인하고 인계했어요.", "시간준수,상태좋음"),
    ("이서연 (한국대학교 인증)", "박선우", "2026.12.08", "일반물리학 및 실험 (북스힐)", 5, "대여 기간을 정확히 지키고 물품도 깔끔하게 돌려줬습니다.", "약속준수,예의바름"),
    ("김민준 (한국대학교 인증)", "박선우", "2026.12.09", "닌텐도 스위치 + 조이콘 4개 세트", 4, "연락이 빠르고 동아리 활동에 잘 사용했습니다.", "연락원활,책임감"),
    ("박지훈 (한국대학교 인증)", "박선우", "2026.12.10", "면접용 남성 정장 세트 (자켓+슬랙스, 100/32)", 5, "반납도 제때 하고 교환 약속도 잘 지켰습니다.", "약속준수,신뢰감"),
]


def main():
    for filename, title, color in IMAGES:
        make_placeholder(filename, title, color)

    with app.app_context():
        db.create_all()

        Wishlist.query.delete()
        Dispute.query.delete()
        ChatMessage.query.delete()
        Review.query.delete()
        Trade.query.delete()
        RequestPost.query.delete()
        SupplyItem.query.delete()
        db.session.commit()

        item_by_name = {}
        for name, owner, category, price, place, desc, image_filename in ITEMS:
            item = SupplyItem(
                owner=owner,
                category=category,
                name=name,
                price=price,
                place=place,
                desc=desc,
                status="대여가능",
                image_filename=image_filename,
            )
            db.session.add(item)
            item_by_name[name] = item

        db.session.flush()

        for title, writer, content in REQUESTS:
            db.session.add(RequestPost(
                writer=writer,
                category="생활/취미",
                title=title,
                content=content,
                status="모집중",
            ))

        db.session.flush()

        trade_records = []
        for trade_type, item_name, requester, owner, status, days, place, rental_fee, deposit in TRADES:
            trade = Trade(
                type=trade_type,
                supply_item_id=item_by_name[item_name].id,
                requester_name=requester,
                owner_name=owner,
                item_name=item_name,
                days=days,
                place=place,
                rental_fee=rental_fee,
                deposit=deposit,
                status=status,
                payment_method="카카오페이" if status == "결제대기" else "",
            )
            db.session.add(trade)
            trade_records.append(trade)

        db.session.flush()

        additional_chat_lines = [
            (2, "김민준", "책은 필기한 부분만 확인해보세요."),
            (2, "최유진", "네 감사합니다! 기간은 7일로 맞출게요."),
            (2, "김민준", "경영대 로비에서 오전에 수령하겠습니다."),
            (2, "최유진", "좋아요, 그때 뵙겠습니다."),
            (3, "정현우", "주말에 돗자리 세트 빌려도 될까요?"),
            (3, "박지훈", "네 대여 가능합니다. 테이블도 함께 드릴게요."),
            (3, "정현우", "감사합니다! 대운동장 앞에서 뵈어요."),
            (3, "박지훈", "수령 확인했습니다. 즐거운 피크닉 되세요!"),
            (4, "박선우", "빔프로젝터와 스크린 모두 빌릴 수 있나요?"),
            (4, "이서연", "네 공대 2호관에서 인계 가능합니다."),
        ]

        for trade_index, sender, text in CHAT_LINES + additional_chat_lines:
            db.session.add(ChatMessage(
                trade_id=trade_records[trade_index].id,
                sender=sender,
                text=text,
            ))

        for writer, target, date, item, rating, comment, tags in REVIEWS:
            db.session.add(Review(
                writer=writer,
                target_user=target,
                date=date,
                item=item,
                rating=rating,
                comment=comment,
                tags=tags,
            ))

        db.session.commit()

        print("총 물품 수:", SupplyItem.query.count())
        print("총 요청 수:", RequestPost.query.count())
        print("총 거래 수:", Trade.query.count())
        print("총 채팅 수:", ChatMessage.query.count())
        print("총 후기 수:", Review.query.count())


if __name__ == "__main__":
    main()
