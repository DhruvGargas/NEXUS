from pydantic import BaseModel
from typing import Any


class JobCreate(BaseModel):
    id: str
    type: str
    payload: dict[str, Any]


class JobResponse(BaseModel):
    id: str
    type: str
    payload: dict[str, Any]
    status: str
    attempts: int

    class Config:
        from_attributes = True