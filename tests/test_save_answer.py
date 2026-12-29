"""Хук сохраняет ответ MPData там, где его ищет проверка."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "ozon-or-wb" / "scripts"))

from answers import Answers

BODY = {"products": [{"id": "1", "title": "Кружка", "price": 500}], "meta": {"fetched_at": "2026-12-28T09:10:00Z"}}


class SaveAnswerTest(unittest.TestCase):
    def save(self, response):
        call = {"session_id": "s1", "tool_use_id": "t1", "tool_name": "mcp__mpdata__get_products",
                "tool_input": {"marketplace": "wb", "product_ids": ["1"]}, "tool_response": response}
        with tempfile.TemporaryDirectory() as data:
            subprocess.run([sys.executable, ROOT / "hooks" / "save_answer.py"], input=json.dumps(call), text=True, check=True,
                           env={**os.environ, "CLAUDE_PLUGIN_DATA": data})
            return Answers(Path(data) / "answers" / "s1").fields("card", ("wb", "1"))

    def test_saves_text_and_block_answers(self):
        text = json.dumps(BODY)
        for response in (text, [{"type": "text", "text": text}]):
            self.assertEqual(self.save(response), BODY["products"][0])

    def test_skips_errors(self):
        self.assertIsNone(self.save("Сервер не ответил"))
        self.assertIsNone(self.save(json.dumps({"status": 402, "code": "insufficient_credits"})))


if __name__ == "__main__":
    unittest.main()
