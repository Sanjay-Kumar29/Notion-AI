import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import logging
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main_api")

from notion_helper import NotionHelper
from agent import AgentEngine

# Initialize FastAPI
app = FastAPI(title="Notion AI Analyst API")

# Setup CORS to allow React frontend (port 5173) in dev mode
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Instantiate helper and agent
NOTION_TOKEN = os.getenv("NOTION_TOKEN")
notion = NotionHelper(NOTION_TOKEN) if NOTION_TOKEN else None
agent = AgentEngine()

# Pydantic schemas
class ChatRequest(BaseModel):
    message: str
    history: List[Dict[str, Any]] = []

class ConfirmationPayload(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]
    tool_call_id: str
    history: List[Dict[str, Any]]

@app.on_event("startup")
async def startup_event():
    global notion
    token = os.getenv("NOTION_TOKEN")
    if token and not notion:
        notion = NotionHelper(token)
    logger.info("FastAPI backend started.")

@app.on_event("shutdown")
async def shutdown_event():
    if notion:
        await notion.close()
    logger.info("FastAPI backend shutting down.")

@app.get("/databases")
async def get_databases():
    """Lists available databases connected to the integration."""
    global notion
    if not notion:
        token = os.getenv("NOTION_TOKEN")
        if not token:
            raise HTTPException(status_code=400, detail="NOTION_TOKEN is not set in backend/.env file.")
        notion = NotionHelper(token)
        
    try:
        databases = await notion.search_databases()
        return {"databases": databases}
    except Exception as e:
        logger.error(f"Error fetching databases: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat")
async def post_chat(payload: ChatRequest):
    """Processes natural language user requests, routes tools via agent."""
    try:
        response = await agent.run_chat(payload.message, payload.history)
        return response
    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/confirm")
async def post_confirm(payload: ConfirmationPayload = Body(...)):
    """Executes the pending destructive operation and resumes conversation."""
    try:
        # Convert Pydantic payload to dictionary
        conf_data = payload.model_dump()
        response = await agent.execute_confirmed_action(conf_data)
        return response
    except Exception as e:
        logger.error(f"Error in confirm endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

# Mount frontend build folder if it exists (for production build hosting)
frontend_dist = os.path.abspath(os.path.join(os.path.dirname(__file__), "../frontend/dist"))
if os.path.exists(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="static")
    logger.info(f"Mounted React static build directory from {frontend_dist}")
else:
    logger.info("React build directory not found. Serving API endpoints only (CORS enabled).")
