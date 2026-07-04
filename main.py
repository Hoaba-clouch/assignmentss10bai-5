from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.ext.declarative import declarative_base
from pydantic import BaseModel
from typing import Optional

# 1. Database Configuration
# Thay đổi thông tin kết nối MySQL của bạn
DATABASE_URL = "mysql+mysqlconnector://root:root@localhost:3306/member_db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# 2. SQLAlchemy Models
class CustomerModel(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)

class MembershipModel(Base):
    __tablename__ = "memberships"
    id = Column(Integer, primary_key=True, index=True)
    card_number = Column(String(50), unique=True, nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)

# 3. Pydantic Schemas
class MembershipCreate(BaseModel):
    customer_id: int
    card_number: str

class GenericResponse(BaseModel):
    message: str
    status_code: int
    success: bool
    id: Optional[int] = None
    card_number: Optional[str] = None
    customer_id: Optional[int] = None

# 4. FastAPI App instance
app = FastAPI(title="Membership API", description="API để đăng ký thẻ thành viên VIP")

# 5. Dependency for Database Session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 6. Exception Handler for consistent 6-field error responses
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "message": exc.detail,
            "status_code": exc.status_code,
            "success": False,
            "id": None,
            "card_number": None,
            "customer_id": None
        }
    )

# 7. Endpoint to create tables and seed initial data (Optional, for testing)
@app.get("/init-db", response_model=GenericResponse, summary="Khởi tạo bảng và thêm khách hàng mẫu")
def init_db(db: Session = Depends(get_db)):
    Base.metadata.create_all(bind=engine)
    try:
        # Add some sample customers if they don't exist
        if not db.query(CustomerModel).first():
            customer1 = CustomerModel(name="Nguyễn Văn A")
            customer2 = CustomerModel(name="Trần Thị B")
            db.add_all([customer1, customer2])
            db.commit()
            db.refresh(customer1)
            db.refresh(customer2)
            return GenericResponse(
                message="Đã tạo bảng và thêm khách hàng mẫu thành công.",
                status_code=status.HTTP_200_OK,
                success=True
            )
        else:
            return GenericResponse(
                message="Bảng đã tồn tại và/hoặc dữ liệu mẫu đã có.",
                status_code=status.HTTP_200_OK,
                success=True
            )
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Lỗi khởi tạo DB: {e}")

# 8. API Endpoint: POST /memberships
@app.post("/memberships", response_model=GenericResponse, status_code=status.HTTP_201_CREATED,
            summary="Đăng ký thẻ thành viên VIP cho khách hàng")
def create_membership(
    membership: MembershipCreate,
    db: Session = Depends(get_db)
):
    # Luồng kiểm tra dữ liệu theo yêu cầu:

    # Bước 1: Kiểm tra customer_id có tồn tại trong bảng customers hay không
    # Sử dụng .first() để chỉ lấy một bản ghi (hoặc None nếu không tìm thấy)
    customer = db.query(CustomerModel).filter(CustomerModel.id == membership.customer_id).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khách hàng không tồn tại trên hệ thống"
        )

    # Bước 2: Kiểm tra card_number có bị trùng trong bảng memberships hay không
    # Sử dụng .first() để chỉ lấy một bản ghi (hoặc None nếu không tìm thấy)
    existing_membership = db.query(MembershipModel).filter(MembershipModel.card_number == membership.card_number).first()
    if existing_membership:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mã số thẻ thành viên này đã được sử dụng"
        )

    # Bước 3: Nếu cả hai điều kiện kiểm tra đều hợp lệ, thực hiện INSERT
    new_membership = MembershipModel(
        customer_id=membership.customer_id,
        card_number=membership.card_number
    )

    try:
        db.add(new_membership)
        db.commit()
        db.refresh(new_membership)

        return GenericResponse(
            message="Đăng ký thẻ thành viên thành công!",
            status_code=status.HTTP_201_CREATED,
            success=True,
            id=new_membership.id,
            card_number=new_membership.card_number,
            customer_id=new_membership.customer_id
        )
    except Exception as e:
        db.rollback()
        # Trong trường hợp có lỗi DB không mong muốn sau khi kiểm tra (ví dụ: lỗi kết nối)
        # Exception handler chung sẽ bắt và định dạng lại lỗi này
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Lỗi trong quá trình tạo thẻ thành viên: {e}")

