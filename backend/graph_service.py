import json
from langchain_community.llms import Ollama
from datetime import datetime


def build_chart_spec(question: str, query_result: dict) -> dict:
    """Analyze query data and pick a graph with mapped props."""
    data = query_result.get("data", [])

    if not data:
        return {
            "graphType": "table",
            "message": "No data returned from query."
        }

    # Check if user explicitly specified a chart type in the question
    question_lower = question.lower()
    specified_chart_type = None
    if 'pie' in question_lower and 'chart' in question_lower:
        specified_chart_type = 'pie'
    elif 'bar' in question_lower and 'chart' in question_lower:
        specified_chart_type = 'bar'
    elif 'line' in question_lower and 'chart' in question_lower:
        specified_chart_type = 'line'
    elif 'table' in question_lower:
        specified_chart_type = 'table'

    # Basic heuristic fallback
    keys = list(data[0].keys())
    numeric_keys = [k for k in keys if isinstance(data[0][k], (int, float))]
    label_key = keys[0]

    # Preferred target numeric column
    value_key = numeric_keys[0] if numeric_keys else keys[1] if len(keys) > 1 else keys[0]

    chart_spec = {
        "graphType": specified_chart_type or "bar",
        "label": label_key,
        "value": value_key,
        "data": data,
        "mapping": {
            "x": label_key,
            "y": value_key
        }
    }

    # If user specified a chart type, use it directly and skip LLM
    if specified_chart_type:
        chart_spec["graphType"] = specified_chart_type
        chart_spec["title"] = f"{question}"
        return chart_spec

    # Use LLM to refine chart type and mapping only if no explicit type specified
    try:
        llm = Ollama(model="mistral:7b")
        sample_rows = data[:5]
        prompt = f"""
You are a data visualization assistant. A user asked: '{question}'.
A query returned rows in JSON:
{json.dumps(sample_rows, default=str, indent=2)}
Choose the best chart type among ['bar','line','pie','table'] and map x/y fields and return strict JSON only:
{{
  "graphType": "...",
  "x": "...",
  "y": "...",
  "title": "..."
}}
"""
        response = llm.invoke(prompt)
        try:
            parsed = json.loads(response.strip())
            if parsed.get("graphType"):
                chart_spec.update({
                    "graphType": parsed.get("graphType", chart_spec["graphType"]),
                    "mapping": {"x": parsed.get("x", label_key), "y": parsed.get("y", value_key)},
                    "title": parsed.get("title", f"{question}"),
                })
        except Exception:
            pass

    except Exception:
        pass

    # Choose table for non-numeric x/y as fallback
    if chart_spec["graphType"] == "pie" and len(numeric_keys) == 0:
        chart_spec["graphType"] = "table"

    return chart_spec
