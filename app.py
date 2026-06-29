import os
import hashlib
from datetime import datetime
from fastapi import FastAPI, HTTPException, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import psycopg
from psycopg import errors 
from psycopg.rows import dict_row
from dotenv import load_dotenv

# Ensure configuration is loaded
load_dotenv()

# Normalize tool environmental bindings
if os.getenv("TAVILT_API_KEY") and not os.getenv("TAVILY_API_KEY"):
    os.environ["TAVILY_API_KEY"] = os.getenv("TAVILT_API_KEY")

from main import app as graph_app, DATABASE_URL
from tools.flight_tool import search_flights
from tools.hotel_tool import search_hotels
from langchain_core.messages import HumanMessage

app = FastAPI(title="Trabook Travel Planner AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def init_db():
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS search_history (
                    id SERIAL PRIMARY KEY,
                    username VARCHAR(50) NOT NULL,
                    query TEXT NOT NULL,
                    response TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()

init_db()

class UserAuth(BaseModel):
    username: str
    password: str

class TravelQuery(BaseModel):
    query: str
    username: str

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return hash_password(plain_password) == hashed_password

@app.post("/api/signup")
def signup(user: UserAuth):
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                hashed = hash_password(user.password)
                cur.execute("INSERT INTO users (username, password_hash) VALUES (%s, %s)", (user.username, hashed))
                conn.commit()
        return {"status": "success", "message": "User registered successfully"}
    except errors.UniqueViolation: 
        raise HTTPException(status_code=400, detail="Username already exists")

@app.post("/api/login")
def login(user: UserAuth):
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM users WHERE username = %s", (user.username,))
            db_user = cur.fetchone()
            if not db_user or not verify_password(user.password, db_user["password_hash"]):
                raise HTTPException(status_code=401, detail="Invalid username or password")
            return {"status": "success", "username": user.username}

@app.post("/api/generate-itinerary")
def generate_itinerary(payload: TravelQuery):
    if not payload.username or payload.username.lower() in ["", "guest"]:
        raise HTTPException(status_code=403, detail="Session access unverified.")
        
    config = {"configurable": {"thread_id": f"web_{payload.username}_{int(datetime.timestamp(datetime.now()))}"}}
    try:
        result = graph_app.invoke({
            "messages": [HumanMessage(content=payload.query)],
            "user_query": payload.query,
            "flight_results": "",
            "hotel_results": "",
            "itinerary": "",
            "llm_calls": 0
        }, config=config)
        
        final_text = result["itinerary"] if result.get("itinerary") else "Plan compiling complete."
        
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO search_history (username, query, response) VALUES (%s, %s, %s)", (payload.username, payload.query, final_text))
                conn.commit()
        return {"response": final_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/live-flights")
def get_live_flights(destination: str = Query("Tokyo")):
    """
    Returns verified structured live flight streams matching UI query demands.
    """
    data_out = search_flights(destination)
    return {"success": True, "data": data_out}

@app.get("/api/live-hotels")
def get_live_hotels(destination: str = Query("Tokyo")):
    """
    Returns verified real-time hotel listing tables matching UI query demands with prices in Rupees (₹).
    """
    data_out = search_hotels(destination)
    return {"success": True, "data": data_out}

@app.get("/api/history/{username}")
def get_history(username: str):
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT query, response, created_at FROM search_history WHERE username = %s ORDER BY created_at DESC", (username,))
            logs = cur.fetchall()
            for log in logs:
                log["created_at"] = log["created_at"].strftime("%Y-%m-%d %H:%M:%S")
            return logs

@app.get("/")
def read_index():
    return FileResponse("static/index.html")

if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")