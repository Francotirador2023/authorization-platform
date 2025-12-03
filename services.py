# backend/app/services/ - Business Logic

## services/__init__.py
from .email_service import EmailService
from .workflow_service import WorkflowService
from .audit_service import AuditService

__all__ = ["EmailService", "WorkflowService", "AuditService"]

---

## services/email_service.py
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.config import settings
from app.models.user import User
from app.models.request import AuthorizationRequest

class EmailService:
    """Service for sending emails"""
    
    def __init__(self):
        self.smtp_server = settings.SMTP_SERVER
        self.smtp_port = settings.SMTP_PORT
        self.sender_email = settings.SENDER_EMAIL
        self.sender_password = settings.SMTP_PASSWORD
    
    def send_email(self, to_email: str, subject: str, html_content: str):
        """Send email"""
        try:
            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = self.sender_email
            message["To"] = to_email
            
            part = MIMEText(html_content, "html")
            message.attach(part)
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.sendmail(self.sender_email, to_email, message.as_string())
            
            return True
        except Exception as e:
            print(f"Error sending email: {e}")
            return False
    
    def send_new_request_notification(self, request: AuthorizationRequest, manager_email: str):
        """Send notification about new request"""
        subject = f"Nueva solicitud de autorización: {request.request_id}"
        html_content = f"""
        <html>
            <body style="font-family: Arial, sans-serif;">
                <h2>Nueva Solicitud de Autorización</h2>
                <p><strong>ID de Solicitud:</strong> {request.request_id}</p>
                <p><strong>Tipo:</strong> {request.request_type}</p>
                <p><strong>Justificación:</strong> {request.justification}</p>
                <p><strong>Prioridad:</strong> {request.priority}</p>
                <p><a href="{settings.FRONTEND_URL}/approvals/{request.id}" style="background-color: #28a745; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Ver Solicitud</a></p>
            </body>
        </html>
        """
        return self.send_email(manager_email, subject, html_content)
    
    def send_approval_email(self, request: AuthorizationRequest, approver: User):
        """Send approval confirmation"""
        subject = f"✓ Solicitud Aprobada: {request.request_id}"
        html_content = f"""
        <html>
            <body style="font-family: Arial, sans-serif;">
                <h2>Solicitud Aprobada</h2>
                <p><strong>ID de Solicitud:</strong> {request.request_id}</p>
                <p><strong>Tipo:</strong> {request.request_type}</p>
                <p><strong>Aprobado por:</strong> {approver.full_name}</p>
                <p>Tu solicitud ha sido aprobada. Los cambios se implementarán próximamente.</p>
            </body>
        </html>
        """
        return self.send_email(request.requestor.email, subject, html_content)
    
    def send_rejection_email(self, request: AuthorizationRequest, approver: User, reason: str):
        """Send rejection notification"""
        subject = f"✗ Solicitud Rechazada: {request.request_id}"
        html_content = f"""
        <html>
            <body style="font-family: Arial, sans-serif;">
                <h2>Solicitud Rechazada</h2>
                <p><strong>ID de Solicitud:</strong> {request.request_id}</p>
                <p><strong>Tipo:</strong> {request.request_type}</p>
                <p><strong>Rechazado por:</strong> {approver.full_name}</p>
                <p><strong>Motivo:</strong> {reason}</p>
                <p>Para más información, por favor contacta a {approver.email}</p>
            </body>
        </html>
        """
        return self.send_email(request.requestor.email, subject, html_content)

---

## services/workflow_service.py
from sqlalchemy.orm import Session
from app.models.request import AuthorizationRequest
from app.models.workflow import Workflow, WorkflowStatus
from app.models.approval import Approval
from app.models.user import User, UserRole

class WorkflowService:
    """Service for managing workflows"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def create_workflow(self, request: AuthorizationRequest, requestor: User) -> Workflow:
        """Create workflow based on request type"""
        
        # Define workflow steps based on request type
        workflow_config = self._get_workflow_config(request.request_type)
        
        # Create workflow
        workflow = Workflow(
            request_id=request.id,
            current_step=1,
            total_steps=len(workflow_config),
            status=WorkflowStatus.IN_PROGRESS
        )
        
        self.db.add(workflow)
        self.db.flush()
        
        # Create approval records for each step
        for step_num, step_config in enumerate(workflow_config, 1):
            approver = self._get_approver(step_config, requestor)
            
            if approver:
                approval = Approval(
                    request_id=request.id,
                    approver_id=approver.id,
                    step_number=step_num
                )
                self.db.add(approval)
            
            if step_num == 1:
                workflow.current_approver_id = approver.id
        
        self.db.flush()
        return workflow
    
    def _get_workflow_config(self, request_type: str) -> list:
        """Get workflow steps for request type"""
        workflows = {
            "vpn_access": ["manager", "security"],
            "folder_permissions": ["manager", "security", "it_admin"],
            "system_access": ["manager", "security", "it_admin", "business_owner"],
            "remote_work": ["manager", "hr", "security"],
            "privilege_elevation": ["manager", "security", "it_director"],
        }
        return workflows.get(request_type, ["manager", "security"])
    
    def _get_approver(self, role: str, requestor: User) -> User:
        """Get approver for role"""
        if role == "manager":
            # TODO: Get actual manager from org structure
            # For now, return first security user as fallback
            return self.db.query(User).filter(User.role == UserRole.SECURITY).first()
        elif role == "security":
            return self.db.query(User).filter(User.role == UserRole.SECURITY).first()
        elif role == "it_admin":
            return self.db.query(User).filter(User.role == UserRole.ADMIN).first()
        elif role == "hr":
            # TODO: Get HR department user
            return self.db.query(User).filter(User.role == UserRole.ADMIN).first()
        elif role == "it_director":
            return self.db.query(User).filter(User.role == UserRole.ADMIN).first()
        
        return None

---

## services/audit_service.py
from sqlalchemy.orm import Session
from app.models.audit_log import AuditLog
from datetime import datetime
import json

class AuditService:
    """Service for audit logging"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def log_action(self, user_id: int, action: str, entity_type: str, entity_id: str, details: dict = None, ip_address: str = None):
        """Log user action"""
        
        audit_log = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
            ip_address=ip_address,
            timestamp=datetime.utcnow()
        )
        
        self.db.add(audit_log)
        self.db.commit()
        
        return audit_log
    
    def get_audit_logs(self, entity_type: str = None, entity_id: str = None, limit: int = 100):
        """Get audit logs"""
        query = self.db.query(AuditLog)
        
        if entity_type:
            query = query.filter(AuditLog.entity_type == entity_type)
        
        if entity_id:
            query = query.filter(AuditLog.entity_id == entity_id)
        
        return query.order_by(AuditLog.timestamp.desc()).limit(limit).all()
