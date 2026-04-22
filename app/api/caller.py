from fastapi import APIRouter, HTTPException

from app.schemas.caller_schemas import InitiateCallSchema
from app.services.twilio_service import initiate_call

router = APIRouter()


@router.post("/")
def call_user(req_body:InitiateCallSchema):
    phone_number= req_body.phone_number
    
    result = initiate_call(phone_number)
    if not result.get('success'):
        raise HTTPException(f"Failed to initiate call, {result.get("message")}")
    
    return result