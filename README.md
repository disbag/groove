# Groove

**Groove** — некоммерческий агрегатор цен на **новые** виниловые пластинки в российских магазинах.
Сайт: <https://disbag.github.io/groove/> · репозиторий: `disbag/groove`.
Каждую ночь конвейер собирает цены, сопоставляет позиции с Discogs по штрихкоду и публикует статический сайт.

```
GitHub Actions (cron 00:17 МСК; GitHub может задержать запуск на несколько часов)
  └─ python -m pipeline nightly
       ├─ scrape  — адаптеры магазинов → таблица offer (только текущее состояние)
       ├─ match   — Discogs API: штрихкод → издание → альбом (master)
       └─ export  — web/public/data/*.json
  └─ npm run build → GitHub Pages
Supabase (PostgreSQL) — хранилище конвейера; сайт к базе не обращается
```

## Магазины

| Код | Магазин | Источник данных | Штрихкод |
|---|---|---|---|
| `stoprobot` | stoprobot.ru | InSales JSON `/collection/vinilovye-plastinki.json` | ✅ |
| `korobka` | korobkavinyla.ru | Tilda Store API (раздел «Винил», только в наличии) | ✅ |
| `plstkwrld` | plstkwrld.com | Мегагрупп: папки-жанры, параметры в листинге | ✅ |
| `vinylis` | vinyl-is.ru | Битрикс (Aspro): data-атрибуты карточки, `Crawl-delay: 2` | — |
| `newartstore` | newartstore.ru | Битрикс: раздел «Новый винил» | — |
| `vidika` | vidika.su | Webasyst: категории с пластинками в наличии | — |
| `stereozona` | stereozona.ru | Битрикс: раздел пластинок | — |
| `sferazvyka` | sferazvyka.ru | Мегагрупп: папка «Новый винил» | — |
| `doctorhead` | doctorhead.ru | Битрикс: цены и наличие в листинге винила | — |
| `respublica` | respublica.ru | HTML-листинг винила, разметка schema.org | при наличии GTIN |
| `plastinka` | plastinka.com («Фонотека») | Новый винил, запечатанные SS/SS, наличие Schema.org | — |
| `vinyloman` | vinyloman.ru | Публичные XLS-прайсы зарубежных, российских и независимых изданий; заказ по строке прайса | при наличии |
| `imagineclub` | imagine-club.com | Фильтр состояния S, винил и цена в листинге | — |
| `maximumvinyl` | maximumvinyl.ru | Раздел нового винила, состояние и наличие Schema.org | — |
| `oroshop` | oroshop.ru | Склад в СПб, самая низкая цена доступного экземпляра MINT | — |
| `ultrahd66` | ultrahd66.ru | Неигранные пластинки с хранения, цена и остаток в листинге | — |
| `vinylmarkt` | vinylmarkt.ru | Штатный листинг Битрикс с фильтром наличия | — |
| `pult` | pult.ru | JSON в HTML листинга — **выключен**: 403 серверам GitHub, затем JS-проверка на бота | ✅ |

Без штрихкода позиции сопоставляются по «исполнитель + альбом» (`pipeline/textmatch.py`): исполнитель и альбом
сравниваются отдельно — «Prince» входит в «Prince And The Revolution», приписки вроде «(Original Motion Picture
Soundtrack)» и «= Slovo» не мешают, а лишние слова и номера томов («Kid A Mnesia», «Greatest Hits Vol. 2») — мешают.
Порядок: альбомы, уже известные базе (`master.title_key`, `master.core_key`) → виниловые издания в поиске Discogs →
поиск альбома по полям без фильтра формата. Обходятся только листинги, карточки товаров не запрашиваются.
После улучшения алгоритма ненайденное можно перепроверить: `python -m pipeline match --retry-not-found`
или запуск Nightly update с галочкой `retry_not_found`.

Новый магазин — это модуль в `pipeline/adapters/` с `SHOP` и `fetch(http, *, sections=None) -> list[Offer]`, добавленный в `ADAPTERS`.
Магазин можно временно выключить в базе: `update shop set is_active = false where code = '...'`.

## Настройка (один раз)

1. **Supabase**: создать проект → *Connect* → *Session pooler* → скопировать строку подключения
   (`postgresql://postgres.<ref>:<пароль>@aws-...pooler.supabase.com:5432/postgres`).
   Прямое подключение `db.<ref>.supabase.co` работает только по IPv6, а раннеры GitHub его не поддерживают.
2. **Discogs**: <https://www.discogs.com/settings/developers> → *Generate new token*.
3. **GitHub** → *Settings* → *Secrets and variables* → *Actions*: секреты `DATABASE_URL` и `DISCOGS_TOKEN`.
4. **GitHub** → *Settings* → *Pages* → *Source*: **GitHub Actions**.
5. *Actions* → *Nightly update* → *Run workflow*. Первое сопоставление ~8,5 тыс. штрихкодов занимает ~5 часов;
   за ночь конвейер обрабатывает сколько успеет (`--budget-minutes`, по умолчанию 240) и продолжает в следующую ночь.

## Локальный сбор (Пульт)

Пульт отвечает 403 серверам GitHub, поэтому в Actions он пропускается (`GROOVE_SHOPS_EXCLUDE=pult`)
и при проверке 27 ноября 2026 года вернул 403 также с локального компьютера. Локальный сбор стоит включать после подтверждения доступа или подключения согласованного с магазином фида. Для доступного источника команды ниже записывают результат в Supabase:

```bash
# app/.env.production — строка Session pooler (не попадает в git)
read -rs "DB?Supabase Session pooler URL: " && printf 'DATABASE_URL=%s\n' "$DB" > .env.production \
  && grep '^DISCOGS_TOKEN=' .env >> .env.production && chmod 600 .env.production
GROOVE_ENV_FILE=.env.production .venv/bin/python -m pipeline migrate
scripts/local_run.sh              # сбор Пульта + сопоставление; лог: ~/Library/Logs/groove-local.log
scripts/install_launchd.sh        # ежедневно в 23:30, до ночного прогона на GitHub; --remove — удалить
.venv/bin/python scripts/copy_catalog.py --source .env --target .env.production   # перенести найденное локально
```

## Локальная разработка

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/dev_db.py          # локальный Postgres; строку подключения — в app/.env
echo "DISCOGS_TOKEN=..." >> .env            # .env в .gitignore
.venv/bin/python -m pipeline migrate
.venv/bin/python -m pipeline scrape --shops stoprobot,korobka
.venv/bin/python -m pipeline match --budget-minutes 10
.venv/bin/python -m pipeline export
cd web && npm install && npm run dev        # http://localhost:5173
.venv/bin/python -m pytest -q tests
```

## Правила

- **Магазины**: свой User-Agent с адресом сайта, не чаще 1 запроса в секунду на магазин, только публичные страницы каталога.
- **Discogs** (API Terms of Use): храним только CC0-поля (названия, год, форматы, жанры, штрихкоды, треклисты),
  обложки подгружаются с `i.discogs.com`; на сайте есть «Data provided by Discogs» со ссылкой и отказ от аффилированности.
  Проект некоммерческий — при монетизации условия Discogs нужно пересмотреть.
- **Персональные данные** не собираются: регистрации нет, избранное хранится в `localStorage` браузера.
