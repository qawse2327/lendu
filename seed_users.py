from werkzeug.security import generate_password_hash

from app import app, db
from models import User


PERSONAS = [
    {
        "user_id": "demo_user",
        "name": "박선우",
        "email": "sunwoo@lendu.ac.kr",
        "univ": "한국대학교",
        "student_id": "20221045",
        "manner_score": 4.8,
        "lend_count": 4,
        "borrow_count": 3,
        "account": "신한은행 110482910421",
    },
    {
        "user_id": "minjun22",
        "name": "김민준",
        "email": "minjun@lendu.ac.kr",
        "univ": "한국대학교",
        "student_id": "20220312",
        "manner_score": 4.9,
        "lend_count": 12,
        "borrow_count": 2,
        "account": "카카오뱅크 333309182734",
    },
    {
        "user_id": "seoyeon23",
        "name": "이서연",
        "email": "seoyeon@lendu.ac.kr",
        "univ": "한국대학교",
        "student_id": "20231108",
        "manner_score": 4.8,
        "lend_count": 9,
        "borrow_count": 4,
        "account": "KB국민은행 458201049281",
    },
    {
        "user_id": "jihun21",
        "name": "박지훈",
        "email": "jihun@lendu.ac.kr",
        "univ": "한국대학교",
        "student_id": "20210877",
        "manner_score": 4.7,
        "lend_count": 7,
        "borrow_count": 5,
        "account": "토스뱅크 100084920192",
    },
    {
        "user_id": "yujin26",
        "name": "최유진",
        "email": "yujin@lendu.ac.kr",
        "univ": "한국대학교",
        "student_id": "20260519",
        "manner_score": 4.6,
        "lend_count": 1,
        "borrow_count": 6,
        "account": "우리은행 100294817263",
    },
    {
        "user_id": "hyunwoo24",
        "name": "정현우",
        "email": "hyunwoo@lendu.ac.kr",
        "univ": "한국대학교",
        "student_id": "20240933",
        "manner_score": 4.5,
        "lend_count": 2,
        "borrow_count": 5,
        "account": "",
    },
]


def main():
    with app.app_context():
        db.create_all()

        for persona in PERSONAS:
            user = User.query.filter_by(user_id=persona["user_id"]).first()
            if user is None:
                user = User(user_id=persona["user_id"])
                db.session.add(user)

            user.password_hash = generate_password_hash("1234")
            user.name = persona["name"]
            user.email = persona["email"]
            user.univ = persona["univ"]
            user.student_id = persona["student_id"]
            user.manner_score = persona["manner_score"]
            user.lend_count = persona["lend_count"]
            user.borrow_count = persona["borrow_count"]
            user.account = persona["account"]

        db.session.commit()

        users = User.query.order_by(User.id.asc()).all()
        print("생성/확인된 총 회원 수:", len(users))
        print("회원 아이디:", ", ".join(user.user_id for user in users))


if __name__ == "__main__":
    main()
