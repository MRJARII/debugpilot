"""
Backend Server Launcher Script
Starts Uvicorn server on http://127.0.0.1:8000
"""

import sys
import os
import uvicorn

# Append app directory to sys.path
app_dir = os.path.join(os.path.dirname(__file__), "app")
sys.path.insert(0, app_dir)

if __name__ == "__main__":
    print("[DebugPilot] Starting AI Agent Engine on http://127.0.0.1:8000 ...")
    # Only reload when files in ai/app change, not when demo code or tests are patched
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)
