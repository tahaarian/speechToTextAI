"""Ava speech-to-text API. Set a strong APP_SECRET before deployment."""
import os, uuid, logging
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from pydantic import BaseModel, EmailStr, Field
from passlib.context import CryptContext
from jose import jwt, JWTError

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log=logging.getLogger("ava")
ROOT=Path(__file__).resolve().parent.parent
DB_URL=os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'ava.sqlite3'}")
engine=create_engine(DB_URL, connect_args={"check_same_thread":False} if DB_URL.startswith("sqlite") else {})
SessionMaker=sessionmaker(bind=engine,autoflush=False,autocommit=False)
Base=declarative_base()
ALGO="HS256"
APP_SECRET=os.getenv("APP_SECRET", "")
if not APP_SECRET and os.getenv("ENVIRONMENT", "development") == "production":
    raise RuntimeError("APP_SECRET must be set in production")
if not APP_SECRET: APP_SECRET="development-only-change-me"
crypt=CryptContext(schemes=["bcrypt"], deprecated="auto")

class Account(Base):
    __tablename__="accounts"
    id=Column(Integer,primary_key=True)
    email=Column(String(254),unique=True,index=True,nullable=False)
    username=Column(String(50),unique=True,index=True,nullable=False)
    password_hash=Column(String(255),nullable=False)
    created_at=Column(DateTime,default=lambda:datetime.now(timezone.utc))
class Job(Base):
    __tablename__="jobs"
    id=Column(Integer,primary_key=True)
    account_id=Column(Integer,ForeignKey("accounts.id"),index=True,nullable=False)
    filename=Column(String(255),nullable=False)
    language=Column(String(2),nullable=False)
    text=Column(Text,nullable=False)
    created_at=Column(DateTime,default=lambda:datetime.now(timezone.utc))
Base.metadata.create_all(engine)

class RegisterIn(BaseModel):
    email:EmailStr
    username:str=Field(min_length=2,max_length=50,pattern=r"^[\w.-]+$")
    password:str=Field(min_length=8,max_length=72)
class LoginIn(BaseModel):
    email:EmailStr
    password:str=Field(min_length=1,max_length=72)
class AuthOut(BaseModel):
    access_token:str
    token_type:str="bearer"
class AccountOut(BaseModel):
    id:int; email:str; username:str; created_at:datetime
class JobOut(BaseModel):
    id:int; filename:str; language:str; text:str; created_at:datetime

def db_session():
    session=SessionMaker()
    try: yield session
    finally: session.close()
def issue_token(account_id:int):
    return jwt.encode({"sub":str(account_id),"exp":datetime.now(timezone.utc)+timedelta(hours=12)},APP_SECRET,algorithm=ALGO)
def current_account(authorization:Optional[str]=__import__("fastapi").Header(default=None), db:Session=Depends(db_session)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401,detail="ورود لازم است")
    try:
        claims=jwt.decode(authorization.split(None,1)[1],APP_SECRET,algorithms=[ALGO])
        account_id=int(claims["sub"])
    except (JWTError,ValueError,KeyError):
        raise HTTPException(status_code=401,detail="نشست نامعتبر یا منقضی شده است")
    account=db.query(Account).filter(Account.id==account_id).first()
    if not account: raise HTTPException(status_code=401,detail="کاربر یافت نشد")
    return account

app=FastAPI(title="Ava Speech to Text",version="1.0.0")
app.mount("/static",StaticFiles(directory=str(ROOT/"frontend"/"static")),name="static")
LANGUAGES={"fa":{"name":"فارسی","direction":"rtl"},"en":{"name":"English","direction":"ltr"},"de":{"name":"Deutsch","direction":"ltr"}}
EXTS={".wav",".mp3",".ogg",".flac",".m4a",".webm",".mp4",".mpeg",".mpga"}
MAX_BYTES=25*1024*1024

@app.get("/",include_in_schema=False)
def home(): return FileResponse(ROOT/"frontend"/"templates"/"index.html")
@app.get("/health")
def health(): return {"status":"ok"}
@app.get("/api/languages")
def languages(): return LANGUAGES
@app.post("/api/auth/signup",response_model=AuthOut)
def signup(body:RegisterIn,db:Session=Depends(db_session)):
    if db.query(Account).filter((Account.email==body.email)|(Account.username==body.username)).first():
        raise HTTPException(status_code=409,detail="ایمیل یا نام کاربری قبلاً ثبت شده است")
    user=Account(email=body.email,username=body.username,password_hash=crypt.hash(body.password))
    db.add(user)
    try: db.commit(); db.refresh(user)
    except Exception:
        db.rollback(); raise HTTPException(status_code=409,detail="حساب با این مشخصات موجود است")
    return {"access_token":issue_token(user.id)}
@app.post("/api/auth/login",response_model=AuthOut)
def login(body:LoginIn,db:Session=Depends(db_session)):
    user=db.query(Account).filter(Account.email==body.email).first()
    if not user or not crypt.verify(body.password,user.password_hash):
        raise HTTPException(status_code=401,detail="ایمیل یا رمز عبور اشتباه است")
    return {"access_token":issue_token(user.id)}
@app.get("/api/auth/me",response_model=AccountOut)
def me(user:Account=Depends(current_account)): return user

async def mock_or_tinyasr(path:Path,language:str)->str:
    """Mock default keeps setup light. Replace with verified tinyasr inference adapter."""
    examples={"fa":"پردازش آزمایشی انجام شد. برای رونویسی واقعی، آداپتور tinyasr را پیکربندی کنید.","en":"Mock transcription complete. Configure the tinyasr adapter for real inference.","de":"Testverarbeitung abgeschlossen. Für echte Erkennung den tinyasr-Adapter konfigurieren."}
    return examples[language]

@app.post("/api/transcribe",response_model=JobOut)
async def transcribe(file:UploadFile=File(...),language:str=Form("fa"),db:Session=Depends(db_session),user:Account=Depends(current_account)):
    if language not in LANGUAGES: raise HTTPException(400,"زبان پشتیبانی نمی‌شود")
    ext=Path(file.filename or "audio").suffix.lower()
    if ext not in EXTS: raise HTTPException(400,"فرمت فایل پشتیبانی نمی‌شود")
    temp_dir=ROOT/"uploads"; temp_dir.mkdir(exist_ok=True)
    temp=temp_dir/(uuid.uuid4().hex+ext); size=0
    try:
        with temp.open("wb") as out:
            while True:
                chunk=await file.read(1024*1024)
                if not chunk: break
                size+=len(chunk)
                if size>MAX_BYTES: raise HTTPException(413,"حداکثر حجم فایل ۲۵ مگابایت است")
                out.write(chunk)
        if size==0: raise HTTPException(400,"فایل صوتی خالی است")
        text=await mock_or_tinyasr(temp,language)
    finally:
        await file.close()
        temp.unlink(missing_ok=True)
    item=Job(account_id=user.id,filename=Path(file.filename or "audio").name[:255],language=language,text=text)
    db.add(item);db.commit();db.refresh(item)
    return item
@app.get("/api/history",response_model=list[JobOut])
def history(db:Session=Depends(db_session),user:Account=Depends(current_account)):
    return db.query(Job).filter(Job.account_id==user.id).order_by(Job.created_at.desc()).limit(100).all()
