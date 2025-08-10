import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from core.config import HEALTH_CONFIG
from utils.logger import logger

class HealthMonitor:
    """Health monitoring service for AI components"""
    
    def __init__(self):
        self.check_interval = HEALTH_CONFIG["check_interval"]
        self.timeout = HEALTH_CONFIG["timeout"]
        self.retry_attempts = HEALTH_CONFIG["retry_attempts"]
        self.llm_client = None
        self.image_client = None
        self.last_check = None
        self.health_status = {
            "llm_service": {"status": "unknown", "last_check": None, "error": None},
            "image_service": {"status": "unknown", "last_check": None, "error": None},
            "overall_status": "unknown"
        }
    
    async def run_health_checks(self) -> Dict[str, Any]:
        """Run comprehensive health checks on all services"""
        try:
            logger.info("Starting health checks for all AI services")
            
            # Initialize clients if not already done
            if self.llm_client is None:
                from services.llm_client import NVIDIALLMClient
                self.llm_client = NVIDIALLMClient()
            
            if self.image_client is None:
                from services.image_client import FLUXImageClient
                self.image_client = FLUXImageClient()
            
            # Check LLM service
            llm_status = await self._check_llm_health()
            
            # Check image generation service
            image_status = await self._check_image_health()
            
            # Update health status
            self.health_status["llm_service"] = llm_status
            self.health_status["image_service"] = image_status
            self.health_status["overall_status"] = self._calculate_overall_status()
            self.last_check = datetime.now()
            
            logger.info(f"Health check completed. Overall status: {self.health_status['overall_status']}")
            return self.health_status
            
        except Exception as e:
            logger.error(f"Error during health checks: {str(e)}")
            self.health_status["overall_status"] = "error"
            return self.health_status
    
    async def _check_llm_health(self) -> Dict[str, Any]:
        """Check NVIDIA LLM service health"""
        status_info = {
            "status": "unhealthy",
            "last_check": datetime.now().isoformat(),
            "error": None,
            "response_time": None
        }
        
        try:
            start_time = datetime.now()
            
            # Perform health check with retries
            for attempt in range(self.retry_attempts):
                try:
                    is_healthy = await asyncio.wait_for(
                        self.llm_client.health_check(),
                        timeout=self.timeout
                    )
                    
                    if is_healthy:
                        end_time = datetime.now()
                        status_info["status"] = "healthy"
                        status_info["response_time"] = (end_time - start_time).total_seconds()
                        logger.info("LLM service health check passed")
                        return status_info
                    
                except asyncio.TimeoutError:
                    logger.warning(f"LLM health check timeout (attempt {attempt + 1})")
                    status_info["error"] = "Timeout"
                except Exception as e:
                    logger.warning(f"LLM health check error (attempt {attempt + 1}): {str(e)}")
                    status_info["error"] = str(e)
                
                if attempt < self.retry_attempts - 1:
                    await asyncio.sleep(2)  # Wait before retry
            
            logger.error("LLM service health check failed after all retries")
            return status_info
            
        except Exception as e:
            logger.error(f"Critical error in LLM health check: {str(e)}")
            status_info["error"] = str(e)
            return status_info
    
    async def _check_image_health(self) -> Dict[str, Any]:
        """Check FLUX image generation service health"""
        status_info = {
            "status": "unhealthy",
            "last_check": datetime.now().isoformat(),
            "error": None,
            "response_time": None
        }
        
        try:
            start_time = datetime.now()
            
            # Perform health check with retries
            for attempt in range(self.retry_attempts):
                try:
                    is_healthy = await asyncio.wait_for(
                        self.image_client.health_check(),
                        timeout=self.timeout
                    )
                    
                    if is_healthy:
                        end_time = datetime.now()
                        status_info["status"] = "healthy"
                        status_info["response_time"] = (end_time - start_time).total_seconds()
                        logger.info("Image service health check passed")
                        return status_info
                    
                except asyncio.TimeoutError:
                    logger.warning(f"Image health check timeout (attempt {attempt + 1})")
                    status_info["error"] = "Timeout"
                except Exception as e:
                    logger.warning(f"Image health check error (attempt {attempt + 1}): {str(e)}")
                    status_info["error"] = str(e)
                
                if attempt < self.retry_attempts - 1:
                    await asyncio.sleep(2)  # Wait before retry
            
            logger.error("Image service health check failed after all retries")
            return status_info
            
        except Exception as e:
            logger.error(f"Critical error in image health check: {str(e)}")
            status_info["error"] = str(e)
            return status_info
    
    def _calculate_overall_status(self) -> str:
        """Calculate overall system health status"""
        llm_status = self.health_status["llm_service"]["status"]
        image_status = self.health_status["image_service"]["status"]
        
        if llm_status == "healthy" and image_status == "healthy":
            return "healthy"
        elif llm_status == "healthy" or image_status == "healthy":
            return "degraded"  # Partial functionality
        else:
            return "unhealthy"
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get current health status"""
        return self.health_status.copy()
    
    def is_system_healthy(self) -> bool:
        """Check if system is healthy enough to process requests"""
        return self.health_status["overall_status"] in ["healthy", "degraded"]
    
    def get_service_recommendations(self) -> List[str]:
        """Get recommendations based on service health"""
        recommendations = []
        
        llm_status = self.health_status["llm_service"]["status"]
        image_status = self.health_status["image_service"]["status"]
        
        if llm_status != "healthy":
            recommendations.append("LLM service is unavailable. Presentations will use fallback content.")
        
        if image_status != "healthy":
            recommendations.append("Image generation service is unavailable. Presentations will use placeholder visuals.")
        
        if not recommendations:
            recommendations.append("All services are operational.")
        
        return recommendations
    
    async def start_monitoring(self):
        """Start continuous health monitoring (for background service)"""
        logger.info("Starting continuous health monitoring")
        
        while True:
            try:
                await self.run_health_checks()
                await asyncio.sleep(self.check_interval)
            except Exception as e:
                logger.error(f"Error in health monitoring loop: {str(e)}")
                await asyncio.sleep(60)  # Wait 1 minute before retrying
    
    def get_health_summary(self) -> Dict[str, Any]:
        """Get a summary of health status for UI display"""
        return {
            "overall_status": self.health_status["overall_status"],
            "services": {
                "llm": {
                    "name": "NVIDIA LLM",
                    "status": self.health_status["llm_service"]["status"],
                    "error": self.health_status["llm_service"]["error"]
                },
                "image": {
                    "name": "FLUX Image Generation",
                    "status": self.health_status["image_service"]["status"],
                    "error": self.health_status["image_service"]["error"]
                }
            },
            "last_check": self.last_check.isoformat() if self.last_check else None,
            "recommendations": self.get_service_recommendations()
        }