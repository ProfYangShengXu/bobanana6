import json

answer = {
    "ref": "summary.json",
    "columns": [
        {"name": "sources_used", "dtype": "int"},
        {"name": "companies_covered", "dtype": "int"},
        {"name": "questions_collected", "dtype": "int"},
        {"name": "stages", "dtype": "int"},
        {"name": "degraded_sources", "dtype": "int"}
    ],
    "rows": [
        {"sources_used": 6, "companies_covered": 9, "questions_collected": 27, "stages": 5, "degraded_sources": 2}
    ]
}

print(json.dumps(answer, indent=2))