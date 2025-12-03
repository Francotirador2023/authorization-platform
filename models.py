# backend/app/models/ - Database Models

## models/__init__.py
from .user import User
from .request import AuthorizationRequest
from .approval import Approval
from .workflow import Workflow
from .audit_log import AuditLog

__all__ = ["User", "AuthorizationRequest", "Approval", "Workflow", "AuditLog"]

---

## models/user.py
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Enum as SQLEnum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.database import Base

class UserRole(str, enum.Enum):
    EMPLOYEE = "employee"
    MANAGER = "manager"
    SECURITY = "security"
    ADMIN = "admin"

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    full_name = Column(String)
    department = Column(String)
    role = Column(SQLEnum(UserRole), default=UserRole.EMPLOYEE)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    requests = relationship("AuthorizationRequest", back_populates="requestor")
    approvals = relationship("Approval", back_populates="approver")
    workflows = relationship("Workflow", back_populates="current_approver")
    audit_logs = relationship("AuditLog", back_populates="user")

---

## models/request.py
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum as SQLEnum, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.database import Base

class RequestType(str, enum.Enum):
    VPN_ACCESS = "vpn_access"
    FOLDER_PERMISSIONS = "folder_permissions"
    SYSTEM_ACCESS = "system_access"
    REMOTE_WORK = "remote_work"
    PRIVILEGE_ELEVATION = "privilege_elevation"
    OTHER = "other"

class Priority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

class RequestStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"

class AuthorizationRequest(Base):
    __tablename__ = "requests"
    
    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String, unique=True, index=True)  # REQ-2025-0847
    requestor_id = Column(Integer, ForeignKey("users.id"))
    request_type = Column(SQLEnum(RequestType))
    justification = Column(Text)
    resource_name = Column(String, nullable=True)
    priority = Column(SQLEnum(Priority), default=Priority.MEDIUM)
    status = Column(SQLEnum(RequestStatus), default=RequestStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    requestor = relationship("User", back_populates="requests")
    workflow = relationship("Workflow", back_populates="request", uselist=False)
    approvals = relationship("Approval", back_populates="request")

---

## models/approval.py
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum as SQLEnum, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.database import Base

class ApprovalDecision(str, enum.Enum):
    APPROVED = "approved"
    REJECTED = "rejected"

class Approval(Base):
    __tablename__ = "approvals"
    
    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(Integer, ForeignKey("requests.id"))
    approver_id = Column(Integer, ForeignKey("users.id"))
    decision = Column(SQLEnum(ApprovalDecision), nullable=True)
    comment = Column(Text, nullable=True)
    step_number = Column(Integer)  # 1, 2, 3, 4...
    created_at = Column(DateTime, default=datetime.utcnow)
    approved_at = Column(DateTime, nullable=True)
    
    # Relationships
    request = relationship("AuthorizationRequest", back_populates="approvals")
    approver = relationship("User", back_populates="approvals")

---

## models/workflow.py
from sqlalchemy import Column, Integer, String, DateTime, Enum as SQLEnum, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.database import Base

class WorkflowStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"

class Workflow(Base):
    __tablename__ = "workflows"
    
    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(Integer, ForeignKey("requests.id"))
    current_step = Column(Integer, default=1)
    total_steps = Column(Integer)
    current_approver_id = Column(Integer, ForeignKey("users.id"))
    status = Column(SQLEnum(WorkflowStatus), default=WorkflowStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    request = relationship("AuthorizationRequest", back_populates="workflow")
    current_approver = relationship("User", back_populates="workflows")

---

## models/audit_log.py
from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime

from app.database import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String)  # create_request, approve, reject, etc.
    entity_type = Column(String)  # request, approval, user, etc.
    entity_id = Column(String)
    details = Column(JSON, nullable=True)
    ip_address = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="audit_logs")
