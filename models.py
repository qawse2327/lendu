from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class SupplyItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    owner = db.Column(db.String(50), nullable=False)
    category = db.Column(db.String(30), default="생활/취미")  # 전공서적, 전자기기, 생활/취미
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    place = db.Column(db.String(100), default="캠퍼스 내 협의")
    desc = db.Column(db.Text, default="")
    status = db.Column(db.String(20), default="대여가능")  # 대여가능, 예약중, 대여중
    image_filename = db.Column(db.String(200), nullable=True)

class RequestPost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    writer = db.Column(db.String(50), nullable=False)
    category = db.Column(db.String(30), default="생활/취미")
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, default="")
    status = db.Column(db.String(20), default="모집중")    # 모집중, 거래진행중, 모집완료
    image_filename = db.Column(db.String(200), nullable=True)

class Trade(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(50), nullable=False)          # "빌려주세요 요청" / "빌려드릴게요 요청"
    supply_item_id = db.Column(db.Integer, db.ForeignKey("supply_item.id"), nullable=True)
    request_post_id = db.Column(db.Integer, db.ForeignKey("request_post.id"), nullable=True)
    requester_name = db.Column(db.String(50), nullable=False) # 수요자
    owner_name = db.Column(db.String(50), nullable=False)     # 공급자
    item_name = db.Column(db.String(100), nullable=False)
    days = db.Column(db.Integer, default=1)
    place = db.Column(db.String(100), default="캠퍼스 내 협의")
    rental_fee = db.Column(db.Integer, default=0)
    deposit = db.Column(db.Integer, default=0)
    status = db.Column(db.String(30), default="요청됨")
    payment_method = db.Column(db.String(100), default="")

    def to_dict(self, current_name):
        other = self.requester_name if current_name == self.owner_name else self.owner_name
        return {
            "id": self.id,
            "type": self.type,
            "supply_item_id": self.supply_item_id,
            "request_post_id": self.request_post_id,
            "partner": f"{other} (학교 인증 완료)",
            "partner_name": other,
            "requester_name": self.requester_name,
            "owner_name": self.owner_name,
            "item_name": self.item_name,
            "days": self.days,
            "place": self.place,
            "rental_fee": self.rental_fee,
            "deposit": self.deposit,
            "status": self.status,
            "payment_method": self.payment_method,
        }

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    trade_id = db.Column(db.Integer, db.ForeignKey("trade.id"), nullable=False)
    sender = db.Column(db.String(50), nullable=False)
    text = db.Column(db.Text, nullable=False)

class Wishlist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_name = db.Column(db.String(50), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey("supply_item.id"), nullable=False)

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    trade_id = db.Column(db.Integer, db.ForeignKey("trade.id"), nullable=True)
    writer = db.Column(db.String(100), nullable=False)
    target_user = db.Column(db.String(50), nullable=False)
    date = db.Column(db.String(20), nullable=False)
    item = db.Column(db.String(100), nullable=False)
    rating = db.Column(db.Integer, default=5)
    comment = db.Column(db.Text, default="")
    tags = db.Column(db.Text, default="")

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(100), default="")
    univ = db.Column(db.String(50), default="한국대학교")
    student_id = db.Column(db.String(30), default="20250001")
    account = db.Column(db.String(100), default="")
    manner_score = db.Column(db.Float, default=4.5)
    lend_count = db.Column(db.Integer, default=0)
    borrow_count = db.Column(db.Integer, default=0)

class Dispute(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    trade_id = db.Column(db.Integer, db.ForeignKey("trade.id"), nullable=False)
    reporter_name = db.Column(db.String(50), nullable=False)
    dispute_type = db.Column(db.String(30), default="파손")
    reason = db.Column(db.Text, nullable=False)
    image_filename = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(30), default="보증금보류")
    created_at = db.Column(db.String(30), default="")