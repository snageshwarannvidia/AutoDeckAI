import os
from typing import Dict, Any

# NVIDIA LLM Configuration
NGC_CONFIG = {
    "api_key": os.getenv("NVIDIA_API_KEY"),
    "endpoint": os.getenv("NVIDIA_API_URL", "https://integrate.api.nvidia.com/v1/chat/completions"),
    "model": os.getenv("LLM_MODEL", "meta/llama-3.1-70b-instruct"),
    "max_tokens": 8192,
    "temperature": 0.2,  # Lower for consistent professional tone
    "timeout": 60,
    "max_retries": 3
}

# Enhanced FLUX Image Generation Configuration - FLUX.1-dev Model
FLUX_CONFIG = {
    # API Configuration - Match test_flux.py
    "api_url": os.getenv("FLUX_API_URL", "http://204.52.27.243:8000/v1/infer"),
    "timeout": 60,  # Match test_flux.py timeout
    "max_retries": 3,
    
    # Model Configuration - FLUX.1-dev
    "model": "black-forest-labs/FLUX.1-dev",  # Specified model
    "mode": os.getenv("FLUX_MODE", "base"),  # Match test_flux.py mode detection
    
    # Generation Parameters - Match working test_flux.py configuration
    "width": 1344,   # Original working resolution from test_flux.py
    "height": 1344,  # Original working resolution from test_flux.py
    "steps": 50,  # Match test_flux.py parameter name
    "num_inference_steps": 50,  # For compatibility
    "guidance_scale": 7.5,  # Match test_flux.py guidance scale
    "seed": 42,  # Match test_flux.py default seed
    
    # Prompt Configuration - Match test_flux.py negative prompt
    "negative_prompt": "text, words, letters, watermark, captions, typography",
    "auto_inject_no_text": True,  # Automatically inject "no text, no words, no letters" into prompts
    "no_text_injection": "no text, no words, no letters",  # Text to inject into prompts
    "max_prompt_length": 500,  # Maximum characters for image generation prompts
    "max_prompt_tokens": 77,   # Approximate token limit (500 chars ÷ 6.5 chars/token)
    
    # Image Generation Optimization Settings
    "enable_smart_prompts": True,      # Use enhanced prompt creation instead of generic prompts
    "enable_prompt_caching": True,     # Cache similar prompts to reduce generation time
    "enable_prompt_variation": True,   # Add variation to similar prompts for uniqueness
    "cache_similarity_threshold": 0.8,  # 80% similarity threshold for cache hits
    "max_cache_size": 10,             # Maximum number of cached images
        "free_style_prompts": True,        # Use LLM's free-style prompt verbatim instead of template-based
    "auto_inject_no_text": True,       # Always add 'no text, no words, no letters' to prompts
    "no_text_injection": "no text, no words, no letters",
    
    # Color Scheme Configuration
    "color_scheme": os.getenv("IMAGE_COLOR_SCHEME", "balanced"),  # Options: nvidia_green, balanced, blue_corporate, warm_corporate
    "custom_color_accent": os.getenv("CUSTOM_COLOR_ACCENT", "")  # Custom color for accents (e.g., "purple", "orange")
}

# PowerPoint Template Configuration
TEMPLATE_CONFIG = {
    "nvidia_template_path": os.path.join("templates", "nvidia_template.pptx"),
    "default_font": "Calibri",
    "title_font_size": 44,
    "content_font_size": 24,
    "bullet_font_size": 20
}

# File Processing Configuration
FILE_CONFIG = {
    "supported_formats": [".docx", ".pdf", ".xlsx", ".csv", ".txt"],
    "max_file_size_mb": 50,
    "chunk_size": 1000,  # For text processing
    "overlap": 200  # Text chunk overlap
}

# Application Configuration
APP_CONFIG = {
    "name": "AUTO DECK AI",
    "version": "1.6",
    "max_slides": 20,
    "default_slide_count": 5,
    "output_format": "pptx"
}

# Content Generation Configuration
CONTENT_CONFIG = {
    "context_limit": 10000,        # Maximum characters from uploaded documents
    "max_key_points": 25,          # Maximum key points extracted from documents
    "max_bullet_points": 10,       # Maximum bullet points per slide
    "max_title_length": 100,       # Maximum characters for slide titles
    "min_bullet_length": 5,        # Minimum characters for bullet points
    "preserve_sentence_truncation": True  # Try to preserve complete sentences when truncating
}

# Layout Configuration
LAYOUT_CONFIG = {
    "title_slide": "Title Slide",
    "title_content": "Title and Content",
    "title_visual": "Title and Picture",
    "content_only": "Content with Caption",
    "visual_only": "Picture with Caption"
}

# Health Check Configuration
HEALTH_CONFIG = {
    "check_interval": 300,  # 5 minutes
    "timeout": 30,
    "retry_attempts": 3
}

# Logging Configuration
LOGGING_CONFIG = {
    "level": os.getenv("LOG_LEVEL", "INFO"),
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "file": "auto_deck_ai.log"
}