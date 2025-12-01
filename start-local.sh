#!/bin/bash

# =============================================================================
# Quick Start Script for Local Development
# =============================================================================

set -e

echo "🎭 Scambait Voice Agent - Local Development Setup"
echo "================================================="

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# Check for .env file
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        echo -e "${YELLOW}Creating .env from example...${NC}"
        cp .env.example .env
        echo -e "${RED}⚠️  Please edit .env and add your OPENAI_API_KEY${NC}"
        echo "   Run: nano .env"
        exit 1
    else
        echo -e "${RED}Error: No .env or .env.example found${NC}"
        exit 1
    fi
fi

# Check for OpenAI key
if grep -q "sk-your-openai-api-key-here" .env 2>/dev/null; then
    echo -e "${RED}⚠️  Please add your real OPENAI_API_KEY to .env${NC}"
    exit 1
fi

# Check uv
if ! command -v uv &> /dev/null; then
    echo -e "${RED}uv is required but not installed.${NC}"
    echo -e "${YELLOW}Install with: curl -LsSf https://astral.sh/uv/install.sh | sh${NC}"
    exit 1
fi

# Create virtual environment if needed
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}Creating virtual environment...${NC}"
    uv venv
fi

# Activate venv
source .venv/bin/activate

# Install dependencies
echo -e "${YELLOW}Installing dependencies...${NC}"
uv pip install -r requirements.txt -q

# Check for ngrok
if ! command -v ngrok &> /dev/null; then
    echo -e "${YELLOW}ngrok not found. Installing...${NC}"

    # Detect OS
    if [[ "$OSTYPE" == "darwin"* ]]; then
        # macOS
        if command -v brew &> /dev/null; then
            brew install ngrok/ngrok/ngrok
        else
            echo -e "${RED}Please install ngrok: https://ngrok.com/download${NC}"
            exit 1
        fi
    elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
        # Linux
        curl -s https://ngrok-agent.s3.amazonaws.com/ngrok.asc | \
            sudo tee /etc/apt/trusted.gpg.d/ngrok.asc >/dev/null && \
            echo "deb https://ngrok-agent.s3.amazonaws.com buster main" | \
            sudo tee /etc/apt/sources.list.d/ngrok.list && \
            sudo apt update && sudo apt install ngrok
    else
        echo -e "${RED}Please install ngrok manually: https://ngrok.com/download${NC}"
        exit 1
    fi
fi

# Start the server in background
echo -e "${GREEN}Starting server...${NC}"
uvicorn main:app --reload --port 8000 &
SERVER_PID=$!

# Give server time to start
sleep 3

# Start ngrok
echo -e "${GREEN}Starting ngrok tunnel...${NC}"
ngrok http 8000 &
NGROK_PID=$!

# Wait for ngrok to initialize
sleep 3

# Get ngrok URL
NGROK_URL=$(curl -s http://localhost:4040/api/tunnels | python3 -c "import sys, json; tunnels = json.load(sys.stdin).get('tunnels', []); print(tunnels[0]['public_url'] if tunnels else '')" 2>/dev/null)

if [ -z "$NGROK_URL" ]; then
    echo -e "${YELLOW}Waiting for ngrok...${NC}"
    sleep 5
    NGROK_URL=$(curl -s http://localhost:4040/api/tunnels | python3 -c "import sys, json; tunnels = json.load(sys.stdin).get('tunnels', []); print(tunnels[0]['public_url'] if tunnels else '')" 2>/dev/null)
fi

echo ""
echo -e "${GREEN}==========================================${NC}"
echo -e "${GREEN}✅ Scambait Agent is running!${NC}"
echo -e "${GREEN}==========================================${NC}"
echo ""
echo -e "${CYAN}📡 Local URL:${NC}    http://localhost:8000"
echo -e "${CYAN}🌐 Public URL:${NC}   ${NGROK_URL:-'Check http://localhost:4040'}"
echo ""
echo -e "${YELLOW}📋 Configure Twilio webhook:${NC}"
echo "   ${NGROK_URL}/incoming-call"
echo ""
echo -e "${YELLOW}📊 View ngrok dashboard:${NC}"
echo "   http://localhost:4040"
echo ""
echo -e "Press ${RED}Ctrl+C${NC} to stop"
echo ""

# Cleanup function
cleanup() {
    echo -e "\n${YELLOW}Shutting down...${NC}"
    kill $SERVER_PID 2>/dev/null
    kill $NGROK_PID 2>/dev/null
    echo -e "${GREEN}Done!${NC}"
    exit 0
}

trap cleanup INT TERM

# Wait for processes
wait
