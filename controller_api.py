from fastapi import FastAPI

app = FastAPI()

last_command: str | None = None

@app.post("/command")
async def receive_command(data: dict):
    global last_command
    last_command = data.get("command")
    print("POST /command -> salvando:", last_command)
    return {"status": "ok"}

@app.get("/command")
async def get_command():
    global last_command
    cmd = last_command     # pega o último comando
    last_command = None    # CONSUME: limpa depois de ler
    print("GET /command -> retornando e limpando:", cmd)
    return {"command": cmd}
