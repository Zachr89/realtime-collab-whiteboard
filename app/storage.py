"""Storage layer for persisting rooms and media (Redis + S3/local)."""

import json
import os
from pathlib import Path
from typing import Optional
import aiofiles
from datetime import datetime

from app.models import Room


class StorageManager:
    """
    Manages persistence of rooms and media files.
    
    Uses JSON file storage by default (for easy development).
    Production should use Redis for room state + S3 for media.
    """
    
    def __init__(self):
        self.storage_dir = Path("data")
        self.rooms_dir = self.storage_dir / "rooms"
        self.media_dir = self.storage_dir / "media"
    
    async def initialize(self):
        """Create storage directories."""
        self.rooms_dir.mkdir(parents=True, exist_ok=True)
        self.media_dir.mkdir(parents=True, exist_ok=True)
        print(f"📁 Storage initialized at {self.storage_dir}")
    
    async def save_room(self, room: Room):
        """Persist room state to disk."""
        room_file = self.rooms_dir / f"{room.id}.json"
        
        # Serialize to JSON
        data = {
            "id": room.id,
            "name": room.name,
            "created_at": room.created_at.isoformat(),
            "users": [u.model_dump() for u in room.users],
            "draw_events": [e.model_dump(mode="json") for e in room.draw_events],
            "voice_annotations": [v.model_dump(mode="json") for v in room.voice_annotations],
        }
        
        async with aiofiles.open(room_file, "w") as f:
            await f.write(json.dumps(data, indent=2))
    
    async def load_room(self, room_id: str) -> Optional[Room]:
        """Load room state from disk."""
        room_file = self.rooms_dir / f"{room_id}.json"
        
        if not room_file.exists():
            return None
        
        try:
            async with aiofiles.open(room_file, "r") as f:
                content = await f.read()
                data = json.loads(content)
            
            # Reconstruct Room object
            return Room(
                id=data["id"],
                name=data["name"],
                created_at=datetime.fromisoformat(data["created_at"]),
                users=[],  # Don't restore users (they'll rejoin)
                draw_events=[
                    {
                        "id": e["id"],
                        "user_id": e["user_id"],
                        "timestamp": datetime.fromisoformat(e["timestamp"]),
                        "event_type": e["event_type"],
                        "data": e["data"],
                    }
                    for e in data.get("draw_events", [])
                ],
                voice_annotations=data.get("voice_annotations", []),
            )
        
        except Exception as e:
            print(f"Failed to load room {room_id}: {e}")
            return None
    
    async def save_audio(self, room_id: str, audio_data: bytes, content_type: str) -> str:
        """
        Save audio file and return URL.
        
        Args:
            room_id: Room ID
            audio_data: Audio file bytes
            content_type: MIME type (audio/webm, audio/mp3, etc.)
        
        Returns:
            URL to access the audio file
        """
        # Generate filename
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        ext = content_type.split("/")[1] if "/" in content_type else "webm"
        filename = f"{room_id}_{timestamp}.{ext}"
        
        # Save to disk
        audio_path = self.media_dir / filename
        
        async with aiofiles.open(audio_path, "wb") as f:
            await f.write(audio_data)
        
        # Return URL (relative)
        return f"/media/{filename}"
    
    async def close(self):
        """Cleanup on shutdown."""
        pass  # No connections to close for file storage
