"""
app.py — FastAPI application entry point for the Finance Service Agent.

Wires together:
  - CORS middleware (allow-all origins for local dev)
  - Redis cache lifecycle (initialised / closed via `lifespan`)
  - Stock data routes  (/stock/*)  — raw yfinance data endpoints
  - Agent routes       (/agent/*)  — AI-powered analysis endpoints

Run with:
    uvicorn app:app --reload
or via Docker Compose (see docker-compose.yml).
"""

from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from utils.redisCache import lifespan, get_cache
from routes.stockRoutes import router as stock_router
from routes.agentRoutes import router as agent_router

app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],  
    allow_headers=["*"],  
)

app.include_router(stock_router)
app.include_router(agent_router)