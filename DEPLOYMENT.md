# AUTO DECK AI - Linux Server Deployment Guide

This guide provides comprehensive instructions for deploying AUTO DECK AI on a Linux server in production.

## 🚀 Quick Start

```bash
# Clone the repository
git clone <repository-url>
cd auto_deck_ai

# Make deployment script executable
chmod +x deploy.sh

# Choose your deployment method:
sudo ./deploy.sh docker    # Recommended: Docker deployment
sudo ./deploy.sh systemd   # Alternative: Systemd service
./deploy.sh dev           # Development setup
```

## 📋 Prerequisites

### System Requirements
- **OS**: Ubuntu 20.04+, CentOS 8+, RHEL 8+, or compatible Linux distribution
- **CPU**: 2+ cores recommended
- **RAM**: 4GB minimum, 8GB recommended
- **Storage**: 10GB minimum free space
- **Network**: Internet access for AI services

### Required Software
- Python 3.8 or higher
- pip (Python package manager)
- curl
- Docker (for containerized deployment)
- nginx (for reverse proxy)

## 🔧 Environment Configuration

### 1. Copy Environment Template
```bash
cp env.example .env
```

### 2. Required Environment Variables
Edit `.env` file and set:

```bash
# REQUIRED: Get your API key from https://build.nvidia.com/
NVIDIA_API_KEY=your_nvidia_api_key_here

# Optional configurations
LOG_LEVEL=INFO
LOG_TO_FILE=true
ENV=prod
```

## 🐳 Docker Deployment (Recommended)

### Quick Docker Setup
```bash
# Install and start with Docker
sudo ./deploy.sh docker
```

### Manual Docker Setup
```bash
# Build the image
docker-compose build

# Start the service
docker-compose up -d autodeck-ai

# Start with nginx proxy (production)
docker-compose --profile production up -d
```

### Docker Management Commands
```bash
# View logs
docker-compose logs -f autodeck-ai

# Check status
docker-compose ps

# Update application
docker-compose pull && docker-compose up -d

# Stop services
docker-compose down
```

## ⚙️ Systemd Service Deployment

### Quick Systemd Setup
```bash
# Install as system service
sudo ./deploy.sh systemd
```

### Manual Systemd Setup

1. **Create service user:**
```bash
sudo useradd -r -s /bin/false -d /opt/autodeck-ai autodeck
```

2. **Install application:**
```bash
sudo mkdir -p /opt/autodeck-ai
sudo cp -r . /opt/autodeck-ai/
sudo chown -R autodeck:autodeck /opt/autodeck-ai
```

3. **Install dependencies:**
```bash
cd /opt/autodeck-ai
sudo -u autodeck python3 -m venv venv
sudo -u autodeck ./venv/bin/pip install -r requirements.txt
```

4. **Install systemd service:**
```bash
sudo cp autodeck-ai.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable autodeck-ai
sudo systemctl start autodeck-ai
```

### Systemd Management Commands
```bash
# Check service status
sudo systemctl status autodeck-ai

# View logs
sudo journalctl -u autodeck-ai -f

# Restart service
sudo systemctl restart autodeck-ai

# Stop service
sudo systemctl stop autodeck-ai
```

## 🌐 Nginx Reverse Proxy

### Basic Configuration
The included `nginx.conf` provides:
- Reverse proxy to Streamlit application
- WebSocket support for real-time features
- File upload handling (up to 100MB)
- Security headers
- Rate limiting
- JSON access logging

### Install Nginx Configuration
```bash
# Backup existing config
sudo cp /etc/nginx/nginx.conf /etc/nginx/nginx.conf.backup

# Install our configuration
sudo cp nginx.conf /etc/nginx/nginx.conf

# Test configuration
sudo nginx -t

# Restart nginx
sudo systemctl restart nginx
sudo systemctl enable nginx
```

### SSL Configuration (Production)
1. **Obtain SSL certificates** (Let's Encrypt recommended):
```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

2. **Update nginx.conf** to uncomment HTTPS sections and set your domain name.

## 🔍 Health Monitoring

### Built-in Health Checks
```bash
# Run health check
python run.py --health

# For Docker deployment
docker-compose exec autodeck-ai python run.py --health

# For systemd deployment
sudo -u autodeck /opt/autodeck-ai/venv/bin/python /opt/autodeck-ai/run.py --health
```

### Health Check Endpoints
- Application health: `http://your-server/health`
- Streamlit health: `http://your-server/_stcore/health`

### Monitoring Integration
The application provides structured JSON logging compatible with:
- **ELK Stack** (Elasticsearch, Logstash, Kibana)
- **Grafana Loki**
- **Prometheus** (via log parsing)
- **Datadog**

## 📊 Logging

### Log Locations
- **Docker**: Container logs via `docker-compose logs`
- **Systemd**: 
  - Application logs: `/var/log/autodeck/app.log`
  - AI call logs: `/var/log/autodeck/ai_calls.log` (if enabled)
  - System logs: `journalctl -u autodeck-ai`

### Log Configuration
Set these environment variables to control logging:
```bash
LOG_LEVEL=INFO          # DEBUG, INFO, WARNING, ERROR
LOG_TO_FILE=true        # Enable file logging
LOG_AI_CALLS=false      # Log AI API calls (disable for privacy)
LOG_ALLOW_EMAILS=false  # Allow email addresses in logs
```

## 🔒 Security Considerations

### Environment Variables
- ✅ **Never commit `.env` files** to version control
- ✅ **Use strong API keys** and rotate them regularly
- ✅ **Limit file upload sizes** (configured in nginx)
- ✅ **Run services as non-root user**

### Network Security
- Configure firewall to only allow necessary ports (80, 443)
- Use SSL/TLS certificates for production
- Consider VPN access for administrative interfaces

### Application Security
- Rate limiting is configured in nginx
- Security headers are automatically added
- Input validation is handled by the application

## 🚨 Troubleshooting

### Common Issues

1. **"NVIDIA_API_KEY not set" error:**
   ```bash
   # Set environment variable
   export NVIDIA_API_KEY="your-api-key"
   # Or add to .env file
   ```

2. **Port 8501 already in use:**
   ```bash
   # Check what's using the port
   sudo netstat -tlnp | grep 8501
   # Stop conflicting service or change port
   ```

3. **Permission denied errors:**
   ```bash
   # Fix ownership
   sudo chown -R autodeck:autodeck /opt/autodeck-ai
   sudo chown -R autodeck:autodeck /var/log/autodeck
   ```

4. **Image generation failures:**
   - Check FLUX service availability
   - Verify network connectivity
   - Review logs for API errors

### Log Analysis
```bash
# View recent application logs
sudo tail -f /var/log/autodeck/app.log

# Search for errors
sudo grep -i error /var/log/autodeck/app.log

# View systemd logs
sudo journalctl -u autodeck-ai --since "1 hour ago"
```

## 📈 Performance Optimization

### Resource Limits
The systemd service includes resource limits:
- File descriptor limit: 65536
- Startup timeout: 60 seconds
- Stop timeout: 30 seconds

### Scaling Considerations
For high-traffic deployments:
1. Use a load balancer (nginx, HAProxy)
2. Deploy multiple instances
3. Use external AI service endpoints
4. Implement caching for generated content

## 🔄 Updates and Maintenance

### Application Updates
```bash
# Docker deployment
git pull
docker-compose build
docker-compose up -d

# Systemd deployment
sudo systemctl stop autodeck-ai
cd /opt/autodeck-ai
sudo -u autodeck git pull
sudo -u autodeck ./venv/bin/pip install -r requirements.txt
sudo systemctl start autodeck-ai
```

### Log Rotation
Logs are automatically rotated:
- **Docker**: Managed by Docker logging driver
- **Systemd**: Configured in logging setup (3-day rotation)

### Backup Recommendations
Regular backups should include:
- Application configuration (`.env`, `nginx.conf`)
- Generated presentations (`/opt/autodeck-ai/outputs`)
- Application logs (for compliance)

## 📞 Support

For deployment issues:
1. Check the troubleshooting section above
2. Review application logs
3. Run health checks
4. Contact: snageshwaran@nvidia.com

## 🔗 Additional Resources

- [NVIDIA AI API Documentation](https://docs.api.nvidia.com/)
- [Streamlit Deployment Guide](https://docs.streamlit.io/streamlit-cloud/get-started/deploy-an-app)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Nginx Configuration Guide](https://nginx.org/en/docs/)