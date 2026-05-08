import json
from pydantic import ValidationError
from papermatrix.core.schemas import SectionSummary
from papermatrix.core.paper_analyzer import validate_model

data = {
    "section_name": "Methods",
    "tools_or_instruments": ["Data Lab", "TAP", "SIA"],
    "data_analysis_methods": ["SQL/ADQL query capabili", "image cutouts"]
}

try:
    res = validate_model(SectionSummary, data)
    print("Success:", res)
except ValidationError as e:
    print("Error:", e)
