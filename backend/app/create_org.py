"""İlk kurumu ve kurum yöneticisini oluşturur. Üretim kurulumunda bir kez çalıştırılır:

    docker compose exec api python -m app.create_org --org "Kurum adı" --slug kurum --email ad@kurum.org --name "Ad Soyad"

Parola terminalden sorulur, komut satırına yazılmaz.
"""

import argparse
import getpass
import re

from sqlalchemy import select

from .db import SessionLocal
from .models import Organization, RoleMembership, User
from .security import hash_password


def main() -> int:
    parser = argparse.ArgumentParser(description="İlk kurumu ve yöneticisini oluşturur")
    parser.add_argument("--org", required=True)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()

    email = args.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        parser.error("Geçerli bir e-posta adresi girin.")
    if not re.fullmatch(r"[a-z0-9-]{2,60}", args.slug):
        parser.error("Kısa ad yalnız küçük harf, rakam ve tire içerebilir.")
    with SessionLocal() as db, db.begin():
        if db.scalar(select(Organization).where(Organization.slug == args.slug)):
            parser.error("Bu kısa adla bir kurum zaten var.")
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            password = getpass.getpass("Yönetici parolası (en az 10 karakter): ")
            if len(password) < 10 or password != getpass.getpass("Parola tekrar: "):
                parser.error("Parola en az 10 karakter olmalı ve iki giriş aynı olmalı.")
            user = User(email=email, display_name=args.name.strip(), password_hash=hash_password(password))
            db.add(user)
        else:
            print("Bu e-postayla kayıtlı kullanıcı var; mevcut parolası kullanılacak.")
        org = Organization(name=args.org.strip(), slug=args.slug)
        db.add(org)
        db.flush()
        db.add(RoleMembership(org_id=org.id, user_id=user.id, role="admin", title=""))
    print(f"Kurum oluşturuldu: {args.org}. Yönetici: {email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
