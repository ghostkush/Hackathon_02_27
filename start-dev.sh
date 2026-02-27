#!/bin/bash
# start-dev.sh - Start both frontend and backend for development

echo "🚀 Starting AquaCheck NYC Development Environment"
echo "=================================================="

# Check if backend venv exists
if [ ! -d "backend/venv" ]; then
    echo "❌ Backend virtual environment not found."
    echo "   Run: cd backend && python3 -m venv venv && pip install -r requirements.txt"
    exit 1
fi

# Check if backend database exists
if [ ! -f "backend/water.db" ]; then
    echo "⚠️  Database not found. Running data pipeline first..."
    cd backend
    source venv/bin/activate
    python -m data_pipeline.ingest_sites
    python -m data_pipeline.ingest_zips
    python -m data_pipeline.ingest_water
    python -m data_pipeline.build_zip_site_map
    python -m data_pipeline.build_zip_summary
    cd ..
    echo "✅ Database initialized"
fi

# Start backend in background
echo "🔧 Starting Python backend on port 8000..."
cd backend
source venv/bin/activate
uvicorn app.main:app --port 8000 &
BACKEND_PID=$!
cd ..

# Wait for backend to be ready
echo "⏳ Waiting for backend to start..."
sleep 3

# Check if backend is running
if ! curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "❌ Backend failed to start"
    kill $BACKEND_PID 2>/dev/null
    exit 1
fi
echo "✅ Backend running at http://localhost:8000"

# Start frontend
echo "🎨 Starting Next.js frontend on port 3000..."
npm run dev &
FRONTEND_PID=$!

echo ""
echo "=================================================="
echo "✅ Development environment ready!"
echo "   Frontend: http://localhost:3000"
echo "   Backend:  http://localhost:8000"
echo "   API Docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop both servers"
echo "=================================================="

# Trap Ctrl+C to kill both processes
trap "echo 'Stopping servers...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit 0" SIGINT SIGTERM

# Wait for either process to exit
wait
