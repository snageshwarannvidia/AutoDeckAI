# AUTO DECK AI - Production Dockerfile
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN groupadd -r autodeck && useradd -r -g autodeck autodeck

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p /var/log/autodeck /app/outputs /app/logs && \
    chown -R autodeck:autodeck /var/log/autodeck /app/outputs /app/logs /app

# Switch to non-root user
USER autodeck

# Expose port
EXPOSE 8501

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

# Environment variables
ENV PYTHONPATH=/app
ENV LOG_TO_FILE=true
ENV LOG_LEVEL=INFO
ENV ENV=prod
ENV SERVICE_NAME=autodeck-api

# Run the application
CMD ["python", "run.py", "--host", "0.0.0.0", "--port", "8501"]