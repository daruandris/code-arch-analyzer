import traceback
from flask import Blueprint, request, jsonify
from code_arch_analyzer.model.analyzer_service import AnalyzerService

api_bp = Blueprint("api", __name__)

@api_bp.route("/default-excludes", methods=["GET"])
def get_default_excludes():
    excludes = AnalyzerService.get_default_excludes()
    return jsonify({"excludes": excludes})

@api_bp.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json()
    source_type = data.get("type", "local")
    source_path = data.get("path")
    include_list = data.get("include", [])
    exclude_list = data.get("exclude", [])

    if not source_path:
        return jsonify({"error": "Hiányzó elérési út vagy URL", "details": ""}), 400

    analyzer_service = AnalyzerService()

    try:
        result = analyzer_service.analyze_project(
            path=source_path,
            include=include_list,
            exclude=exclude_list,
            source_type=source_type,
        )
        return jsonify(result)

    except (ValueError, RuntimeError) as e:
        return jsonify({
            "error": str(e),
            "details": ""
        }), 400

    except Exception as e:
        error_details = traceback.format_exc()
        return jsonify({
            "error": "Váratlan, hiba.",
            "details": error_details
        }), 500