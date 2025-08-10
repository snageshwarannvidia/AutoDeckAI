#!/bin/bash

# AUTO DECK AI - Linux Server Deployment Script
# Usage: ./deploy.sh [docker|systemd|dev]

set -e

DEPLOY_MODE=${1:-docker}
INSTALL_DIR="/opt/autodeck-ai"
SERVICE_USER="autodeck"
SERVICE_GROUP="autodeck"

echo "🚀 AUTO DECK AI - Linux Deployment Script"
echo "Deployment mode: $DEPLOY_MODE"
echo "========================================"

# Check if running as root for system-wide installation
check_permissions() {
    if [[ $EUID -eq 0 ]] && [[ "$DEPLOY_MODE" != "dev" ]]; then
        echo "✅ Running as root - system-wide installation"
    elif [[ "$DEPLOY_MODE" == "dev" ]]; then
        echo "✅ Development mode - user installation"
    else
        echo "❌ Please run as root for system-wide installation or use './deploy.sh dev' for development"
        exit 1
    fi
}

# Install system dependencies
install_dependencies() {
    echo "📦 Installing system dependencies..."
    
    if command -v apt-get &> /dev/null; then
        apt-get update
        apt-get install -y python3 python3-pip python3-venv curl nginx
    elif command -v yum &> /dev/null; then
        yum update -y
        yum install -y python3 python3-pip curl nginx
    elif command -v dnf &> /dev/null; then
        dnf update -y
        dnf install -y python3 python3-pip curl nginx
    else
        echo "❌ Unsupported package manager. Please install Python 3.8+, pip, and curl manually."
        exit 1
    fi
    
    echo "✅ System dependencies installed"
}

# Create service user
create_user() {
    if [[ "$DEPLOY_MODE" == "dev" ]]; then
        return 0
    fi
    
    echo "👤 Creating service user..."
    
    if ! id "$SERVICE_USER" &>/dev/null; then
        useradd -r -s /bin/false -d "$INSTALL_DIR" "$SERVICE_USER"
        echo "✅ Created user: $SERVICE_USER"
    else
        echo "✅ User already exists: $SERVICE_USER"
    fi
}

# Setup directories
setup_directories() {
    echo "📁 Setting up directories..."
    
    if [[ "$DEPLOY_MODE" == "dev" ]]; then
        mkdir -p ./logs ./outputs
        echo "✅ Development directories created"
        return 0
    fi
    
    # System-wide installation
    mkdir -p "$INSTALL_DIR"
    mkdir -p /var/log/autodeck
    mkdir -p /var/lib/autodeck
    
    # Copy application files
    cp -r . "$INSTALL_DIR/"
    
    # Set permissions
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_DIR"
    chown -R "$SERVICE_USER:$SERVICE_GROUP" /var/log/autodeck
    chown -R "$SERVICE_USER:$SERVICE_GROUP" /var/lib/autodeck
    
    chmod 755 "$INSTALL_DIR"
    chmod 755 /var/log/autodeck
    chmod 755 /var/lib/autodeck
    
    echo "✅ Directories set up"
}

# Install Python dependencies
install_python_deps() {
    echo "🐍 Installing Python dependencies..."
    
    if [[ "$DEPLOY_MODE" == "dev" ]]; then
        python3 -m venv venv
        source venv/bin/activate
        pip install -r requirements.txt
        echo "✅ Development Python environment set up"
        return 0
    fi
    
    # System-wide installation
    cd "$INSTALL_DIR"
    python3 -m venv venv
    ./venv/bin/pip install --upgrade pip
    ./venv/bin/pip install -r requirements.txt
    
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_DIR/venv"
    
    echo "✅ Python dependencies installed"
}

# Deploy with Docker
deploy_docker() {
    echo "🐳 Deploying with Docker..."
    
    # Install Docker if not present
    if ! command -v docker &> /dev/null; then
        echo "Installing Docker..."
        curl -fsSL https://get.docker.com -o get-docker.sh
        sh get-docker.sh
        systemctl start docker
        systemctl enable docker
    fi
    
    # Install Docker Compose if not present
    if ! command -v docker-compose &> /dev/null; then
        echo "Installing Docker Compose..."
        curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
        chmod +x /usr/local/bin/docker-compose
    fi
    
    # Build and start services
    docker-compose build
    docker-compose up -d autodeck-ai
    
    echo "✅ Docker deployment completed"
    echo "🌐 Application available at: http://localhost:8501"
}

# Deploy with systemd
deploy_systemd() {
    echo "⚙️ Deploying with systemd..."
    
    # Copy service file
    cp autodeck-ai.service /etc/systemd/system/
    
    # Reload systemd
    systemctl daemon-reload
    
    # Enable and start service
    systemctl enable autodeck-ai
    systemctl start autodeck-ai
    
    echo "✅ Systemd service deployed"
    echo "📊 Service status:"
    systemctl status autodeck-ai --no-pager
}

# Configure Nginx
configure_nginx() {
    if [[ "$DEPLOY_MODE" == "dev" ]]; then
        echo "⏭️ Skipping Nginx configuration in development mode"
        return 0
    fi
    
    echo "🌐 Configuring Nginx..."
    
    # Backup existing configuration
    if [[ -f /etc/nginx/nginx.conf ]]; then
        cp /etc/nginx/nginx.conf /etc/nginx/nginx.conf.backup
    fi
    
    # Copy our configuration
    cp nginx.conf /etc/nginx/nginx.conf
    
    # Test configuration
    nginx -t
    
    # Restart nginx
    systemctl restart nginx
    systemctl enable nginx
    
    echo "✅ Nginx configured"
}

# Setup environment variables
setup_environment() {
    echo "🔧 Setting up environment..."
    
    ENV_FILE=""
    if [[ "$DEPLOY_MODE" == "dev" ]]; then
        ENV_FILE=".env"
    else
        ENV_FILE="/etc/autodeck-ai/config.env"
        mkdir -p /etc/autodeck-ai
    fi
    
    if [[ ! -f "$ENV_FILE" ]]; then
        cp env.example "$ENV_FILE"
        echo "📝 Environment template created at: $ENV_FILE"
        echo "⚠️  IMPORTANT: Edit $ENV_FILE and set your NVIDIA_API_KEY!"
    else
        echo "✅ Environment file already exists: $ENV_FILE"
    fi
}

# Run health check
run_health_check() {
    echo "🔍 Running health check..."
    
    if [[ "$DEPLOY_MODE" == "docker" ]]; then
        sleep 10  # Wait for services to start
        docker-compose exec autodeck-ai python run.py --health
    elif [[ "$DEPLOY_MODE" == "systemd" ]]; then
        sleep 5   # Wait for service to start
        cd "$INSTALL_DIR"
        sudo -u "$SERVICE_USER" ./venv/bin/python run.py --health
    else
        # Development mode
        source venv/bin/activate
        python run.py --health
    fi
}

# Main deployment function
main() {
    check_permissions
    
    case $DEPLOY_MODE in
        "docker")
            install_dependencies
            create_user
            setup_directories
            setup_environment
            deploy_docker
            configure_nginx
            ;;
        "systemd")
            install_dependencies
            create_user
            setup_directories
            install_python_deps
            setup_environment
            deploy_systemd
            configure_nginx
            ;;
        "dev")
            setup_directories
            install_python_deps
            setup_environment
            echo "🚀 Development setup complete!"
            echo "To start the application:"
            echo "  source venv/bin/activate"
            echo "  python run.py"
            return 0
            ;;
        *)
            echo "❌ Invalid deployment mode: $DEPLOY_MODE"
            echo "Usage: $0 [docker|systemd|dev]"
            exit 1
            ;;
    esac
    
    run_health_check
    
    echo ""
    echo "🎉 Deployment completed successfully!"
    echo "========================================"
    echo "🌐 Application URL: http://your-server-ip:8501"
    echo "📊 Docker status: docker-compose ps"
    echo "📊 Service status: systemctl status autodeck-ai"
    echo "📝 Logs: journalctl -u autodeck-ai -f"
    echo ""
    echo "⚠️  Don't forget to:"
    echo "   1. Set your NVIDIA_API_KEY in the environment file"
    echo "   2. Configure your domain name in nginx.conf"
    echo "   3. Set up SSL certificates for production"
}

# Run main function
main