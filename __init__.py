"""
AUTO DECK AI - Advanced AI-Powered Presentation Generation System

An intelligent presentation generation system that automatically creates 
professional PowerPoint presentations from text prompts or uploaded documents 
using NVIDIA LLM and FLUX image generation.

Version: 1.6
Author: NVIDIA Corporation
"""

__version__ = "1.6"
__author__ = "NVIDIA Corporation"
__description__ = "Advanced AI-Powered Presentation Generation System"

# Core modules
from core.content_generator import ContentGenerator
from core.ppt_builder import PowerPointBuilder
from services.llm_client import NVIDIALLMClient
from services.image_client import FLUXImageClient
from services.health_monitor import HealthMonitor

__all__ = [
    "ContentGenerator",
    "PowerPointBuilder", 
    "NVIDIALLMClient",
    "FLUXImageClient",
    "HealthMonitor"
]