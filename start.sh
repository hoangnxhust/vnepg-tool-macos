#!/bin/bash
# ══════════════════════════════════════════════════════════════════
# VNeGP Agent for macOS — Start Script
# Replacement for Windows-only VNeGP Client Agent
# ══════════════════════════════════════════════════════════════════

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"
PORT="${VNEGP_PORT:-1234}"
DOWNLOAD_DIR="${VNEGP_DOWNLOAD_DIR:-$HOME/Downloads/VNeGP}"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo ""
echo -e "${BLUE}🇻🇳  VNeGP Agent for macOS${NC}"
echo "══════════════════════════════════════"

# Check Python 3
if ! command -v python3 &>/dev/null; then
    echo -e "${YELLOW}⚠  Python3 is not installed.${NC}"
    echo "   Install with: brew install python3"
    exit 1
fi

PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo -e "   Python: ${GREEN}$PYTHON_VERSION${NC}"

# Create virtual environment if not exists
if [ ! -d "$VENV_DIR" ]; then
    echo -e "${YELLOW}📦 Creating virtual environment...${NC}"
    python3 -m venv "$VENV_DIR"
fi

# Activate venv
source "$VENV_DIR/bin/activate"

# Install dependencies
echo -e "${YELLOW}📦 Installing dependencies...${NC}"
pip install -q -r "$SCRIPT_DIR/requirements.txt"

# Create download directory
mkdir -p "$DOWNLOAD_DIR"

echo ""
echo -e "${GREEN}🚀 Starting VNeGP Agent...${NC}"
echo ""

# Run the server
python3 "$SCRIPT_DIR/server.py" --port "$PORT" --download-dir "$DOWNLOAD_DIR"
