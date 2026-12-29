"""Проверка данных и сборка страницы. Запуск: python3 -m unittest discover -s tests"""

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from html import unescape
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parent.parent / "skills" / "ozon-or-wb"
sys.path.insert(0, str(SKILL / "scripts"))

import photos
import render_page

EXAMPLE = SKILL / "evals" / "example-compare.json"
ANSWERS = SKILL / "evals" / "example-answers"
CASE_URL = "https://www.ozon.ru/product/9900000105/"
PICTURE = b"\xff\xd8\xff\xe0"


class CompareTest(unittest.TestCase):
    """Каждый тест портит или меняет пример и его ответы MPData."""

    def setUp(self):
        patched = mock.patch.object(photos, "download", return_value=PICTURE)
        self.download = patched.start()
        self.addCleanup(patched.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.page = self.folder / "page.html"
        self.doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.answers = {file.stem: json.loads(file.read_text(encoding="utf-8")) for file in ANSWERS.glob("*.json")}
        self.tishina, self.wb, self.ozon = self.doc["products"]
        self.rows = {row["key"]: row for row in self.doc["rows"]}
        self.verdict = self.doc["verdict"]
        self.ozon_cards = {row["id"]: row for row in self.answers["ozon-cards"]["answer"]["products"]}
        self.wb_card = self.answers["wb-card"]["answer"]["products"][0]

    def build(self):
        source, answers = self.folder / "compare.json", self.folder / "answers"
        source.write_text(json.dumps(self.doc, ensure_ascii=False), encoding="utf-8")
        answers.mkdir(exist_ok=True)
        for name, saved in self.answers.items():
            (answers / f"{name}.json").write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
        self.page.unlink(missing_ok=True)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = render_page.main(source, self.page, answers)
        return code, out.getvalue()

    def assert_rejected(self, expected):
        code, output = self.build()
        self.assertEqual(code, 1, output)
        self.assertIn(expected, output)
        self.assertFalse(self.page.exists())

    def shown(self):
        """Возвращает текст страницы, каким его видно без скриптов."""
        code, output = self.build()
        self.assertEqual(code, 0, output)
        body = self.page.read_text(encoding="utf-8").split("<body>")[1].split("<script>")[0]
        body = re.sub(r"<section[^>]* hidden.*?</section>", "", body, flags=re.DOTALL)
        body = re.sub(r'<div class="with-card">.*?(?=<footer)', "", body, flags=re.DOTALL)
        return self.plain(body)

    def shown_with_card(self):
        """Возвращает то, что видно после галочки «есть карта»."""
        self.shown()
        return self.plain(self.page.read_text(encoding="utf-8").split('<div class="with-card">')[1].split('<section class="no-print"')[0])

    @staticmethod
    def plain(body):
        return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", body)))

    def use_ozon_bank_card(self):
        self.doc["cards"] = ["partner_banks"]
        self.doc["priorities"][2]["row"] = "your-price"
        self.verdict.update(pick="nord-ozon", headline="С вашей картой дешевле на 500 ₽", because=["weight", "your-price"],
                            runner_up={"id": "nord-wb", "when": "если платить без карты"},
                            best_for=[{"label": "Дешевле с вашей картой", "id": "nord-ozon", "row": "your-price"}])

    # B1: страница считает цену этого покупателя.
    def test_buyer_card_decides_price_row(self):
        self.use_ozon_bank_card()
        shown = self.shown()
        self.assertIn("впереди Норд Лайт Про на Ozon: лучше в 3 из 3", shown)
        self.assertIn("4 990 ₽ на Ozon С картой Ozon Банка или банка-партнёра. Для всех 5 590 ₽.", shown)
        html = self.page.read_text(encoding="utf-8")
        your_price = html.split('scope="row"><span>Ваша цена без доставки')[1].split("</tr>")[0]
        for_all = html.split('scope="row"><span>Цена для всех<')[1].split("</tr>")[0]
        self.assertEqual(re.findall(r'class="win"><span class="val">([^<]+)', your_price), ["4\u00a0990\u00a0₽"])
        self.assertNotIn('class="win"', for_all)

    def test_price_for_everyone_cannot_be_reason_for_card_holder(self):
        self.use_ozon_bank_card()
        self.verdict["because"] = ["price"]
        self.assert_rejected("строке «your-price»")

    def test_tie_on_all_priorities_is_said_in_words(self):
        self.doc["priorities"] = [{"label": "Хорошая оценка", "row": "rating"}]
        self.answers["ozon-reviews-9900000101"]["answer"]["summary"]["rating"] = 4.7
        self.rows["rating"]["values"]["tishina"]["v"] = 4.7
        self.verdict["best_for"] = []
        self.tishina["pros"] = []
        shown = self.shown()
        self.assertIn("Наш совет, но почти поровну", shown)
        self.assertIn("По вашим пожеланиям поровну: возьмёте другой и не проиграете.", shown)
        self.assertNotIn("лучше в 0", shown)
        rating = self.page.read_text(encoding="utf-8").split("<span>Оценка покупателей")[1].split("</tr>")[0]
        self.assertIn("Поровну", rating)
        self.assertNotIn('class="win"', rating)

    def test_same_product_on_other_marketplace_is_not_a_tie(self):
        self.doc["priorities"] = [{"label": "Не давят на очки", "row": "weight"}]
        shown = self.shown()
        self.assertNotIn("оровну", shown)
        self.assertIn("впереди Норд Лайт Про на WB и Норд Лайт Про на Ozon: лучше в 1 из 1", shown)

    def test_unknown_or_unranked_priority_is_not_called_tie(self):
        self.doc["priorities"] = [{"label": "Долгая гарантия", "row": "warranty"}, {"label": "Быстро", "row": "delivery"}]
        shown = self.shown()
        self.assertIn("Лучший не определён: «Долгая гарантия», «Быстро».", shown)
        self.assertNotIn("оровну", shown)
        self.doc["priorities"][0] = {"label": "Мало весят", "row": "weight"}
        for row in self.ozon_cards.values():
            row["characteristics"]["Вес, г"] = "250"
        self.rows["weight"]["values"]["tishina"]["v"] = 250
        self.verdict["why"] = "Дешевле без карты."
        self.assertIn("Поровну: «Мало весят». Лучший не определён: «Быстро».", self.shown())

    # B2: всё важное видно без скриптов.
    def test_page_without_scripts_has_everything_important(self):
        shown = self.shown()
        for expected in ("Лёгкие наушники для тех, кто носит очки", "Но гул в транспорте слышно.", "5 490 ₽ на WB Цена для всех. С WB Кошельком 5 325 ₽.",
                         "Есть карта Ozon Банка: на Ozon дешевле на 500 ₽", "Сравнили цены для всех: какие у вас карты, мы не знаем.",
                         "Цену видели 28 декабря в 12:10.", "Наушники с шумоподавлением, пример", "250 г", "Минусы, с которыми можно жить",
                         "Об этом пишут в 2 из 3 прочитанных отзывов с низкой оценкой", "Откуда цифры", "Сравнить свои товары"):
            self.assertIn(expected, shown)
        self.assertNotIn("в браузере", shown)
        self.assertNotIn("Спросить Claude", shown)

    # S1: «тот же товар» нужно доказать.
    def test_same_product_needs_matching_card(self):
        case = {**self.ozon_cards["9900000103"], "id": "9900000105", "title": "Чехол для наушников Норд Лайт Про",
                "characteristics": {"Тип": "Чехол для наушников"}}
        self.answers["ozon-cards"]["answer"]["products"].append(case)
        self.ozon.update(url=CASE_URL, pros=[], cons=[])
        next(s for s in self.doc["sources"] if s["id"] == "nord-ozon-card")["url"] = CASE_URL
        self.doc["sources"] = [s for s in self.doc["sources"] if s["id"] != "nord-ozon-reviews"]
        for row in self.doc["rows"]:
            row["values"]["nord-ozon"] = {"v": None, "note": "В карточке нет"}
        self.verdict["best_for"] = []
        self.assert_rejected("признак «Артикул производителя» в карточках не совпал")

    def test_same_product_rejected_when_brand_generation_or_version_differ(self):
        card = self.ozon_cards["9900000103"]
        for change, expected in (({"brand": None}, "бренд"), ({"title": "Наушники Норд Лайт Про Max"}, "разные версии"),
                                 ({"characteristics": {**card["characteristics"], "Партномер": "NLP-2023"}}, "артикул производителя в карточках разные")):
            self.setUp()
            self.ozon_cards["9900000103"].update(change)
            self.assert_rejected(expected)

    def test_unproven_pair_is_called_similar(self):
        self.doc["twins"] = []
        self.assert_rejected("одно название")
        self.doc["twins"] = [{"products": ["nord-ozon", "nord-wb"], "same": False, "note": "В карточке WB нет бренда"}]
        self.assert_rejected("Напишите «похожий»")
        self.ozon["tagline"] = "Похожие, но, может быть, не те же"
        self.assertIn("один ли это товар, не подтверждено. В карточке WB нет бренда", self.shown())

    # S2: цены сверяются с ответом по полям.
    def test_swapped_or_foreign_prices_are_rejected(self):
        for change, expected in (({"amount": 5325, "card_amount": 5490}, "цена по карте выше"),
                                 ({"amount": 5325}, "amount: на странице 5325, в ответе MPData 5490"),
                                 ({"card_for": "partner_banks"}, "card_for: на wb это wb_wallet"),
                                 ({"delivery_fee": None}, "delivery_fee: на странице null, в ответе MPData 0"),
                                 ({"as_of": "2026-12-28T11:00:00Z"}, "as_of: на странице")):
            self.setUp()
            self.wb["price"].update(change)
            self.assert_rejected(expected)

    def test_old_price_reading_is_rejected(self):
        self.answers["wb-card"]["answer"]["meta"]["fetched_at"] = self.wb["price"]["as_of"] = "2024-12-28T09:10:00Z"
        self.assert_rejected("Прочитайте её заново")

    def test_price_of_size_comes_from_variant(self):
        size = {"id": self.wb_card["id"], "variant_id": "45", "label": "красный • 45", "availability": "in_stock", "price": 5890,
                "special_price": 5713, "special_price_for": "wb_wallet", "delivery": [{"hours": 31, "fee": 0}]}
        self.wb_card.update(price_is_from=True, variants=[size])
        self.wb["price"].update(variant="45", note="размер 45", amount=5490)
        self.assert_rejected("в ответе MPData 5890")

    def test_from_price_cannot_be_cheapest(self):
        self.wb_card.update(price_is_from=True, cheapest_variant_value="45")
        self.wb["price"].update({"from": True, "note": "размер 45"})
        self.assert_rejected("цена «от»")

    def test_sold_out_product_has_no_price(self):
        self.wb_card["availability"] = "sold_out"
        self.assert_rejected("сейчас не купить")

    # S3: неизвестная доставка — не бесплатная.
    def test_unknown_delivery_is_left_out_and_said(self):
        self.wb_card["delivery"][0]["fee"] = self.wb["price"]["delivery_fee"] = 300
        shown = self.shown()
        self.assertIn("сколько она стоит на Ozon, мы не знаем", shown)
        self.assertIn("Цена для всех без доставки", shown)
        self.assertIn("И 300 ₽ за доставку.", shown)

    def test_known_delivery_can_flip_cheapest(self):
        for card in self.ozon_cards.values():
            card["delivery"][0]["fee"] = 0
        self.tishina["price"]["delivery_fee"] = self.ozon["price"]["delivery_fee"] = 0
        self.wb_card["delivery"][0]["fee"] = self.wb["price"]["delivery_fee"] = 300
        self.assert_rejected("не лучший в строке «price»")

    # S4: число жалоб считает страница.
    def test_complaint_count_comes_from_read_reviews(self):
        self.assertIn("Давят на очки: 2 из 5 прочитанных отзывов с низкой оценкой", self.shown())
        complaint = self.tishina["cons"][0]
        complaint["text"] = "Давят на очки: 999 из 1000 прочитанных"
        self.assert_rejected("чисел 999 нет")
        complaint.update(text="Давят на очки", reviews=["r_9900000101_0", "r_made_up"])
        self.assert_rejected("отзывов r_made_up нет в ответе MPData")

    def test_review_count_uses_family_name(self):
        self.assertIn("1 240", self.shown())
        self.rows["reviews"]["values"]["nord-ozon"]["field"] = "summary.review_count"
        self.assert_rejected("поля «summary.review_count» в ответе нет")

    # Нет источника — нет цифры.
    def test_value_must_match_saved_answer(self):
        weight = self.rows["weight"]["values"]["tishina"]
        for change, expected in (({"v": 190}, "в ответе MPData [\"290\"]"), ({"source": None}, "Нет источника — нет цифры"),
                                 ({"field": "characteristics.Масса"}, "в ответе нет"), ({"source": "nord-wb-card"}, "страница другого товара")):
            with self.subTest(change):
                original = dict(weight)
                weight.update(change)
                self.assert_rejected(expected)
                weight.update(original)
        self.rows["folds"]["values"]["tishina"]["v"] = True
        self.assert_rejected("rows[1].values.tishina.v")

    def test_units_are_converted_and_not_confused(self):
        self.wb_card["characteristics"]["Вес товара без упаковки (г)"] = "0,25 кг"
        self.shown()
        self.rows["weight"]["unit"] = "кг"
        self.assert_rejected("rows[0].values.tishina.v")

    def test_source_without_saved_answer_is_rejected(self):
        del self.answers["wb-card"]
        self.assert_rejected("сохранённого ответа MPData о товаре 9900000202 на wb нет")

    def test_invented_number_in_text_is_rejected(self):
        for change in (lambda: self.verdict.update(why="Служат 8 лет."), lambda: self.verdict.update(headline="Дешевле на 30%"),
                       lambda: self.rows["warranty"]["values"]["nord-wb"].update(note="Обычно 24 месяца"),
                       lambda: self.rows["weight"]["values"]["tishina"].update(note="С чехлом 410 г")):
            self.setUp()
            change()
            self.assert_rejected("Нет источника — нет цифры")

    def test_false_superlative_is_rejected(self):
        self.tishina["tagline"] = "Дешевле всех"
        self.assert_rejected("не самый дешёвый")
        self.tishina["tagline"] = "Легче всех и тише всех"
        self.assert_rejected("лучше всего в 1 строках")

    def test_card_prices_do_not_compare_without_buyer_cards(self):
        self.verdict["best_for"][0]["row"] = "card-price"
        self.assert_rejected("разные условия")

    def test_fields_with_different_meaning_do_not_share_row(self):
        del self.rows["weight"]["same"]
        self.assert_rejected("разные поля")
        self.setUp()
        for pid, cell in self.rows["rating"]["values"].items():
            cell.update(field="rating", source=f"{pid}-card")
        self.assert_rejected("better: уберите")

    def test_product_count_is_limited(self):
        self.doc["products"] = [self.wb]
        self.assert_rejected("от 2 до 5")

    def test_hostile_text_stays_text(self):
        self.verdict["why"] = "</script><img src=x onerror=alert()>"
        self.assertIn("<img src=x", self.shown())
        self.assertNotIn("<img src=x", self.page.read_text(encoding="utf-8"))

    def test_price_does_not_break_across_lines(self):
        self.verdict["headline"] = "На Ozon 4 990 ₽ с картой"
        self.shown()
        self.assertIn("4\u00a0990\u00a0₽ с картой</h1>", self.page.read_text(encoding="utf-8"))

    def test_advice_needs_a_drawback(self):
        for but, expected in ((None, "verdict.but: 1–100 знаков"), ("Гул слышно", "начинается с «Но»"), ("Но гул на 80 дБ", "чисел 80 нет")):
            self.verdict["but"] = but
            self.assert_rejected(expected)

    def test_number_in_way_around_drawback_is_checked(self):
        self.wb["cons"][0]["instead"] = "У Северина гул тише на 7 дБ"
        self.assert_rejected("products[1].cons[0].instead: чисел 7 нет")

    # Фото: из ответа MPData, только с адресов площадок, вшито в файл.
    def test_photos_come_from_answers_and_are_embedded(self):
        self.shown()
        html = self.page.read_text(encoding="utf-8")
        self.assertEqual(html.count("url(data:image/jpeg;base64,"), 3)
        self.assertEqual({call.args[0] for call in self.download.call_args_list},
                         {row["image_urls"][0] for row in (*self.ozon_cards.values(), self.wb_card)})
        self.assertNotRegex(html, r"(?:src|href)=\"https://[^\"]*(?:ozone|wbbasket)|url\(http|@import")

    def test_foreign_photo_address_is_not_opened(self):
        for url in ("http://ir.ozone.ru/a.jpg", "https://ir.ozone.ru.example.com/a.jpg", "https://example.com/?.ozone.ru", "file:///etc/passwd"):
            self.download.reset_mock()
            self.wb_card["image_urls"] = [url]
            code, output = self.build()
            self.assertEqual(code, 0, output)
            self.assertIn("фото лежит не на адресах Ozon и WB", output)
            self.assertNotIn(url, [call.args[0] for call in self.download.call_args_list])

    def test_page_is_built_without_photos(self):
        del self.wb_card["image_urls"]
        self.download.return_value = b"<html>"
        code, output = self.build()
        self.assertEqual(code, 0, output)
        self.assertIn("в ответе нет фото", output)
        self.assertIn("Без фото: Норд Лайт Про на WB, Норд Лайт Про на Ozon, Северин Тишина 2 на Ozon", output)
        self.assertNotIn('class="photo', self.page.read_text(encoding="utf-8"))

    # Срок доставки — дата на обеих площадках.
    def test_delivery_hours_become_a_day_in_moscow(self):
        self.assertEqual(re.search(r"Доставка в Москву (\d+ \w+) \d (\d+ \w+) \d (\d+ \w+)", self.shown()).groups(),
                         ("29 декабря", "30 декабря", "29 декабря"))
        day = self.rows["delivery"]["values"]["nord-wb"]
        for wrong in ("2026-12-30", "Через 31 час", "29 декабря", 31):
            day["v"] = wrong
            self.assert_rejected("rows[6].values.nord-wb.v: срок доставки пишите датой, по ответу MPData и московскому времени это 2026-12-29")
        # 12:10 в Москве плюс 36 часов — уже следующие сутки, а по UTC ещё нет.
        self.wb_card["delivery"][0]["hours"] = 36
        day["v"] = "2026-12-29"
        self.assert_rejected("это 2026-12-30")
        day["v"] = "2026-12-30"
        self.shown()

    def test_delivery_words_of_ozon_are_not_a_day(self):
        self.rows["delivery"]["values"]["tishina"].update(v="Завтра", field="delivery.text")
        self.assert_rejected("это 2026-12-29")

    # Вариант «если есть карта» показывает цену по карте.
    def test_card_condition_needs_card_price_in_link(self):
        runner_up = self.verdict["runner_up"]
        del runner_up["card"]
        self.assert_rejected('поставьте "card": "partner_banks"')
        runner_up["card"] = "wb_wallet"
        self.assert_rejected("нет такой цены по карте")
        del runner_up["card"]
        runner_up["when"] = "если платить без карты и важна гарантия"
        self.assertIn("5 590 ₽ на Ozon → Цена для всех.", self.shown())
        self.assertNotIn('id="card"', self.page.read_text(encoding="utf-8"))

    # Галочка про карту меняет весь ответ, а не только обводку.
    def test_card_switch_changes_whole_answer(self):
        shown = self.shown_with_card()
        for expected in ("Ozon 4 990 ₽ с картой Берите здесь WB 5 490 ₽ для всех Есть карта", "4 990 ₽ на Ozon С картой Ozon Банка или банка-партнёра. Для всех 5 590 ₽.",
                         "Недорого 4 990 ₽ Северин Тишина 2: 5 990 ₽", "впереди Норд Лайт Про на Ozon: лучше в 3 из 3",
                         "Через месяц перестал заряжаться левый наушник."):
            self.assertIn(expected, shown)
        for wrong in ("нашего совета", "какие у вас карты", "впереди Норд Лайт Про на WB"):
            self.assertNotIn(wrong, shown)

    def test_no_card_switch_when_its_answer_fails_check(self):
        # Обе похвалы заслужил только товар на WB, с картой советовать пришлось бы Ozon.
        self.answers["wb-reviews-9900000202"]["answer"]["summary"]["rating"] = 4.9
        self.rows["rating"]["values"]["nord-wb"]["v"] = 4.9
        self.doc["rows"] = [self.rows[key] for key in ("bt", "return", "rating", "reviews")]
        self.doc["priorities"] = [{"label": "Хорошая оценка", "row": "rating"}]
        self.verdict.update(headline="Самая высокая оценка и самая честная цена", why="Оценка 4,9.", because=["rating"], best_for=[])
        self.wb["pros"] = self.wb["cons"] = self.ozon["pros"] = []
        self.tishina["pros"] = []
        self.tishina["tagline"] = "Дороже"
        code, output = self.build()
        self.assertEqual(code, 0, output)
        self.assertIn("Галочки про карту на странице не будет", output)
        self.assertNotIn('id="card"', self.page.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
