from sqlalchemy import Column, DateTime, func, Uuid
from sqlalchemy.orm import declarative_base
from sqlalchemy.types import TypeDecorator
import uuid


class UUID(TypeDecorator):
    """Portable UUID column.

    Native UUID on PostgreSQL, CHAR(32) on SQLite (used by the tests).
    Accepts uuid.UUID or its string form, because services pass ids
    straight from URLs and request bodies.
    """

    impl = Uuid
    cache_ok = True

    def __init__(self, as_uuid: bool = True):
        super().__init__(as_uuid=as_uuid)

    def process_bind_param(self, value, dialect):
        if value is None or isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(str(value))


Base = declarative_base()


class BaseModel(Base):
    __abstract__ = True

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
