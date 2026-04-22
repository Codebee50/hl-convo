from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from app.services.twilio_service import twilio_handler
from .api import caller


app = FastAPI(
    title="Habitlock conversations",
    description="A microservice that places and holds conversations between the ai model and humans",
    version="1.0.0"
)


@app.get('/health')
async def health_check():
    return {
        "status": "Healthy",
        "version": app.version
    }


app.include_router(caller.router, prefix="/caller", tags=['Caller'])

@app.websocket("/twilio")
async def websocket_endpoint(websocket: WebSocket):
    try:
        await websocket.accept()
        data = await websocket.receive_text()
        print('called ws', data)
        await twilio_handler(websocket)
    except WebSocketDisconnect:
        print("A client disconnected")


@app.get("/")
async def root():
    return {
        "app": "BallDraft API",
        "version": app.version,
        "docs_url": "/docs",
        "redoc_url": "/redoc"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8800,
        reload=True,
        log_level="info"
    )