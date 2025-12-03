# backend/app/schemas/ - Pydantic Models for Validation

## schemas/__init__.py
from .user import UserCreate, UserLogin, UserResponse, TokenResponse
from .request import RequestCreate, RequestResponse, RequestUpdate
from .approval import ApprovalDecision, ApprovalResponse
from .workflow import WorkflowResponse

__all__ = [
    "UserCreate", "UserLogin", "UserResponse", "TokenResponse",
    "RequestCreate", "RequestResponse", "RequestUpdate",
    "ApprovalDecision", "ApprovalResponse",
    "WorkflowResponse"
]

---

## schemas/user.py
from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    department: str
    role: str = "employee"

class UserCreate(UserBase):
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse

---

## schemas/request.py
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class RequestCreate(BaseModel):
    request_type: str
    justification: str
    resource_name: Optional[str] = None
    priority: str = "medium"

class RequestUpdate(BaseModel):
    request_type: Optional[str] = None
    justification: Optional[str] = None
    priority: Optional[str] = None

class RequestResponse(BaseModel):
    id: int
    request_id: str
    requestor: dict
    request_type: str
    justification: str
    priority: str
    status: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True

---

## schemas/approval.py
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class ApprovalDecision(BaseModel):
    decision: str  # "approved" or "rejected"
    comment: Optional[str] = None

class ApprovalResponse(BaseModel):
    id: int
    request_id: int
    approver: dict
    decision: Optional[str]
    comment: Optional[str]
    step_number: int
    created_at: datetime
    approved_at: Optional[datetime]
    
    class Config:
        from_attributes = True

---

## schemas/workflow.py
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class WorkflowResponse(BaseModel):
    id: int
    request_id: int
    current_step: int
    total_steps: int
    current_approver: dict
    status: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
