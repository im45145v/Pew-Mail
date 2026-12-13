from sqlalchemy import Column, DateTime, func, JSON
from sqlalchemy import Uuid as UUID  # portable: native UUID on PostgreSQL, CHAR(32) elsewhere
from sqlalchemy.ext.declarative import declarative_base
import uuid

Base = declarative_base()

class BaseModel(Base):
    __abstract__ = True
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)