from sqlalchemy import or_
from ..models import ContentItem

def search_items(query: str, city: str | None = None, category: str | None = None):
    q = (query or "").strip()
    base = ContentItem.query

    if city:
        base = base.filter(ContentItem.city == city)
    if category:
        base = base.filter(ContentItem.category == category)

    if q:
        like = f"%{q}%"
        base = base.filter(or_(
            ContentItem.title.ilike(like),
            ContentItem.summary.ilike(like),
            ContentItem.body.ilike(like),
            ContentItem.tags.ilike(like),
        ))

    return base.order_by(ContentItem.created_at.desc()).all()
