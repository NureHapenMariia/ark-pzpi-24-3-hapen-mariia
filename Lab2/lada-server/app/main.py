from fastapi import FastAPI

from app.routers import users, devices, sessions, measurements, analytics, care

app = FastAPI(title="Lada API", version="1.0",
              description="Серверна частина системи моніторингу умов догляду за шкірою")

app.include_router(users.router)
app.include_router(devices.router)
app.include_router(sessions.router)
app.include_router(measurements.router)
app.include_router(analytics.router)
app.include_router(care.router)