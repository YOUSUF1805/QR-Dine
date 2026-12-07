from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import create_access_token, get_current_staff, verify_secret
from ..database import get_db
from ..models import Staff
from ..schemas import LoginRequest, LoginResponse, ShiftToggleRequest, StaffOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    staff = db.query(Staff).filter(Staff.username == body.username.strip().lower()).first()
    if not staff or not verify_secret(body.password, staff.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    token = create_access_token(staff)
    return LoginResponse(access_token=token, staff=StaffOut.model_validate(staff))


@router.get("/me", response_model=StaffOut)
def get_me(staff: Staff = Depends(get_current_staff)):
    return StaffOut.model_validate(staff)


@router.patch("/shift", response_model=StaffOut)
def toggle_shift(
    body: ShiftToggleRequest,
    staff: Staff = Depends(get_current_staff),
    db: Session = Depends(get_db),
):
    staff.is_on_shift = body.is_on_shift
    db.commit()
    db.refresh(staff)
    return StaffOut.model_validate(staff)


@router.get("/demo-staff", response_model=list[StaffOut])
def list_demo_staff(db: Session = Depends(get_db)):
    return [StaffOut.model_validate(s) for s in db.query(Staff).order_by(Staff.id.asc()).all()]
