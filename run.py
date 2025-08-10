#!/usr/bin/env python3
"""
AUTO DECK AI - Unified Application Launcher
Advanced AI-Powered Presentation Generation System
"""

import os
import sys
import subprocess
import argparse
from pathlib import Path

def setup_environment():
    """Set up the environment and check dependencies"""
    try:
        # Add project root to Python path
        project_root = Path(__file__).parent
        sys.path.insert(0, str(project_root))
        
        # Check if we're in the correct directory
        if not (project_root / "app" / "main.py").exists():
            print("Error: Please run this script from the AUTO DECK AI project root directory")
            sys.exit(1)
        
        return project_root
        
    except Exception as e:
        print(f"Error setting up environment: {e}")
        sys.exit(1)

def check_dependencies():
    """Check if required dependencies are installed"""
    # Map package names to their actual import names
    package_mapping = {
        "streamlit": "streamlit",
        "python-pptx": "pptx", 
        "pandas": "pandas",
        "python-docx": "docx",
        "PyPDF2": "PyPDF2",
        "aiohttp": "aiohttp",
        "asyncio": "asyncio"
    }
    
    missing_packages = []
    
    for package_name, import_name in package_mapping.items():
        try:
            __import__(import_name)
        except ImportError:
            missing_packages.append(package_name)
    
    if missing_packages:
        print("Missing required packages:")
        for pkg in missing_packages:
            print(f"  - {pkg}")
        print("\nPlease install missing packages with:")
        print(f"pip install {' '.join(missing_packages)}")
        return False
    
    return True

def check_environment():
    """Check required environment variables"""
    required_vars = {
        "NVIDIA_API_KEY": "NVIDIA API key is required. Get it from https://build.nvidia.com/"
    }
    
    missing_vars = []
    
    for var, description in required_vars.items():
        if not os.getenv(var):
            missing_vars.append((var, description))
    
    if missing_vars:
        print("❌ Missing required environment variables:")
        for var, desc in missing_vars:
            print(f"  - {var}: {desc}")
        print("\nPlease set these environment variables and try again.")
        print("You can create a .env file or export them in your shell.")
        return False
    
    return True

def run_streamlit_app(host="localhost", port=8501):
    """Launch the Streamlit application"""
    try:
        print(f"🚀 Starting AUTO DECK AI on http://{host}:{port}")
        print("Press Ctrl+C to stop the application")
        
        # Production vs Development settings
        is_production = os.getenv("ENV", "dev").lower() == "prod"
        
        # Run Streamlit app
        cmd = [
            "streamlit", "run", 
            "app/main.py",
            "--server.address", host,
            "--server.port", str(port),
            "--server.headless", "true" if is_production else "false",
            "--browser.gatherUsageStats", "false",
            "--server.enableCORS", "false",
            "--server.enableXsrfProtection", "true"
        ]
        
        # Add production-specific settings
        if is_production:
            cmd.extend([
                "--server.maxUploadSize", "100",  # 100MB max upload
                "--server.maxMessageSize", "200"  # 200MB max message size
            ])
        
        subprocess.run(cmd, check=True)
        
    except KeyboardInterrupt:
        print("\n👋 Shutting down AUTO DECK AI...")
    except subprocess.CalledProcessError as e:
        print(f"Error running Streamlit: {e}")
        sys.exit(1)
    except FileNotFoundError:
        print("Error: Streamlit not found. Please install with: pip install streamlit")
        sys.exit(1)

def run_health_check():
    """Run system health check"""
    try:
        print("🔍 Running AUTO DECK AI Health Check...")
        
        # Import and run health check
        from services.health_monitor import HealthMonitor
        import asyncio
        
        async def check_health():
            monitor = HealthMonitor()
            health_status = await monitor.run_health_checks()
            
            print("\n📊 Health Check Results:")
            print("=" * 40)
            
            overall_status = health_status.get("overall_status", "unknown")
            status_icon = {
                "healthy": "🟢",
                "degraded": "🟡", 
                "unhealthy": "🔴",
                "unknown": "⚫"
            }.get(overall_status, "⚫")
            
            print(f"Overall Status: {status_icon} {overall_status.upper()}")
            
            # LLM Service
            llm_status = health_status.get("llm_service", {})
            llm_icon = "✅" if llm_status.get("status") == "healthy" else "❌"
            print(f"\nNVIDIA LLM Service: {llm_icon} {llm_status.get('status', 'unknown')}")
            if llm_status.get("error"):
                print(f"  Error: {llm_status['error']}")
            
            # Image Service  
            img_status = health_status.get("image_service", {})
            img_icon = "✅" if img_status.get("status") == "healthy" else "❌"
            print(f"\nFLUX Image Service: {img_icon} {img_status.get('status', 'unknown')}")
            if img_status.get("error"):
                print(f"  Error: {img_status['error']}")
            
            print("\n" + "=" * 40)
            
            return overall_status in ["healthy", "degraded"]
        
        is_healthy = asyncio.run(check_health())
        
        if is_healthy:
            print("✅ System is ready for presentation generation!")
        else:
            print("⚠️  Some services may not be available. Check configuration.")
            
        return is_healthy
        
    except Exception as e:
        print(f"❌ Health check failed: {e}")
        return False

def show_info():
    """Display application information"""
    print("""
🎯 AUTO DECK AI - Advanced AI-Powered Presentation Generation
================================================================

Version: 1.6
Description: Automatically creates professional PowerPoint presentations 
            from text prompts or uploaded documents using AI.

Features:
• 🧠 NVIDIA LLM for intelligent content generation
• 🎨 FLUX AI for context-aware image generation  
• 📊 Professional NVIDIA-branded templates
• 📁 Multi-format document parsing (.docx, .pdf, .xlsx, .csv)
• 🚀 One-click PowerPoint generation
• 💾 Direct .pptx download

System Requirements:
• Python 3.8+
• Internet connection for AI services
• NVIDIA API key (set NVIDIA_API_KEY environment variable)

Usage:
  python run.py                 # Start web application
  python run.py --health        # Run health check
  python run.py --info          # Show this information
  python run.py --host 0.0.0.0  # Run on all interfaces

For more information, visit: https://github.com/nvidia/auto-deck-ai
""")

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="AUTO DECK AI - Advanced AI-Powered Presentation Generation"
    )
    parser.add_argument("--host", default="localhost", help="Host to bind to (default: localhost)")
    parser.add_argument("--port", type=int, default=8501, help="Port to bind to (default: 8501)")
    parser.add_argument("--health", action="store_true", help="Run health check only")
    parser.add_argument("--info", action="store_true", help="Show application information")
    parser.add_argument("--no-deps-check", action="store_true", help="Skip dependency check")
    
    args = parser.parse_args()
    
    # Show info and exit
    if args.info:
        show_info()
        return
    
    # Setup environment
    project_root = setup_environment()
    os.chdir(project_root)
    
    # Check dependencies unless skipped
    if not args.no_deps_check:
        if not check_dependencies():
            sys.exit(1)
        
        # Check environment variables
        if not check_environment():
            sys.exit(1)
    
    # Run health check only
    if args.health:
        is_healthy = run_health_check()
        sys.exit(0 if is_healthy else 1)
    
    # Run health check before starting app
    print("🔍 Performing initial health check...")
    run_health_check()
    print()
    
    # Start the application
    run_streamlit_app(args.host, args.port)

if __name__ == "__main__":
    main()