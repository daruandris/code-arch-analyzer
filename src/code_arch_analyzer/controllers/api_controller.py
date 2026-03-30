import os
from flask import Blueprint, request, jsonify
from code_arch_analyzer.model.analyzer_service import AnalyzerService
from code_arch_analyzer.persistence.default_excludes import DEFAULT_EXCLUDES

api_bp = Blueprint("api", __name__)


@api_bp.route("/default-excludes", methods=["GET"])
def get_default_excludes():
    return jsonify({"excludes": DEFAULT_EXCLUDES})


@api_bp.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json()
    folder_path = data.get("path")
    include_list = data.get("include", [])
    exclude_list = data.get("exclude", [])

    if not folder_path or not os.path.isdir(folder_path):
        return jsonify({"error": "Incorrect path"}), 400

    analyzer_service = AnalyzerService()
    result = analyzer_service.analyze_project(folder_path, include_list, exclude_list)

    return jsonify(result)
