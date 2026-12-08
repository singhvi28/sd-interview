import uvicorn
from app.config import HOST, PORT

if __name__ == "__main__":
    print(f"Starting SD Interview Studio Backend on http://{HOST}:{PORT}")
    uvicorn.run("app.main:app", host=HOST, port=PORT, reload=False)
