# backend/app/routes/ - API Endpoints

## routes/__init__.py
from . import auth, requests, approvals, users, dashboard

__all__ = ["auth", "requests", "approvals", "users", "dashboard"]

---

## routes/auth.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import timedelta

from app.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserResponse, TokenResponse
from app.utils.security import SecurityUtils, get_current_user
from app.config import settings

router = APIRouter()

@router.post("/register", response_model=UserResponse)
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    # Check if user exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user
    user = User(
        email=user_data.email,
        password_hash=SecurityUtils.hash_password(user_data.password),
        full_name=user_data.full_name,
        department=user_data.department,
        role=user_data.role
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@router.post("/login", response_model=TokenResponse)
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    """Login user and return tokens"""
    user = db.query(User).filter(User.email == user_data.email).first()
    
    if not user or not SecurityUtils.verify_password(user_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is inactive"
        )
    
    # Create tokens
    access_token = SecurityUtils.create_access_token(data={"sub": user.email})
    refresh_token = SecurityUtils.create_refresh_token(data={"sub": user.email})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user
    }

@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Refresh access token"""
    access_token = SecurityUtils.create_access_token(data={"sub": current_user.email})
    refresh_token = SecurityUtils.create_refresh_token(data={"sub": current_user.email})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": current_user
    }

@router.post("/logout")
async def logout(current_user: User = Depends(get_current_user)):
    """Logout user"""
    return {"message": "Logged out successfully"}

---

## routes/requests.py
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from datetime import datetime
import random
import string

from app.database import get_db
from app.models.request import AuthorizationRequest, RequestStatus, Priority
from app.models.user import User, UserRole
from app.models.workflow import Workflow, WorkflowStatus
from app.models.approval import Approval
from app.schemas.request import RequestCreate, RequestResponse, RequestUpdate
from app.utils.security import get_current_user
from app.services.workflow_service import WorkflowService

router = APIRouter()

def generate_request_id() -> str:
    """Generate unique request ID like REQ-2025-0847"""
    year = datetime.now().year
    random_num = random.randint(1000, 9999)
    return f"REQ-{year}-{random_num}"

@router.post("", response_model=RequestResponse)
async def create_request(
    request_data: RequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create new authorization request"""
    
    # Generate request ID
    request_id = generate_request_id()
    
    # Create request
    new_request = AuthorizationRequest(
        request_id=request_id,
        requestor_id=current_user.id,
        request_type=request_data.request_type,
        justification=request_data.justification,
        resource_name=request_data.resource_name,
        priority=request_data.priority,
        status=RequestStatus.PENDING
    )
    
    db.add(new_request)
    db.flush()
    
    # Create workflow
    workflow_service = WorkflowService(db)
    workflow = workflow_service.create_workflow(new_request, current_user)
    
    db.commit()
    db.refresh(new_request)
    
    return {
        "id": new_request.id,
        "request_id": new_request.request_id,
        "requestor": {
            "id": current_user.id,
            "email": current_user.email,
            "full_name": current_user.full_name
        },
        "request_type": new_request.request_type,
        "justification": new_request.justification,
        "priority": new_request.priority,
        "status": new_request.status,
        "created_at": new_request.created_at,
        "updated_at": new_request.updated_at
    }

@router.get("", response_model=list)
async def list_requests(
    skip: int = Query(0),
    limit: int = Query(20),
    status_filter: str = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List user's requests or pending approvals if security role"""
    
    if current_user.role == UserRole.SECURITY or current_user.role == UserRole.ADMIN:
        # Security can see all pending requests
        query = db.query(AuthorizationRequest).filter(
            AuthorizationRequest.status == RequestStatus.PENDING
        )
    else:
        # User sees only their own requests
        query = db.query(AuthorizationRequest).filter(
            AuthorizationRequest.requestor_id == current_user.id
        )
    
    if status_filter:
        query = query.filter(AuthorizationRequest.status == status_filter)
    
    requests = query.offset(skip).limit(limit).all()
    
    return [
        {
            "id": req.id,
            "request_id": req.request_id,
            "requestor": {
                "id": req.requestor.id,
                "email": req.requestor.email,
                "full_name": req.requestor.full_name
            },
            "request_type": req.request_type,
            "justification": req.justification,
            "priority": req.priority,
            "status": req.status,
            "created_at": req.created_at,
            "updated_at": req.updated_at
        }
        for req in requests
    ]

@router.get("/{request_id}", response_model=RequestResponse)
async def get_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get request details"""
    request = db.query(AuthorizationRequest).filter(
        AuthorizationRequest.id == request_id
    ).first()
    
    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    
    # Check authorization
    if request.requestor_id != current_user.id and current_user.role not in [UserRole.SECURITY, UserRole.ADMIN]:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return {
        "id": request.id,
        "request_id": request.request_id,
        "requestor": {
            "id": request.requestor.id,
            "email": request.requestor.email,
            "full_name": request.requestor.full_name
        },
        "request_type": request.request_type,
        "justification": request.justification,
        "priority": request.priority,
        "status": request.status,
        "created_at": request.created_at,
        "updated_at": request.updated_at
    }

@router.put("/{request_id}", response_model=RequestResponse)
async def update_request(
    request_id: int,
    request_data: RequestUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update request (only if pending and by owner)"""
    request = db.query(AuthorizationRequest).filter(
        AuthorizationRequest.id == request_id
    ).first()
    
    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    
    # Check authorization
    if request.requestor_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Can only update pending requests
    if request.status != RequestStatus.PENDING:
        raise HTTPException(status_code=400, detail="Can only update pending requests")
    
    # Update fields
    if request_data.request_type:
        request.request_type = request_data.request_type
    if request_data.justification:
        request.justification = request_data.justification
    if request_data.priority:
        request.priority = request_data.priority
    
    request.updated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(request)
    
    return {
        "id": request.id,
        "request_id": request.request_id,
        "requestor": {
            "id": request.requestor.id,
            "email": request.requestor.email,
            "full_name": request.requestor.full_name
        },
        "request_type": request.request_type,
        "justification": request.justification,
        "priority": request.priority,
        "status": request.status,
        "created_at": request.created_at,
        "updated_at": request.updated_at
    }

@router.delete("/{request_id}")
async def delete_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete request (only if pending and by owner)"""
    request = db.query(AuthorizationRequest).filter(
        AuthorizationRequest.id == request_id
    ).first()
    
    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    
    if request.requestor_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    if request.status != RequestStatus.PENDING:
        raise HTTPException(status_code=400, detail="Can only delete pending requests")
    
    db.delete(request)
    db.commit()
    
    return {"message": "Request deleted successfully"}

---

## routes/approvals.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.models.request import AuthorizationRequest, RequestStatus
from app.models.approval import Approval, ApprovalDecision
from app.models.user import User, UserRole
from app.schemas.approval import ApprovalDecision as ApprovalDecisionSchema, ApprovalResponse
from app.utils.security import get_current_user
from app.services.email_service import EmailService
from app.services.audit_service import AuditService

router = APIRouter()

@router.get("", response_model=list)
async def get_pending_approvals(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get pending approvals for current user"""
    
    # Only security and admins can approve
    if current_user.role not in [UserRole.SECURITY, UserRole.ADMIN]:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    approvals = db.query(Approval).filter(
        Approval.approver_id == current_user.id,
        Approval.decision == None
    ).all()
    
    return [
        {
            "id": approval.id,
            "request_id": approval.request_id,
            "approver": {
                "id": approval.approver.id,
                "email": approval.approver.email,
                "full_name": approval.approver.full_name
            },
            "decision": approval.decision,
            "comment": approval.comment,
            "step_number": approval.step_number,
            "created_at": approval.created_at,
            "approved_at": approval.approved_at
        }
        for approval in approvals
    ]

@router.post("/{request_id}/approve")
async def approve_request(
    request_id: int,
    approval_data: ApprovalDecisionSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Approve authorization request"""
    
    request = db.query(AuthorizationRequest).filter(
        AuthorizationRequest.id == request_id
    ).first()
    
    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    
    # Find the pending approval for this user
    approval = db.query(Approval).filter(
        Approval.request_id == request_id,
        Approval.approver_id == current_user.id,
        Approval.decision == None
    ).first()
    
    if not approval:
        raise HTTPException(status_code=400, detail="No pending approval for this user")
    
    # Record approval
    approval.decision = ApprovalDecision.APPROVED
    approval.comment = approval_data.comment
    approval.approved_at = datetime.utcnow()
    
    # Check if all approvals are done
    all_approvals = db.query(Approval).filter(
        Approval.request_id == request_id
    ).all()
    
    if all(a.decision for a in all_approvals):
        # Check if all approved
        if all(a.decision == ApprovalDecision.APPROVED for a in all_approvals):
            request.status = RequestStatus.APPROVED
            # Send approval email
            email_service = EmailService()
            email_service.send_approval_email(request, current_user)
        else:
            request.status = RequestStatus.REJECTED
    
    db.commit()
    
    # Log action
    audit_service = AuditService(db)
    audit_service.log_action(
        user_id=current_user.id,
        action="approve_request",
        entity_type="request",
        entity_id=str(request_id),
        details={"comment": approval_data.comment}
    )
    
    return {"message": "Request approved successfully"}

@router.post("/{request_id}/reject")
async def reject_request(
    request_id: int,
    approval_data: ApprovalDecisionSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Reject authorization request"""
    
    if not approval_data.comment:
        raise HTTPException(status_code=400, detail="Comment required for rejection")
    
    request = db.query(AuthorizationRequest).filter(
        AuthorizationRequest.id == request_id
    ).first()
    
    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    
    # Find the pending approval for this user
    approval = db.query(Approval).filter(
        Approval.request_id == request_id,
        Approval.approver_id == current_user.id,
        Approval.decision == None
    ).first()
    
    if not approval:
        raise HTTPException(status_code=400, detail="No pending approval for this user")
    
    # Record rejection
    approval.decision = ApprovalDecision.REJECTED
    approval.comment = approval_data.comment
    approval.approved_at = datetime.utcnow()
    
    # Reject entire request
    request.status = RequestStatus.REJECTED
    
    db.commit()
    
    # Send rejection email
    email_service = EmailService()
    email_service.send_rejection_email(request, current_user, approval_data.comment)
    
    # Log action
    audit_service = AuditService(db)
    audit_service.log_action(
        user_id=current_user.id,
        action="reject_request",
        entity_type="request",
        entity_id=str(request_id),
        details={"reason": approval_data.comment}
    )
    
    return {"message": "Request rejected successfully"}

---

## routes/users.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserResponse
from app.utils.security import get_current_user

router = APIRouter()

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user info"""
    return current_user

@router.get("", response_model=list)
async def list_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all users (admin only)"""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    users = db.query(User).filter(User.is_active == True).all()
    return users

@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user info"""
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    return user

---

## routes/dashboard.py
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.request import AuthorizationRequest, RequestStatus
from app.models.approval import Approval
from app.models.user import User, UserRole
from app.utils.security import get_current_user

router = APIRouter()

@router.get("/metrics")
async def get_metrics(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get dashboard metrics"""
    
    pending_count = db.query(func.count(AuthorizationRequest.id)).filter(
        AuthorizationRequest.status == RequestStatus.PENDING
    ).scalar()
    
    approved_count = db.query(func.count(AuthorizationRequest.id)).filter(
        AuthorizationRequest.status == RequestStatus.APPROVED
    ).scalar()
    
    rejected_count = db.query(func.count(AuthorizationRequest.id)).filter(
        AuthorizationRequest.status == RequestStatus.REJECTED
    ).scalar()
    
    return {
        "pending": pending_count,
        "approved_today": approved_count,
        "rejected_today": rejected_count,
        "total_users": db.query(func.count(User.id)).scalar()
    }

@router.get("/pending")
async def get_pending_requests(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get pending requests for security dashboard"""
    
    if current_user.role != UserRole.SECURITY and current_user.role != UserRole.ADMIN:
        return []
    
    requests = db.query(AuthorizationRequest).filter(
        AuthorizationRequest.status == RequestStatus.PENDING
    ).all()
    
    return [
        {
            "id": req.id,
            "request_id": req.request_id,
            "requestor": {
                "id": req.requestor.id,
                "email": req.requestor.email,
                "full_name": req.requestor.full_name
            },
            "request_type": req.request_type,
            "priority": req.priority,
            "created_at": req.created_at
        }
        for req in requests
    ]

@router.get("/stats")
async def get_stats(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Get statistics"""
    
    total_requests = db.query(func.count(AuthorizationRequest.id)).scalar()
    avg_approval_time = "2.5 horas"  # TODO: Calculate from actual data
    
    return {
        "total_requests": total_requests,
        "avg_approval_time": avg_approval_time,
        "active_users": db.query(func.count(User.id)).filter(User.is_active == True).scalar()
    }
