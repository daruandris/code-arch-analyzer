import json
import queue
import threading
import traceback
from flask import Blueprint, request, jsonify, Response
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
    
    use_ai = data.get("use_ai", False)
    ai_provider = data.get("ai_provider", "gemini")
    ai_model = data.get("ai_model", "gemini-2.5-flash")
    ai_api_key = data.get("ai_api_key", "")

    if not source_path:
        return jsonify({"error": "Hiányzó elérési út vagy URL", "details": ""}), 400

    q = queue.Queue()

    def progress_callback(pct, msg):
        q.put({"type": "progress", "progress": pct, "message": msg})

    def worker():
        try:
            analyzer_service = AnalyzerService()
            result = analyzer_service.analyze_project(
                path=source_path,
                include=include_list,
                exclude=exclude_list,
                source_type=source_type,
                use_ai=use_ai,
                ai_provider=ai_provider,
                ai_model=ai_model,
                ai_api_key=ai_api_key,
                progress_callback=progress_callback,
            )

            if hasattr(result, "__iter__") and not isinstance(result, dict):
                for chunk in result:
                    q.put({"type": "result_chunk", "data": chunk})
                q.put({"type": "result_done"})
            else:
                q.put({"type": "result", "data": result})

        except Exception as e:
            error_details = traceback.format_exc()
            q.put({"type": "error", "message": str(e), "details": error_details})

    threading.Thread(target=worker).start()

    def generate():
        while True:
            item = q.get()
            yield json.dumps(item) + "\n"
            if item["type"] in ("result", "error", "result_done"):
                break

    return Response(generate(), mimetype="application/x-ndjson")
