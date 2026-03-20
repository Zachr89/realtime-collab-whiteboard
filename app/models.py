"""Pydantic models for whiteboard data structures."""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional, Dict, Any


class User(BaseModel):
    """Active user in a whiteboard room."""
    id: str
    name: str
    color: str = "#3B82F6"  # Hex color for cursor/strokes


class DrawEvent(BaseModel):
    """A drawing event (stroke, shape, text, etc.)."""
    id: str
    user_id: str
    timestamp: datetime
    event_type: str = Field(
        ...,
        description="Type: stroke, rectangle, circle, text, image, erase"
    )
    data: Dict[str, Any] = Field(
        ...,
        description="Event-specific data (points, dimensions, content, etc.)"
    )


class VoiceAnnotation(BaseModel):
    """Voice note attached to a location on the canvas."""
    id: str
    user_id: str
    audio_url: str
    transcription: str
    timestamp: datetime
    position: Optional[Dict[str, float]] = None  # {x, y} canvas coordinates
    duration_seconds: Optional[float] = None


class Room(BaseModel):
    """A collaborative whiteboard room."""
    id: str
    name: str
    created_at: datetime
    users: List[User] = []
    draw_events: List[DrawEvent] = []
    voice_annotations: List[VoiceAnnotation] = []


class DiagramAnalysisRequest(BaseModel):
    """Request to analyze a diagram/whiteboard snapshot."""
    image_data: str = Field(..., description="Base64-encoded image data")
    context: Optional[str] = Field(None, description="Optional context about the diagram")


class DiagramAnalysisResponse(BaseModel):
    """AI analysis of a diagram."""
    diagram_type: str = Field(
        ...,
        description="Detected type: flowchart, uml, wireframe, architecture, mindmap, freeform"
    )
    description: str = Field(..., description="Natural language description of the diagram")
    entities: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Detected entities (boxes, arrows, labels)"
    )
    suggestions: List[str] = Field(
        default_factory=list,
        description="AI suggestions for improvement"
    )
    confidence: float = Field(..., ge=0.0, le=1.0, description="Analysis confidence score")
