from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from models import db, User, SupplyItem, RequestPost, Trade, ChatMessage, Review, Wishlist, Dispute
from sqlalchemy import text
import os
import re
import time
from werkzeug.utils import secure_filename
from collections import Counter

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///lendu.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.secret_key = os.environ.get("SECRET_KEY", "lendu-secret-key-2026")

db.init_app(app)

UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")
DISPUTE_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, "disputes")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(DISPUTE_UPLOAD_FOLDER, exist_ok=True)

DEPOSIT_POLICY_MESSAGE = "보증금 정책 안내: 보증금은 최소 3,000원부터 최대 대여료의 300%(한도 50,000원) 이내로 설정해야 합니다."


def validate_deposit(rental_fee: int, deposit: int) -> bool:
    rental_fee = max(0, rental_fee)
    deposit = max(0, deposit)
    if rental_fee == 0:
        return 0 <= deposit <= 10000
    maximum = min(rental_fee * 3, 50000)
    return 3000 <= deposit <= maximum


def seed_data():
    if not User.query.filter_by(user_id="buyer1").first():
        db.session.add(User(
            user_id="buyer1",
            password_hash=generate_password_hash("12345678"),
            name="박선우",
            email="buyer1@korea.ac.kr",
            univ="한국대학교",
            student_id="20250001",
            account="신한 110-123-456789"
        ))
    if not User.query.filter_by(user_id="seller1").first():
        db.session.add(User(
            user_id="seller1",
            password_hash=generate_password_hash("12345678"),
            name="서태민",
            email="seller1@korea.ac.kr",
            univ="한국대학교",
            student_id="20250002",
            account="국민 456-78-901234"
        ))

    if not SupplyItem.query.first():
        db.session.add_all([
            SupplyItem(owner="서태민", category="전자기기", name="캐논 DSLR 카메라", price=10000, place="공대 본관 1층", desc="배터리 2개 포함, 상태 최상입니다.", status="대여가능"),
            SupplyItem(owner="서태민", category="전공서적", name="전공 서적 (경영학원론)", price=2000, place="중앙도서관 로비", desc="필기 거의 없는 깨끗한 책입니다.", status="대여가능"),
            SupplyItem(owner="서태민", category="생활/취미", name="캠핑용 돗자리 & 테이블", price=5000, place="학생회관 앞", desc="축제 기간 잔디밭에서 쓰기 좋습니다.", status="대여가능"),
        ])
    if not RequestPost.query.first():
        db.session.add_all([
            RequestPost(writer="박선우", category="전자기기", title="내일 발표용 맥북 충전기 빌려주세요", content="C타입 65W 이상 급하게 구합니다. 정문 직거래 희망", status="모집중"),
            RequestPost(writer="박선우", category="생활/취미", title="이번 주말 MT용 블루투스 스피커 구해요", content="1박 2일 대여 원합니다. 일당 5천원 생각중입니다.", status="모집중"),
        ])
    db.session.commit()


def ensure_columns():
    # Review 테이블 보정
    rev_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(review)")).fetchall()}
    if "trade_id" not in rev_cols:
        db.session.execute(text("ALTER TABLE review ADD COLUMN trade_id INTEGER"))
    if "target_user" not in rev_cols:
        db.session.execute(text("ALTER TABLE review ADD COLUMN target_user VARCHAR(50) NOT NULL DEFAULT ''"))
    if "tags" not in rev_cols:
        db.session.execute(text("ALTER TABLE review ADD COLUMN tags TEXT DEFAULT ''"))

    # SupplyItem 테이블 보정
    sup_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(supply_item)")).fetchall()}
    if "image_filename" not in sup_cols:
        db.session.execute(text("ALTER TABLE supply_item ADD COLUMN image_filename VARCHAR(200)"))
    if "category" not in sup_cols:
        db.session.execute(text("ALTER TABLE supply_item ADD COLUMN category VARCHAR(30) DEFAULT '생활/취미'"))

    # RequestPost 테이블 보정
    req_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(request_post)")).fetchall()}
    if "category" not in req_cols:
        db.session.execute(text("ALTER TABLE request_post ADD COLUMN category VARCHAR(30) DEFAULT '생활/취미'"))
    if "image_filename" not in req_cols:
        db.session.execute(text("ALTER TABLE request_post ADD COLUMN image_filename VARCHAR(200)"))

    # User 테이블 보정
    user_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(user)")).fetchall()}
    if "email" not in user_cols:
        db.session.execute(text("ALTER TABLE user ADD COLUMN email VARCHAR(100) DEFAULT ''"))
    if "manner_score" not in user_cols:
        db.session.execute(text("ALTER TABLE user ADD COLUMN manner_score FLOAT DEFAULT 4.5"))
    if "lend_count" not in user_cols:
        db.session.execute(text("ALTER TABLE user ADD COLUMN lend_count INTEGER DEFAULT 0"))
    if "borrow_count" not in user_cols:
        db.session.execute(text("ALTER TABLE user ADD COLUMN borrow_count INTEGER DEFAULT 0"))

    # Trade 테이블 보정
    trade_cols = {row[1] for row in db.session.execute(text("PRAGMA table_info(trade)")).fetchall()}
    if "payment_method" not in trade_cols:
        db.session.execute(text("ALTER TABLE trade ADD COLUMN payment_method VARCHAR(100) DEFAULT ''"))

    db.session.commit()


with app.app_context():
    db.create_all()
    ensure_columns()
    seed_data()


def get_current_user():
    legacy_name = request.args.get("user") or request.form.get("user")
    if legacy_name:
        legacy_user = User.query.filter_by(name=legacy_name).first()
        if legacy_user:
            session["user_id"] = legacy_user.user_id

    user_id = session.get("user_id")
    user = User.query.filter_by(user_id=user_id).first() if user_id else None
    if not user:
        return {
            "is_logged_in": False,
            "user_id": "",
            "name": "",
            "email": "",
            "univ": "",
            "student_id": "",
            "verified": False,
            "manner_score": 4.5,
            "lend_count": 0,
            "borrow_count": 0,
            "account": ""
        }

    lend_cnt = user.lend_count if user.lend_count is not None else Trade.query.filter(Trade.owner_name == user.name, Trade.status.in_(["반납완료", "후기완료"])).count()
    borrow_cnt = user.borrow_count if user.borrow_count is not None else Trade.query.filter(Trade.requester_name == user.name, Trade.status.in_(["반납완료", "후기완료"])).count()
    received_reviews = Review.query.filter_by(target_user=user.name).all()
    manner_score = user.manner_score if user.manner_score is not None else (round(sum(r.rating for r in received_reviews) / len(received_reviews), 1) if received_reviews else 4.5)
    return {
        "is_logged_in": True,
        "user_id": user.user_id,
        "name": user.name,
        "email": user.email,
        "univ": user.univ,
        "student_id": user.student_id,
        "verified": True,
        "manner_score": manner_score,
        "lend_count": lend_cnt,
        "borrow_count": borrow_cnt,
        "account": user.account
    }


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not get_current_user()["is_logged_in"]:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.context_processor
def inject_user():
    return dict(current_user=get_current_user())


# 원본 물품 및 요청글 상태를 거래 상태와 동기화하는 헬퍼
def sync_post_status(trade):
    if trade.supply_item_id:
        item = SupplyItem.query.get(trade.supply_item_id)
        if item:
            if trade.status in ["결제대기", "결제완료"]:
                item.status = "예약중"
            elif trade.status in ["대여중 (수령완료)", "분쟁중"]:
                item.status = "대여중"
            elif trade.status in ["반납완료", "후기완료", "취소됨"]:
                item.status = "대여가능"

    if trade.request_post_id:
        req_post = RequestPost.query.get(trade.request_post_id)
        if req_post:
            if trade.status in ["결제대기", "결제완료"]:
                req_post.status = "거래진행중"
            elif trade.status in ["대여중 (수령완료)", "반납완료", "후기완료", "분쟁중"]:
                req_post.status = "모집완료"
            elif trade.status == "취소됨":
                req_post.status = "모집중"


# ---------------------------------------------------------
# 메인 / 물품 찾기(수요) / 빌려주기(공급)
# ---------------------------------------------------------
@app.route("/")
def index():
    category = request.args.get("category", "").strip()
    query = SupplyItem.query
    if category:
        query = query.filter_by(category=category)
    items = query.order_by(SupplyItem.id.desc()).limit(6).all()
    return render_template("index.html", items=items, selected_category=category)


@app.route("/items")
def items_list():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    query = SupplyItem.query
    if category:
        query = query.filter_by(category=category)
    if q:
        query = query.filter(SupplyItem.name.contains(q) | SupplyItem.desc.contains(q))
    items = query.order_by(SupplyItem.id.desc()).all()
    return render_template("items.html", items=items, selected_category=category, q=q)


@app.route("/items/<int:item_id>", methods=["GET", "POST"])
def item_detail(item_id):
    user = get_current_user()
    item = SupplyItem.query.get_or_404(item_id)

    if request.method == "POST" and not user["is_logged_in"]:
        return redirect(url_for("login"))

    if request.method == "POST":
        if item.owner == user["name"] or item.status != "대여가능":
            return redirect(url_for("item_detail", item_id=item.id))

        action_type = request.form.get("action", "rent")
        days = int(request.form.get("days") or 1)
        place = request.form.get("place") or item.place
        rental_fee = item.price * days
        if rental_fee == 0:
            deposit = 0
        else:
            recommended = round(rental_fee * (2 if item.category == "전자기기" else 1.5))
            deposit = max(3000, min(recommended, rental_fee * 3, 50000))

        new_trade = Trade(
            type="빌려주세요 요청",
            supply_item_id=item.id,
            requester_name=user["name"],
            owner_name=item.owner,
            item_name=item.name,
            days=days,
            place=place,
            rental_fee=rental_fee,
            deposit=deposit,
            status="채팅중" if action_type == "chat" else "요청됨"
        )
        db.session.add(new_trade)
        db.session.commit()

        init_msg = (
            f"[{item.name}] 문의드립니다."
            if action_type == "chat"
            else f"[{item.name}] {days}일 대여 신청했습니다. (희망장소: {place})"
        )
        db.session.add(ChatMessage(trade_id=new_trade.id, sender=user["name"], text=init_msg))
        db.session.commit()

        return redirect(url_for("manage", trade_id=new_trade.id))

    related_items = SupplyItem.query.filter(SupplyItem.id != item_id).limit(4).all()
    is_wished = (
        Wishlist.query.filter_by(user_name=user["name"], item_id=item.id).first() is not None
        if user["is_logged_in"] else False
    )
    return render_template("item_detail.html", item=item, related_items=related_items, is_wished=is_wished)


@app.route("/wishlist/<int:item_id>", methods=["POST"])
@login_required
def wishlist_toggle(item_id):
    user = get_current_user()
    item = SupplyItem.query.get_or_404(item_id)

    existing = Wishlist.query.filter_by(user_name=user["name"], item_id=item.id).first()
    if existing:
        db.session.delete(existing)
    else:
        db.session.add(Wishlist(user_name=user["name"], item_id=item.id))
    db.session.commit()

    return redirect(request.referrer or url_for("item_detail", item_id=item.id))


@app.route("/lend")
def lend_list():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    query = RequestPost.query
    if category:
        query = query.filter_by(category=category)
    if q:
        query = query.filter((RequestPost.title.contains(q)) | (RequestPost.content.contains(q)))
    requests_data = query.order_by(RequestPost.id.desc()).all()
    writer_profiles = {}
    desired_prices = {}
    for post in requests_data:
        writer = User.query.filter_by(name=post.writer).first()
        writer_profiles[post.writer] = {
            "manner_score": writer.manner_score if writer and writer.manner_score is not None else 4.5
        }
        price_match = re.search(r"([0-9][0-9,]*)\s*원", post.content)
        desired_prices[post.id] = int(price_match.group(1).replace(",", "")) if price_match else None

    return render_template("lend.html", requests=requests_data, selected_category=category, q=q,
                           writer_profiles=writer_profiles, desired_prices=desired_prices)


@app.route("/items/new", methods=["GET", "POST"])
@login_required
def item_new():
    user = get_current_user()
    if request.method == "POST":
        category = request.form.get("category") or "생활/취미"
        try:
            price = max(0, int(request.form.get("price") or 0))
            deposit = max(0, int(request.form.get("deposit") or 0))
        except (TypeError, ValueError):
            flash(DEPOSIT_POLICY_MESSAGE)
            return redirect(url_for("item_new"))
        if not validate_deposit(price, deposit):
            flash(DEPOSIT_POLICY_MESSAGE)
            return redirect(url_for("item_new"))

        image_filename = None
        image = request.files.get("image")
        if image and image.filename:
            filename = secure_filename(image.filename)
            image_filename = f"{int(time.time())}_{filename}"
            image.save(os.path.join(UPLOAD_FOLDER, image_filename))
        new_item = SupplyItem(
            owner=user["name"],
            category=category,
            name=request.form.get("title"),
            price=price,
            place=request.form.get("place") or "캠퍼스 내 협의",
            desc=request.form.get("content"),
            status="대여가능",
            image_filename=image_filename
        )
        db.session.add(new_item)
        db.session.commit()
        return redirect(url_for("items_list"))
    return render_template("item_new.html")


@app.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def item_edit(item_id):
    user = get_current_user()
    item = SupplyItem.query.get_or_404(item_id)
    if item.owner != user["name"]:
        return redirect(url_for("item_detail", item_id=item.id))

    if request.method == "POST":
        item.name = request.form.get("title") or item.name
        item.category = request.form.get("category") or item.category
        item.price = int(request.form.get("price") or item.price)
        item.place = request.form.get("place") or item.place
        item.desc = request.form.get("content") or ""

        image = request.files.get("image")
        if image and image.filename:
            filename = secure_filename(image.filename)
            image_filename = f"{int(time.time())}_{filename}"
            image.save(os.path.join(UPLOAD_FOLDER, image_filename))
            item.image_filename = image_filename

        db.session.commit()
        return redirect(url_for("item_detail", item_id=item.id))

    return render_template("post_edit.html", post_type="supply", post=item)


@app.route("/requests/new", methods=["GET", "POST"])
@login_required
def request_new():
    user = get_current_user()
    if request.method == "POST":
        image_filename = None
        image = request.files.get("image")
        if image and image.filename:
            filename = secure_filename(image.filename)
            image_filename = f"request_{int(time.time())}_{filename}"
            image.save(os.path.join(UPLOAD_FOLDER, image_filename))

        new_req = RequestPost(
            writer=user["name"],
            category=request.form.get("category") or "생활/취미",
            title=request.form.get("title"),
            content=request.form.get("content"),
            status="모집중",
            image_filename=image_filename
        )
        db.session.add(new_req)
        db.session.commit()
        return redirect(url_for("lend_list"))
    return render_template("request_new.html")


@app.route("/requests/<int:req_id>/edit", methods=["GET", "POST"])
@login_required
def request_edit(req_id):
    user = get_current_user()
    req = RequestPost.query.get_or_404(req_id)
    if req.writer != user["name"]:
        return redirect(url_for("request_detail", req_id=req.id))

    if request.method == "POST":
        req.title = request.form.get("title") or req.title
        req.category = request.form.get("category") or req.category
        req.content = request.form.get("content") or ""
        db.session.commit()
        return redirect(url_for("request_detail", req_id=req.id))

    return render_template("post_edit.html", post_type="request", post=req)


@app.route("/requests/<int:req_id>", methods=["GET", "POST"])
def request_detail(req_id):
    user = get_current_user()
    req = RequestPost.query.get_or_404(req_id)

    if request.method == "POST":
        if not user["is_logged_in"]:
            return redirect(url_for("login"))
        if req.writer == user["name"] or req.status != "모집중":
            return redirect(url_for("request_detail", req_id=req.id))

        try:
            proposed_price = max(0, int(request.form.get("proposed_price") or 0))
            proposed_deposit = max(0, int(request.form.get("proposed_deposit") or 0))
        except (TypeError, ValueError):
            flash(DEPOSIT_POLICY_MESSAGE)
            return redirect(url_for("request_detail", req_id=req.id))
        if not validate_deposit(proposed_price, proposed_deposit):
            flash(DEPOSIT_POLICY_MESSAGE)
            return redirect(url_for("request_detail", req_id=req.id))

        trade = Trade.query.filter_by(
            request_post_id=req.id,
            requester_name=req.writer,
            owner_name=user["name"]
        ).first()

        if trade is None:
            trade = Trade(
                type="빌려드릴게요 요청",
                request_post_id=req.id,
                requester_name=req.writer,
                owner_name=user["name"],
                item_name=req.title,
                days=1,
                place="캠퍼스 내 협의",
                rental_fee=proposed_price,
                deposit=proposed_deposit,
                status="협의중",
                payment_method=""
            )
            db.session.add(trade)
            db.session.flush()
            db.session.add(ChatMessage(
                trade_id=trade.id,
                sender="시스템",
                text=f"'{req.title}' 요청에 대해 대여 제안 채팅이 시작되었습니다."
            ))
        else:
            trade.rental_fee = proposed_price
            trade.deposit = proposed_deposit

        db.session.commit()
        return redirect(url_for("manage", trade_id=trade.id))

    proposed_price_default = None
    price_match = re.search(r"(?:희망|제안|대여)[가-힣\s]*([0-9][0-9,]*)\s*원", req.content)
    if price_match:
        proposed_price_default = int(price_match.group(1).replace(",", ""))

    writer = User.query.filter_by(name=req.writer).first()
    writer_profile = {
        "manner_score": writer.manner_score if writer and writer.manner_score is not None else 4.5
    }
    place_match = re.search(r"(?:희망장소|거래장소|장소)[ :：]*([^\n,.]+)", req.content)
    desired_place = place_match.group(1).strip() if place_match else "캠퍼스 내 협의"

    return render_template("request_detail.html", req=req, proposed_price_default=proposed_price_default,
                           writer_profile=writer_profile, desired_place=desired_place)


@app.route("/requests/<int:req_id>/chat", methods=["POST"])
@login_required
def request_chat(req_id):
    user = get_current_user()
    req = RequestPost.query.get_or_404(req_id)

    if req.writer == user["name"]:
        flash("본인이 작성한 요청 글에는 빌려주기 제안을 보낼 수 없습니다.")
        return redirect(url_for("request_detail", req_id=req.id))

    if req.status != "모집중":
        flash("이미 모집이 완료되거나 거래 진행 중인 요청 글입니다.")
        return redirect(url_for("request_detail", req_id=req.id))

    try:
        proposed_price = max(0, int(request.form.get("proposed_price") or 0))
        proposed_deposit = max(0, int(request.form.get("proposed_deposit") or 0))
    except (TypeError, ValueError):
        flash(DEPOSIT_POLICY_MESSAGE)
        return redirect(url_for("request_detail", req_id=req.id))
    if not validate_deposit(proposed_price, proposed_deposit):
        flash(DEPOSIT_POLICY_MESSAGE)
        return redirect(url_for("request_detail", req_id=req.id))

    trade = Trade.query.filter_by(
        request_post_id=req.id,
        requester_name=req.writer,
        owner_name=user["name"]
    ).first()

    if trade is None:
        trade = Trade(
            type="빌려드릴게요 요청",
            request_post_id=req.id,
            requester_name=req.writer,
            owner_name=user["name"],
            item_name=req.title,
            days=1,
            place="캠퍼스 내 협의",
            rental_fee=proposed_price,
            deposit=proposed_deposit,
            status="협의중",
            payment_method=""
        )
        db.session.add(trade)
        db.session.flush()

        db.session.add(ChatMessage(
            trade_id=trade.id,
            sender="시스템",
            text=f"'{req.title}' 요청에 대해 대여 제안 채팅이 시작되었습니다."
        ))
        db.session.add(ChatMessage(
            trade_id=trade.id,
            sender="시스템",
            text=f"[가격 제안] 일당 {proposed_price:,}원 / 보증금 {proposed_deposit:,}원으로 대여를 제안했습니다."
        ))
    else:
        trade.rental_fee = proposed_price
        trade.deposit = proposed_deposit
        db.session.add(ChatMessage(
            trade_id=trade.id,
            sender="시스템",
            text=f"[가격 제안] 일당 {proposed_price:,}원 / 보증금 {proposed_deposit:,}원으로 대여를 제안했습니다."
        ))

    offer_message = (request.form.get("offer_message") or "").strip()
    if offer_message:
        db.session.add(ChatMessage(
            trade_id=trade.id,
            sender=user["name"],
            text=offer_message
        ))

    db.session.commit()

    return redirect(url_for("manage", trade_id=trade.id))


@app.route("/requests/<int:req_id>/delete", methods=["POST"])
@login_required
def request_delete(req_id):
    user = get_current_user()
    req = RequestPost.query.get_or_404(req_id)
    if req.writer == user["name"]:
        trade_ids = [trade.id for trade in Trade.query.filter_by(request_post_id=req.id).all()]
        if trade_ids:
            ChatMessage.query.filter(ChatMessage.trade_id.in_(trade_ids)).delete(synchronize_session=False)
            Dispute.query.filter(Dispute.trade_id.in_(trade_ids)).delete(synchronize_session=False)
        Trade.query.filter_by(request_post_id=req.id).delete(synchronize_session=False)
        db.session.delete(req)
        db.session.commit()
    return redirect(url_for("mypage"))


# ---------------------------------------------------------
# 상대방 프로필 조회 (추가 페이지 3)
# ---------------------------------------------------------
@app.route("/user/<user_name>")
def user_profile(user_name):
    target = User.query.filter_by(name=user_name).first_or_404()
    lend_cnt = target.lend_count if target.lend_count is not None else Trade.query.filter(Trade.owner_name == target.name, Trade.status.in_(["반납완료", "후기완료"])).count()
    borrow_cnt = target.borrow_count if target.borrow_count is not None else Trade.query.filter(Trade.requester_name == target.name, Trade.status.in_(["반납완료", "후기완료"])).count()
    reviews = Review.query.filter_by(target_user=target.name).order_by(Review.id.desc()).all()
    manner_score = target.manner_score if target.manner_score is not None else (round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else 4.5)
    supply_items = SupplyItem.query.filter_by(owner=target.name).order_by(SupplyItem.id.desc()).all()
    request_posts = RequestPost.query.filter_by(writer=target.name).order_by(RequestPost.id.desc()).all()

    keyword_counts = Counter()
    for review_item in reviews:
        for tag in (review_item.tags or "").split(","):
            tag = tag.strip()
            if tag:
                keyword_counts[tag] += 1

    return render_template(
        "user_profile.html",
        profile_user=target,
        manner_score=manner_score,
        lend_cnt=lend_cnt,
        borrow_cnt=borrow_cnt,
        reviews=reviews,
        top_keywords=keyword_counts.most_common(),
        supply_items=supply_items,
        request_posts=request_posts
    )


# ---------------------------------------------------------
# 거래 관리 & 채팅 & 영수증 & 파손/연체 신고
# ---------------------------------------------------------
@app.route("/manage", methods=["GET", "POST"])
@login_required
def manage():
    user = get_current_user()
    my_trades_obj = Trade.query.filter(
        (Trade.requester_name == user["name"]) | (Trade.owner_name == user["name"])
    ).order_by(Trade.id.desc()).all()

    trades = [t.to_dict(user["name"]) for t in my_trades_obj]
    selected_id = request.args.get("trade_id", type=int) or (trades[0]["id"] if trades else None)

    if request.method == "POST":
        msg = request.form.get("message")
        target_trade_id = request.form.get("trade_id", type=int) or selected_id
        if msg and target_trade_id:
            db.session.add(ChatMessage(trade_id=target_trade_id, sender=user["name"], text=msg))
            db.session.commit()
        return redirect(url_for("manage", trade_id=target_trade_id))

    chats = ChatMessage.query.filter_by(trade_id=selected_id).all() if selected_id else []
    dispute = Dispute.query.filter_by(trade_id=selected_id).first() if selected_id else None
    has_reviewed = bool(
        selected_id and
        Review.query.filter_by(trade_id=selected_id, writer=user["name"]).first()
    )
    return render_template(
        "manage.html",
        trades=trades,
        chats=chats,
        selected_id=selected_id,
        dispute=dispute,
        has_reviewed=has_reviewed
    )


@app.route("/trade/<int:trade_id>/<action>", methods=["POST"])
@login_required
def trade_action(trade_id, action):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)

    if user["name"] not in [trade.requester_name, trade.owner_name]:
        return redirect(url_for("manage"))

    if action == "request_rent":
        trade.status = "요청됨"
    elif action == "accept":
        trade.status = "결제대기"
    elif action == "cancel":
        trade.status = "취소됨"
        db.session.add(ChatMessage(
            trade_id=trade.id,
            sender="시스템",
            text=f"[{user['name']}] 님이 거래를 취소/거절했습니다. 게시물 상태가 원상복구되었습니다."
        ))
    elif action == "receive":
        trade.status = "대여중 (수령완료)"
    elif action == "return":
        if user["name"] != trade.owner_name:
            flash("반납 확인은 물품을 빌려준 공급자만 처리할 수 있습니다.")
            return redirect(url_for("manage", trade_id=trade_id))
        if trade.status not in ["결제완료", "대여중", "진행중", "대여중 (수령완료)"]:
            return redirect(url_for("manage", trade_id=trade_id))
        trade.status = "반납완료"
        db.session.add(ChatMessage(
            trade_id=trade.id,
            sender="시스템",
            text="[반납 및 정산 완료] 정상 반납이 확인되어 대여료 정산 및 보증금 전액 반환이 완료되었습니다."
        ))
        flash("[반납 및 정산 완료] 정상 반납이 확인되어 대여료 정산 및 보증금 전액 반환이 완료되었습니다.")

    sync_post_status(trade)
    db.session.commit()
    return redirect(url_for("manage", trade_id=trade_id))


@app.route("/trade/<int:trade_id>/update_terms", methods=["POST"])
@login_required
def update_trade_terms(trade_id):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)

    if user["name"] not in [trade.requester_name, trade.owner_name]:
        return redirect(url_for("manage", trade_id=trade_id))
    if user["name"] != trade.owner_name:
        flash("거래 조건(대여료·보증금) 변경은 물품을 빌려주는 사람(공급자)만 가능합니다.")
        return redirect(url_for("manage", trade_id=trade_id))
    if trade.status not in ["협의중", "결제대기", "채팅중", "요청됨"]:
        return redirect(url_for("manage", trade_id=trade_id))

    try:
        days = max(1, int(request.form.get("days") or 1))
        rental_fee = max(0, int(request.form.get("rental_fee") or 0))
        deposit = max(0, int(request.form.get("deposit") or request.form.get("proposed_deposit") or 0))
    except (TypeError, ValueError):
        flash("거래 조건의 숫자 값을 확인해주세요.")
        return redirect(url_for("manage", trade_id=trade_id))

    if not validate_deposit(rental_fee, deposit):
        flash(DEPOSIT_POLICY_MESSAGE)
        return redirect(url_for("manage", trade_id=trade_id))

    trade.days = days
    trade.rental_fee = rental_fee
    trade.deposit = deposit
    trade.place = (request.form.get("place") or "캠퍼스 내 협의").strip()

    db.session.add(ChatMessage(
        trade_id=trade.id,
        sender="시스템",
        text=f"[조건 변경] 거래 조건이 수정되었습니다. · 대여료: {trade.rental_fee:,}원 / 보증금: {trade.deposit:,}원"
    ))
    db.session.commit()
    return redirect(url_for("manage", trade_id=trade_id))


@app.route("/payment/<int:trade_id>", methods=["GET", "POST"])
@login_required
def payment(trade_id):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)

    if user["name"] != trade.requester_name:
        flash("안전결제는 해당 거래의 빌리는 사람(수요자)만 진행할 수 있습니다.")
        return redirect(url_for("manage", trade_id=trade_id))

    if trade.status not in ["협의중", "결제대기", "요청됨", "요청중", "대기", "채팅중"]:
        if trade.status in ["결제완료", "대여중", "대여중 (수령완료)", "반납완료", "후기완료"]:
            return redirect(url_for("payment_receipt", trade_id=trade_id))
        return redirect(url_for("manage", trade_id=trade_id))

    if request.method == "POST":
        account_mode = (request.form.get("account_mode") or "").strip()
        payment_method = ""

        if account_mode == "saved":
            db_user = User.query.filter_by(user_id=user["user_id"]).first()
            saved_account = (db_user.account if db_user else "").strip()
            if not saved_account:
                return render_template("payment.html", trade=trade.to_dict(user["name"]), payment_error="등록된 결제 / 정산 계좌가 없습니다.")
            parts = saved_account.split(maxsplit=1)
            bank_name = parts[0] if parts else ""
            account_number = re.sub(r"[^0-9]", "", parts[1] if len(parts) > 1 else "")
            if not bank_name or not account_number:
                return render_template("payment.html", trade=trade.to_dict(user["name"]), payment_error="등록된 계좌 형식이 올바르지 않습니다.")
            payment_method = f"{bank_name} {account_number[:6]}{'*' * max(0, len(account_number) - 6)}"

        elif account_mode == "new":
            bank_name = (request.form.get("bank_name") or "").strip()
            account_number = re.sub(r"[^0-9]", "", request.form.get("account_number") or "")
            if not bank_name or not account_number:
                return render_template("payment.html", trade=trade.to_dict(user["name"]), payment_error="은행과 유효한 계좌번호를 입력해주세요.")
            payment_method = f"{bank_name} {account_number[:6]}{'*' * max(0, len(account_number) - 6)}"
            if request.form.get("save_as_default"):
                db_user = User.query.filter_by(user_id=user["user_id"]).first()
                if db_user:
                    db_user.account = f"{bank_name} {account_number}"
        else:
            return render_template("payment.html", trade=trade.to_dict(user["name"]), payment_error="결제 계좌를 선택해주세요.")

        trade.payment_method = payment_method
        trade.status = "결제완료"
        sync_post_status(trade)
        db.session.add(ChatMessage(
            trade_id=trade.id,
            sender="시스템",
            text="[안전결제 완료] 대여료와 보증금이 LENDU 에스크로에 예치되었습니다."
        ))
        flash("[에스크로 결제 완료] 대여료와 보증금이 LENDU 안전결제 시스템에 예치되었습니다. 정상 반납 시 보증금은 전액 자동 반환됩니다.")
        db.session.commit()
        return redirect(url_for("manage", trade_id=trade_id))

    return render_template("payment.html", trade=trade.to_dict(user["name"]))


@app.route("/payment/<int:trade_id>/pay", methods=["POST"])
@login_required
def payment_pay(trade_id):
    return payment(trade_id)


# 결제 완료 확인 영수증 페이지 (추가 페이지 4)
@app.route("/receipt/<int:trade_id>")
@app.route("/payment/receipt/<int:trade_id>")
@login_required
def payment_receipt(trade_id):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)
    if user["name"] not in [trade.requester_name, trade.owner_name]:
        return redirect(url_for("manage"))
    return render_template("receipt.html", trade=trade.to_dict(user["name"]))


# 파손·연체 신고(분쟁) 접수 페이지 (추가 페이지 6)
@app.route("/trade/<int:trade_id>/dispute", methods=["GET", "POST"])
@login_required
def trade_dispute(trade_id):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)
    if user["name"] not in [trade.requester_name, trade.owner_name]:
        return redirect(url_for("manage"))

    if request.method == "POST":
        dispute_type = request.form.get("dispute_type") or "파손"
        reason = (request.form.get("reason") or "").strip()
        image_filename = None
        image = request.files.get("image")
        if image and image.filename:
            filename = secure_filename(image.filename)
            image_filename = f"dispute_{trade.id}_{int(time.time())}_{filename}"
            image.save(os.path.join(DISPUTE_UPLOAD_FOLDER, image_filename))

        new_dispute = Dispute(
            trade_id=trade.id,
            reporter_name=user["name"],
            dispute_type=dispute_type,
            reason=reason,
            image_filename=image_filename,
            status="보증금보류",
            created_at=datetime.now().strftime("%Y.%m.%d %H:%M")
        )
        trade.status = "분쟁중"
        sync_post_status(trade)
        db.session.add(new_dispute)
        db.session.add(ChatMessage(
            trade_id=trade.id,
            sender="시스템",
            text=f"[분쟁 접수 - 보증금 보류] {user['name']}님이 '{dispute_type}' 사유로 신고를 접수했습니다."
        ))
        db.session.commit()
        return redirect(url_for("manage", trade_id=trade.id))

    existing_dispute = Dispute.query.filter_by(trade_id=trade.id).first()
    return render_template("dispute.html", trade=trade.to_dict(user["name"]), dispute=existing_dispute)


@app.route("/trade/<int:trade_id>/review", methods=["POST"])
@app.route("/review/<int:trade_id>", methods=["GET", "POST"])
@login_required
def review(trade_id):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)

    if user["name"] not in [trade.requester_name, trade.owner_name]:
        flash("이 거래의 참여자만 후기를 작성할 수 있습니다.")
        return redirect(url_for("manage", trade_id=trade_id))

    if request.method == "POST":
        existing_review = Review.query.filter_by(
            trade_id=trade.id,
            writer=user["name"]
        ).first()
        if existing_review:
            flash("이미 이 거래에 후기를 작성했습니다.")
            return redirect(url_for("manage", trade_id=trade_id))

        if trade.status not in ["반납완료", "후기완료"]:
            flash("반납이 완료된 거래만 후기를 작성할 수 있습니다.")
            return redirect(url_for("manage", trade_id=trade_id))

        try:
            rating = int(request.form.get("rating") or 5)
        except (TypeError, ValueError):
            rating = 5
        rating = min(5, max(1, rating))

        comment = (request.form.get("comment") or "").strip()
        if not comment:
            flash("한줄 후기를 입력해주세요.")
            return redirect(url_for("manage", trade_id=trade_id))

        target_name = trade.owner_name if user["name"] == trade.requester_name else trade.requester_name
        tags = ",".join(request.form.getlist("tags"))

        db.session.add(Review(
            trade_id=trade.id,
            writer=user["name"],
            target_user=target_name,
            date=datetime.now().strftime("%Y-%m-%d"),
            item=trade.item_name,
            rating=rating,
            comment=comment,
            tags=tags
        ))

        target = User.query.filter_by(name=target_name).first()
        if target:
            current_score = target.manner_score if target.manner_score is not None else 4.5
            target.manner_score = round(min(5.0, current_score + 0.1), 1)

        trade.status = "후기완료"
        sync_post_status(trade)
        db.session.add(ChatMessage(
            trade_id=trade.id,
            sender="시스템",
            text=f"[거래 후기] {user['name']}님이 거래 후기를 남겼습니다. (★ {rating}.0)"
        ))
        db.session.commit()
        flash("거래 후기가 등록되었습니다.")
        return redirect(url_for("manage", trade_id=trade_id))

    return render_template("review.html", trade=trade.to_dict(user["name"]))


# ---------------------------------------------------------
# 마이페이지 / 정산 계좌 등록 / 프로필 수정 / 회원 탈퇴
# ---------------------------------------------------------
@app.route("/mypage")
@login_required
def mypage():
    user = get_current_user()
    my_trades_obj = Trade.query.filter(
        (Trade.requester_name == user["name"]) | (Trade.owner_name == user["name"])
    ).order_by(Trade.id.desc()).all()
    trades = [t.to_dict(user["name"]) for t in my_trades_obj]
    my_supply = SupplyItem.query.filter_by(owner=user["name"]).all()
    my_requests = RequestPost.query.filter_by(writer=user["name"]).all()
    wished_items = db.session.query(SupplyItem).join(
        Wishlist, Wishlist.item_id == SupplyItem.id
    ).filter(Wishlist.user_name == user["name"]).all()
    reviews = Review.query.filter_by(target_user=user["name"]).order_by(Review.id.desc()).all()

    keyword_counts = Counter()
    for review_item in reviews:
        for tag in (review_item.tags or "").split(","):
            tag = tag.strip()
            if tag:
                keyword_counts[tag] += 1
    top_keywords = keyword_counts.most_common()

    return render_template(
        "mypage.html",
        trades=trades,
        my_supply=my_supply,
        my_requests=my_requests,
        wished_items=wished_items,
        reviews=reviews,
        top_keywords=top_keywords
    )


# 정산 계좌 등록/변경 페이지 (추가 페이지 5)
@app.route("/mypage/account", methods=["GET", "POST"])
@login_required
def mypage_account():
    user_info = get_current_user()
    user_obj = User.query.filter_by(user_id=user_info["user_id"]).first_or_404()
    message = None
    if request.method == "POST":
        bank_name = (request.form.get("bank_name") or "").strip()
        account_num = (request.form.get("account_number") or "").strip()
        if bank_name and account_num:
            user_obj.account = f"{bank_name} {account_num}"
            db.session.commit()
            return redirect(url_for("mypage"))
        message = "은행명과 계좌번호를 모두 입력해주세요."
    return render_template("account_edit.html", user_obj=user_obj, message=message)


@app.route("/mypage/profile", methods=["POST"])
@login_required
def mypage_profile():
    user_info = get_current_user()
    user_obj = User.query.filter_by(user_id=user_info["user_id"]).first_or_404()

    old_name = user_obj.name
    new_name = (request.form.get("name") or old_name).strip()
    user_obj.name = new_name
    user_obj.email = (request.form.get("email") or user_obj.email).strip()
    user_obj.univ = (request.form.get("univ") or user_obj.univ).strip()
    student_id = (request.form.get("student_id") or "").strip()
    if student_id.isdigit():
        user_obj.student_id = student_id

    if new_name and new_name != old_name:
        for item in SupplyItem.query.filter_by(owner=old_name).all():
            item.owner = new_name
        for post in RequestPost.query.filter_by(writer=old_name).all():
            post.writer = new_name
        for trade in Trade.query.filter(Trade.requester_name == old_name).all():
            trade.requester_name = new_name
        for trade in Trade.query.filter(Trade.owner_name == old_name).all():
            trade.owner_name = new_name
        for review in Review.query.filter_by(target_user=old_name).all():
            review.target_user = new_name
        for wishlist in Wishlist.query.filter_by(user_name=old_name).all():
            wishlist.user_name = new_name
        for chat in ChatMessage.query.filter_by(sender=old_name).all():
            chat.sender = new_name

    db.session.commit()
    return redirect(url_for("mypage"))


@app.route("/mypage/withdraw", methods=["POST"])
@login_required
def mypage_withdraw():
    user_info = get_current_user()
    user_obj = User.query.filter_by(user_id=user_info["user_id"]).first()
    if user_obj:
        Wishlist.query.filter_by(user_name=user_obj.name).delete()
        db.session.delete(user_obj)
        db.session.commit()
    session.clear()
    return redirect(url_for("index"))


# ---------------------------------------------------------
# 회원 인증 (로그인 / 회원가입 / 중복확인 / 아이디·비번 찾기)
# ---------------------------------------------------------
@app.route("/api/check_id")
def check_id():
    user_id = (request.args.get("user_id") or "").strip()
    if not re.match(r"^[a-zA-Z0-9]{4,20}$", user_id):
        return jsonify({"available": False, "message": "아이디는 영문·숫자 4~20자여야 합니다."})
    exists = User.query.filter_by(user_id=user_id).first() is not None
    if exists:
        return jsonify({"available": False, "message": "이미 사용 중인 아이디입니다."})
    return jsonify({"available": True, "message": "사용 가능한 아이디입니다."})


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        user = User.query.filter_by(user_id=(request.form.get("user_id") or "").strip()).first()
        if user and check_password_hash(user.password_hash, request.form.get("password") or ""):
            session["user_id"] = user.user_id
            return redirect(url_for("index"))
        error = "아이디 또는 비밀번호가 일치하지 않습니다."
    return render_template("login.html", error=error)


@app.route("/signup", methods=["GET", "POST"])
def signup():
    error = None
    if request.method == "POST":
        user_id = (request.form.get("user_id") or "").strip()
        password = request.form.get("password") or ""
        password_confirm = request.form.get("password_confirm") or password
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        univ = (request.form.get("univ_name") or "한국대학교").strip()
        student_id = (request.form.get("student_id") or "").strip()

        if not re.match(r"^[a-zA-Z0-9]{4,20}$", user_id):
            error = "아이디는 영문·숫자 4~20자로 입력해주세요."
        elif User.query.filter_by(user_id=user_id).first():
            error = "이미 사용 중인 아이디입니다."
        elif len(password) < 8:
            error = "비밀번호는 8자 이상이어야 합니다."
        elif password != password_confirm:
            error = "비밀번호 확인이 일치하지 않습니다."
        elif not name:
            error = "이름을 입력해주세요."
        elif not student_id.isdigit():
            error = "학번은 숫자만 입력해주세요."
        else:
            user = User(
                user_id=user_id,
                password_hash=generate_password_hash(password),
                name=name,
                email=email,
                univ=univ,
                student_id=student_id
            )
            db.session.add(user)
            db.session.commit()
            session["user_id"] = user.user_id
            return redirect(url_for("index"))
    return render_template("signup.html", error=error)


# 아이디 / 비밀번호 찾기 페이지 (추가 페이지 1)
@app.route("/find-account", methods=["GET", "POST"])
def find_account():
    found_id = None
    message = None
    error = None
    if request.method == "POST":
        mode = request.form.get("mode", "find_id")
        student_id = (request.form.get("student_id") or "").strip()
        email = (request.form.get("email") or "").strip()

        if mode == "find_id":
            user = User.query.filter_by(student_id=student_id, email=email).first()
            if user:
                found_id = user.user_id
            else:
                error = "입력하신 학번과 이메일에 일치하는 계정이 없습니다."
        elif mode == "reset_pw":
            user_id = (request.form.get("user_id") or "").strip()
            new_pw = request.form.get("new_password") or ""
            user = User.query.filter_by(user_id=user_id, student_id=student_id, email=email).first()
            if not user:
                error = "일치하는 회원 정보가 없습니다."
            elif len(new_pw) < 8:
                error = "새 비밀번호는 8자 이상이어야 합니다."
            else:
                user.password_hash = generate_password_hash(new_pw)
                db.session.commit()
                message = "비밀번호가 성공적으로 재설정되었습니다. 새 비밀번호로 로그인해주세요."

    return render_template("find_account.html", found_id=found_id, message=message, error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/trade/<int:trade_id>/return", methods=["POST"])
@login_required
def confirm_trade_return(trade_id):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)

    if user["name"] != trade.owner_name:
        flash("반납 확인은 물품을 빌려준 공급자만 처리할 수 있습니다.")
        return redirect(url_for("manage", trade_id=trade_id))

    if trade.status not in ["결제완료", "대여중", "진행중", "대여중 (수령완료)"]:
        flash("결제 및 대여 진행 상태에서만 반납 확인을 처리할 수 있습니다.")
        return redirect(url_for("manage", trade_id=trade_id))

    trade.status = "반납완료"
    sync_post_status(trade)
    db.session.add(ChatMessage(
        trade_id=trade.id,
        sender="시스템",
        text="[반납 및 정산 완료] 정상 반납이 확인되어 대여료 정산 및 보증금 전액 반환이 완료되었습니다."
    ))
    db.session.commit()
    flash("[반납 및 정산 완료] 정상 반납이 확인되어 대여료 정산 및 보증금 전액 반환이 완료되었습니다.")
    return redirect(url_for("manage", trade_id=trade_id))


if __name__ == "__main__":
    app.run(debug=True)