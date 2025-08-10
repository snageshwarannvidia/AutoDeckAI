import asyncio
import aiohttp
import json
import time
from typing import Dict, Any, List, Optional
from core.config import NGC_CONFIG, CONTENT_CONFIG
from utils.logger import logger
from app.logging_config import log_ai_call

class NVIDIALLMClient:
    """Client for NVIDIA LLM API integration"""
    
    def __init__(self):
        self.api_key = NGC_CONFIG["api_key"]
        self.endpoint = NGC_CONFIG["endpoint"]
        self.model = NGC_CONFIG["model"]
        self.max_tokens = NGC_CONFIG["max_tokens"]
        self.temperature = NGC_CONFIG["temperature"]
        self.timeout = NGC_CONFIG["timeout"]
        self.max_retries = NGC_CONFIG["max_retries"]
    
    async def generate_slide_content(self, prompt: str, context: str = "", settings: Dict[str, Any] = None) -> Dict[str, Any]:
        """Generate slide content from prompt and context"""
        try:
            # Default settings
            if settings is None:
                settings = {"include_images": True}
                
            system_prompt = self._create_system_prompt(settings)
            user_prompt = self._create_user_prompt(prompt, context, settings)
            
            response = await self._make_api_call(system_prompt, user_prompt)
            return self._parse_slide_response(response, settings)
            
        except Exception as e:
            logger.error(f"Error generating slide content: {str(e)}")
            raise
    
    def _create_system_prompt(self, settings: Dict[str, Any]) -> str:
        """Create system prompt for slide generation"""
        include_images = settings.get("include_images", True)
        
        base_prompt = """You are an expert presentation designer. Your task is to create comprehensive professional PowerPoint slide content.

REQUIREMENTS:
1. Generate 8-12 slides maximum for any topic
2. Use professional corporate tone: technology-focused, innovative, business-oriented
3. Structure each slide with descriptive titles and comprehensive bullet points (8-10 points per slide when appropriate)
4. Include slide types: title, content, visual suggestions
5. Provide detailed, substantive content - avoid generic placeholder text
6. When context is provided from documents, incorporate specific details and insights
7. Create rich, informative content that fully explores the topic"""

        if include_images:
            base_prompt += """
8. AI IMAGE GENERATION ENABLED - For any slide that requires an image, generate a highly descriptive and cinematic image prompt (maximum 500 characters). 
The image must be professional, corporate, and presentation-ready with clean composition, realistic rendering, and subtle visual balance. 
Incorporate mood, lighting, environment, and fine details to make it engaging, but avoid any text, labels, or words in the image. 
Do not use cartoonish or overly artistic styles; maintain a modern, executive aesthetic suitable for a business presentation. 
Always end the prompt with: 'no text, no words, no letters'.
   - Use "title_visual" layout for image-focused slides with minimal text
   - Use "title_content" layout for content slides that would benefit from supporting images
   - Only include visual_concept when the slide would genuinely benefit from an image"""
        else:
            base_prompt += """
8. AI IMAGE GENERATION DISABLED - Focus on text-based content only:
   - Do not include visual_concept fields in your response
   - Use "title_slide" for the first slide and "title_content" for all other slides
   - Focus on clear, comprehensive bullet points and detailed content"""

        base_prompt += """

OUTPUT FORMAT:
Return a JSON object with this exact structure:
{
    "presentation_title": "Main Title",
    "slides": [
        {
            "slide_number": 1,
            "title": "Slide Title",
            "content": ["Bullet point 1", "Bullet point 2"],
            "slide_type": "title|content|visual","""

        if include_images:
            base_prompt += """
            "visual_concept": "Description for AI image generation (only when slide benefits from imagery)","""

        base_prompt += """
            "layout": "title_slide|title_content|title_visual"
        }
    ]
}"""
        
        return base_prompt
    
    def _create_user_prompt(self, prompt: str, context: str, settings: Dict[str, Any]) -> str:
        """Create user prompt with context"""
        include_images = settings.get("include_images", True)
        
        base_prompt = f"Create a professional corporate presentation about: {prompt}"
        
        if context:
            # Use configurable context limit for better content population
            context_limit = CONTENT_CONFIG["context_limit"]
            if len(context) > context_limit:
                # Smart truncation: try to preserve complete sentences
                truncated_context = context[:context_limit]
                last_period = truncated_context.rfind('.')
                if last_period > context_limit * 0.8:  # If we can preserve 80% and get complete sentence
                    truncated_context = truncated_context[:last_period + 1]
                truncated_context += f"\n\n[Note: Context truncated from {len(context)} to {len(truncated_context)} characters]"
                base_prompt += f"\n\nAdditional context from uploaded documents:\n{truncated_context}"
            else:
                base_prompt += f"\n\nAdditional context from uploaded documents:\n{context}"
        
        if include_images:
            base_prompt += "\n\nIMPORTANT: AI image generation is ENABLED. Please intelligently decide which slides would benefit from visual support and include appropriate visual_concept descriptions for those slides."
        else:
            base_prompt += "\n\nIMPORTANT: AI image generation is DISABLED. Focus on creating comprehensive text-based content without visual_concept fields."
        
        base_prompt += "\n\nGenerate slide content following the JSON format specified."
        return base_prompt
    
    async def _make_api_call(self, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        """Make API call to LLM API"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "stream": False
        }
        
        for attempt in range(self.max_retries):
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                    start = time.perf_counter()
                    async with session.post(self.endpoint, headers=headers, json=payload) as response:
                        if response.status == 200:
                            result = await response.json()
                            elapsed = (time.perf_counter() - start) * 1000
                            logger.info("llm_call_success", status=response.status, latency_ms=round(elapsed, 2))
                            log_ai_call(
                                model=self.model,
                                status=response.status,
                                latency_ms=round(elapsed, 2),
                                provider="nvidia",
                                endpoint=self.endpoint,
                                attempt=attempt + 1,
                            )
                            return result
                        else:
                            error_text = await response.text()
                            elapsed = (time.perf_counter() - start) * 1000
                            logger.warning("llm_call_failed", status=response.status, latency_ms=round(elapsed, 2))
                            log_ai_call(
                                model=self.model,
                                status=response.status,
                                latency_ms=round(elapsed, 2),
                                provider="nvidia",
                                endpoint=self.endpoint,
                                attempt=attempt + 1,
                                error="http_error",
                            )
                            
            except asyncio.TimeoutError:
                logger.warning("llm_call_timeout", attempt=attempt + 1)
                log_ai_call(model=self.model, provider="nvidia", endpoint=self.endpoint, attempt=attempt + 1, error="timeout")
            except Exception as e:
                logger.warning("llm_call_exception", attempt=attempt + 1, exception_type=type(e).__name__)
                log_ai_call(model=self.model, provider="nvidia", endpoint=self.endpoint, attempt=attempt + 1, error=type(e).__name__)
            
            if attempt < self.max_retries - 1:
                await asyncio.sleep(2 ** attempt)  # Exponential backoff
        
        raise Exception("Failed to get response from LLM API after all retries")
    
    def _parse_slide_response(self, response: Dict[str, Any], settings: Dict[str, Any] = None) -> Dict[str, Any]:
        """Parse and validate LLM response"""
        try:
            content = response["choices"][0]["message"]["content"]
            
            # Try to extract JSON from response - handle multiple formats
            json_content = content.strip()
            
            # Look for JSON within code blocks (multiple formats)
            if "```json" in content:
                json_start = content.find("```json") + 7
                json_end = content.find("```", json_start)
                json_content = content[json_start:json_end].strip()
                logger.info("Found JSON block with 'json' identifier")
            elif "```" in content:
                # Handle plain triple backticks without "json" identifier
                json_start = content.find("```") + 3
                json_end = content.find("```", json_start)
                if json_end > json_start:
                    json_content = content[json_start:json_end].strip()
                    logger.info("Found JSON block with plain backticks")
            else:
                # Try to find JSON object boundaries
                start_brace = content.find("{")
                if start_brace != -1:
                    # Find the matching closing brace
                    brace_count = 0
                    end_brace = start_brace
                    for i, char in enumerate(content[start_brace:], start_brace):
                        if char == "{":
                            brace_count += 1
                        elif char == "}":
                            brace_count -= 1
                            if brace_count == 0:
                                end_brace = i + 1
                                break
                    
                    if brace_count == 0:
                        json_content = content[start_brace:end_brace]
                        logger.info("Extracted JSON object from response")
                    else:
                        logger.warning("Unmatched braces in JSON content")
            
            # Clean up the JSON content
            json_content = json_content.strip()
            
            # Log what we're trying to parse
            logger.info("parsing_llm_json", content_length=len(json_content))
            
            slide_data = json.loads(json_content)
            
            # Validate structure
            if "slides" not in slide_data:
                raise ValueError("Response missing 'slides' key")
            
            # Ensure each slide has required fields
            for i, slide in enumerate(slide_data["slides"]):
                slide["slide_number"] = i + 1
                if "layout" not in slide:
                    slide["layout"] = "title_content" if slide.get("content") else "title_visual"
                
                # Only add visual_concept if images are enabled
                include_images = settings.get("include_images", True) if settings else True
                if not include_images:
                    # Remove visual_concept and force content layout when images disabled
                    slide.pop("visual_concept", None)
                    if slide.get("layout") == "title_visual":
                        slide["layout"] = "title_content"
                elif "visual_concept" not in slide:
                    slide["visual_concept"] = f"Professional technology illustration for: {slide.get('title', '')}"
            
            logger.info(f"Successfully parsed {len(slide_data['slides'])} slides")
            return slide_data
            
        except (KeyError, json.JSONDecodeError, ValueError) as e:
            logger.error(f"Error parsing LLM response: {str(e)}")
            logger.error(f"Raw content length: {len(content) if 'content' in locals() else 'unknown'}")
            if 'content' in locals() and len(content) > 0:
                logger.error(f"Raw content preview: {content[:300]}...")
            # Fallback to simple structure
            return self._create_fallback_slides(response, settings)
    
    def _create_fallback_slides(self, response: Dict[str, Any], settings: Dict[str, Any] = None) -> Dict[str, Any]:
        """Create fallback slide structure if parsing fails"""
        content = response.get("choices", [{}])[0].get("message", {}).get("content", "")
        logger.info("Creating fallback slide structure due to parsing failure")
        
        # Create more structured fallback content
        fallback_content = []
        if content:
            # Try to split content into meaningful chunks
            content_lines = content.strip().split('\n')
            # Take first few meaningful lines as bullet points
            for line in content_lines[:5]:
                line = line.strip()
                if line and len(line) > 10:  # Skip very short lines
                    # Remove common markdown formatting
                    line = line.replace('**', '').replace('*', '').replace('#', '').strip()
                    if line:
                        fallback_content.append(line[:100] + "..." if len(line) > 100 else line)
        
        # Ensure we have at least some content
        if not fallback_content:
            fallback_content = [
                "AI-powered presentation content",
                "Technology solutions and insights", 
                "Professional analysis and recommendations"
            ]
        
        # Check if images are enabled
        include_images = settings.get("include_images", True) if settings else True
        
        # Build fallback slides with conditional visual concepts
        title_slide = {
            "slide_number": 1,
            "title": "Professional Presentation",
            "content": ["AI-Powered Content Generation", "Professional Technology Solutions"],
            "slide_type": "title",
            "layout": "title_slide"
        }
        
        content_slide = {
            "slide_number": 2,
            "title": "Key Information",
            "content": fallback_content,
            "slide_type": "content",
            "layout": "title_content"
        }
        
        # Only add visual_concept if images are enabled
        if include_images:
            title_slide["visual_concept"] = "Professional corporate title slide"
            content_slide["visual_concept"] = "Professional technology presentation slide"
        
        fallback_structure = {
            "presentation_title": "Professional Presentation",
            "slides": [title_slide, content_slide]
        }
        
        logger.info(f"Created fallback with {len(fallback_structure['slides'])} slides and {len(fallback_content)} content items")
        return fallback_structure
    
    async def health_check(self) -> bool:
        """Check if the LLM service is available"""
        try:
            test_response = await self._make_api_call(
                "You are a helpful assistant.",
                "Say 'OK' if you're working."
            )
            return True
        except Exception as e:
            logger.error(f"LLM health check failed: {str(e)}")
            return False