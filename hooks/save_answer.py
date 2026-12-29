"""Сохраняет ответ MPData, чтобы проверка страницы сверяла цифры с ним, а не с пересказом модели.

Claude Code запускает файл после каждого чтения товара. Ответы лежат в папке данных плагина,
отдельно для каждого разговора, и удаляются через неделю. В сеть отсюда ничего не уходит.
"""

import json
import os
import shutil
import sys
import time
from pathlib import Path

KEEP_SECONDS = 7 * 24 * 3600


def body_of(response):
    """Возвращает тело ответа MPData. Claude Code отдаёт его текстом или списком блоков с текстом."""
    if isinstance(response, list):
        response = "".join(block.get("text", "") for block in response)
    return json.loads(response) if isinstance(response, str) else response


def main():
    call = json.load(sys.stdin)
    try:
        body = body_of(call["tool_response"])
    except json.JSONDecodeError:
        return
    if "meta" not in body:
        return

    answers = Path(os.environ["CLAUDE_PLUGIN_DATA"]) / "answers"
    folder = answers / call["session_id"]
    folder.mkdir(parents=True, exist_ok=True)
    saved = {"tool": call["tool_name"].rsplit("__", 1)[1], "input": call["tool_input"], "answer": body}
    (folder / f"{call['tool_use_id']}.json").write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")

    for old in answers.iterdir():
        if time.time() - old.stat().st_mtime > KEEP_SECONDS:
            shutil.rmtree(old, ignore_errors=True)


if __name__ == "__main__":
    main()
