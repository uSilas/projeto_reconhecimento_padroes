from fastapi import FastAPI

app = FastAPI()

last_command = None

@app.post("/command")
async def receive_command(data: dict):
    global last_command
    last_command = data["command"]
    print("Recebido:", last_command)
    return {"status": "ok"}

@app.get("/command")
async def get_command():
    global last_command
    cmd = last_command
    last_command = None  # 🔥 limpa depois de ler
    return {"command": cmd}