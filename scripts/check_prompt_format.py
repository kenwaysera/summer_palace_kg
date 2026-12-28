"""Verify that all custom prompts format without missing placeholders."""
from pathlib import Path

PROMPTS = Path(r"D:\rag_project\summer_palace_kg\graphrag\prompts_zh_clean")

checks = {
    "entity_extraction.txt": {
        "entity_types": "人物, 建筑",
        "input_text": "测试文本",
        "tuple_delimiter": "<|>",
        "record_delimiter": "##",
        "completion_delimiter": "<END>",
    },
    "summarize_descriptions.txt": {
        "entity_name": "测试实体",
        "description_list": "- 测试描述",
    },
    "community_report.txt": {"input_text": "测试输入"},
    "local_search_system_prompt.txt": {
        "context_data": "测试上下文",
        "response_type": "多个自然段",
    },
}

for filename, mapping in checks.items():
    text = (PROMPTS / filename).read_text(encoding="utf-8")
    try:
        formatted = text.format(**mapping)
        print(f"OK {filename}: {len(formatted)} chars")
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL {filename}: {type(exc).__name__}: {exc}")
