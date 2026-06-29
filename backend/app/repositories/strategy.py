"""
策略 CRUD 操作
"""
import json
import sqlite3
from pathlib import Path
from sqlalchemy.orm import Session
from app.models.strategy import Strategy
from app.schemas.strategy import StrategyCreate, StrategyUpdate


class StrategyRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, strategy_id: int) -> Strategy | None:
        return self.db.query(Strategy).filter(Strategy.id == strategy_id).first()

    def list_by_user(self, user_id: int) -> list[Strategy]:
        return self.db.query(Strategy).filter(Strategy.user_id == user_id).all()

    def create(self, strategy: StrategyCreate, user_id: int) -> Strategy:
        db_strategy = Strategy(
            user_id=user_id,
            name=strategy.name,
            type=strategy.type,
            symbol=strategy.symbol,
            params=strategy.params,
        )
        self.db.add(db_strategy)
        self.db.commit()
        self.db.refresh(db_strategy)
        return db_strategy

    def update(self, strategy: Strategy, updates: StrategyUpdate) -> Strategy:
        update_data = updates.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(strategy, key, value)
        self.db.commit()
        self.db.refresh(strategy)
        return strategy

    def delete(self, strategy: Strategy) -> None:
        self.db.delete(strategy)
        self.db.commit()

    # --- 便捷方法：通过 strategy_id (字符串) 操作，用于 API ---

    def save(self, strategy_id: str, name: str, strategy_type: str,
             symbol: str, params: dict) -> dict:
        """保存到 SQLite（轻量级持久化，不依赖 ORM）"""
        db_path = Path(__file__).resolve().parent.parent.parent.parent / "data" / "strategies.db"
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(db_path)) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS strategies (
                    strategy_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    params TEXT,
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            conn.execute(
                "INSERT OR REPLACE INTO strategies (strategy_id, name, type, symbol, params) VALUES (?, ?, ?, ?, ?)",
                (strategy_id, name, strategy_type, symbol, json.dumps(params)),
            )

    def list_all(self) -> list[dict]:
        """列出所有持久化策略"""
        db_path = Path(__file__).resolve().parent.parent.parent.parent / "data" / "strategies.db"
        if not db_path.exists():
            return []
        with sqlite3.connect(str(db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM strategies").fetchall()
        result = []
        for r in rows:
            rd = dict(r)
            try:
                rd["params"] = json.loads(rd["params"] or "{}")
            except (json.JSONDecodeError, TypeError):
                rd["params"] = {}
            result.append(rd)
        return result

    def delete_by_id(self, strategy_id: str) -> None:
        """按 ID 删除策略"""
        db_path = Path(__file__).resolve().parent.parent.parent.parent / "data" / "strategies.db"
        if db_path.exists():
            with sqlite3.connect(str(db_path)) as conn:
                conn.execute("DELETE FROM strategies WHERE strategy_id = ?", (strategy_id,))
