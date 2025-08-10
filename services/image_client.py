import asyncio
import aiohttp
import json
import base64
from io import BytesIO
from typing import Dict, Any, Optional
from core.config import FLUX_CONFIG
from utils.logger import logger

class FLUXImageClient:
    """Client for FLUX image generation API"""
    
    def __init__(self):
        self.api_url = FLUX_CONFIG["api_url"]
        self.timeout = FLUX_CONFIG["timeout"]
        self.max_retries = FLUX_CONFIG["max_retries"]
        self.model = FLUX_CONFIG["model"]
        self.mode = FLUX_CONFIG["mode"]
        self.width = FLUX_CONFIG["width"]
        self.height = FLUX_CONFIG["height"]
        self.num_inference_steps = FLUX_CONFIG["num_inference_steps"]
        self.guidance_scale = FLUX_CONFIG["guidance_scale"]
        self.seed = FLUX_CONFIG["seed"]
        self.negative_prompt = FLUX_CONFIG["negative_prompt"]
        self.auto_inject_no_text = FLUX_CONFIG["auto_inject_no_text"]
        self.no_text_injection = FLUX_CONFIG["no_text_injection"]
        self.free_style_prompts = FLUX_CONFIG.get("free_style_prompts", True)
        
        # Define default visual templates directly (removed from config for FLUX simplification)
        self.visual_templates = {
            "metrics": "professional data visualization, clean modern chart design, subtle brand colors",
            "process": "clean workflow diagram, clear step-by-step process, professional layout",
            "comparison": "modern comparison layout, side-by-side analysis, corporate design",
            "timeline": "contemporary timeline visualization, milestone progression, sleek design",
            "team": "professional organizational structure, clean team layout, modern aesthetic",
            "strategy": "strategic diagram, high-level planning visual, business-focused design",
            "financial": "professional financial visualization, growth-oriented chart, clean aesthetics",
            "generic": "professional design, clean modern layout, balanced color palette"
        }
        
        # Define default style configs directly (removed from config for FLUX simplification)
        self.style_configs = {
            "professional": {
                "steps": 50,
                "emphasis": "professional design, modern aesthetic, balanced colors",
                "color_priority": "blue, white, gray, subtle accents",
                "avoid": "overly bright colors, cartoons"
            },
            "corporate": {
                "steps": 50,
                "emphasis": "clean design, simple layout",
                "color_priority": "blue, white, gray", 
                "avoid": "bright colors, cartoons"
            }
        }
        
        self.max_prompt_length = FLUX_CONFIG["max_prompt_length"]
        self.max_prompt_tokens = FLUX_CONFIG["max_prompt_tokens"]
        
        # Smart caching system for similar prompts (configurable)
        self.enable_smart_prompts = FLUX_CONFIG.get("enable_smart_prompts", True)
        self.enable_prompt_caching = FLUX_CONFIG.get("enable_prompt_caching", True)
        self.enable_prompt_variation = FLUX_CONFIG.get("enable_prompt_variation", True)
        self.cache_similarity_threshold = FLUX_CONFIG.get("cache_similarity_threshold", 0.8)
        self.max_cache_size = FLUX_CONFIG.get("max_cache_size", 10)
        
        self.prompt_cache = {} if self.enable_prompt_caching else None
        
        # Color scheme configuration
        self.color_scheme = FLUX_CONFIG.get("color_scheme", "balanced")
        self.custom_color_accent = FLUX_CONFIG.get("custom_color_accent", "")
        
        # Prompt uniqueness tracking for current presentation
        self.current_presentation_prompts = set()
        self.max_regeneration_attempts = 5
    
    async def generate_slide_image(self, visual_concept: str, slide_title: str, visual_type: str = "generic") -> Optional[bytes]:
        """Generate image for a slide with guaranteed unique prompts"""
        try:
            # Generate unique prompt with retry mechanism
            final_prompt = await self._generate_unique_prompt(visual_concept, slide_title, visual_type)
            
            if not final_prompt:
                logger.error(f"Failed to generate unique prompt for slide: {slide_title}")
                return None
            
            # Check cache for similar prompts if caching is enabled
            if self.enable_prompt_caching and self.prompt_cache is not None:
                cached_image = self._check_prompt_cache(final_prompt)
                if cached_image:
                    logger.info(f"Using cached image for unique prompt: {slide_title}")
                    # Still track this prompt as used
                    self.current_presentation_prompts.add(final_prompt.lower())
                    return cached_image
            
            # Generate image
            image_data = await self._generate_image(final_prompt)
            
            if image_data:
                # Cache the generated image if caching is enabled
                if self.enable_prompt_caching and self.prompt_cache is not None:
                    self._cache_prompt_result(final_prompt, image_data)
                
                # Track this prompt as used for uniqueness
                self.current_presentation_prompts.add(final_prompt.lower())
                
                logger.info(f"Successfully generated unique image for slide: {slide_title}")
                return image_data
            else:
                logger.warning(f"Failed to generate image for slide: {slide_title}")
                return None
                
        except Exception as e:
            logger.error(f"Error generating slide image: {str(e)}")
            return None
    
    def _select_visual_template(self, visual_concept: str, slide_title: str) -> str:
        """Select the best visual template based on content"""
        concept_lower = visual_concept.lower()
        title_lower = slide_title.lower()
        
        # Keywords to template mapping
        template_keywords = {
            "metrics": ["metric", "kpi", "performance", "dashboard", "analytics", "data", "chart", "graph"],
            "process": ["process", "workflow", "step", "procedure", "methodology", "framework"],
            "comparison": ["comparison", "versus", "vs", "compare", "competitive", "analysis"],
            "timeline": ["timeline", "roadmap", "schedule", "milestone", "phase", "journey"],
            "team": ["team", "organization", "structure", "hierarchy", "people", "roles"],
            "strategy": ["strategy", "strategic", "vision", "mission", "planning", "approach"],
            "financial": ["financial", "revenue", "cost", "budget", "roi", "investment", "profit"]
        }
        
        # Check for keyword matches
        for template, keywords in template_keywords.items():
            for keyword in keywords:
                if keyword in concept_lower or keyword in title_lower:
                    return template
        
        return "generic"
    
    def _get_color_accent_terms(self) -> str:
        """Get color accent terms based on configured color scheme"""
        if self.custom_color_accent:
            return f"{self.custom_color_accent} accent colors"
        
        color_schemes = {
            "professional_green": "green accent colors",
            "balanced": "professional color scheme",
            "blue_corporate": "blue and gray professional colors",
            "warm_corporate": "warm orange and brown accents",
            "cool_corporate": "cool blue and teal accents",
            "modern_purple": "purple and silver modern colors",
            "tech_orange": "orange and dark gray tech colors"
        }
        
        return color_schemes.get(self.color_scheme, "professional color scheme")
    
    async def _generate_unique_prompt(self, visual_concept: str, slide_title: str, visual_type: str) -> Optional[str]:
        """Generate a unique prompt, retrying with variations if duplicates are found"""
        
        for attempt in range(self.max_regeneration_attempts):
            # Create prompt based on configuration
            if self.enable_smart_prompts:
                # Use enhanced prompt creation
                template_key = self._select_visual_template(visual_concept, slide_title)
                template_prompt = self.visual_templates.get(template_key, self.visual_templates["generic"])
                enhanced_prompt = self._create_enhanced_prompt(visual_concept, template_prompt, slide_title, attempt)
            else:
                # Fallback to simple prompt creation
                enhanced_prompt = self._create_simple_prompt(visual_concept, slide_title)
            
            # Add slide-specific variation if enabled
            if self.enable_prompt_variation:
                final_prompt = self._add_prompt_variation(enhanced_prompt, slide_title, attempt)
            else:
                final_prompt = enhanced_prompt
            
            # Check if this prompt is unique
            if final_prompt.lower() not in self.current_presentation_prompts:
                logger.info(f"Generated unique prompt for '{slide_title}' on attempt {attempt + 1}")
                return final_prompt
            else:
                logger.warning(f"Prompt collision detected for '{slide_title}' on attempt {attempt + 1}, regenerating...")
        
        # If we couldn't generate a unique prompt after max attempts, add a timestamp-based suffix
        import time
        timestamp_suffix = f"variation_{int(time.time() * 1000) % 10000}"
        fallback_prompt = f"{final_prompt}, {timestamp_suffix}"
        
        logger.warning(f"Using timestamp-based fallback prompt for '{slide_title}': {fallback_prompt[:80]}...")
        return fallback_prompt
    
    def reset_presentation_prompts(self):
        """Reset prompt tracking for a new presentation"""
        self.current_presentation_prompts.clear()
        logger.info("Reset presentation prompt tracking for new presentation")
    
    def get_prompt_statistics(self):
        """Get statistics about current presentation prompts"""
        return {
            "total_prompts": len(self.current_presentation_prompts),
            "unique_prompts": len(set(self.current_presentation_prompts)),
            "cache_size": len(self.prompt_cache) if self.prompt_cache else 0
        }
    
    def _create_enhanced_prompt(self, visual_concept: str, template_prompt: str, slide_title: str, attempt: int = 0) -> str:
        """Create optimized prompt that utilizes the actual visual concept"""
        
        # Use free-style prompt directly if enabled
        if self.free_style_prompts and len(visual_concept.strip()) > 0:
            enhanced_prompt = visual_concept.strip()
            # ✅ Ensure professional tone always added
            enhanced_prompt += ", professional corporate presentation style, clean composition, realistic rendering"
        else:
            # Fallback to template-based prompt
            enhanced_prompt = f"{visual_concept}, {template_prompt}, professional, clean design"

        # ✅ Always enforce no-text rule
        if self.auto_inject_no_text and self.no_text_injection not in enhanced_prompt:
            enhanced_prompt += f", {self.no_text_injection}"

        # ✅ Enforce 500-character limit
        enhanced_prompt = self._validate_prompt_length(enhanced_prompt)
        
        logger.debug(f"Enhanced prompt created: {enhanced_prompt[:100]}...")
        return enhanced_prompt
    
    def _create_simple_prompt(self, visual_concept: str, slide_title: str) -> str:
        """Create simple prompt (original behavior fallback)"""
        # Simple fallback behavior - just use professional technology visual
        simple_prompt = "professional technology visual, clean design"
        
        # Add no-text instruction
        if self.auto_inject_no_text:
            simple_prompt += f", {self.no_text_injection}"
        
        return simple_prompt
    
    def _check_prompt_cache(self, prompt: str) -> Optional[bytes]:
        """Check if a similar prompt exists in cache"""
        if not self.prompt_cache:
            return None
            
        import difflib
        
        for cached_prompt, cached_image in self.prompt_cache.items():
            # Calculate similarity ratio
            similarity = difflib.SequenceMatcher(None, prompt.lower(), cached_prompt.lower()).ratio()
            
            if similarity >= self.cache_similarity_threshold:
                logger.info(f"Found cached image with {similarity:.1%} similarity")
                return cached_image
        
        return None
    
    def _cache_prompt_result(self, prompt: str, image_data: bytes):
        """Cache the prompt and its generated image"""
        if not self.prompt_cache:
            return
            
        # Limit cache size to prevent memory issues
        if len(self.prompt_cache) >= self.max_cache_size:
            # Remove oldest entry (FIFO)
            oldest_key = next(iter(self.prompt_cache))
            del self.prompt_cache[oldest_key]
            logger.debug("Cache limit reached, removed oldest entry")
        
        self.prompt_cache[prompt] = image_data
        logger.debug(f"Cached image for prompt: {prompt[:50]}...")
    
    def _add_prompt_variation(self, prompt: str, slide_title: str, attempt: int = 0) -> str:
        """Add subtle variation to prompt to ensure unique images"""
        import hashlib
        
        # Create a deterministic but unique variation based on slide title and attempt
        title_hash = hashlib.md5(slide_title.encode()).hexdigest()[:8]
        variation_seed = (int(title_hash, 16) + attempt * 127) % 1000  # Include attempt in seed
        
        # Add subtle variation words based on the hash and attempt
        variations = [
            "subtle lighting variation",
            "slightly different angle", 
            "alternative composition",
            "varied perspective",
            "different mood lighting",
            "alternate visual focus",
            "unique styling approach",
            "distinct visual emphasis",
            "creative visual direction",
            "innovative composition",
            "dynamic lighting setup",
            "architectural perspective",
            "atmospheric rendering",
            "contemporary styling",
            "sophisticated design",
            "elegant presentation"
        ]
        
        # Use different variations based on attempt
        primary_variation = variations[variation_seed % len(variations)]
        
        # Add secondary variation for higher attempts
        if attempt > 0:
            secondary_variations = [
                "enhanced detail",
                "refined aesthetics", 
                "premium quality",
                "studio lighting",
                "professional finish",
                "polished look",
                "elevated design",
                "sophisticated touch"
            ]
            secondary_variation = secondary_variations[(variation_seed + attempt) % len(secondary_variations)]
            varied_prompt = f"{prompt}, {primary_variation}, {secondary_variation}"
        else:
            varied_prompt = f"{prompt}, {primary_variation}"
        
        logger.debug(f"Added variation (attempt {attempt}): {primary_variation}")
        return varied_prompt
    
    def _validate_prompt_length(self, prompt: str) -> str:
        """Validate and truncate prompt if it exceeds length limits"""
        if len(prompt) <= self.max_prompt_length:
            return prompt
        
        logger.warning(f"Prompt length ({len(prompt)}) exceeds limit ({self.max_prompt_length}), truncating...")
        
        # Reserve space for essential additions (no-text injection)
        essential_text = f", {self.no_text_injection}" if self.auto_inject_no_text else ""
        available_length = self.max_prompt_length - len(essential_text)
        
        # Truncate the main prompt
        truncated = prompt[:available_length].rsplit(',', 1)[0]  # Cut at last comma to avoid mid-word cuts
        
        # Add back essential text
        if essential_text and essential_text not in truncated:
            truncated += essential_text
        
        logger.info(f"Truncated prompt to {len(truncated)} characters")
        return truncated
    
    async def _generate_image(self, prompt: str) -> Optional[bytes]:
        """Generate image using FLUX API with conditional payload format like test_flux.py"""
        # Create the final prompt with automatic injection
        final_prompt = prompt
        if self.auto_inject_no_text and self.no_text_injection not in prompt:
            final_prompt = f"{prompt}, {self.no_text_injection}"
        
        # ✅ Detect if this is a base API or FLUX.1-dev by config (like test_flux.py)
        base_api = "base" in self.mode
        
        if base_api:
            # Minimal schema for base server (like test_flux.py)
            payload = {
                "prompt": final_prompt,
                "width": self.width,
                "height": self.height,
                "mode": "base",
                "seed": self.seed if self.seed is not None else 42
            }
        else:
            # Full FLUX.1-dev schema (like test_flux.py)
            payload = {
                "prompt": final_prompt,
                "negative_prompt": self.negative_prompt,
                "width": self.width,
                "height": self.height,
                "num_inference_steps": self.num_inference_steps,
                "guidance_scale": self.guidance_scale,
                "seed": self.seed if self.seed is not None else 42
            }
        
        logger.info(f"FLUX payload: {json.dumps(payload, indent=2)}")
        
        for attempt in range(self.max_retries):
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                    async with session.post(self.api_url, json=payload) as response:
                        if response.status == 200:
                            result = await response.json()
                            
                            # Handle different response formats (like test_flux.py)
                            image_b64 = None
                            if isinstance(result, dict):
                                if "artifacts" in result:
                                    image_b64 = result["artifacts"][0].get("base64")
                                elif "image" in result:
                                    image_b64 = result["image"]
                                elif "data" in result:
                                    image_b64 = result["data"]
                            elif isinstance(result, str):
                                image_b64 = result
                            
                            if image_b64:
                                image_data = base64.b64decode(image_b64)
                                return image_data
                            else:
                                logger.warning("No image data in response")
                                return None
                                
                        else:
                            error_text = await response.text()
                            logger.warning(f"Image generation failed (attempt {attempt + 1}): {response.status} - {error_text}")
                            
            except asyncio.TimeoutError:
                logger.warning(f"Image generation timeout (attempt {attempt + 1})")
            except Exception as e:
                logger.warning(f"Image generation error (attempt {attempt + 1}): {str(e)}")
            
            if attempt < self.max_retries - 1:
                await asyncio.sleep(2 ** attempt)  # Exponential backoff
        
        logger.error("Failed to generate image after all retries")
        return None
    
    async def health_check(self) -> bool:
        """Check if the FLUX image generation service is available"""
        try:
            # ✅ Detect if this is a base API or FLUX.1-dev by config (like test_flux.py)
            base_api = "base" in self.mode
            
            if base_api:
                # Minimal test payload for base server
                test_payload = {
                    "prompt": "test image, simple clean background, no text, no words, no letters",
                    "width": 768,   # Minimum valid FLUX dimension for health check
                    "height": 768,  # Minimum valid FLUX dimension for health check
                    "mode": "base",
                    "seed": 42
                }
            else:
                # Full test payload for FLUX.1-dev
                test_payload = {
                    "prompt": "test image, simple clean background, no text, no words, no letters",
                    "negative_prompt": self.negative_prompt,
                    "width": 768,   # Minimum valid FLUX dimension for health check
                    "height": 768,  # Minimum valid FLUX dimension for health check
                    "num_inference_steps": 10,  # Minimal steps for health check
                    "guidance_scale": self.guidance_scale,
                    "seed": 42
                }
            
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30)) as session:
                async with session.post(self.api_url, json=test_payload) as response:
                    if response.status == 200:
                        # Try to parse response to ensure it's valid
                        try:
                            result = await response.json()
                            # Check if response has expected structure (artifacts is the correct format)
                            return "artifacts" in result or "image" in result or "data" in result
                        except:
                            return False
                    return False
                    
        except Exception as e:
            logger.error(f"FLUX health check failed: {str(e)}")
            return False
    
    def get_visual_templates(self) -> Dict[str, str]:
        """Get available visual templates"""
        return self.visual_templates.copy()
    
    def get_style_configs(self) -> Dict[str, Dict[str, Any]]:
        """Get available style configurations"""
        return self.style_configs.copy()