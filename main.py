from fastapi import FastAPI

app=FastAPI()

@app.get("/")
def home():
    return {"message":"URL Shortener is running"}

@app.get("/health")
def health_check():
    return {"status": "healthy",
            "service": "url-shortener"}

@app.get("/info")
def info():
    return {
        "project": "URL Shortener",
        "version": "1.0.0",
        "developer": "Shivang",
        "language": "Python",
        "framework": "FastAPI"
    }

@app.get("/welcome/{name}")
def welcome(name: str):
    return {"message": f"welcome {name}"}

@app.get("/square/{number}")
def sqaure(number: int):
    return {
        "number" : number,
        "square" : number*number
    }