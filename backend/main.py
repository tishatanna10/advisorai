"""AdvisorAI API — self-contained FastAPI service with SQLite persistence."""
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json, os
from typing import Optional
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, Session

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./advisorai.db")
# Some hosted providers expose the legacy postgres:// scheme; SQLAlchemy expects postgresql://.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
SECRET_KEY = os.getenv("SECRET_KEY", "advisorai-development-secret-change-me")
ALGORITHM, TOKEN_MINUTES = "HS256", 60 * 24 * 7
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base(); pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2 = OAuth2PasswordBearer(tokenUrl="auth/login")

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True); name = Column(String(120), nullable=False); email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False); created_at = Column(DateTime, default=datetime.utcnow)
    profile = relationship("Profile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    assessments = relationship("Assessment", back_populates="user", cascade="all, delete-orphan")
class Profile(Base):
    __tablename__ = "profiles"
    id = Column(Integer, primary_key=True); user_id = Column(Integer, ForeignKey("users.id"), unique=True)
    age = Column(Integer, nullable=True); gender = Column(String(40)); country = Column(String(80)); state = Column(String(80)); city = Column(String(80))
    education_level = Column(String(100)); college = Column(String(150)); degree = Column(String(120)); branch = Column(String(120)); cgpa = Column(String(20)); graduation_year = Column(String(10)); languages = Column(Text, default="[]"); skills = Column(Text, default="[]"); hobbies = Column(Text, default="[]")
    user = relationship("User", back_populates="profile")
class Assessment(Base):
    __tablename__ = "assessments"
    id = Column(Integer, primary_key=True); user_id = Column(Integer, ForeignKey("users.id")); answers = Column(Text, nullable=False); created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="assessments")
class CareerRecommendation(Base):
    __tablename__ = "career_recommendations"
    id = Column(Integer, primary_key=True); user_id = Column(Integer, ForeignKey("users.id"), nullable=False); career_name = Column(String(160), nullable=False); confidence = Column(Integer, nullable=False); payload = Column(Text, nullable=False); created_at = Column(DateTime, default=datetime.utcnow)
class Roadmap(Base):
    __tablename__ = "roadmaps"
    id = Column(Integer, primary_key=True); user_id = Column(Integer, ForeignKey("users.id"), nullable=False); career_name = Column(String(160), nullable=False); stages = Column(Text, nullable=False); created_at = Column(DateTime, default=datetime.utcnow)
class College(Base):
    __tablename__ = "colleges"
    id = Column(Integer, primary_key=True); name = Column(String(200), unique=True, nullable=False); state = Column(String(80)); degree = Column(String(120)); details = Column(Text, nullable=False)
class Report(Base):
    __tablename__ = "reports"
    id = Column(Integer, primary_key=True); user_id = Column(Integer, ForeignKey("users.id"), nullable=False); filename = Column(String(255), nullable=False); created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(engine)
app = FastAPI(title="AdvisorAI API", version="1.0.0")
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class Signup(BaseModel): name: str = Field(min_length=2, max_length=120); email: EmailStr; password: str = Field(min_length=8, max_length=72)
class Login(BaseModel): email: EmailStr; password: str
class ProfileIn(BaseModel):
    age: Optional[int] = Field(None, ge=13, le=100); gender: Optional[str] = None; country: Optional[str] = None; state: Optional[str] = None; city: Optional[str] = None; education_level: Optional[str] = None; college: Optional[str] = None; degree: Optional[str] = None; branch: Optional[str] = None; cgpa: Optional[str] = None; graduation_year: Optional[str] = None; languages: list[str] = []; skills: list[str] = []; hobbies: list[str] = []
class AssessmentIn(BaseModel): answers: dict[str, int | str | list[str]]
class ChatIn(BaseModel): message: str = Field(min_length=1, max_length=2000)
def db():
    s = SessionLocal()
    try: yield s
    finally: s.close()
def token(user: User): return jwt.encode({"sub": str(user.id), "exp": datetime.now(timezone.utc)+timedelta(minutes=TOKEN_MINUTES)}, SECRET_KEY, algorithm=ALGORITHM)
def current_user(t: str = Depends(oauth2), s: Session = Depends(db)):
    try: uid = int(jwt.decode(t, SECRET_KEY, algorithms=[ALGORITHM])["sub"])
    except (JWTError, ValueError): raise HTTPException(401, "Invalid or expired session")
    u = s.get(User, uid)
    if not u: raise HTTPException(401, "User not found")
    return u
def serialize_profile(p):
    if not p: return {}
    d = {c.name:getattr(p,c.name) for c in p.__table__.columns if c.name not in ("id","user_id")}
    for k in ("languages","skills","hobbies"): d[k] = json.loads(d[k] or "[]")
    return d

CAREERS = [
 {"name":"Software Engineer","confidence":92,"salary":"₹6–24 LPA","scope":"Excellent","difficulty":"Moderate","skills":["Python","JavaScript","Data Structures","Git","SQL"],"roles":["Frontend Engineer","Backend Engineer","Full-stack Developer"],"industries":["SaaS","FinTech","AI"],"why":"Your logical thinking, curiosity and problem-solving profile strongly align with building digital products."},
 {"name":"Data Scientist","confidence":88,"salary":"₹7–25 LPA","scope":"Excellent","difficulty":"High","skills":["Python","Statistics","SQL","Machine Learning","Data Visualization"],"roles":["Data Analyst","ML Engineer","Analytics Consultant"],"industries":["Healthcare","Finance","E-commerce"],"why":"You show an analytical mindset and interest in extracting useful insight from complex information."},
 {"name":"Product Manager","confidence":84,"salary":"₹10–30 LPA","scope":"Strong","difficulty":"Moderate","skills":["Product Strategy","Research","Communication","Analytics","Leadership"],"roles":["Associate PM","Product Analyst","Growth PM"],"industries":["Consumer Tech","EdTech","FinTech"],"why":"Your communication, creativity and ownership preferences fit cross-functional product leadership."},
 {"name":"UX Designer","confidence":80,"salary":"₹5–18 LPA","scope":"Strong","difficulty":"Moderate","skills":["Figma","User Research","Wireframing","Prototyping","Visual Design"],"roles":["UX Designer","UI Designer","Design Researcher"],"industries":["SaaS","Agencies","Consumer Apps"],"why":"Your creative instincts and empathy can translate into intuitive user experiences."},
 {"name":"Business Analyst","confidence":77,"salary":"₹5–16 LPA","scope":"Strong","difficulty":"Moderate","skills":["Excel","SQL","Business Communication","Power BI","Requirements Analysis"],"roles":["Business Analyst","Strategy Analyst","Operations Analyst"],"industries":["Consulting","Banking","Technology"],"why":"You balance structured thinking with the ability to connect business goals and people."}
]
QUESTIONS = [
 ("interests","I enjoy solving puzzles and complex problems."),("interests","I enjoy creating visual or written ideas."),("personality","I feel energised collaborating with a team."),("personality","I like taking the lead when a decision is needed."),("logic","I enjoy working with numbers and patterns."),("communication","I can explain difficult ideas clearly."),("risk","I am comfortable trying uncertain new opportunities."),("creativity","I often find unusual solutions to problems."),("work","I prefer work with clear, measurable outcomes."),("goals","A high salary is important to my career choice."),("education","I would consider higher studies after graduation."),("entrepreneurship","I want to build or lead something of my own."),("interest","Technology products excite me."),("interest","I am interested in people and their behaviour."),("interest","I enjoy understanding how businesses grow."),("interest","I enjoy science and research."),("teamwork","I actively seek feedback to improve."),("leadership","People often trust me to organise work."),("problem_solving","I persist when I do not find an answer quickly."),("work","I prefer a flexible, creative work environment."),("communication","Presenting to a group feels comfortable."),("logic","I enjoy learning how systems work."),("creativity","I notice design details others miss."),("risk","I can make decisions with incomplete information."),("goals","I value meaningful impact in my work."),("education","I am willing to learn new tools consistently."),("interest","My favourite subject is maths or computer science."),("interest","My favourite subject is art, design, or literature."),("interest","My favourite subject is economics or commerce."),("personality","I am curious about why people make choices."),("work","I would like to work remotely or globally."),("teamwork","I enjoy helping peers succeed."),("leadership","I can resolve conflict constructively."),("goals","I want career stability and growth."),("entrepreneurship","I regularly turn ideas into small projects.")]
COLLEGES = [
 {"name":"Indian Institute of Technology, Delhi","state":"Delhi","degree":"B.Tech / M.Tech","fees":"₹8–10 L","placement":"₹20+ LPA median","roi":"Excellent","cutoff":"JEE Advanced"},
 {"name":"BITS Pilani","state":"Rajasthan","degree":"B.E. / M.E.","fees":"₹22–25 L","placement":"₹18+ LPA median","roi":"Strong","cutoff":"BITSAT"},
 {"name":"Vellore Institute of Technology","state":"Tamil Nadu","degree":"B.Tech","fees":"₹8–12 L","placement":"₹8+ LPA average","roi":"Strong","cutoff":"VITEEE"},
 {"name":"IIIT Hyderabad","state":"Telangana","degree":"B.Tech / MS","fees":"₹12–16 L","placement":"₹25+ LPA median","roi":"Excellent","cutoff":"UGEE / JEE Main"}
]
def recommendations(user: User, s: Session):
    a = s.query(Assessment).filter_by(user_id=user.id).order_by(Assessment.created_at.desc()).first()
    if not a: return CAREERS
    ans = json.loads(a.answers); creative=sum(int(ans.get(str(i),3)) for i in [1,7,22,27]); logic=sum(int(ans.get(str(i),3)) for i in [0,4,18,21,26]); people=sum(int(ans.get(str(i),3)) for i in [2,3,5,20,32]); weights={"Software Engineer":logic,"Data Scientist":logic+int(ans.get("15",3)),"Product Manager":people+int(ans.get("14",3)),"UX Designer":creative+int(ans.get("13",3)),"Business Analyst":logic+people}
    ordered=sorted(CAREERS,key=lambda x:weights[x["name"]],reverse=True)
    top=weights[ordered[0]["name"]]
    for c in ordered: c=c; c["confidence"]=min(96,max(68,round(68+(weights[c["name"]]/max(top,1))*28)))
    return ordered

@app.get("/health")
def health(): return {"status":"ok"}
@app.post("/auth/signup", status_code=201)
def signup(data: Signup, s: Session=Depends(db)):
    if s.query(User).filter_by(email=data.email.lower()).first(): raise HTTPException(409,"An account already exists for this email")
    u=User(name=data.name.strip(),email=data.email.lower(),password_hash=pwd.hash(data.password)); s.add(u); s.commit(); s.refresh(u)
    return {"access_token":token(u),"token_type":"bearer","user":{"name":u.name,"email":u.email}}
@app.post("/auth/login")
def login(data: Login, s: Session=Depends(db)):
    u=s.query(User).filter_by(email=data.email.lower()).first()
    if not u or not pwd.verify(data.password,u.password_hash): raise HTTPException(status.HTTP_401_UNAUTHORIZED,"Incorrect email or password")
    return {"access_token":token(u),"token_type":"bearer","user":{"name":u.name,"email":u.email}}
@app.get("/auth/me")
def me(u:User=Depends(current_user)): return {"id":u.id,"name":u.name,"email":u.email}
@app.get("/profile")
def get_profile(u:User=Depends(current_user)): return {"name":u.name,**serialize_profile(u.profile)}
@app.put("/profile")
def update_profile(data:ProfileIn,u:User=Depends(current_user),s:Session=Depends(db)):
    p=u.profile or Profile(user_id=u.id); s.add(p)
    for k,v in data.model_dump().items(): setattr(p,k,json.dumps(v) if k in ("languages","skills","hobbies") else v)
    s.commit(); return {"name":u.name,**serialize_profile(p)}
@app.get("/assessment/questions")
def questions(): return [{"id":str(i),"category":c,"text":q,"scale":["Strongly disagree","Disagree","Neutral","Agree","Strongly agree"]} for i,(c,q) in enumerate(QUESTIONS)]
@app.post("/assessment")
def save_assessment(data:AssessmentIn,u:User=Depends(current_user),s:Session=Depends(db)):
    if len(data.answers)<35: raise HTTPException(422,"Please answer all 35 questions")
    s.add(Assessment(user_id=u.id,answers=json.dumps(data.answers))); s.commit(); return {"message":"Assessment saved","recommendations":recommendations(u,s)}
@app.get("/recommendations")
def get_recommendations(u:User=Depends(current_user),s:Session=Depends(db)): return recommendations(u,s)
@app.get("/roadmap/{career}")
def roadmap(career:str,u:User=Depends(current_user)):
    c=next((x for x in CAREERS if x["name"].lower()==career.lower()),CAREERS[0]); skills=c["skills"]
    return {"career":c["name"],"stages":[{"period":"First 30 days","topics":skills[:2],"projects":["Personal portfolio and learning journal"],"resources":["freeCodeCamp","Coursera"],"certificates":["Google Career Certificate"]},{"period":"3 months","topics":skills[2:4],"projects":["Build one end-to-end case study"],"resources":["roadmap.sh","LinkedIn Learning"],"certificates":["IBM SkillsBuild"]},{"period":"6 months","topics":skills,"projects":["Collaborative real-world project"],"resources":["GitHub","Kaggle"],"certificates":["Relevant professional certification"]},{"period":"1 year","topics":["Specialisation","Interview preparation"],"projects":["Flagship portfolio project"],"resources":["Industry communities"],"certificates":["Advanced specialisation"]}]}
@app.get("/skill-gap/{career}")
def skill_gap(career:str,u:User=Depends(current_user)):
    c=next((x for x in CAREERS if x["name"].lower()==career.lower()),CAREERS[0]); current=(u.profile and json.loads(u.profile.skills or "[]")) or []
    missing=[x for x in c["skills"] if x.lower() not in [z.lower() for z in current]]
    return {"career":c["name"],"current_skills":current,"required_skills":c["skills"],"missing_skills":missing,"resources":[{"title":f"Learn {x}","provider":"Coursera / YouTube","project":f"Build a small {x} practice project"} for x in missing]}
@app.get("/colleges")
def colleges(state:Optional[str]=None,budget:Optional[int]=None,u:User=Depends(current_user)):
    items=[x for x in COLLEGES if not state or x["state"].lower()==state.lower()]
    return items or COLLEGES
@app.post("/chat")
def chat(data:ChatIn,u:User=Depends(current_user),s:Session=Depends(db)):
    q=data.message.lower(); top=recommendations(u,s)[0]
    # The deterministic guide keeps the product useful without third-party credentials.
    fallback = (f"Based on your profile, {top['name']} is your strongest current match ({top['confidence']}%). Start with {', '.join(top['skills'][:2])}, then build one demonstrable project." if "career" in q or "recommend" in q else "Prioritise fit over rankings: compare total cost, median placement, curriculum, location, and entrance cut-off. I have curated college options in the Colleges section." if "college" in q else f"For {top['name']}, focus next on {', '.join(top['skills'][:3])}. Use a 70/30 split between building projects and structured learning." if "skill" in q else "I’m your AdvisorAI guide. Ask me about career choices, skills, colleges, roadmaps, or how to strengthen your profile.")
    key = os.getenv("OPENAI_API_KEY")
    if key:
        try:
            from openai import OpenAI
            context = f"Student: {u.name}. Best current match: {top['name']} ({top['confidence']}%). Answer as a concise, encouraging career advisor. Do not invent admissions data."
            answer = OpenAI(api_key=key).responses.create(model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"), instructions=context, input=data.message).output_text
            return {"answer":answer,"source":"openai"}
        except Exception:
            pass
    return {"answer":fallback,"source":"advisorai"}
@app.get("/report")
def report(u:User=Depends(current_user),s:Session=Depends(db)):
    buf=BytesIO(); pdf=canvas.Canvas(buf,pagesize=A4); w,h=A4
    pdf.setFillColor(HexColor("#101B4B")); pdf.rect(0,0,w,h,fill=1,stroke=0); pdf.setFillColor(HexColor("#FFFFFF")); pdf.setFont("Helvetica-Bold",30); pdf.drawString(54,h-130,"AdvisorAI"); pdf.setFont("Helvetica",16); pdf.drawString(54,h-164,"Personal Career Intelligence Report"); pdf.setFont("Helvetica",11); pdf.drawString(54,h-215,f"Prepared for {u.name} · {datetime.now().strftime('%d %B %Y')}"); pdf.showPage()
    pdf.setFillColor(HexColor("#111827")); pdf.setFont("Helvetica-Bold",22); pdf.drawString(54,h-64,"Your Top Career Matches"); y=h-110
    for c in recommendations(u,s):
        pdf.setFont("Helvetica-Bold",14); pdf.drawString(54,y,f"{c['name']} — {c['confidence']}% match"); pdf.setFont("Helvetica",10); pdf.drawString(54,y-16,c["why"][:95]); pdf.drawString(54,y-31,f"Salary: {c['salary']}   Future scope: {c['scope']}"); y-=72
    pdf.setFont("Helvetica-Bold",18); pdf.drawString(54,y-8,"Next best step"); pdf.setFont("Helvetica",11); pdf.drawString(54,y-29,"Complete your skill gap and follow the personalised 30-day learning plan in AdvisorAI."); pdf.save(); buf.seek(0)
    return StreamingResponse(buf,media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=advisorai-report.pdf"})
