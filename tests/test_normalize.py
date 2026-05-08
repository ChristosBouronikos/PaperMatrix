from typing import Any, Dict
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def normalize_json_data(data: Dict[str, Any]) -> Dict[str, Any]:
    normalized = data.copy()
    string_fields = ["keywords", "important_references", "notes_or_warnings", "important_citations_mentioned", "warnings", "tools_or_instruments", "data_analysis_methods"]
    for field in string_fields:
        if field in normalized and isinstance(normalized[field], list):
            normalized[field] = ", ".join(str(item).strip() for item in normalized[field] if item)
            if not normalized[field]:
                normalized[field] = ""
            logger.debug(f"Converted {field} from list to string: {normalized[field][:100]}")
    return normalized

data = {
    "tools_or_instruments": ["Data Lab", "TAP", "SIA"]
}
print(normalize_json_data(data))
