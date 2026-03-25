#!/bin/bash
# ═══════════════════════════════════════════════════════════════
#  O2C Graph System — Local Dev Setup Script
#  Run: chmod +x setup.sh && ./setup.sh
# ═══════════════════════════════════════════════════════════════
set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'

echo -e "${BLUE}"
echo "  ╔═══════════════════════════════════════════╗"
echo "  ║   O2C Graph System — Dodge AI Assignment  ║"
echo "  ╚═══════════════════════════════════════════╝"
echo -e "${NC}"

# ── Check prerequisites ──────────────────────────────────────────
check_cmd() {
  command -v "$1" >/dev/null 2>&1 || { echo -e "${RED}✗ $1 not found. Please install it.${NC}"; exit 1; }
  echo -e "${GREEN}✓ $1 found${NC}"
}

echo -e "\n${YELLOW}Checking prerequisites...${NC}"
check_cmd python3
check_cmd node
check_cmd npm

# ── Check .env ───────────────────────────────────────────────────
echo -e "\n${YELLOW}Checking environment config...${NC}"
if [ ! -f "backend/.env" ]; then
  echo -e "${YELLOW}⚠  backend/.env not found. Creating from template...${NC}"
  cp backend/.env.example backend/.env
  echo -e "${RED}❗ ACTION REQUIRED: Open backend/.env and set your GEMINI_API_KEY${NC}"
  echo -e "   Get a free key at: https://ai.google.dev/"
  echo ""
  read -p "   Press ENTER after you've added your API key... "
fi

GEMINI_KEY=$(grep GEMINI_API_KEY backend/.env | cut -d '=' -f2 | tr -d ' ')
if [ -z "$GEMINI_KEY" ] || [ "$GEMINI_KEY" = "your_gemini_api_key_here" ]; then
  echo -e "${RED}✗ GEMINI_API_KEY is not set in backend/.env${NC}"
  exit 1
fi
echo -e "${GREEN}✓ GEMINI_API_KEY configured${NC}"

# ── Backend setup ─────────────────────────────────────────────────
echo -e "\n${YELLOW}Setting up backend...${NC}"
cd backend
python3 -m pip install -r requirements.txt -q
echo -e "${GREEN}✓ Backend dependencies installed${NC}"
cd ..

# ── Frontend setup ────────────────────────────────────────────────
echo -e "\n${YELLOW}Setting up frontend...${NC}"
cd frontend
if [ ! -f ".env" ]; then
  cp .env.example .env
fi
npm install --silent
echo -e "${GREEN}✓ Frontend dependencies installed${NC}"
cd ..

# ── Launch ────────────────────────────────────────────────────────
echo -e "\n${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}  Starting O2C Graph System...${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "  Backend  → ${BLUE}http://localhost:8000${NC}"
echo -e "  Frontend → ${BLUE}http://localhost:5173${NC}"
echo -e "  API Docs → ${BLUE}http://localhost:8000/docs${NC}"
echo ""

# Start backend in background
cd backend
export $(cat .env | grep -v '^#' | xargs)
python3 main.py &
BACKEND_PID=$!
echo -e "${GREEN}✓ Backend started (PID: $BACKEND_PID)${NC}"

# Wait for backend to be ready
echo -n "  Waiting for backend"
for i in {1..15}; do
  sleep 1
  echo -n "."
  if curl -s http://localhost:8000/api/health > /dev/null 2>&1; then
    echo -e "\n${GREEN}✓ Backend is ready!${NC}"
    break
  fi
done

# Start frontend
cd ../frontend
npm run dev &
FRONTEND_PID=$!
echo -e "${GREEN}✓ Frontend started (PID: $FRONTEND_PID)${NC}"

echo ""
echo -e "${GREEN}🚀 System running! Open http://localhost:5173${NC}"
echo -e "${YELLOW}   Press Ctrl+C to stop both services${NC}"
echo ""

# Cleanup on exit
trap "echo -e '\n${YELLOW}Stopping services...${NC}'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo -e '${GREEN}Done.${NC}'" EXIT

wait
