from typing import Any
from pydantic import BaseModel, field_validator

class TestModel(BaseModel):
    field1: str
    field2: str

    @field_validator('*', mode='before')
    @classmethod
    def cast_to_str(cls, v: Any) -> Any:
        if isinstance(v, list):
            return ", ".join(str(i) for i in v)
        elif isinstance(v, dict):
            return str(v)
        return v

try:
    print(TestModel.model_validate({"field1": ["A", "B"], "field2": {"key": "val"}}))
except Exception as e:
    print("Error:", e)
