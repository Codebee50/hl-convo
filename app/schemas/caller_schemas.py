from pydantic import BaseModel


class InitiateCallSchema(BaseModel):
    phone_number: str
    habit_name: str
    user_name: str