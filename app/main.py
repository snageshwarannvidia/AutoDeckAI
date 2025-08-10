import streamlit as st
import asyncio
import io
import sys
import os
from datetime import datetime
from typing import List, Dict, Any

# Add parent directory to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import core modules
from core.content_generator import ContentGenerator
from core.ppt_builder import PowerPointBuilder
from services.health_monitor import HealthMonitor
from utils.logger import logger
from core.config import APP_CONFIG, FILE_CONFIG

class AutoDeckAI:
    """Main Streamlit application class"""
    
    def __init__(self):
        self.content_generator = ContentGenerator()
        self.ppt_builder = PowerPointBuilder()
        self.health_monitor = HealthMonitor()
        
        # Set page config
        st.set_page_config(
            page_title=APP_CONFIG["name"],
            page_icon="🎯",
            layout="wide",
            initial_sidebar_state="expanded"
        )
    
    def _run_async_safe(self, coro):
        """Safely run async coroutine in Streamlit context"""
        import concurrent.futures
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, coro)
                    return future.result()
            else:
                return asyncio.run(coro)
        except RuntimeError:
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, coro)
                return future.result()
    
    def run(self):
        """Main application entry point"""
        try:
            # Initialize session state
            self._initialize_session_state()
            
            # Render main interface
            self._render_header()
            self._render_sidebar()
            self._render_main_content()
            # Global footer
            self._render_footer()
            
        except Exception as e:
            logger.error(f"Error in main app: {str(e)}")
            st.error(f"Application error: {str(e)}")
    
    def _initialize_session_state(self):
        """Initialize Streamlit session state variables"""
        if "generation_history" not in st.session_state:
            st.session_state.generation_history = []
        
        if "health_status" not in st.session_state:
            st.session_state.health_status = None
        
        if "current_presentation" not in st.session_state:
            st.session_state.current_presentation = None
    
    def _render_header(self):
        """Render application header"""
        col1, col2, col3 = st.columns([2, 3, 1])
        
        with col1:
            st.image("https://www.nvidia.com/content/dam/en-zz/Solutions/about-nvidia/logo-and-brand/01-nvidia-logo-vert-500x200-2c50-d.png", width=200)
        
        with col2:
            st.title("AUTO DECK AI")
            st.markdown("**Advanced AI-Powered Presentation Generation**")
        
        with col3:
            if st.button("🔍 Health Check"):
                with st.spinner("Checking AI services..."):
                    # Use thread-safe asyncio execution for Streamlit compatibility
                    # First perform checks to update internal state
                    self._run_async_safe(self.health_monitor.run_health_checks())
                    # Store a summary that includes a 'services' section for UI rendering
                    st.session_state.health_status = self.health_monitor.get_health_summary()
    
    def _render_sidebar(self):
        """Render sidebar with health status and settings"""
        with st.sidebar:
            st.header("🔧 System Status")
            
            # Health status display
            if st.session_state.health_status:
                self._display_health_status()
            else:
                st.info("Click 'Health Check' to verify AI services")
            
            st.divider()
            
            # Settings
            st.header("⚙️ Settings")
            
            # Advanced options
            with st.expander("Advanced Options"):
                max_slides = st.slider("Max Slides", 5, 20, APP_CONFIG["default_slide_count"])
                # Default to no images to avoid blocking when image server is unavailable
                include_images = st.checkbox("Generate AI Images", value=False)
                
                st.session_state.settings = {
                    "max_slides": max_slides,
                    "include_images": include_images
                }
            
            # Generation history
            st.header("📚 Recent Presentations")
            if st.session_state.generation_history:
                for i, item in enumerate(st.session_state.generation_history[-3:]):
                    with st.expander(f"#{len(st.session_state.generation_history)-i}: {item['title'][:30]}..."):
                        st.write(f"**Created:** {item['timestamp']}")
                        st.write(f"**Slides:** {item['slide_count']}")
                        if st.button(f"Reuse Prompt", key=f"reuse_{i}"):
                            st.session_state.reuse_prompt = item['prompt']
    
    def _display_health_status(self):
        """Display AI services health status"""
        health = st.session_state.health_status
        overall_status = health.get("overall_status", "unknown")
        
        # Overall status indicator
        if overall_status == "healthy":
            st.success("🟢 All Systems Operational")
        elif overall_status == "degraded":
            st.warning("🟡 Partial Service Available")
        else:
            st.error("🔴 Service Issues Detected")
        
        # Explicitly show NVIDIA services
        services = health.get("services")
        if services is None:
            # Fallback to raw keys if summary structure is not present
            services = {
                "llm": {
                    "name": "NVIDIA LLM",
                    "status": health.get("llm_service", {}).get("status", "unknown"),
                    "error": health.get("llm_service", {}).get("error"),
                },
                "image": {
                    "name": "NVIDIA FLUX Image Server",
                    "status": health.get("image_service", {}).get("status", "unknown"),
                    "error": health.get("image_service", {}).get("error"),
                },
            }

        # NVIDIA LLM Status
        llm_info = services.get("llm", {})
        llm_status = llm_info.get("status", "unknown")
        if llm_status == "healthy":
            st.success("✅ NVIDIA LLM Status: Healthy")
        else:
            llm_error = llm_info.get("error") or llm_status.capitalize()
            st.error(f"❌ NVIDIA LLM Status: {llm_error}")

        # NVIDIA FLUX Image Server Status
        image_info = services.get("image", {})
        image_status = image_info.get("status", "unknown")
        if image_status == "healthy":
            st.success("✅ NVIDIA FLUX Image Server Status: Healthy")
        else:
            image_error = image_info.get("error") or image_status.capitalize()
            st.error(f"❌ NVIDIA FLUX Image Server Status: {image_error}")
        
        # Recommendations
        recommendations = health.get("recommendations", [])
        if recommendations:
            with st.expander("ℹ️ System Recommendations"):
                for rec in recommendations:
                    st.info(rec)
    
    def _render_main_content(self):
        """Render main content area"""
        # Main input section
        st.header("🎯 Create Your Presentation")
        
        # Input method selection
        input_method = st.radio(
            "Choose input method:",
            ["Text Prompt", "Upload Documents", "Text + Documents"],
            horizontal=True
        )
        
        # Text prompt input
        prompt = ""
        if input_method in ["Text Prompt", "Text + Documents"]:
            prompt = st.text_area(
                "📝 Describe your presentation:",
                placeholder="Example: Create a presentation about NVIDIA's AI computing solutions for enterprise customers, including market opportunities, technical advantages, and implementation strategies.",
                height=120,
                value=st.session_state.get("reuse_prompt", "")
            )
        
        # File upload
        uploaded_files = []
        if input_method in ["Upload Documents", "Text + Documents"]:
            files = st.file_uploader(
                "📁 Upload reference documents:",
                type=FILE_CONFIG["supported_formats"],
                accept_multiple_files=True,
                help=f"Supported formats: {', '.join(FILE_CONFIG['supported_formats'])}"
            )
            
            if files:
                uploaded_files = []
                for file in files:
                    uploaded_files.append({
                        "name": file.name,
                        "content": file.getvalue()
                    })
                
                st.success(f"✅ {len(uploaded_files)} file(s) uploaded")
        
        # Generation button
        col1, col2, col3 = st.columns([1, 2, 1])
        
        with col2:
            if st.button("🚀 Generate Presentation", type="primary", use_container_width=True):
                if not prompt and not uploaded_files:
                    st.error("Please provide either a text prompt or upload documents")
                else:
                    self._generate_presentation(prompt, uploaded_files)
        
        # Display current presentation
        if st.session_state.current_presentation:
            self._display_presentation_preview()
    
    def _generate_presentation(self, prompt: str, uploaded_files: List[Dict]):
        """Generate presentation from inputs"""
        try:
            # Show progress
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            with st.spinner("🎨 Generating your presentation..."):
                # Step 1: Content generation
                status_text.text("🧠 Generating content with AI...")
                progress_bar.progress(20)
                
                # Get settings for image generation
                settings = st.session_state.get("settings", {"include_images": True}).copy()
                
                # Force-disable images if image service is unhealthy
                try:
                    health = st.session_state.get("health_status") or {}
                    image_status = None
                    # Prefer summarized structure
                    if isinstance(health, dict) and health.get("services"):
                        image_status = health["services"].get("image", {}).get("status")
                    # Fallback to raw keys if present
                    if image_status is None:
                        image_status = health.get("image_service", {}).get("status")
                    if image_status and image_status != "healthy":
                        settings["include_images"] = False
                        st.info("🖼️ Image service unavailable. Proceeding without images.")
                except Exception:
                    # If health not available, proceed with user-selected setting
                    pass
                
                # Use thread-safe asyncio execution for Streamlit compatibility
                content_data = self._run_async_safe(
                    self.content_generator.generate_presentation(prompt, uploaded_files, settings)
                )
                
                # Step 2: PowerPoint building
                status_text.text("📊 Building PowerPoint presentation...")
                progress_bar.progress(60)
                
                ppt_bytes = self._run_async_safe(
                    self.ppt_builder.build_presentation(content_data, settings)
                )
                
                # Step 3: Finalization
                status_text.text("✅ Finalizing presentation...")
                progress_bar.progress(100)
                
                # Store in session state
                st.session_state.current_presentation = {
                    "content_data": content_data,
                    "ppt_bytes": ppt_bytes,
                    "prompt": prompt,
                    "timestamp": datetime.now().isoformat()
                }
                
                # Add to history
                st.session_state.generation_history.append({
                    "title": content_data["presentation_title"],
                    "prompt": prompt,
                    "slide_count": len(content_data["slides"]),
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "has_files": bool(uploaded_files)
                })
                
                # Clear progress indicators
                progress_bar.empty()
                status_text.empty()
                
                st.success("🎉 Presentation generated successfully!")
                logger.info(f"Successfully generated presentation: {content_data['presentation_title']}")
                
        except Exception as e:
            logger.error(f"Error generating presentation: {str(e)}")
            st.error(f"Generation failed: {str(e)}")
    
    def _display_presentation_preview(self):
        """Display preview of generated presentation"""
        presentation = st.session_state.current_presentation
        content_data = presentation["content_data"]
        
        st.divider()
        st.header("📋 Presentation Preview")
        
        # Download button with improved file handling
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            # Create safe filename
            safe_title = content_data['presentation_title'].replace(' ', '_').replace('/', '_').replace('\\', '_')
            safe_title = ''.join(c for c in safe_title if c.isalnum() or c in ['_', '-'])
            file_name = f"{safe_title}.pptx"
            
            try:
                # Use the presentation bytes data directly with better error handling
                ppt_data = presentation["ppt_bytes"]
                
                if ppt_data and len(ppt_data) > 0:
                    st.download_button(
                        label="💾 Download PowerPoint",
                        data=ppt_data,
                        file_name=file_name,
                        mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                        type="primary",
                        use_container_width=True,
                        key=f"download_{safe_title}_{presentation['timestamp']}"  # Unique key to avoid conflicts
                    )
                    
                    # Show file size info
                    file_size_mb = len(ppt_data) / (1024 * 1024)
                    st.caption(f"📁 File size: {file_size_mb:.1f} MB")
                    
                    # Alternative: Save to outputs directory as backup
                    try:
                        outputs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "outputs")
                        os.makedirs(outputs_dir, exist_ok=True)
                        
                        local_file_path = os.path.join(outputs_dir, file_name)
                        with open(local_file_path, "wb") as f:
                            f.write(ppt_data)
                        
                        st.success(f"💾 Backup saved to: `{local_file_path}`")
                        st.caption("💡 If download fails, you can find your file in the outputs folder")
                        
                    except Exception as backup_error:
                        logger.warning(f"Could not save backup file: {backup_error}")
                
                else:
                    st.error("❌ No presentation data available for download")
                    
            except Exception as e:
                logger.error(f"Error preparing download: {str(e)}")
                st.error("❌ Error preparing download. Please regenerate the presentation.")
                
                # Alternative: Save to temporary file and provide manual download instructions
                try:
                    import tempfile
                    with tempfile.NamedTemporaryFile(delete=False, suffix='.pptx') as tmp_file:
                        tmp_file.write(presentation["ppt_bytes"])
                        st.info(f"📁 File saved to: {tmp_file.name}")
                        st.caption("You can manually copy this file to your desired location.")
                except Exception as e2:
                    logger.error(f"Fallback save failed: {str(e2)}")
        
        # Presentation details
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("📊 Slides", len(content_data["slides"]))
        
        with col2:
            st.metric("⏰ Generated", presentation["timestamp"].split("T")[1][:5])
        
        with col3:
            fallback = content_data.get("metadata", {}).get("fallback", False)
            st.metric("🎯 Mode", "Fallback" if fallback else "Full AI")
        
        # Slide previews
        st.subheader("🎨 Slide Overview")
        
        for i, slide in enumerate(content_data["slides"]):
            with st.expander(f"Slide {slide['slide_number']}: {slide['title']}"):
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.write("**Content:**")
                    for point in slide.get("content", []):
                        st.write(f"• {point}")
                
                with col2:
                    st.write(f"**Layout:** {slide['layout']}")
                    st.write(f"**Type:** {slide['slide_type']}")
                    
                    if slide.get("visual_concept"):
                        st.write("**Visual Concept:**")
                        st.write(slide["visual_concept"][:100] + "...")

    def _render_footer(self):
        """Render a sticky footer across the app"""
        st.markdown(
            """
            <style>
            /* Ensure content is not hidden behind the fixed footer */
            .stApp { padding-bottom: 3rem; }
            .footer {
                position: fixed; left: 0; bottom: 0; width: 100%;
                text-align: center; padding: 6px 0; font-size: 12px;
                color: #6c757d; background: rgba(255,255,255,0.0);
                z-index: 9999;
            }
            .footer a { text-decoration: none; color: #6c757d; }
            </style>
            <div class="footer">
                <strong>Powered by NVIDIA AI | SCBT – Operations | Support:</strong>
                <a href="mailto:snageshwaran@nvidia.com">snageshwaran@nvidia.com</a>
            </div>
            """,
            unsafe_allow_html=True,
        )

def main():
    """Application entry point"""
    try:
        app = AutoDeckAI()
        app.run()
    except Exception as e:
        logger.error(f"Critical application error: {str(e)}")
        st.error("Critical application error. Please check logs.")

if __name__ == "__main__":
    main()