from flask import Blueprint, jsonify, request

from backend.auth import login_required
from backend.repositories.transaction_repository import get_transactions
from backend.services.recurring_service import materialize_if_needed
from backend.services.transaction_service import delete_transaction, insert_transaction, update_transaction
from backend.utils.date_utils import period_range

bp = Blueprint("transactions", __name__, url_prefix="/api/transactions")


@bp.get("")
@login_required
def list_transactions():
    materialize_if_needed()
    start = request.args.get("start")
    end = request.args.get("end")
    if not (start or end):
        try:
            start, end = period_range(request.args.get("period", "this-month"))
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
    return jsonify(get_transactions(
        start,
        end,
        category=request.args.get("category"),
        type=request.args.get("type"),
        subcategory=request.args.get("subcategory"),
        search=request.args.get("search"),
    ))


@bp.post("")
@login_required
def create_transaction():
    data = request.get_json(silent=True) or {}
    missing = {"amount", "type", "category"} - set(data)
    if missing:
        return jsonify({"error": f"Missing required fields: {sorted(missing)}"}), 400
    try:
        txn_id, distributed = insert_transaction(
            amount=data["amount"],
            type=data["type"],
            category=data["category"],
            subcategory=data.get("subcategory"),
            note=data.get("note"),
            date=data.get("date"),
        )
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    result = {"success": True, "id": txn_id}
    if distributed:
        result["distributions"] = distributed
    return jsonify(result), 201


@bp.patch("/<int:transaction_id>")
@login_required
def edit_transaction(transaction_id):
    data = request.json or {}
    amount = data.get("amount")
    note = data.get("note")
    date = data.get("date")
    if amount is None and note is None and date is None:
        return jsonify({"error": "Supply at least one of: amount, note, date"}), 400
    try:
        result = update_transaction(transaction_id, amount=amount, note=note, date=date)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    if result is None:
        return jsonify({"error": "Transaction not found"}), 404
    return jsonify(result)


@bp.delete("/<int:transaction_id>")
@login_required
def remove_transaction(transaction_id):
    success = delete_transaction(transaction_id)
    if success:
        return jsonify({"success": True, "id": transaction_id})
    return jsonify({"success": False, "error": "Not found"}), 404
