#!/bin/bash

# =============================================================================
# Scambait Voice Agent - VPS Deployment Script
# Tested on: Ubuntu 22.04/24.04 LTS (DigitalOcean, Linode, Vultr, etc.)
# =============================================================================

set -e  # Exit on error

echo "🚀 Scambait Voice Agent Deployment Script"
echo "=========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
APP_DIR="/opt/scambait-agent"
SERVICE_NAME="scambait-agent"
PYTHON_VERSION="3.11"
DOMAIN=""  # Set this if you have a domain

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    echo -e "${RED}Please run as root (sudo ./deploy.sh)${NC}"
    exit 1
fi

# =============================================================================
# Step 1: System Updates and Dependencies
# =============================================================================
echo -e "\n${YELLOW}[1/6] Installing system dependencies...${NC}"

apt-get update
apt-get install -y \
    python${PYTHON_VERSION} \
    python${PYTHON_VERSION}-venv \
    python3-pip \
    nginx \
    certbot \
    python3-certbot-nginx \
    git \
    curl \
    supervisor

# =============================================================================
# Step 2: Create application directory and user
# =============================================================================
echo -e "\n${YELLOW}[2/6] Setting up application directory...${NC}"

# Create app directory
mkdir -p ${APP_DIR}

# Create a non-root user for the app
id -u scambait &>/dev/null || useradd -r -s /bin/false scambait

# =============================================================================
# Step 3: Copy application files
# =============================================================================
echo -e "\n${YELLOW}[3/6] Copying application files...${NC}"

# If files are in current directory, copy them
if [ -f "main.py" ]; then
    cp main.py ${APP_DIR}/
    cp requirements.txt ${APP_DIR}/
    cp .env.example ${APP_DIR}/.env.example
    [ -f ".env" ] && cp .env ${APP_DIR}/.env
else
    echo -e "${RED}Error: main.py not found in current directory${NC}"
    echo "Please run this script from the scambait-agent directory"
    exit 1
fi

# =============================================================================
# Step 4: Python virtual environment and dependencies
# =============================================================================
echo -e "\n${YELLOW}[4/6] Setting up Python environment...${NC}"

cd ${APP_DIR}

# Create virtual environment
python${PYTHON_VERSION} -m venv venv
source venv/bin/activate

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Set ownership
chown -R scambait:scambait ${APP_DIR}

# =============================================================================
# Step 5: Configure systemd service
# =============================================================================
echo -e "\n${YELLOW}[5/6] Configuring systemd service...${NC}"

cat > /etc/systemd/system/${SERVICE_NAME}.service << EOF
[Unit]
Description=Scambait Voice Agent
After=network.target

[Service]
Type=simple
User=scambait
Group=scambait
WorkingDirectory=${APP_DIR}
Environment="PATH=${APP_DIR}/venv/bin"
EnvironmentFile=${APP_DIR}/.env
ExecStart=${APP_DIR}/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

# Security hardening
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=${APP_DIR}

[Install]
WantedBy=multi-user.target
EOF

# Reload systemd and enable service
systemctl daemon-reload
systemctl enable ${SERVICE_NAME}

# =============================================================================
# Step 6: Configure Nginx reverse proxy
# =============================================================================
echo -e "\n${YELLOW}[6/6] Configuring Nginx...${NC}"

cat > /etc/nginx/sites-available/${SERVICE_NAME} << 'EOF'
upstream scambait_backend {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name _;  # Replace with your domain if you have one

    # WebSocket support for Twilio Media Streams
    location /media-stream {
        proxy_pass http://scambait_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 86400;
        proxy_send_timeout 86400;
    }

    # Regular HTTP endpoints
    location / {
        proxy_pass http://scambait_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

# Enable site
ln -sf /etc/nginx/sites-available/${SERVICE_NAME} /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Test and reload nginx
nginx -t
systemctl reload nginx

# =============================================================================
# Final Steps
# =============================================================================
echo -e "\n${GREEN}=========================================="
echo "✅ Deployment Complete!"
echo "==========================================${NC}"

# Check if .env exists
if [ ! -f "${APP_DIR}/.env" ]; then
    echo -e "\n${YELLOW}⚠️  IMPORTANT: You need to configure your environment variables!${NC}"
    echo "   1. Copy the example: cp ${APP_DIR}/.env.example ${APP_DIR}/.env"
    echo "   2. Edit with your API keys: nano ${APP_DIR}/.env"
    echo "   3. Then start the service: systemctl start ${SERVICE_NAME}"
else
    # Start the service
    systemctl start ${SERVICE_NAME}
    echo -e "\n${GREEN}✅ Service started!${NC}"
fi

# Get server IP
SERVER_IP=$(curl -s ifconfig.me 2>/dev/null || echo "YOUR_SERVER_IP")

echo -e "\n📋 Next Steps:"
echo "=============="
echo "1. Configure environment variables:"
echo "   nano ${APP_DIR}/.env"
echo ""
echo "2. Start/restart the service:"
echo "   systemctl restart ${SERVICE_NAME}"
echo ""
echo "3. Check service status:"
echo "   systemctl status ${SERVICE_NAME}"
echo ""
echo "4. View logs:"
echo "   journalctl -u ${SERVICE_NAME} -f"
echo ""
echo "5. Configure Twilio webhook URL:"
echo "   http://${SERVER_IP}/incoming-call"
echo ""
echo "6. (Optional) Set up SSL with Let's Encrypt:"
echo "   certbot --nginx -d yourdomain.com"
echo ""
echo -e "${GREEN}Your scambait agent is ready at: http://${SERVER_IP}${NC}"
