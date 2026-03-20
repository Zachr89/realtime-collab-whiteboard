"""WebSocket connection manager for handling multiple rooms and users."""

from fastapi import WebSocket
from typing import Dict, Set, List
import asyncio


class ConnectionManager:
    """Manages WebSocket connections across multiple rooms."""
    
    def __init__(self):
        # room_id -> set of user_ids
        self.active_rooms: Dict[str, Set[str]] = {}
        
        # user_id -> websocket
        self.active_connections: Dict[str, WebSocket] = {}
        
        # user_id -> room_id (for cleanup)
        self.user_rooms: Dict[str, str] = {}
    
    async def connect(self, user_id: str, room_id: str, websocket: WebSocket):
        """Register a new WebSocket connection."""
        self.active_connections[user_id] = websocket
        self.user_rooms[user_id] = room_id
        
        if room_id not in self.active_rooms:
            self.active_rooms[room_id] = set()
        
        self.active_rooms[room_id].add(user_id)
        
        print(f"✅ User {user_id} joined room {room_id}")
    
    async def disconnect(self, user_id: str, room_id: str):
        """Remove a WebSocket connection."""
        if user_id in self.active_connections:
            del self.active_connections[user_id]
        
        if user_id in self.user_rooms:
            del self.user_rooms[user_id]
        
        if room_id in self.active_rooms:
            self.active_rooms[room_id].discard(user_id)
            
            # Clean up empty rooms
            if not self.active_rooms[room_id]:
                del self.active_rooms[room_id]
        
        print(f"❌ User {user_id} left room {room_id}")
    
    async def broadcast_to_room(
        self,
        room_id: str,
        message: dict,
        exclude: List[str] = None
    ):
        """
        Broadcast a message to all users in a room.
        
        Args:
            room_id: Target room
            message: JSON-serializable message
            exclude: List of user_ids to exclude from broadcast
        """
        if room_id not in self.active_rooms:
            return
        
        exclude = exclude or []
        
        # Get all users in room
        user_ids = self.active_rooms[room_id] - set(exclude)
        
        # Send to all (with error handling)
        disconnected = []
        
        for user_id in user_ids:
            websocket = self.active_connections.get(user_id)
            if not websocket:
                disconnected.append(user_id)
                continue
            
            try:
                await websocket.send_json(message)
            except Exception as e:
                print(f"Failed to send to user {user_id}: {e}")
                disconnected.append(user_id)
        
        # Clean up disconnected users
        for user_id in disconnected:
            await self.disconnect(user_id, room_id)
    
    async def send_to_user(self, user_id: str, message: dict):
        """Send a message to a specific user."""
        websocket = self.active_connections.get(user_id)
        
        if websocket:
            try:
                await websocket.send_json(message)
            except Exception as e:
                print(f"Failed to send to user {user_id}: {e}")
                # Don't auto-disconnect here; let the main loop handle it
    
    def get_room_users(self, room_id: str) -> Set[str]:
        """Get all user IDs in a room."""
        return self.active_rooms.get(room_id, set()).copy()
    
    def get_connection_count(self) -> int:
        """Get total number of active connections."""
        return len(self.active_connections)
    
    async def disconnect_all(self):
        """Disconnect all users (for shutdown)."""
        for user_id in list(self.active_connections.keys()):
            room_id = self.user_rooms.get(user_id)
            if room_id:
                await self.disconnect(user_id, room_id)
