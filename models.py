from sqlalchemy import Column, Integer, String, ForeignKey
from database import Base
from sqlalchemy.orm import relationship
from datetime import datetime
from sqlalchemy import DateTime

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    email = Column(String)
    password = Column(String)
    points = Column(Integer, default=0)
    role = Column(String, default="student")
    department = Column(String)
    posts = relationship("Post", back_populates="user")
    orders = relationship("Order", back_populates="user")


class Post(Base):
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    content = Column(String)
    image = Column(String, nullable=True)

    user = relationship("User", back_populates="posts")




class Notice(Base):
    __tablename__ = "notices"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    content = Column(String, nullable=False)
    category = Column(String, nullable=False)  
    posted_by = Column(String)
    posted_by_department = Column(String)

class MenuItem(Base):
    __tablename__ = "menu_items"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    price = Column(Integer, nullable=False)


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    item_name = Column(String)
    amount = Column(Integer)
    points_used = Column(Integer, default=0)  # ✅ NEW
    payment_status = Column(String,default="SUCCESS")
    order_status = Column(String, default="Pending")  # ✅ NEW
    created_at = Column(DateTime, default=datetime.utcnow)  # ✅ NEW
    user = relationship("User", back_populates="orders")

# -------------------- LIBRARY --------------------

class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    author = Column(String, nullable=False)
    available = Column(Integer, default=1)


class BookRequest(Base):
    __tablename__ = "book_requests"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    book_id = Column(Integer, ForeignKey("books.id"))

    status = Column(String, default="Pending")  # Pending / Issued / Rejected
    issue_date = Column(DateTime, nullable=True)
    return_date = Column(DateTime, nullable=True)

    user = relationship("User")