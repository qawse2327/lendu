from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from models import db, User, SupplyItem, RequestPost, Trade, ChatMessage, Review, Wishlist
from sqlalchemy import text
import os
import time
from werkzeug.utils import secure_filename
from collections import Counter

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///lendu.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.secret_key = "lendu-secret-key-2026"

db.init_app(app)

UPLOAD_FOLDER = os.path.join(app.root_path, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def seed_data():
    if not User.query.filter_by(user_id="buyer1").first():
        db.session.add(User(user_id="buyer1", password_hash=generate_password_hash("1234"), name="박선우", univ="한국대학교", student_id="20250001"))
    if not User.query.filter_by(user_id="seller1").first():
        db.session.add(User(user_id="seller1", password_hash=generate_password_hash("1234"), name="서태민", univ="한국대학교", student_id="20250002"))

    if not SupplyItem.query.first():
        db.session.add_all([
            SupplyItem(owner="서태민", name="캐논 DSLR 카메라", price=10000, place="공대 본관 1층", desc="배터리 2개 포함, 상태 최상입니다.", status="대여가능"),
            SupplyItem(owner="서태민", name="전공 서적 (경영학원론)", price=2000, place="중앙도서관 로비", desc="필기 거의 없는 깨끗한 책입니다.", status="대여가능"),
            SupplyItem(owner="서태민", name="캠핑용 돗자리 & 테이블", price=5000, place="학생회관 앞", desc="축제 기간 잔디밭에서 쓰기 좋습니다.", status="대여가능"),
        ])
    if not RequestPost.query.first():
        db.session.add_all([
            RequestPost(writer="박선우", title="내일 발표용 맥북 충전기 빌려주세요", content="C타입 65W 이상 급하게 구합니다. 정문 직거래 희망", status="모집중"),
            RequestPost(writer="박선우", title="이번 주말 MT용 블루투스 스피커 구해요", content="1박 2일 대여 원합니다. 일당 5천원 생각중입니다.", status="모집중"),
        ])
    db.session.commit()

def ensure_review_columns():
    columns = {row[1] for row in db.session.execute(text("PRAGMA table_info(review)")).fetchall()}
    if "target_user" not in columns:
        db.session.execute(text("ALTER TABLE review ADD COLUMN target_user VARCHAR(50) NOT NULL DEFAULT ''"))
    if "tags" not in columns:
        db.session.execute(text("ALTER TABLE review ADD COLUMN tags TEXT DEFAULT ''"))
    db.session.commit()

def ensure_supply_item_columns():
    columns = {row[1] for row in db.session.execute(text("PRAGMA table_info(supply_item)")).fetchall()}
    if "image_filename" not in columns:
        db.session.execute(text("ALTER TABLE supply_item ADD COLUMN image_filename VARCHAR(200)"))
    db.session.commit()

with app.app_context():
    db.create_all()
    ensure_review_columns()
    ensure_supply_item_columns()
    seed_data()

# URL의 ?user=박선우 또는 ?user=서태민 으로 완전 분리 (기본값: 박선우)
def get_current_user():
    legacy_name = request.args.get("user") or request.form.get("user")
    if legacy_name:
        legacy_user = User.query.filter_by(name=legacy_name).first()
        if legacy_user:
            session["user_id"] = legacy_user.user_id

    user_id = session.get("user_id")
    user = User.query.filter_by(user_id=user_id).first() if user_id else None
    if not user:
        return {"is_logged_in": False, "name": "", "univ": "", "student_id": "", "verified": False,
                "manner_score": 4.5, "lend_count": 0, "borrow_count": 0, "account": ""}

    lend_cnt = Trade.query.filter(Trade.owner_name == user.name, Trade.status.in_(["반납완료", "후기완료"])).count()
    borrow_cnt = Trade.query.filter(Trade.requester_name == user.name, Trade.status.in_(["반납완료", "후기완료"])).count()
    received_reviews = Review.query.filter_by(target_user=user.name).all()
    manner_score = round(sum(r.rating for r in received_reviews) / len(received_reviews), 1) if received_reviews else 4.5
    return {"is_logged_in": True, "name": user.name, "univ": user.univ, "student_id": user.student_id,
            "verified": True, "manner_score": manner_score, "lend_count": lend_cnt,
            "borrow_count": borrow_cnt, "account": user.account}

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
            elif trade.status == "대여중 (수령완료)":
                item.status = "대여중"
            elif trade.status in ["반납완료", "후기완료", "취소됨"]:
                item.status = "대여가능"

    if trade.request_post_id:
        req_post = RequestPost.query.get(trade.request_post_id)
        if req_post:
            if trade.status in ["결제대기", "결제완료"]:
                req_post.status = "거래진행중"
            elif trade.status in ["대여중 (수령완료)", "반납완료", "후기완료"]:
                req_post.status = "모집완료"
            elif trade.status == "취소됨":
                req_post.status = "모집중"

# ---------------------------------------------------------
# 진입점: 수요자(박선우) / 공급자(서태민)
# ---------------------------------------------------------
@app.route("/buyer")
def buyer_page():
    user = User.query.filter_by(user_id="buyer1").first()
    if user:
        session["user_id"] = user.user_id
    return redirect(url_for("index"))

@app.route("/seller")
def seller_page():
    user = User.query.filter_by(user_id="seller1").first()
    if user:
        session["user_id"] = user.user_id
    return redirect(url_for("manage"))

# ---------------------------------------------------------
# 메인 / 물품 찾기(수요) / 빌려주기(공급)
# ---------------------------------------------------------
@app.route("/")
def index():
    items = SupplyItem.query.limit(3).all()
    return render_template("index.html", items=items)

@app.route("/items")
def items_list():
    q = request.args.get("q", "").strip()
    items = SupplyItem.query.filter(SupplyItem.name.contains(q)).all() if q else SupplyItem.query.all()
    return render_template("items.html", items=items)

@app.route("/items/<int:item_id>", methods=["GET", "POST"])
def item_detail(item_id):
    user = get_current_user()
    item = SupplyItem.query.get_or_404(item_id)

    if request.method == "POST" and not get_current_user()["is_logged_in"]:
        return redirect(url_for("login"))

    if request.method == "POST":
        # 본인 물품 신청 차단 및 대여가능 상태 검증
        if item.owner == user["name"] or item.status != "대여가능":
            return redirect(url_for("item_detail", item_id=item.id, user=user["name"]))

        action_type = request.form.get("action", "rent")
        days = int(request.form.get("days") or 1)
        place = request.form.get("place") or item.place
        rental_fee = item.price * days

        new_trade = Trade(
            type="빌려주세요 요청",
            supply_item_id=item.id,
            requester_name=user["name"],
            owner_name=item.owner,
            item_name=item.name,
            days=days,
            place=place,
            rental_fee=rental_fee,
            deposit=int(rental_fee * 0.5),
            status="채팅중" if action_type == "chat" else "요청됨"
        )
        db.session.add(new_trade)
        db.session.commit()

        init_msg = f"[{item.name}] 문의드립니다." if action_type == "chat" else f"[{item.name}] {days}일 대여 신청했습니다. (희망장소: {place})"
        db.session.add(ChatMessage(trade_id=new_trade.id, sender=user["name"], text=init_msg))
        db.session.commit()

        return redirect(url_for("manage", user=user["name"], trade_id=new_trade.id))

    related_items = SupplyItem.query.filter(SupplyItem.id != item_id).all()
    is_wished = Wishlist.query.filter_by(user_name=user["name"], item_id=item.id).first() is not None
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

    referrer = request.referrer
    return redirect(referrer or url_for("item_detail", item_id=item.id, user=user["name"]))

@app.route("/lend")
def lend_list():
    q = request.args.get("q", "").strip()
    if q:
        requests_data = RequestPost.query.filter(
            (RequestPost.title.contains(q)) | (RequestPost.content.contains(q))
        ).all()
    else:
        requests_data = RequestPost.query.all()
    return render_template("lend.html", requests=requests_data)

@app.route("/items/new", methods=["GET", "POST"])
@login_required
def item_new():
    user = get_current_user()
    if request.method == "POST":
        image_filename = None
        image = request.files.get("image")
        if image and image.filename:
            filename = secure_filename(image.filename)
            image_filename = f"{int(time.time())}_{filename}"
            image.save(os.path.join(UPLOAD_FOLDER, image_filename))
        new_item = SupplyItem(
            owner=user["name"],
            name=request.form.get("title"),
            price=int(request.form.get("price") or 0),
            place=request.form.get("place") or "캠퍼스 내 협의",
            desc=request.form.get("content"),
            status="대여가능",
            image_filename=image_filename
        )
        db.session.add(new_item)
        db.session.commit()
        return redirect(url_for("items_list", user=user["name"]))
    return render_template("item_new.html")

@app.route("/requests/new", methods=["GET", "POST"])
@login_required
def request_new():
    user = get_current_user()
    if request.method == "POST":
        new_req = RequestPost(
            writer=user["name"],
            title=request.form.get("title"),
            content=request.form.get("content"),
            status="모집중"
        )
        db.session.add(new_req)
        db.session.commit()
        return redirect(url_for("lend_list", user=user["name"]))
    return render_template("request_new.html")

@app.route("/requests/<int:req_id>", methods=["GET", "POST"])
def request_detail(req_id):
    user = get_current_user()
    req = RequestPost.query.get_or_404(req_id)

    if request.method == "POST":
        # 본인 요청글 제안 차단 및 모집중 상태 검증
        if req.writer == user["name"] or req.status != "모집중":
            return redirect(url_for("request_detail", req_id=req.id, user=user["name"]))

        days = int(request.form.get("days") or 1)
        rental_fee = int(request.form.get("rental_fee") or 5000)
        place = request.form.get("place") or "캠퍼스 정문"

        new_trade = Trade(
            type="빌려드릴게요 요청",
            request_post_id=req.id,
            requester_name=req.writer,
            owner_name=user["name"],
            item_name=req.title,
            days=days,
            place=place,
            rental_fee=rental_fee,
            deposit=int(rental_fee * 0.5),
            status="요청됨"
        )
        db.session.add(new_trade)
        db.session.commit()

        init_msg = f"[{req.title}] 빌려드릴 수 있습니다! ({days}일 / 대여료 {rental_fee:,}원 / 장소: {place})"
        db.session.add(ChatMessage(trade_id=new_trade.id, sender=user["name"], text=init_msg))
        db.session.commit()

        return redirect(url_for("manage", user=user["name"], trade_id=new_trade.id))

    return render_template("request_detail.html", req=req)

@app.route("/items/<int:item_id>/delete", methods=["POST"])
@login_required
def item_delete(item_id):
    user = get_current_user()
    item = SupplyItem.query.get_or_404(item_id)
    if item.owner == user["name"]:
        Wishlist.query.filter_by(item_id=item.id).delete()
        trade_ids = [trade.id for trade in Trade.query.filter_by(supply_item_id=item.id).all()]
        if trade_ids:
            ChatMessage.query.filter(ChatMessage.trade_id.in_(trade_ids)).delete(synchronize_session=False)
        Trade.query.filter_by(supply_item_id=item.id).delete(synchronize_session=False)
        db.session.delete(item)
        db.session.commit()
    return redirect(url_for("mypage", user=user["name"]))

@app.route("/requests/<int:req_id>/delete", methods=["POST"])
@login_required
def request_delete(req_id):
    user = get_current_user()
    req = RequestPost.query.get_or_404(req_id)
    if req.writer == user["name"]:
        trade_ids = [trade.id for trade in Trade.query.filter_by(request_post_id=req.id).all()]
        if trade_ids:
            ChatMessage.query.filter(ChatMessage.trade_id.in_(trade_ids)).delete(synchronize_session=False)
        Trade.query.filter_by(request_post_id=req.id).delete(synchronize_session=False)
        db.session.delete(req)
        db.session.commit()
    return redirect(url_for("mypage", user=user["name"]))

# ---------------------------------------------------------
# 거래 관리 & 채팅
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
        return redirect(url_for("manage", user=user["name"], trade_id=target_trade_id))

    chats = ChatMessage.query.filter_by(trade_id=selected_id).all() if selected_id else []
    return render_template("manage.html", trades=trades, chats=chats, selected_id=selected_id)

@app.route("/trade/<int:trade_id>/<action>", methods=["POST"])
@login_required
def trade_action(trade_id, action):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)

    # 거래 당사자 외 접근 차단
    if user["name"] not in [trade.requester_name, trade.owner_name]:
        return redirect(url_for("manage", user=user["name"]))

    if action == "request_rent":
        trade.status = "요청됨"
    elif action == "accept":
        trade.status = "결제대기"
    elif action == "cancel":
        trade.status = "취소됨"
    elif action == "receive":
        trade.status = "대여중 (수령완료)"
    elif action == "return":
        trade.status = "반납완료"

    sync_post_status(trade)
    db.session.commit()
    return redirect(url_for("manage", user=user["name"], trade_id=trade_id))

@app.route("/payment/<int:trade_id>", methods=["GET", "POST"])
@login_required
def payment(trade_id):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)

    if request.method == "POST":
        trade.status = "결제완료"
        sync_post_status(trade)
        db.session.commit()
        return redirect(url_for("manage", user=user["name"], trade_id=trade_id))

    return render_template("payment.html", trade=trade.to_dict(user["name"]))

@app.route("/review/<int:trade_id>", methods=["GET", "POST"])
@login_required
def review(trade_id):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)

    if request.method == "POST":
        trade.status = "후기완료"
        sync_post_status(trade)
        target_user = trade.owner_name if user["name"] == trade.requester_name else trade.requester_name
        db.session.add(Review(
            writer=f"{user['name']} ({user['univ']} 인증)",
            target_user=target_user,
            date=datetime.now().strftime("%Y.%m.%d"),
            item=trade.item_name,
            rating=int(request.form.get("rating") or 5),
            comment=request.form.get("comment"),
            tags=", ".join(request.form.getlist("tags"))
        ))
        db.session.commit()
        return redirect(url_for("mypage", user=user["name"]))

    return render_template("review.html", trade=trade.to_dict(user["name"]))

@app.route("/mypage")
@login_required
def mypage():
    user = get_current_user()
    my_trades_obj = Trade.query.filter(
        (Trade.requester_name == user["name"]) | (Trade.owner_name == user["name"])
    ).all()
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

@app.route("/trade/<int:trade_id>/update_terms", methods=["POST"])
@login_required
def update_trade_terms(trade_id):
    user = get_current_user()
    trade = Trade.query.get_or_404(trade_id)
    if user["name"] not in [trade.requester_name, trade.owner_name]:
        return redirect(url_for("manage", user=user["name"], trade_id=trade_id))
    if trade.status not in ["채팅중", "요청됨"]:
        return redirect(url_for("manage", user=user["name"], trade_id=trade_id))

    trade.days = int(request.form.get("days") or 1)
    trade.rental_fee = int(request.form.get("rental_fee") or 0)
    trade.place = request.form.get("place") or "캠퍼스 내 협의"
    trade.deposit = int(trade.rental_fee * 0.5)
    db.session.add(ChatMessage(
        trade_id=trade.id,
        sender="시스템",
        text=f"[조건 변경] {trade.days}일 / 대여료 {trade.rental_fee:,}원 / 장소: {trade.place}"
    ))
    db.session.commit()
    return redirect(url_for("manage", user=user["name"], trade_id=trade_id))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(user_id=request.form.get("user_id")).first()
        if user and check_password_hash(user.password_hash, request.form.get("password") or ""):
            session["user_id"] = user.user_id
            return redirect(url_for("index"))
    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        user_id = (request.form.get("user_id") or "").strip()
        password = request.form.get("password") or ""
        name = (request.form.get("name") or user_id).strip()
        if user_id and password and not User.query.filter_by(user_id=user_id).first():
            user = User(
                user_id=user_id,
                password_hash=generate_password_hash(password),
                name=name,
                univ=request.form.get("univ_name") or "한국대학교",
                student_id=request.form.get("student_id") or "20250001"
            )
            db.session.add(user)
            db.session.commit()
            session["user_id"] = user.user_id
            return redirect(url_for("index"))
    return render_template("signup.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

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
            elif trade.status == "대여중 (수령완료)":
                item.status = "대여중"
            elif trade.status in ["반납완료", "후기완료", "취소됨"]:
                item.status = "대여가능"

    if trade.request_post_id:
        req_post = RequestPost.query.get(trade.request_post_id)
        if req_post:
            if trade.status in ["결제대기", "결제완료"]:
                req_post.status = "거래진행중"
            elif trade.status in ["대여중 (수령완료)", "반납완료", "후기완료"]:
                req_post.status = "모집완료"
            elif trade.status == "취소됨":
                req_post.status = "모집중"

# ---------------------------------------------------------
# 진입점: 수요자(박선우) / 공급자(서태민)
# ---------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True)
