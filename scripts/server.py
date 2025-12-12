import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import uvicorn
import json
import threading
import sys
import os

# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from scripts.multi_agent.orchestrator import SurveyOrchestrator

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QueryRequest(BaseModel):
    query: str

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"Error sending to websocket: {e}")

manager = ConnectionManager()
orchestrator = SurveyOrchestrator()

def run_orchestrator(query: str):
    """
    Runs the orchestrator in a separate thread and pushes events to the websocket.
    """
    def event_callback(event):
        # We need to run the async broadcast from this sync thread
        # This is a bit tricky. For now, we'll use a simple fire-and-forget or run_coroutine_threadsafe
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(manager.broadcast(event))
            loop.close()
        except Exception as e:
            # If we are already in an event loop (which we shouldn't be in this thread), handle differently
            # Actually, the manager.broadcast needs to run on the MAIN event loop where the websockets are.
            # So we should use the main loop.
            pass

    # Better approach: Use a queue or run_in_executor?
    # Since FastAPI runs on an event loop, we can use `asyncio.run_coroutine_threadsafe`
    # provided we have access to that loop.
    
    # Simplified: We will just define the callback to use the global loop if possible, 
    # but since this is a thread, we need to be careful.
    
    # Let's try a different pattern: The orchestrator is synchronous. 
    # We can wrap it in an async function and run it in a threadpool.
    pass

# We need a reference to the main loop
main_loop = None

@app.on_event("startup")
async def startup_event():
    global main_loop
    main_loop = asyncio.get_running_loop()

# Global state for feedback
feedback_event = threading.Event()
feedback_data = {}

class FeedbackSubmission(BaseModel):
    score: Optional[float] = None
    action: Optional[str] = None
    data: Optional[Dict[str, Any]] = None

@app.post("/submit_feedback")
async def submit_feedback(submission: FeedbackSubmission):
    global feedback_data
    feedback_data = submission.dict()
    feedback_event.set()
    return {"status": "received"}

# Deprecated but kept for compatibility if needed (though we update frontend)
@app.post("/submit_score")
async def submit_score(submission: FeedbackSubmission):
    return await submit_feedback(submission)

@app.post("/start")
async def start_survey(request: QueryRequest):
    query = request.query
    
    def worker():
        def callback(event):
            if main_loop:
                asyncio.run_coroutine_threadsafe(manager.broadcast(event), main_loop)
        
        def input_callback(request_type, data):
            # Block until user submits score
            print(f"Waiting for user input: {request_type}")
            feedback_event.clear()
            feedback_event.wait()
            return feedback_data

        try:
            orchestrator.run(query, event_callback=callback, input_callback=input_callback)
        except Exception as e:
            print(f"Orchestrator error: {e}")
            if main_loop:
                asyncio.run_coroutine_threadsafe(manager.broadcast({
                    "type": "error",
                    "message": str(e)
                }), main_loop)

    thread = threading.Thread(target=worker)
    thread.start()
    
    return {"status": "started", "query": query}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Handle client messages if any (e.g. feedback)
            pass
    except WebSocketDisconnect:
        manager.disconnect(websocket)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
