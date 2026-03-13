from unittest import result

from fastapi import FastAPI, Depends, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from pydantic import BaseModel
from fastapi.encoders import jsonable_encoder
import shutil
import os
from fastapi import Body
import models
from database import engine, get_db
from datetime import datetime, timedelta
# -------------------- APP SETUP --------------------

app = FastAPI()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create tables ONCE
if not os.path.exists("database.db"):
    open("database.db", "w").close()
models.Base.metadata.create_all(bind=engine)

# -------------------- REQUEST MODELS --------------------

class LoginRequest(BaseModel):
    email: str
    password: str

# -------------------- ROUTES --------------------

@app.get("/")
def home():
    return {"message": "Welcome to UniPulse Backend"}

# -------------------- AUTH --------------------

@app.post("/signup")
def signup(
    name: str,
    email: str,
    password: str,
    department: str | None = None,
    role: str='student',
    db: Session = Depends(get_db)
):
    existing = db.query(models.User).filter(models.User.email == email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    points = 0 if role in ["canteen_admin", "library_admin"] else 10
    user = models.User(
        name=name,
        email=email,
        password=password,
        department=department,
        role=role,
        points=10
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {"message": "Signup successful"}

@app.post("/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(
        models.User.email == data.email
    ).first()

    if not user or user.password != data.password:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return {
        "message": "Login successful",
        "user_id": user.id,
        "name": user.name,
        "role": user.role,
        "department": user.department,
        "points": user.points
    }

# -------------------- NOTICES --------------------

@app.post("/add-notice")
def add_notice(
    title: str,
    content: str,
    category: str,
    user_id: int,
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()

    if not user:
        return {"message": "User not found"}

    category = category.strip().capitalize()  # 🔥 FIX

    # ROLE RULES
    if user.role == "student" and category == "Exam":
        return {"message": "Students cannot post exam notices"}

    notice = models.Notice(
        title=title,
        content=content,
        category=category,
        posted_by=user.name,
        posted_by_department=user.department
    )
    db.add(notice)
    db.commit()
    db.refresh(notice)

    return {"message": "Notice added successfully"}


@app.get("/notices/{user_id}")
def get_notices(user_id: int, category: str = None, db: Session = Depends(get_db)):

    user = db.query(models.User).filter(models.User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Base query depending on role
    if user.role == "teacher":
        query = db.query(models.Notice)

    else:
        query = db.query(models.Notice).filter(
            (models.Notice.posted_by_department == user.department) |
            (models.Notice.category == "General")
        )

    # Apply category filter if selected
    if category and category != "All":
        query = query.filter(models.Notice.category == category)

    notices = query.order_by(models.Notice.id.desc()).all()

    return jsonable_encoder(notices)

@app.get("/notices/{category}")
def get_notices_by_category(category: str, db: Session = Depends(get_db)):
    notices = db.query(models.Notice).filter(
        models.Notice.category == category
    ).order_by(models.Notice.id.desc()).all()
    return jsonable_encoder(notices)

# -------------------- PROFILE --------------------

@app.get("/profile/{user_id}")
def get_profile(user_id: int, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "points": user.points,
        "role": user.role,
        "department": user.department
    }

# -------------------- POSTS (FEED) --------------------

@app.post("/add-post")
def add_post(
    user_id: int = Form(...),
    content: str = Form(""),
    image: UploadFile = File(None),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    image_filename = None

    if image:
        image_filename = f"{user_id}_{image.filename}"
        image_path = os.path.join(UPLOAD_DIR, image_filename)
        with open(image_path, "wb") as buffer:
            shutil.copyfileobj(image.file, buffer)

    post = models.Post(
        user_id=user_id,
        content=content,
        image=image_filename
    )

    db.add(post)
    if user.role not in ["canteen_admin", "library_admin"]:
        user.points += 5
    db.commit()
    db.refresh(post)

    return {
        "message": "Post added successfully",
        "points_awarded": 5,
        "total_points": user.points,
        "image": image_filename
    }

@app.get("/feed")
def get_feed(db: Session = Depends(get_db)):
    posts = db.query(models.Post).order_by(models.Post.id.desc()).all()

    result = []
    for post in posts:
        result.append({
            "id": post.id,
            "content": post.content,
            "image": post.image,
            "user": {
                "name": post.user.name,
                "department": post.user.department,
                "role": post.user.role
            }
        })

    return result

# -------------------- CANTEEN --------------------

@app.post("/add-menu")
def add_menu(name: str, price: int, db: Session = Depends(get_db)):
    item = models.MenuItem(name=name, price=price)
    db.add(item)
    db.commit()
    return {"message": "Menu item added"}

@app.post("/delete-menu-item")
def delete_menu_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(models.MenuItem).filter(models.MenuItem.id == item_id).first()

    if not item:
        return {"message": "Menu item not found"}

    db.delete(item)
    db.commit()

    return {"message": "Menu item deleted successfully"}

@app.get("/menu")
def get_menu(db: Session = Depends(get_db)):
    return jsonable_encoder(db.query(models.MenuItem).all())

@app.post("/place-order")
def place_order(
    user_id: int,
    item_name: str,
    amount: int,
    points_to_use: int = 0,
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if points_to_use > user.points:
        raise HTTPException(status_code=400, detail="Not enough points")

    if 0 < points_to_use < 50:
        raise HTTPException(
            status_code=400,
            detail="Minimum 50 points required"
        )

    discount = points_to_use // 10
    final_amount = max(amount - discount, 0)
    user.points -= points_to_use

    order = models.Order(
        user_id=user_id,
        item_name=item_name,
        amount=final_amount,
        points_used=points_to_use,
        payment_status="SUCCESS",
        order_status="Pending"
    )

    db.add(order)
    db.commit()

    return {
    "message": "Order placed successfully",
    "original_amount": amount,
    "points_used": points_to_use,
    "final_amount": final_amount,
    "remaining_points": user.points,
    "transaction_id": f"DUMMY_TXN_{order.id}"
}

@app.get("/orders")
def get_orders(user_id: int = None,db: Session = Depends(get_db)):
    if user_id:
        orders = db.query(models.Order).filter(models.Order.user_id == user_id).order_by(models.Order.id.desc()).all()
    else:
        orders = db.query(models.Order).order_by(models.Order.id.desc()).all()
    result = []
    for o in orders:
        user = db.query(models.User).filter(models.User.id == o.user_id).first()

        result.append({
            "id": o.id,
            "item_name": o.item_name,
            "amount": o.amount,
            "points_used": o.points_used,
            "payment_status": o.payment_status,
            "order_status": o.order_status,
            "created_at": str(o.created_at),
            "user": {
                "name": user.name if user else "Unknown",
                "department": user.department if user else "Unknown"
            }
        })

    return jsonable_encoder(result)

@app.post("/mark-delivered")
def mark_delivered(order_id: int, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.id == order_id).first()

    if not order:
        return {"message": "Order not found"}

    order.order_status = "DELIVERED"
    db.commit()

    return {"message": "Order marked as delivered"}


@app.post("/update-order-status")
def update_order_status(
    order_id: int = Body(...),
    status: str = Body(...),
    db: Session = Depends(get_db)
):
    order = db.query(models.Order).filter(models.Order.id == order_id).first()

    if not order:
        return {"message": "Order not found"}

    order.order_status = status
    db.commit()

    return {"message": "Order updated"}
# -------------------- LEADERBOARD --------------------

@app.get("/leaderboard")
def leaderboard(db: Session = Depends(get_db)):
    users = db.query(models.User).filter(
        models.User.role.in_(["student"])
    ).order_by(models.User.points.desc()
    ).all()

    return [
        {"rank": i + 1, "name": u.name, "points": u.points}
        for i, u in enumerate(users)
    ]


@app.get("/books")
def get_books(db: Session = Depends(get_db)):
    books = db.query(models.Book).all()
    return[
        {
            "id": b.id,
            "title": b.title,
            "author": b.author,
            "available": b.available
        }
        for b in books
    ]
    return jsonable_encoder(books)

@app.post("/add-book")
def add_book(title: str, author: str, quantity: int, db: Session = Depends(get_db)):

    book = models.Book(
        title=title,
        author=author,
        available=quantity
    )

    db.add(book)
    db.commit()

    return {"message": "Book added successfully"}

@app.post("/request-book")
def request_book(user_id: int, book_id: int, db: Session = Depends(get_db)):

    book = db.query(models.Book).filter(models.Book.id == book_id).first()

    if not book:
        return {"message": "Book not found"}

    if book.available <= 0:
        return {"message": "Book not available"}

    # ⭐ Only block if request is still active
    existing = db.query(models.BookRequest).filter(
        models.BookRequest.user_id == user_id,
        models.BookRequest.book_id == book_id,
        models.BookRequest.status.in_(["Pending", "Approved"])
    ).first()

    if existing:
        return {"message": "You already have an active request for this book"}

    request = models.BookRequest(
        user_id=user_id,
        book_id=book_id,
        status="Pending"
    )

    db.add(request)
    db.commit()

    return {"message": "Request submitted"}

    db.add(request)
    db.commit()

    return {"message": "Request submitted"}

@app.get("/book-requests")
def get_book_requests(db: Session = Depends(get_db)):

    requests = db.query(models.BookRequest).order_by(
        models.BookRequest.id.desc()
    ).all()

    result = []

    for r in requests:
        user = db.query(models.User).filter(models.User.id == r.user_id).first()
        book = db.query(models.Book).filter(models.Book.id == r.book_id).first()

        result.append({
            "id": r.id,
            "status": r.status,
            "user": user.name if user else "Unknown",
            "book": book.title if book else "Unknown"
        })

    return result

@app.post("/approve-book")
def approve_book(request_id: int, days: int = 14, db: Session = Depends(get_db)):

    req = db.query(models.BookRequest).filter(
        models.BookRequest.id == request_id
    ).first()

    if not req:
        return {"message": "Request not found"}

    book = db.query(models.Book).filter(models.Book.id == req.book_id).first()

    if book.available <= 0:
        return {"message": "Book not available"}

    issue = datetime.utcnow()
    return_date = issue + timedelta(days=days)

    req.status = "Issued"
    req.issue_date = issue
    req.return_date = return_date

    book.available -= 1

    db.commit()

    return {
        "message": "Book issued",
        "issue_date": issue.strftime("%d %B %Y"),
        "return_date": return_date
    }

@app.post("/delete-book")
def delete_book(book_id: int, db: Session = Depends(get_db)):
    book = db.query(models.Book).filter(models.Book.id == book_id).first()

    if not book:
        return {"message": "Book not found"}

    db.delete(book)
    db.commit()

    return {"message": "Book deleted successfully"}

@app.post("/return-book")
def return_book(request_id: int, db: Session = Depends(get_db)):

    req = db.query(models.BookRequest).filter(
        models.BookRequest.id == request_id
    ).first()

    if not req:
        return {"message": "Request not found"}

    book = db.query(models.Book).filter(models.Book.id == req.book_id).first()

    if not book:
        return {"message": "Book not found"}
    req.status = "Returned"
    book.available += 1

    db.commit()

    return {"message": "Book returned successfully"}

@app.get("/my-books/{user_id}")
def get_my_books(user_id: int, db: Session = Depends(get_db)):

    requests = db.query(models.BookRequest).filter(
        models.BookRequest.user_id == user_id,
        models.BookRequest.status == "Issued"
    ).all()

    result = []

    for r in requests:
        book = db.query(models.Book).filter(
            models.Book.id == r.book_id
        ).first()
    
    from datetime import datetime

    remaining_days = None

    if r.return_date:
      remaining_days = (r.return_date - datetime.utcnow()).days

    result.append({
    "book": book.title if book else "Unknown",
    "issue_date": r.issue_date.strftime("%d %b %Y") if r.issue_date else None,
    "return_date": r.return_date.strftime("%d %b %Y") if r.return_date else None,
    "remaining_days": remaining_days,
    "status": r.status
})
        
@app.post("/like-post")
def like_post(post_id: int, db: Session = Depends(get_db)):

    post = db.query(models.Post).filter(models.Post.id == post_id).first()

    if not post:
        return {"message": "Post not found"}

    post.likes += 1

    db.commit()

    return {"message": "Post liked"}

    return result