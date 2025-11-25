from fastapi import FastAPI, HTTPException, WebSocket, UploadFile, File
from pydantic import BaseModel
from game import Game
from actions import create_action
from typing import Any
import json
from fastapi.middleware.cors import CORSMiddleware
import asyncio
from copy import deepcopy
app = FastAPI()

origins = [
    'http://localhost:5173'
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

g: Game | None = None
history = []
idx = 0

async def wait_for_upload():
    while not g:
        await asyncio.sleep(1)
    return True

@app.websocket('/ws')
async def websocket_endpoint(websocket: WebSocket):
    global idx
    await websocket.accept()
    await wait_for_upload()
    await websocket.send_json(g.to_json_obj())

    while True:
        cmd = await websocket.receive_text()
        if cmd == 'next':
            json_action = deepcopy(history[idx])
            action = create_action(json_action['type'], json_action['kwargs'])
            r = g.step(action)
            if not r:
                print('uh oh')
                print(json_action)
            idx += 1
        await websocket.send_json(g.to_json_obj())

@app.post('/')
async def upload_file(file: UploadFile = File(...)):
    global g
    global history
    try:
        contents = await file.read()
        data = json.loads(contents.decode('utf-8'))
        g = Game(data['players'], seed=data['seed'], logging=True)
        history = data['actions']
    except json.decoder.JSONDecodeError as e:
        g = None
        history = []
        raise HTTPException(status_code=400, detail='Error reading file')
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))