import asyncio
import time
from typing import Dict, Any, List, Optional
from services.llm_client import NVIDIALLMClient
from utils.file_parser import DocumentParser
from utils.text_cleaner import TextCleaner
from utils.logger import logger
from core.config import APP_CONFIG, CONTENT_CONFIG
from app.logging_config import (
    set_request_context,
    clear_request_context,
    new_request_id,
    redact_prompt,
    log_request_summary,
)

class ContentGenerator:
    """Main content generation orchestrator"""
    
    def __init__(self):
        self.llm_client = NVIDIALLMClient()
        self.document_parser = DocumentParser()
        self.text_cleaner = TextCleaner()
        self.max_slides = APP_CONFIG["max_slides"]
        self.default_slide_count = APP_CONFIG["default_slide_count"]
    
    async def generate_presentation(self, prompt: str, uploaded_files: List[Dict[str, Any]] = None, settings: Dict[str, Any] = None) -> Dict[str, Any]:
        """Generate complete presentation content from prompt and optional files"""
        try:
            request_id = new_request_id()
            source = "streamlit"
            route = "/generate"
            method = "POST"
            prompt_preview = redact_prompt(prompt)
            set_request_context(
                request_id=request_id,
                route=route,
                method=method,
                source=source,
                prompt_preview=prompt_preview,
            )
            t0 = time.perf_counter()
            logger.info("generation_start")
            
            # Default settings
            if settings is None:
                # Default to no images so generation works even when image server is down
                settings = {"include_images": False}
            
            # Process uploaded documents if any
            context = ""
            if uploaded_files:
                context = await self._process_uploaded_files(uploaded_files)
            
            # Generate slide content using LLM with settings
            slide_data = await self.llm_client.generate_slide_content(prompt, context, settings)
            
            # Post-process and enhance content
            enhanced_slides = self._enhance_slide_content(slide_data)
            
            # Validate and structure final output
            final_presentation = self._finalize_presentation(enhanced_slides, prompt)
            
            slides_count = len(final_presentation["slides"])
            latency_ms = (time.perf_counter() - t0) * 1000
            log_request_summary(
                status=200,
                latency_ms=latency_ms,
                method=method,
                route=route,
                source=source,
                slides_count=slides_count,
            )
            logger.info("generation_success", slide_count=slides_count)
            return final_presentation
            
        except Exception as e:
            logger.exception("generation_error")
            try:
                latency_ms = (time.perf_counter() - t0) * 1000
            except Exception:
                latency_ms = 0.0
            log_request_summary(
                status=500,
                latency_ms=latency_ms,
                method="POST",
                route="/generate",
                source="streamlit",
            )
            return self._create_fallback_presentation(prompt)
        finally:
            clear_request_context()
    
    async def _process_uploaded_files(self, uploaded_files: List[Dict[str, Any]]) -> str:
        """Process uploaded files and extract context"""
        try:
            combined_context = []
            
            for file_info in uploaded_files:
                file_path = file_info.get("name", "unknown")
                file_content = file_info.get("content")
                
                logger.info(f"Processing uploaded file: {file_path}")
                
                # Validate file
                if not self.document_parser.validate_file(file_path, file_content):
                    logger.warning(f"Skipping invalid file: {file_path}")
                    continue
                
                # Parse document
                try:
                    parsed_data = self.document_parser.parse_document(file_path, file_content)
                    
                    # Clean and extract key information
                    cleaned_text = self.text_cleaner.clean_for_presentation(parsed_data["text"])
                    # Use configurable max key points for better content coverage
                    key_points = self.text_cleaner.extract_key_points(cleaned_text, max_points=CONTENT_CONFIG["max_key_points"])
                    
                    # Add to context
                    file_context = f"File: {file_path}\n"
                    file_context += f"Key Points:\n" + "\n".join([f"- {point}" for point in key_points])
                    combined_context.append(file_context)
                    
                except Exception as e:
                    logger.warning(f"Error processing file {file_path}: {str(e)}")
                    continue
            
            context_text = "\n\n".join(combined_context)
            logger.info("files_processed", count=len(uploaded_files), context_chars=len(context_text))
            
            return context_text
            
        except Exception as e:
            logger.error(f"Error processing uploaded files: {str(e)}")
            return ""
    
    def _enhance_slide_content(self, slide_data: Dict[str, Any]) -> Dict[str, Any]:
        """Enhance and refine slide content"""
        try:
            enhanced_slides = []
            
            slides = slide_data.get("slides", [])
            
            # Limit number of slides
            if len(slides) > self.max_slides:
                slides = slides[:self.max_slides]
                logger.info(f"Limited slides to {self.max_slides}")
            
            for i, slide in enumerate(slides):
                enhanced_slide = {
                    "slide_number": i + 1,
                    "title": self._enhance_title(slide.get("title", f"Slide {i + 1}")),
                    "content": self._enhance_content(slide.get("content", [])),
                    "slide_type": slide.get("slide_type", "content"),
                    "visual_concept": self._enhance_visual_concept(slide.get("visual_concept", "")),
                    "layout": self._determine_layout(slide)
                }
                
                enhanced_slides.append(enhanced_slide)
            
            return {
                "presentation_title": slide_data.get("presentation_title", "Professional Presentation"),
                "slides": enhanced_slides
            }
            
        except Exception as e:
            logger.error(f"Error enhancing slide content: {str(e)}")
            return slide_data
    
    def _enhance_title(self, title: str) -> str:
        """Enhance slide title"""
        if not title or title.strip() == "":
            return "Key Information"
        
        # Clean and format title
        cleaned_title = self.text_cleaner.clean_for_presentation(title)
        
        # Use configurable title length limit for better descriptive titles
        max_title_length = CONTENT_CONFIG["max_title_length"]
        if len(cleaned_title) > max_title_length:
            cleaned_title = cleaned_title[:max_title_length-3] + "..."
        
        # Ensure it doesn't end with period
        if cleaned_title.endswith('.'):
            cleaned_title = cleaned_title[:-1]
        
        return cleaned_title
    
    def _enhance_content(self, content: List[str]) -> List[str]:
        """Enhance slide content points"""
        if not content:
            return ["Content to be developed"]
        
        enhanced_points = []
        
        for point in content:
            if isinstance(point, str) and point.strip():
                # Clean and format each point
                cleaned_point = self.text_cleaner.clean_for_presentation(point)
                formatted_point = self.text_cleaner._format_bullet_point(cleaned_point)
                
                min_length = CONTENT_CONFIG["min_bullet_length"]
                if formatted_point and len(formatted_point) > min_length:
                    enhanced_points.append(formatted_point)
        
        # Ensure we have at least one point
        if not enhanced_points:
            enhanced_points = ["Key content to be presented"]
        
        # Use configurable bullet points limit for richer content
        return enhanced_points[:CONTENT_CONFIG["max_bullet_points"]]
    
    def _enhance_visual_concept(self, visual_concept: str) -> str:
        """Enhance visual concept for better image generation"""
        if not visual_concept or visual_concept.strip() == "":
            return "Professional technology presentation visual, corporate branding"
        
        # Clean the concept
        cleaned_concept = self.text_cleaner.clean_for_presentation(visual_concept)
        
        # Ensure it maintains professional branding
        if "professional" not in cleaned_concept.lower() and "corporate" not in cleaned_concept.lower():
            cleaned_concept = f"Professional {cleaned_concept}"
        
        # Add professional styling guidance
        if "professional" not in cleaned_concept.lower():
            cleaned_concept = f"Professional {cleaned_concept}"
        
        return cleaned_concept
    
    def _determine_layout(self, slide: Dict[str, Any]) -> str:
        """Determine the best layout for a slide"""
        slide_type = slide.get("slide_type", "content")
        content = slide.get("content", [])
        has_visual = slide.get("visual_concept", "") != ""
        
        # First slide is typically title slide
        if slide.get("slide_number", 0) == 1:
            return "title_slide"
        
        # If slide has visual concept and minimal content, use visual layout
        if has_visual and (not content or len(content) <= 2):
            return "title_visual"
        
        # For slides with substantial content, use title_content 
        # (which now supports images too via our updated PPT builder)
        if content and len(content) > 0:
            return "title_content"
        
        # If only visual with no content
        if has_visual:
            return "title_visual"
        
        # Default to content layout
        return "title_content"
    
    def _finalize_presentation(self, slide_data: Dict[str, Any], original_prompt: str) -> Dict[str, Any]:
        """Finalize presentation structure"""
        
        # Ensure title slide exists and is first
        slides = slide_data.get("slides", [])
        title = slide_data.get("presentation_title", "Professional Presentation")
        
        # Create title slide if first slide isn't already a title slide
        if not slides or slides[0].get("layout") != "title_slide":
            title_slide = {
                "slide_number": 1,
                "title": title,
                "content": [f"Presentation Overview", original_prompt[:100] + "..." if len(original_prompt) > 100 else original_prompt],
                "slide_type": "title",
                "visual_concept": f"Corporate title slide, {title}, professional technology presentation",
                "layout": "title_slide"
            }
            
            # Renumber existing slides
            for slide in slides:
                slide["slide_number"] += 1
            
            slides.insert(0, title_slide)
        
        # Ensure we have a reasonable number of slides
        if len(slides) < 3:
            # Add a summary slide
            summary_slide = {
                "slide_number": len(slides) + 1,
                "title": "Key Takeaways",
                "content": ["Summary of main points", "Next steps and recommendations", "Questions and discussion"],
                "slide_type": "content",
                "visual_concept": "Corporate summary slide, key takeaways visualization, professional conclusion",
                "layout": "title_content"
            }
            slides.append(summary_slide)
        
        return {
            "presentation_title": title,
            "slides": slides,
            "metadata": {
                "slide_count": len(slides),
                "generation_timestamp": None,  # Will be set by the builder
                "original_prompt": original_prompt
            }
        }
    
    def _create_fallback_presentation(self, prompt: str) -> Dict[str, Any]:
        """Create a basic fallback presentation if generation fails"""
        
        # Extract keywords from prompt for title
        keywords = self.text_cleaner.extract_title_keywords(prompt)
        title = " ".join(keywords[:3]) if keywords else "Professional Presentation"
        
        fallback_slides = [
            {
                "slide_number": 1,
                "title": title,
                "content": ["Presentation Overview", prompt[:200] + "..." if len(prompt) > 200 else prompt],
                "slide_type": "title",
                "visual_concept": f"Corporate title slide, {title}",
                "layout": "title_slide"
            },
            {
                "slide_number": 2,
                "title": "Key Information",
                "content": ["Content based on your request", "Professional analysis and insights", "Technology solutions and recommendations"],
                "slide_type": "content", 
                "visual_concept": "Professional content slide, technology overview",
                "layout": "title_content"
            },
            {
                "slide_number": 3,
                "title": "Next Steps",
                "content": ["Implementation recommendations", "Follow-up actions", "Questions and discussion"],
                "slide_type": "content",
                "visual_concept": "Corporate next steps visualization, roadmap planning",
                "layout": "title_content"
            }
        ]
        
        return {
            "presentation_title": title,
            "slides": fallback_slides,
            "metadata": {
                "slide_count": 3,
                "generation_timestamp": None,
                "original_prompt": prompt,
                "fallback": True
            }
        }
    
    async def health_check(self) -> Dict[str, bool]:
        """Check health of all components"""
        health_status = {
            "llm_client": False,
            "document_parser": True,  # No external dependency
            "text_cleaner": True      # No external dependency
        }
        
        try:
            health_status["llm_client"] = await self.llm_client.health_check()
        except Exception as e:
            logger.error(f"LLM health check failed: {str(e)}")
        
        return health_status