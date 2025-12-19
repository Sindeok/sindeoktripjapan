import os
import re
import requests

from flask import Blueprint, render_template, request, redirect, url_for, jsonify
from .models import ContentItem
from . import db
from .services.search import search_items


bp = Blueprint("main", __name__)

CITY_LABEL = {
    "kanto": "간토(도쿄/수도권)",
    "kansai": "간사이(오사카/교토/고베)",
    "sapporo": "삿포로",
    "fukuoka": "후쿠오카",
}

CATEGORY_LABEL = {
    "airport": "공항→시내 교통",
    "rail": "전철 노선/역",
    "spot": "관광지/번화가",
    "donki": "돈키호테 지점",
    "shinkansen": "신칸센(일부)",
    "driving": "고속도로/운전",
}

@bp.get("/")
def index():
    latest = ContentItem.query.order_by(ContentItem.created_at.desc()).limit(12).all()
    return render_template("index.html", latest=latest, cities=CITY_LABEL, categories=CATEGORY_LABEL)

@bp.get("/city/<city>")
def city_page(city):
    items = ContentItem.query.filter_by(city=city).order_by(ContentItem.created_at.desc()).all()
    return render_template("city.html", city=city, items=items, cities=CITY_LABEL, categories=CATEGORY_LABEL)

@bp.get("/category/<category>")
def category_page(category):
    items = ContentItem.query.filter_by(category=category).order_by(ContentItem.created_at.desc()).all()
    return render_template("category.html", category=category, items=items, cities=CITY_LABEL, categories=CATEGORY_LABEL)

@bp.get("/item/<int:item_id>")
def item_page(item_id):
    item = ContentItem.query.get_or_404(item_id)
    return render_template("item.html", item=item, cities=CITY_LABEL, categories=CATEGORY_LABEL,
                           city_label=CITY_LABEL.get(item.city, item.city),
                           category_label=CATEGORY_LABEL.get(item.category, item.category))

@bp.get("/search")
def search():
    query = request.args.get("q", "")
    city = request.args.get("city") or None
    category = request.args.get("category") or None
    results = search_items(query, city=city, category=category)
    return render_template("search.html", q=query, city=city, category=category, results=results,
                           cities=CITY_LABEL, categories=CATEGORY_LABEL)

# 아주 간단한 관리자 글쓰기(과제용 MVP) — 나중에 로그인 붙이기 쉬움
@bp.get("/admin/new")
def admin_new_form():
    return render_template("admin_new.html", cities=CITY_LABEL, categories=CATEGORY_LABEL)

@bp.post("/admin/new")
def admin_new_post():
    item = ContentItem(
        city=request.form["city"],
        category=request.form["category"],
        title=request.form["title"],
        summary=request.form.get("summary") or None,
        tags=request.form.get("tags") or None,
        body=request.form["body"],
    )
    db.session.add(item)
    db.session.commit()
    return redirect(url_for("main.item_page", item_id=item.id))

@bp.get("/admin/edit/<int:item_id>")
def admin_edit_form(item_id):
    item = ContentItem.query.get_or_404(item_id)
    return render_template(
        "admin_new.html",
        item=item,
        cities=CITY_LABEL,
        categories=CATEGORY_LABEL,
    )


@bp.post("/admin/edit/<int:item_id>")
def admin_edit_post(item_id):
    item = ContentItem.query.get_or_404(item_id)

    item.city = request.form["city"]
    item.category = request.form["category"]
    item.title = request.form["title"]
    item.summary = request.form.get("summary") or None
    item.tags = request.form.get("tags") or None
    item.body = request.form["body"]

    db.session.commit()
    return redirect(url_for("main.item_page", item_id=item.id))


@bp.post("/admin/delete/<int:item_id>")
def admin_delete(item_id):
    item = ContentItem.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    return redirect(url_for("main.index"))

from flask import jsonify

# 네이버 Search API에서 허용할 검색 타입(필요한 것만)
NAVER_ALLOWED_TYPES = {
    "blog": "https://openapi.naver.com/v1/search/blog.json",
    "cafearticle": "https://openapi.naver.com/v1/search/cafearticle.json",
    "webkr": "https://openapi.naver.com/v1/search/webkr.json",
    "image": "https://openapi.naver.com/v1/search/image.json",
    "kin": "https://openapi.naver.com/v1/search/kin.json",
}

def _strip_html(s: str) -> str:
    # 네이버 결과 title/description에 <b> 등이 들어올 수 있어 간단 제거
    return re.sub(r"<[^>]+>", "", s or "")

@bp.get("/api/naver_search")
def api_naver_search():
    q = (request.args.get("q") or "").strip()
    stype = (request.args.get("type") or "blog").strip()
    display = min(int(request.args.get("display") or 8), 10)  # 과제용은 8~10 추천
    start = int(request.args.get("start") or 1)

    if not q:
        return jsonify({"error": "q is required"}), 400
    if stype not in NAVER_ALLOWED_TYPES:
        return jsonify({"error": f"invalid type: {stype}"}), 400

    client_id = os.getenv("NAVER_CLIENT_ID")
    client_secret = os.getenv("NAVER_CLIENT_SECRET")
    if not client_id or not client_secret:
        return jsonify({"error": "NAVER_CLIENT_ID/SECRET not set in .env"}), 500

    url = NAVER_ALLOWED_TYPES[stype]
    headers = {
        "X-Naver-Client-Id": client_id,
        "X-Naver-Client-Secret": client_secret,
    }

    params = {
        "query": q,
        "display": display,
        "start": start,
        "sort": "sim",  # sim(정확도) / date(최신) - 필요하면 바꿔도 됨
    }

    r = requests.get(url, headers=headers, params=params, timeout=6)
    if r.status_code != 200:
        return jsonify({"error": "naver api error", "status": r.status_code, "body": r.text}), 502

    data = r.json()

    # 프론트에 쓰기 쉬운 형태로 정리해서 반환
    items = []
    for it in data.get("items", []):
        items.append({
            "title": _strip_html(it.get("title", "")),
            "link": it.get("link", ""),
            "description": _strip_html(it.get("description", "")),
        })

    return jsonify({
        "query": q,
        "type": stype,
        "total": data.get("total"),
        "start": data.get("start"),
        "display": data.get("display"),
        "items": items,
    })
