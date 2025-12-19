from datetime import datetime
from . import db

class ContentItem(db.Model):
    __tablename__ = "content_items"

    id = db.Column(db.Integer, primary_key=True)

    # 공통 분류
    city = db.Column(db.String(50), nullable=False)        # tokyo, osaka, sapporo, fukuoka ...
    category = db.Column(db.String(50), nullable=False)    # airport, rail, spot, donki, shinkansen, driving
    title = db.Column(db.String(200), nullable=False)
    summary = db.Column(db.String(400), nullable=True)

    # 본문
    body = db.Column(db.Text, nullable=False)

    # 검색/필터용 태그 (쉼표로 관리)
    tags = db.Column(db.String(400), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def tag_list(self):
        if not self.tags:
            return []
        return [t.strip() for t in self.tags.split(",") if t.strip()]
