import json
import queue
import threading
import traceback
from flask import Blueprint, request, jsonify, Response
from code_arch_analyzer.model.analyzer_service import AnalyzerService
from code_arch_analyzer.model.error import AnalysisError

api_bp = Blueprint("api", __name__)

# ==========================================
# HELPER METHODS
# ==========================================


def _extract_analysis_config(data: dict) -> dict:
    """Extracts and formats the configuration from the raw request payload."""
    return {
        "source_type": data.get("type", "local"),
        "source_path": data.get("path"),
        "include_list": data.get("include", []),
        "exclude_list": data.get("exclude", []),
        "use_ai": data.get("use_ai", False),
        "ai_provider": data.get("ai_provider", "gemini"),
        "ai_model": data.get("ai_model", "gemini-2.5-flash"),
        "ai_api_key": data.get("ai_api_key", ""),
    }


def _process_analysis_result(result, q: queue.Queue):
    """
    Handles both streamed (generator) and static results.
    Pushes the appropriately formatted items into the thread queue.
    """
    if hasattr(result, "__iter__") and not isinstance(result, dict):
        for chunk in result:
            q.put({"type": "result_chunk", "data": chunk})
        q.put({"type": "result_done"})
    else:
        q.put({"type": "result", "data": result})


def _analyze_worker(q: queue.Queue, config: dict):
    """
    Background worker that executes the heavy analysis process.
    Communicates events and results back to the main thread via the queue.
    """
    try:
        analyzer_service = AnalyzerService()
        result = analyzer_service.analyze_project(
            path=config["source_path"],
            include=config["include_list"],
            exclude=config["exclude_list"],
            source_type=config["source_type"],
            use_ai=config["use_ai"],
            ai_provider=config["ai_provider"],
            ai_model=config["ai_model"],
            ai_api_key=config["ai_api_key"],
            event_callback=q.put,
        )

        _process_analysis_result(result, q)

    except Exception as e:
        q.put(_error_event(e, fallback_stage="worker"))


def _generate_response(q: queue.Queue):
    """Generates an NDJSON stream from the items placed in the queue."""
    while True:
        item = q.get()
        yield f"{json.dumps(item)}\n"
        if item["type"] in ("result", "error", "result_done"):
            break


def _error_event(error: Exception, *, fallback_stage: str = "api") -> dict:
    if isinstance(error, AnalysisError):
        payload = error.to_dict()
    else:
        payload = AnalysisError(
            "unknown",
            "Unexpected error during analysis.",
            stage=fallback_stage,
            details=traceback.format_exc(),
        ).to_dict()

    return {"type": "error", "error": payload}


# ==========================================
# ROUTES
# ==========================================


@api_bp.route("/default-excludes", methods=["GET"])
def get_default_excludes():
    return jsonify({"excludes": AnalyzerService.get_default_excludes()})


@api_bp.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json() or {}
    config = _extract_analysis_config(data)

    if not config["source_path"]:
        payload = _error_event(
            AnalysisError(
                "source",
                "Missing source path or URL.",
                stage="request_validation",
            )
        )
        return Response(
            f"{json.dumps(payload)}\n",
            status=400,
            mimetype="application/x-ndjson",
        )

    q = queue.Queue()

    # Start analysis in a separate thread to allow real-time streaming of the response
    threading.Thread(target=_analyze_worker, args=(q, config), daemon=True).start()

    return Response(_generate_response(q), mimetype="application/x-ndjson")
