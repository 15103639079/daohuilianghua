"""
数据库初始化
"""
from app.database.connection import Base, engine
from app.models.user import User
from app.models.order import Order
from app.models.trade import Trade
from app.models.strategy import Strategy
from app.models.position import Position


def init_db():
    """初始化数据库"""
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    init_db()
    print("数据库初始化完成")