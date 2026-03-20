"""Main FastAPI application with WebSocket support for realtime collaboration."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import json
import uuid
from datetime import datetime
from typing import Dict, Set, Optional
import asyncio
from pathlib import Path

from app.models import (
    Room,
    DrawEvent,
    User,
    VoiceAnnotation,
    DiagramAnalysisRequest,
    DiagramAnalysisResponse,
)
from app.connection_manager import ConnectionManager
from app.ai_analyzer import DiagramAnalyzer
from app.storage import StorageManager

# Global state
rooms: Dict[str, Room] = {}
connection_manager = ConnectionManager()
diagram_analyzer = DiagramAnalyzer()
storage_manager = StorageManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    # Startup
    print("🚀 Starting Realtime Collab Whiteboard...")
    await storage_manager.initialize()
    
    yield
    
    # Shutdown
    print("👋 Shutting down...")
    await connection_manager.disconnect_all()
    await storage_manager.close()


app = FastAPI(
    title="Realtime Collab Whiteboard",
    description="Multiplayer infinite canvas with AI-powered diagram recognition",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS with restricted origins in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # Add your production domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files (frontend build)
static_path = Path(__file__).parent.parent / "frontend" / "dist"
if static_path.exists():
    app.mount("/assets", StaticFiles(directory=static_path / "assets"), name="assets")


@app.get("/")
async def root():
    """Serve frontend or API info."""
    index_path = static_path / "index.html"
    if index_path.exists():
        return index_path.read_text()
    
    return {
        "message": "Realtime Collab Whiteboard API",
        "version": "0.1.0",
        "endpoints": {
            "websocket": "/ws/{room_id}",
            "create_room": "POST /api/rooms",
            "get_room": "GET /api/rooms/{room_id}",
            "analyze_diagram": "POST /api/analyze",
        }
    }


@app.post("/api/rooms")
async def create_room(name: Optional[str] = None) -> JSONResponse:
    """Create a new whiteboard room."""
    room_id = str(uuid.uuid4())
    room = Room(
        id=room_id,
        name=name or f"Room {room_id[:8]}",
        created_at=datetime.utcnow(),
        users=[],
        draw_events=[],
    )
    rooms[room_id] = room
    
    # Persist to storage
    await storage_manager.save_room(room)
    
    return JSONResponse({
        "room_id": room_id,
        "name": room.name,
        "url": f"/room/{room_id}",
    })


@app.get("/api/rooms/{room_id}")
async def get_room(room_id: str):
    """Get room info and history."""
    room = rooms.get(room_id)
    
    if not room:
        # Try loading from storage
        room = await storage_manager.load_room(room_id)
        if room:
            rooms[room_id] = room
        else:
            raise HTTPException(status_code=404, detail="Room not found")
    
    return {
        "id": room.id,
        "name": room.name,
        "created_at": room.created_at.isoformat(),
        "active_users": len(room.users),
        "draw_events_count": len(room.draw_events),
    }


@app.post("/api/analyze", response_model=DiagramAnalysisResponse)
async def analyze_diagram(request: DiagramAnalysisRequest):
    """
    Analyze a diagram/whiteboard snapshot using AI.
    Detects flowcharts, UML diagrams, wireframes, etc.
    """
    try:
        analysis = await diagram_analyzer.analyze(request.image_data, request.context)
        return analysis
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@app.post("/api/voice-annotation")
async def create_voice_annotation(
    room_id: str,
    user_id: str,
    audio: UploadFile = File(...),
):
    """
    Upload voice annotation audio file.
    Returns transcription and associates with drawing position.
    """
    room = rooms.get(room_id)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    
    # Validate file size (max 10MB)
    content = await audio.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio file too large (max 10MB)")
    
    # Validate audio format
    if not audio.content_type or not audio.content_type.startswith("audio/"):
        raise HTTPException(status_code=400, detail="Invalid audio file")
    
    # Store audio and get URL
    audio_url = await storage_manager.save_audio(room_id, content, audio.content_type)
    
    # Transcribe using Whisper (or fallback to cloud)
    transcription = await diagram_analyzer.transcribe_audio(content)
    
    annotation = VoiceAnnotation(
        id=str(uuid.uuid4()),
        user_id=user_id,
        audio_url=audio_url,
        transcription=transcription,
        timestamp=datetime.utcnow(),
        position=None,  # Client will update via WebSocket
    )
    
    # Broadcast to room
    await connection_manager.broadcast_to_room(
        room_id,
        {
            "type": "voice_annotation",
            "annotation": annotation.model_dump(mode="json"),
        }
    )
    
    return {"annotation_id": annotation.id, "transcription": transcription}


@app.websocket("/ws/{room_id}")
async def websocket_endpoint(websocket: WebSocket, room_id: str):
    """
    WebSocket endpoint for realtime collaboration.
    
    Message types:
    - join: User joins room
    - draw: Drawing event (stroke, shape, text)
    - cursor: Cursor position update
    - clear: Clear canvas
    - undo: Undo last action
    - chat: Text chat message
    """
    # Accept connection
    await websocket.accept()
    
    # Get or create room
    if room_id not in rooms:
        room = await storage_manager.load_room(room_id)
        if not room:
            await websocket.send_json({"type": "error", "message": "Room not found"})
            await websocket.close()
            return
        rooms[room_id] = room
    
    room = rooms[room_id]
    
    # Wait for join message with user info
    try:
        join_msg = await asyncio.wait_for(websocket.receive_json(), timeout=5.0)
        
        if join_msg.get("type") != "join":
            await websocket.send_json({"type": "error", "message": "Expected join message"})
            await websocket.close()
            return
        
        user = User(
            id=join_msg.get("user_id", str(uuid.uuid4())),
            name=join_msg.get("name", "Anonymous"),
            color=join_msg.get("color", "#3B82F6"),
        )
        
    except asyncio.TimeoutError:
        await websocket.send_json({"type": "error", "message": "Join timeout"})
        await websocket.close()
        return
    except Exception as e:
        await websocket.send_json({"type": "error", "message": f"Invalid join message: {e}"})
        await websocket.close()
        return
    
    # Add user to room
    room.users.append(user)
    await connection_manager.connect(user.id, room_id, websocket)
    
    # Send room state to new user
    await websocket.send_json({
        "type": "init",
        "room": {
            "id": room.id,
            "name": room.name,
            "users": [u.model_dump() for u in room.users],
        },
        "history": [e.model_dump(mode="json") for e in room.draw_events[-100:]],  # Last 100 events
    })
    
    # Broadcast user joined
    await connection_manager.broadcast_to_room(
        room_id,
        {"type": "user_joined", "user": user.model_dump()},
        exclude=[user.id],
    )
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_json()
            msg_type = data.get("type")
            
            if msg_type == "draw":
                # Create draw event
                event = DrawEvent(
                    id=str(uuid.uuid4()),
                    user_id=user.id,
                    timestamp=datetime.utcnow(),
                    event_type=data.get("event_type", "stroke"),
                    data=data.get("data", {}),
                )
                
                room.draw_events.append(event)
                
                # Broadcast to all users in room
                await connection_manager.broadcast_to_room(
                    room_id,
                    {"type": "draw", "event": event.model_dump(mode="json")},
                )
                
                # Persist every 10 events
                if len(room.draw_events) % 10 == 0:
                    await storage_manager.save_room(room)
            
            elif msg_type == "cursor":
                # Broadcast cursor position (not stored)
                await connection_manager.broadcast_to_room(
                    room_id,
                    {
                        "type": "cursor",
                        "user_id": user.id,
                        "position": data.get("position"),
                    },
                    exclude=[user.id],
                )
            
            elif msg_type == "clear":
                # Clear canvas
                room.draw_events.clear()
                await connection_manager.broadcast_to_room(
                    room_id,
                    {"type": "clear", "user_id": user.id},
                )
                await storage_manager.save_room(room)
            
            elif msg_type == "undo":
                # Undo last event by user
                user_events = [e for e in room.draw_events if e.user_id == user.id]
                if user_events:
                    last_event = user_events[-1]
                    room.draw_events.remove(last_event)
                    await connection_manager.broadcast_to_room(
                        room_id,
                        {"type": "undo", "event_id": last_event.id},
                    )
                    await storage_manager.save_room(room)
            
            elif msg_type == "chat":
                # Broadcast chat message
                await connection_manager.broadcast_to_room(
                    room_id,
                    {
                        "type": "chat",
                        "user_id": user.id,
                        "user_name": user.name,
                        "message": data.get("message", "")[:500],  # Limit length
                        "timestamp": datetime.utcnow().isoformat(),
                    },
                )
            
            elif msg_type == "ping":
                # Keep-alive
                await websocket.send_json({"type": "pong"})
    
    except WebSocketDisconnect:
        # User disconnected
        pass
    except Exception as e:
        print(f"WebSocket error for user {user.id}: {e}")
    finally:
        # Cleanup
        await connection_manager.disconnect(user.id, room_id)
        
        if user in room.users:
            room.users.remove(user)
        
        # Broadcast user left
        await connection_manager.broadcast_to_room(
            room_id,
            {"type": "user_left", "user_id": user.id},
        )
        
        # Save room state
        await storage_manager.save_room(room)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "active_rooms": len(rooms),
        "active_connections": connection_manager.get_connection_count(),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
