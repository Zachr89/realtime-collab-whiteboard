"""AI-powered diagram analysis using Claude (with fallback to local models)."""

import base64
import io
from typing import Optional
import os
from PIL import Image
import anthropic

from app.models import DiagramAnalysisResponse


class DiagramAnalyzer:
    """Analyzes whiteboard diagrams using multimodal AI."""
    
    def __init__(self):
        self.anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        self.client = anthropic.Anthropic(api_key=self.anthropic_key) if self.anthropic_key else None
    
    async def analyze(
        self,
        image_data: str,
        context: Optional[str] = None
    ) -> DiagramAnalysisResponse:
        """
        Analyze a diagram image and return structured insights.
        
        Args:
            image_data: Base64-encoded image
            context: Optional context about what the diagram represents
        
        Returns:
            DiagramAnalysisResponse with detected type, description, and suggestions
        """
        if not self.client:
            # Fallback to basic analysis without AI
            return self._basic_analysis(image_data)
        
        try:
            # Decode and validate image
            image_bytes = base64.b64decode(image_data.split(",")[1] if "," in image_data else image_data)
            
            # Validate size (max 5MB)
            if len(image_bytes) > 5 * 1024 * 1024:
                raise ValueError("Image too large (max 5MB)")
            
            # Validate it's a real image
            img = Image.open(io.BytesIO(image_bytes))
            img.verify()
            
            # Build prompt
            prompt = self._build_analysis_prompt(context)
            
            # Call Claude with vision
            message = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=1024,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": "image/png",
                                    "data": image_data.split(",")[1] if "," in image_data else image_data,
                                },
                            },
                            {
                                "type": "text",
                                "text": prompt,
                            },
                        ],
                    }
                ],
            )
            
            # Parse response
            response_text = message.content[0].text
            
            return self._parse_analysis_response(response_text)
        
        except Exception as e:
            print(f"AI analysis failed: {e}")
            return self._basic_analysis(image_data)
    
    def _build_analysis_prompt(self, context: Optional[str]) -> str:
        """Build the analysis prompt for Claude."""
        base_prompt = """Analyze this whiteboard diagram and provide:

1. **Diagram Type**: Identify the type (flowchart, UML class diagram, sequence diagram, wireframe, architecture diagram, mind map, or freeform sketch)

2. **Description**: Describe what the diagram shows in 2-3 sentences

3. **Key Entities**: List the main components/boxes/nodes (up to 10)

4. **Suggestions**: Provide 3 actionable suggestions to improve clarity, completeness, or correctness

Format your response as:
TYPE: [diagram type]
DESCRIPTION: [description]
ENTITIES: [entity1], [entity2], ...
SUGGESTIONS:
- [suggestion 1]
- [suggestion 2]
- [suggestion 3]"""
        
        if context:
            base_prompt = f"Context: {context}\n\n{base_prompt}"
        
        return base_prompt
    
    def _parse_analysis_response(self, response: str) -> DiagramAnalysisResponse:
        """Parse Claude's response into structured format."""
        lines = response.strip().split("\n")
        
        diagram_type = "freeform"
        description = ""
        entities = []
        suggestions = []
        
        current_section = None
        
        for line in lines:
            line = line.strip()
            
            if line.startswith("TYPE:"):
                diagram_type = line.replace("TYPE:", "").strip().lower()
            elif line.startswith("DESCRIPTION:"):
                description = line.replace("DESCRIPTION:", "").strip()
            elif line.startswith("ENTITIES:"):
                entity_text = line.replace("ENTITIES:", "").strip()
                entities = [
                    {"name": e.strip(), "type": "box"}
                    for e in entity_text.split(",")
                    if e.strip()
                ]
            elif line.startswith("SUGGESTIONS:"):
                current_section = "suggestions"
            elif current_section == "suggestions" and line.startswith("-"):
                suggestions.append(line[1:].strip())
        
        return DiagramAnalysisResponse(
            diagram_type=diagram_type,
            description=description or "A whiteboard diagram",
            entities=entities,
            suggestions=suggestions,
            confidence=0.85,  # Claude is pretty confident
        )
    
    def _basic_analysis(self, image_data: str) -> DiagramAnalysisResponse:
        """Fallback analysis without AI (just metadata)."""
        try:
            image_bytes = base64.b64decode(image_data.split(",")[1] if "," in image_data else image_data)
            img = Image.open(io.BytesIO(image_bytes))
            
            return DiagramAnalysisResponse(
                diagram_type="freeform",
                description=f"A {img.width}x{img.height} whiteboard diagram",
                entities=[],
                suggestions=[
                    "Enable AI analysis by setting ANTHROPIC_API_KEY",
                    "Export as PNG for better quality",
                    "Add labels to clarify components",
                ],
                confidence=0.3,
            )
        except Exception:
            return DiagramAnalysisResponse(
                diagram_type="unknown",
                description="Unable to analyze diagram",
                entities=[],
                suggestions=["Check image format and size"],
                confidence=0.0,
            )
    
    async def transcribe_audio(self, audio_data: bytes) -> str:
        """
        Transcribe voice annotation audio.
        
        TODO: Integrate with local Whisper model (multimodal-voice-api-proxy)
        For now, returns placeholder.
        """
        # This would integrate with your existing multimodal-voice-api-proxy
        # or call OpenAI Whisper directly
        return "[Audio transcription - integration pending]"
