"""Kullanım: python make_admin.py kullanici_adi

Admin yetkisi bilerek bir API adresiyle verilmiyor.
Sunucuya erişimi olan biri elle vermeli.
"""
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from db import engine, User

username = sys.argv[1]
with Session(engine) as session:
    user = session.scalar(select(User).where(User.username == username))
    if user is None:
        sys.exit(f"{username} bulunamadı")
    user.role = "admin"
    session.commit()
    print(f"{username} artık admin")
