import os
import asyncio
from datetime import datetime
from typing import Dict, Any, List, Optional
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
import io
from PIL import Image
from core.config import TEMPLATE_CONFIG, LAYOUT_CONFIG
from services.image_client import FLUXImageClient
from utils.logger import logger

class PowerPointBuilder:
    """PowerPoint presentation builder using python-pptx"""
    
    def __init__(self):
        self.template_path = TEMPLATE_CONFIG["nvidia_template_path"]
        self.default_font = TEMPLATE_CONFIG["default_font"]
        self.title_font_size = TEMPLATE_CONFIG["title_font_size"]
        self.content_font_size = TEMPLATE_CONFIG["content_font_size"]
        self.bullet_font_size = TEMPLATE_CONFIG["bullet_font_size"]
        self.image_client = FLUXImageClient()
        
        # NVIDIA brand colors
        self.nvidia_green = RGBColor(118, 185, 0)  # NVIDIA Green
        self.nvidia_dark = RGBColor(0, 0, 0)       # Black
        self.nvidia_gray = RGBColor(102, 102, 102)  # Gray
    
    async def build_presentation(self, content_data: Dict[str, Any], settings: Dict[str, Any] = None) -> bytes:
        """Build complete PowerPoint presentation from content data"""
        try:
            logger.info("Starting PowerPoint presentation build")
            
            # Reset image prompt tracking for new presentation
            if hasattr(self.image_client, 'reset_presentation_prompts'):
                self.image_client.reset_presentation_prompts()
            
            # Default settings
            if settings is None:
                # Default to no images so PPT building never waits on image server
                settings = {"include_images": False}
            
            # Store settings for use in slide generation
            self.current_settings = settings
            
            # Create presentation object
            prs = self._create_presentation()
            
            # Process each slide
            slides_data = content_data.get("slides", [])
            for slide_data in slides_data:
                await self._add_slide(prs, slide_data)
            
            # Save to bytes
            ppt_bytes = self._save_to_bytes(prs)
            
            # Update metadata
            content_data["metadata"]["generation_timestamp"] = datetime.now().isoformat()
            
            # Log prompt uniqueness statistics
            if hasattr(self.image_client, 'get_prompt_statistics'):
                stats = self.image_client.get_prompt_statistics()
                logger.info(f"Prompt uniqueness stats: {stats['total_prompts']} total prompts, "
                           f"{stats['unique_prompts']} unique, {stats['cache_size']} cached")
            
            logger.info(f"Successfully built presentation with {len(slides_data)} slides")
            return ppt_bytes
            
        except Exception as e:
            logger.error(f"Error building presentation: {str(e)}")
            raise
    
    def _create_presentation(self) -> Presentation:
        """Create new presentation object"""
        try:
            # Try to use NVIDIA template if available
            if os.path.exists(self.template_path):
                prs = Presentation(self.template_path)
                logger.info("Using NVIDIA template")
            else:
                # Create blank presentation
                prs = Presentation()
                logger.warning("NVIDIA template not found, using blank presentation")
            
            return prs
            
        except Exception as e:
            logger.warning(f"Error loading template, using blank: {str(e)}")
            return Presentation()
    
    async def _add_slide(self, prs: Presentation, slide_data: Dict[str, Any]):
        """Add a single slide to the presentation"""
        try:
            layout_type = slide_data.get("layout", "title_content")
            slide_number = slide_data.get("slide_number", 1)
            
            logger.info(f"Adding slide {slide_number} with layout: {layout_type}")
            
            # If images are disabled, downgrade visual slides to content slides
            include_images = getattr(self, 'current_settings', {}).get('include_images', True)
            if layout_type == "title_visual" and not include_images:
                logger.info(f"Images disabled; rendering slide {slide_number} as 'title_content' instead of 'title_visual'")
                layout_type = "title_content"

            if layout_type == "title_slide":
                await self._add_title_slide(prs, slide_data)
            elif layout_type == "title_visual":
                await self._add_title_visual_slide(prs, slide_data)
            else:  # title_content or default
                await self._add_title_content_slide(prs, slide_data)
                
        except Exception as e:
            logger.error(f"Error adding slide {slide_data.get('slide_number', '?')}: {str(e)}")
            # Add a basic slide as fallback
            self._add_fallback_slide(prs, slide_data)
    
    async def _add_title_slide(self, prs: Presentation, slide_data: Dict[str, Any]):
        """Add title slide"""
        # Use title slide layout (usually layout 0)
        slide_layout = prs.slide_layouts[0]
        slide = prs.slides.add_slide(slide_layout)
        
        # Set title
        title = slide.shapes.title
        title.text = slide_data.get("title", "NVIDIA Presentation")
        self._format_title_text(title)
        
        # Set subtitle if available
        if len(slide.placeholders) > 1:
            subtitle = slide.placeholders[1]
            content = slide_data.get("content", [])
            if content:
                subtitle.text = "\n".join(content[:2])  # First two content lines
                self._format_content_text(subtitle)
    
    async def _add_title_content_slide(self, prs: Presentation, slide_data: Dict[str, Any]):
        """Add slide with title and bullet content"""
        try:
            slide_number = slide_data.get("slide_number", "?")
            logger.info(f"Processing content slide {slide_number}")
            
            # Check if we should try to add image to this content slide
            visual_concept = slide_data.get("visual_concept", "")
            has_visual_concept = visual_concept and visual_concept.strip() != ""
            
            # Use content layout (usually layout 1)
            slide_layout = prs.slide_layouts[1] if len(prs.slide_layouts) > 1 else prs.slide_layouts[0]
            slide = prs.slides.add_slide(slide_layout)
            
            # Set title
            title = slide.shapes.title
            slide_title = slide_data.get("title", "Slide Title")
            title.text = slide_title
            self._format_title_text(title)
            logger.info(f"Set title for slide {slide_number}: '{slide_title}'")
            
            # Debug: Log all available placeholders
            logger.info(f"Available placeholders for slide {slide_number}: {len(slide.placeholders)}")
            for i, placeholder in enumerate(slide.placeholders):
                logger.info(f"  Placeholder {i}: type={placeholder.placeholder_format.type}, has_text_frame={hasattr(placeholder, 'text_frame')}")
            
            # Set content - try multiple methods to find content placeholder
            content_placeholder = None
            
            # Method 1: Look for body placeholder (type 2)
            for placeholder in slide.placeholders:
                if placeholder.placeholder_format.type == 2:  # Body placeholder
                    content_placeholder = placeholder
                    logger.info(f"Found body placeholder (type 2) for slide {slide_number}")
                    break
            
            # Method 2: If no body placeholder, try content placeholder (type 7)
            if not content_placeholder:
                for placeholder in slide.placeholders:
                    if placeholder.placeholder_format.type == 7:  # Content placeholder
                        content_placeholder = placeholder
                        logger.info(f"Found content placeholder (type 7) for slide {slide_number}")
                        break
            
            # Method 3: Use placeholder index 1 if available
            if not content_placeholder and len(slide.placeholders) > 1:
                content_placeholder = slide.placeholders[1]
                logger.info(f"Using placeholder index 1 for slide {slide_number}")
            
            # Get content items and log them
            content_items = slide_data.get("content", [])
            logger.info(f"Content items for slide {slide_number}: {len(content_items)} items")
            for i, item in enumerate(content_items):
                logger.info(f"  Content {i}: '{item[:50]}{'...' if len(item) > 50 else ''}'")
            
            if content_placeholder and content_items:
                try:
                     logger.info(f"Attempting to add content to slide {slide_number}")
                     
                     # Clear placeholder text first
                     try:
                         content_placeholder.text = ""
                         logger.info(f"Cleared placeholder text for slide {slide_number}")
                     except Exception as e:
                         logger.error(f"Failed to clear placeholder text for slide {slide_number}: {str(e)}")
                     
                     # Add bullet points
                     if hasattr(content_placeholder, 'text_frame'):
                         logger.info(f"Content placeholder has text_frame for slide {slide_number}")
                         text_frame = content_placeholder.text_frame
                         
                         try:
                             text_frame.clear()
                             logger.info(f"Cleared text_frame for slide {slide_number}")
                         except Exception as e:
                             logger.error(f"Failed to clear text_frame for slide {slide_number}: {str(e)}")
                             # Try alternative approach - don't clear, just override
                         
                         # Add paragraphs one by one with error handling
                         successful_items = 0
                         for i, item in enumerate(content_items):
                             try:
                                 if i == 0:
                                     p = text_frame.paragraphs[0] if len(text_frame.paragraphs) > 0 else text_frame.add_paragraph()
                                 else:
                                     p = text_frame.add_paragraph()
                                 
                                 p.text = str(item)  # Ensure it's a string
                                 p.level = 0
                                 self._format_bullet_text(p)
                                 successful_items += 1
                                 logger.info(f"Added content item {i+1} to slide {slide_number}")
                                 
                             except Exception as e:
                                 logger.error(f"Failed to add content item {i+1} to slide {slide_number}: {str(e)}")
                                 # Continue with next item
                                 continue
                         
                         if successful_items > 0:
                             logger.info(f"Successfully added {successful_items}/{len(content_items)} content items to slide {slide_number}")
                         else:
                             logger.error(f"Failed to add any content items to slide {slide_number}")
                             raise Exception("No content items were successfully added")
                             
                     else:
                         # Fallback: set text directly
                         logger.info(f"No text_frame available, using direct text for slide {slide_number}")
                         content_placeholder.text = "\n".join([f"• {item}" for item in content_items])
                         logger.info(f"Added content as plain text to slide {slide_number}")
                         
                except Exception as e:
                    logger.error(f"Main content addition failed for slide {slide_number}: {str(e)}")
                    # Fallback: try to add content as simple text
                    try:
                        logger.info(f"Attempting fallback text method for slide {slide_number}")
                        content_placeholder.text = "\n".join([f"• {item}" for item in content_items])
                        logger.info(f"Used fallback text method for slide {slide_number}")
                    except Exception as e2:
                        logger.error(f"Fallback text method also failed for slide {slide_number}: {str(e2)}")
                        # Last resort: try to set basic text
                        try:
                            content_placeholder.text = "Content available - see slide notes"
                            logger.info(f"Set basic fallback text for slide {slide_number}")
                        except:
                            logger.error(f"All content addition methods failed for slide {slide_number}")
                        
            elif not content_placeholder:
                logger.warning(f"No content placeholder found for slide {slide_number}")
            elif not content_items:
                logger.warning(f"No content items provided for slide {slide_number}")
            else:
                logger.warning(f"Unknown issue with slide {slide_number} content")

            # Generate and add image if slide has visual concept and images are enabled
            include_images = getattr(self, 'current_settings', {}).get('include_images', True)
            if has_visual_concept and include_images:
                try:
                    logger.info(f"Generating image for content slide {slide_number} with visual concept: {visual_concept[:100]}...")
                    image_data = await self.image_client.generate_slide_image(visual_concept, slide_title)
                    if image_data:
                        # Add image to the slide in available space
                        self._add_image_to_content_slide(slide, image_data)
                        logger.info(f"Successfully added image to content slide {slide_number}")
                    else:
                        logger.warning(f"Failed to generate image for content slide {slide_number}")
                except Exception as e:
                    logger.warning(f"Error adding image to content slide {slide_number}: {str(e)}")
            elif has_visual_concept and not include_images:
                logger.info(f"Skipping image generation for slide {slide_number} - images disabled in settings")
                # Do not add placeholder visuals when images are disabled
                
        except Exception as e:
            logger.error(f"Error in _add_title_content_slide for slide {slide_data.get('slide_number', '?')}: {str(e)}")
            # Try to add a basic fallback slide
            try:
                if 'slide' in locals():
                    slide.shapes.title.text = slide_data.get("title", "Slide Title")
                    logger.info(f"Added basic fallback slide")
            except:
                pass
    
    async def _add_title_visual_slide(self, prs: Presentation, slide_data: Dict[str, Any]):
        """Add slide with title and visual"""
        # Use picture layout or create custom layout
        slide_layout = prs.slide_layouts[5] if len(prs.slide_layouts) > 5 else prs.slide_layouts[0]
        slide = prs.slides.add_slide(slide_layout)
        
        # Set title
        title = slide.shapes.title
        title.text = slide_data.get("title", "Slide Title")
        self._format_title_text(title)
        
        # Generate and add image if images are enabled
        visual_concept = slide_data.get("visual_concept", "")
        slide_title = slide_data.get("title", "")
        include_images = getattr(self, 'current_settings', {}).get('include_images', True)
        
        if visual_concept and include_images:
            try:
                logger.info(f"Generating image for visual slide with concept: {visual_concept[:100]}...")
                image_data = await self.image_client.generate_slide_image(visual_concept, slide_title)
                if image_data:
                    self._add_image_to_slide(slide, image_data)
                    logger.info("Successfully added image to visual slide")
                else:
                    logger.warning("Failed to generate image; skipping visual placeholder per no-image policy")
            except Exception as e:
                logger.warning(f"Failed to generate image for slide: {str(e)}; skipping placeholder")
        elif visual_concept and not include_images:
            logger.info("Skipping image generation for visual slide - images disabled in settings")
            # When images are disabled, avoid placeholders. Downgrade to content-only presentation:
            # Add a small caption of content (if any) and skip adding any visual block.
            pass
        else:
            # No visual concept provided. Do not add placeholder visuals.
            logger.info("No visual concept provided; skipping visual placeholder")
        
        # Add content as caption if available
        content = slide_data.get("content", [])
        if content:
            self._add_content_caption(slide, content)
    
    def _add_image_to_slide(self, slide, image_data: bytes):
        """Add generated image to slide"""
        try:
            # Calculate position and size
            left = Inches(1)
            top = Inches(2)
            width = Inches(8)
            height = Inches(5)
            
            # Process image for PowerPoint compatibility
            processed_image_data = self._process_image_for_ppt(image_data)
            if processed_image_data:
                image_stream = io.BytesIO(processed_image_data)
                slide.shapes.add_picture(image_stream, left, top, width, height)
                logger.info("Successfully added processed image to slide")
            else:
                logger.warning("Failed to process image; skipping placeholder when images are disabled")
                if getattr(self, 'current_settings', {}).get('include_images', True):
                    self._add_placeholder_visual(slide)
            
        except Exception as e:
            logger.error(f"Error adding image to slide: {str(e)}")
            if getattr(self, 'current_settings', {}).get('include_images', True):
                self._add_placeholder_visual(slide)

    def _add_image_to_content_slide(self, slide, image_data: bytes):
        """Add generated image to a content slide with appropriate positioning"""
        try:
            # Position image in right side of slide, smaller to leave room for content
            left = Inches(6.5)  # Right side of slide
            top = Inches(2.5)   # Below title
            width = Inches(3)   # Smaller width to fit alongside content
            height = Inches(3.5) # Proportional height
            
            # Process image for PowerPoint compatibility
            processed_image_data = self._process_image_for_ppt(image_data)
            if processed_image_data:
                image_stream = io.BytesIO(processed_image_data)
                slide.shapes.add_picture(image_stream, left, top, width, height)
                logger.info("Added processed image to content slide with compact positioning")
            else:
                logger.warning("Failed to process image for content slide")
            
        except Exception as e:
            logger.error(f"Error adding image to content slide: {str(e)}")
            # Don't add placeholder visual for content slides as it might interfere with content
    
    def _process_image_for_ppt(self, image_data: bytes) -> bytes:
        """Process image data to ensure PowerPoint compatibility"""
        try:
            # Open image with PIL
            image_stream = io.BytesIO(image_data)
            pil_image = Image.open(image_stream)
            
            logger.info(f"Processing image: format={pil_image.format}, size={pil_image.size}, mode={pil_image.mode}")
            
            # Check if image has actual content (not all black)
            if pil_image.mode in ['RGB', 'RGBA']:
                # Sample a few pixels to check for content
                width, height = pil_image.size
                sample_pixel = pil_image.getpixel((width//2, height//2))  # Center pixel
                
                # Check if image is all black (common FLUX issue)
                if (isinstance(sample_pixel, tuple) and sample_pixel == (0, 0, 0)) or sample_pixel == 0:
                    # Try a few more pixels to confirm
                    test_pixels = [
                        pil_image.getpixel((width//4, height//4)),
                        pil_image.getpixel((3*width//4, height//4)),
                        pil_image.getpixel((width//4, 3*height//4)),
                        pil_image.getpixel((3*width//4, 3*height//4))
                    ]
                    
                    all_black = all(
                        (pixel == (0, 0, 0) if isinstance(pixel, tuple) else pixel == 0)
                        for pixel in test_pixels
                    )
                    
                    if all_black:
                        logger.warning("Image appears to be all black - this may be a FLUX generation issue")
                        # Still proceed but log the issue
            
            # Convert to RGB if needed (PowerPoint prefers RGB)
            if pil_image.mode == 'RGBA':
                # Create white background for transparency
                rgb_image = Image.new('RGB', pil_image.size, (255, 255, 255))
                rgb_image.paste(pil_image, mask=pil_image.split()[-1])
                logger.info("Converted RGBA to RGB with white background")
            elif pil_image.mode != 'RGB':
                rgb_image = pil_image.convert('RGB')
                logger.info(f"Converted {pil_image.mode} to RGB")
            else:
                rgb_image = pil_image
            
            # Create optimized JPEG for PowerPoint
            output_stream = io.BytesIO()
            rgb_image.save(output_stream, 
                          format='JPEG', 
                          quality=95, 
                          optimize=True,
                          progressive=False)  # Progressive can cause issues in PowerPoint
            
            processed_data = output_stream.getvalue()
            logger.info(f"Processed image: {len(image_data)} -> {len(processed_data)} bytes")
            
            return processed_data
            
        except Exception as e:
            logger.error(f"Error processing image for PowerPoint: {str(e)}")
            # Return original data as fallback
            return image_data
    
    def _add_placeholder_visual(self, slide):
        """Add placeholder visual when image generation fails"""
        try:
            # Add a simple rectangle with NVIDIA branding
            left = Inches(2)
            top = Inches(2.5)
            width = Inches(6)
            height = Inches(4)
            
            shape = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE, left, top, width, height
            )
            
            # Style the rectangle
            fill = shape.fill
            fill.solid()
            fill.fore_color.rgb = self.nvidia_green
            
            # Add text
            text_frame = shape.text_frame
            text_frame.text = "NVIDIA\nVisual Content"
            text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
            
            # Format text
            for paragraph in text_frame.paragraphs:
                paragraph.font.name = self.default_font
                paragraph.font.size = Pt(24)
                paragraph.font.color.rgb = RGBColor(255, 255, 255)
                paragraph.font.bold = True
                
        except Exception as e:
            logger.error(f"Error adding placeholder visual: {str(e)}")
    
    def _add_content_caption(self, slide, content: List[str]):
        """Add content as caption below visual"""
        try:
            # Add text box for caption
            left = Inches(1)
            top = Inches(7)
            width = Inches(8)
            height = Inches(1)
            
            textbox = slide.shapes.add_textbox(left, top, width, height)
            text_frame = textbox.text_frame
            
            # Add caption text
            caption_text = " • ".join(content[:3])  # First 3 items
            text_frame.text = caption_text
            
            # Format caption
            paragraph = text_frame.paragraphs[0]
            paragraph.font.name = self.default_font
            paragraph.font.size = Pt(16)
            paragraph.font.color.rgb = self.nvidia_gray
            paragraph.alignment = PP_ALIGN.CENTER
            
        except Exception as e:
            logger.error(f"Error adding content caption: {str(e)}")
    
    def _add_fallback_slide(self, prs: Presentation, slide_data: Dict[str, Any]):
        """Add basic fallback slide when other methods fail"""
        try:
            slide_layout = prs.slide_layouts[0]
            slide = prs.slides.add_slide(slide_layout)
            
            # Add title
            title = slide.shapes.title
            title.text = slide_data.get("title", "Slide")
            
            # Add basic content
            content = slide_data.get("content", [])
            if content and len(slide.placeholders) > 1:
                subtitle = slide.placeholders[1]
                subtitle.text = "\n".join(content)
                
        except Exception as e:
            logger.error(f"Error adding fallback slide: {str(e)}")
    
    def _format_title_text(self, title_shape):
        """Format title text with NVIDIA styling"""
        try:
            if title_shape.has_text_frame:
                text_frame = title_shape.text_frame
                for paragraph in text_frame.paragraphs:
                    paragraph.font.name = self.default_font
                    paragraph.font.size = Pt(self.title_font_size)
                    paragraph.font.bold = True
                    paragraph.font.color.rgb = self.nvidia_dark
                    
        except Exception as e:
            logger.warning(f"Error formatting title text: {str(e)}")
    
    def _format_content_text(self, content_shape):
        """Format content text with NVIDIA styling"""
        try:
            if content_shape.has_text_frame:
                text_frame = content_shape.text_frame
                for paragraph in text_frame.paragraphs:
                    paragraph.font.name = self.default_font
                    paragraph.font.size = Pt(self.content_font_size)
                    paragraph.font.color.rgb = self.nvidia_dark
                    
        except Exception as e:
            logger.warning(f"Error formatting content text: {str(e)}")
    
    def _format_bullet_text(self, paragraph):
        """Format bullet point text"""
        try:
            paragraph.font.name = self.default_font
            paragraph.font.size = Pt(self.bullet_font_size)
            paragraph.font.color.rgb = self.nvidia_dark
            
        except Exception as e:
            logger.warning(f"Error formatting bullet text: {str(e)}")
    
    def _save_to_bytes(self, prs: Presentation) -> bytes:
        """Save presentation to bytes"""
        try:
            ppt_stream = io.BytesIO()
            prs.save(ppt_stream)
            ppt_stream.seek(0)
            return ppt_stream.getvalue()
            
        except Exception as e:
            logger.error(f"Error saving presentation to bytes: {str(e)}")
            raise