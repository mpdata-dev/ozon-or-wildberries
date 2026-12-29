# Чужая работа внутри

| Что | Откуда | Что взяли |
|---|---|---|
| Весь навык | [mostafa-drz/claude-skills](https://github.com/mostafa-drz/claude-skills/tree/1a01ffd06eb3044d027d0726004e68ebd5d68a06/desktop/which-to-buy), папка `desktop/which-to-buy`, коммит `1a01ffd0`, автор Mostafa Darehzereshki | Порядок работы, `validate_compare.py`, `render_page.py`, шаблон страницы, вид данных, рисунок значка, правило «нет источника — нет цифры» и сценарии проверки. Источник данных, язык, цены, примеры и сверка с ответами MPData наши |
| Ловушки цены | [gustavohsouza/claude-the-price-hunter](https://github.com/gustavohsouza/claude-the-price-hunter/tree/682a1c77562a7551c02db7ae46d15588aa7ff076), `price-hunter/SKILL.md`, коммит `682a1c77`, автор Gustavo Souza | Фаза 3 своими словами: цена «от», платная доставка, доплаты, зачёркнутая цена, реклама в поиске, количество в упаковке. Корзину и купоны не брали |

Вид страницы сделан по открытым страницам Wirecutter, Apple Compare и ShopSavvy: взяли порядок частей и пропорции. Кода, картинок и текстов оттуда нет.

| Что | Автор и лицензия |
|---|---|
| Шрифт Source Serif 4, `source-serif-4.woff2` | [The Source Serif 4 Project Authors](https://github.com/adobe-fonts/source-serif), SIL OFL 1.1 |
| Шрифт Golos Text, `golos.woff2` | [The Golos Text Project Authors](https://github.com/googlefonts/golos-text), SIL OFL 1.1 |
| Шрифт Caveat, `caveat.woff2` | [The Caveat Project Authors](https://github.com/googlefonts/caveat), SIL OFL 1.1 |

Из шрифтов оставлены латиница, кириллица и ₽. Тексты лицензий лежат рядом, в `skills/ozon-or-wb/assets/`.

Наушники на картинках в `docs/` и в `examples/naushniki.html` нарисованы генерацией изображений. Таких товаров и марок нет.

У обоих проектов из первой таблицы лицензия MIT:

```
Copyright (c) 2026 Mostafa Darehzereshki
Copyright (c) 2026 Gustavo Souza

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
