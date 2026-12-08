from pipeline.export import _artists, artist_letter, artist_slug, collapse_repeated_artist


def test_artist_slug():
    assert artist_slug("Björk") == "bjork"
    assert artist_slug("AC/DC") == "ac-dc"
    assert artist_slug("Кино") == "кино"
    assert artist_slug("Мумий Тролль") == "мумий-тролль"
    long = artist_slug("Пётр Ильич Чайковский, Государственный академический симфонический оркестр СССР, Евгений Светланов")
    assert len(long.encode()) <= 120 and long != artist_slug("Пётр Ильич Чайковский, Другой оркестр, Другой дирижёр")


def test_artist_letter():
    assert artist_letter("The Beatles") == "B"
    assert artist_letter("Кино") == "К"
    assert artist_letter("Ёлка") == "Е"  # ё сортируется как е
    assert artist_letter("2Pac") == "#"
    assert artist_letter("Ænigmatum") == "Æ"
    assert artist_letter("'Baby Face' Willette") == "B"
    assert artist_letter("*NSYNC") == "N"
    assert artist_letter("Björk") == "B"
    assert artist_letter("장기하와 얼굴들") == "장"


def test_artists_groups_spellings_and_indexes_various():
    cards = [
        {"id": 1, "artist_display": "AC/DC", "title": "Back In Black", "min_price": 5000},
        {"id": 2, "artist_display": "AC/DC", "title": "Highway To Hell", "min_price": 4000},
        {"id": 3, "artist_display": "Ac-Dc", "title": "Powerage", "min_price": 4500},
        {"id": 4, "artist_display": "Various", "title": "Hits", "min_price": 2000},
        {"id": 5, "artist_display": "Кино", "title": "Группа Крови", "min_price": 3000},
        {"id": 6, "artist_display": "Кино = Кино", "title": "Звезда", "min_price": 3500},
    ]
    artists = _artists(cards)
    assert [(a["slug"], a["name"], len(a["cards"]), a["min_price"]) for a in artists] == [
        ("ac-dc", "AC/DC", 3, 4000), ("various", "Various", 1, 2000), ("кино", "Кино", 2, 3000)]
    assert [c["artist_slug"] for c in cards] == ["ac-dc", "ac-dc", "ac-dc", "various", "кино", "кино"]


def test_collapse_repeated_artist():
    assert collapse_repeated_artist("Koto / Koto") == "Koto"
    assert collapse_repeated_artist("Tatsuro Yamashita = Tatsuro Yamashita") == "Tatsuro Yamashita"
    assert collapse_repeated_artist("Premiata Forneria Marconi, Premiata Forneria Marconi") == "Premiata Forneria Marconi"
    assert collapse_repeated_artist("Лада Дэнс = Лада Дэнс") == "Лада Дэнс"
    # настоящие имена и разные исполнители не трогаем
    for name in ("Duran Duran", "Talk Talk", "The The", "Манго-Манго", "Lada Dance = Лада Дэнс", "Simon & Garfunkel", "AC/DC"):
        assert collapse_repeated_artist(name) == name


def test_discogs_primary_credits_create_separate_artist_pages():
    from pipeline.match import master_values

    examples = [
        (4334469, [("Anderson .Paak", "Presents"), ("Various", "")], ["anderson-paak", "various"]),
        (173584, [("Avey Tare", "And"), ("Panda Bear", "")], ["avey-tare", "panda-bear"]),
        (1830618, [("Andreas Vollenweider", "Featuring"), ("Isabel Gehweiler", "")], ["andreas-vollenweider"]),
        (10, [("Earth, Wind & Fire", "")], ["earth-wind-fire"]),
        (11, [("AC/DC", " & "), ("AC/DC", "")], ["ac-dc"]),
        (12, [("Robert Fripp", "Featuring"), ("Brian Eno", "And"), ("David Bowie", "")], ["robert-fripp"]),
    ]
    for album_id, credits, expected in examples:
        card = master_values(album_id, {"artists": [{"name": name, "join": join} for name, join in credits]})
        card["min_price"] = 1000
        pages = _artists([card])
        assert [link["slug"] for link in card["artist_links"]] == expected
        assert {artist["slug"] for artist in pages} == set(expected)
        assert all(artist["cards"] == [card] for artist in pages)
        if album_id in (4334469, 173584, 1830618):
            card["artist_names"] = None
            _artists([card])
            assert [link["slug"] for link in card["artist_links"]] == expected


def test_boris_grebenshchikov_aliases_share_one_artist_page():
    cards = [
        {"id": 3683547, "artist_display": "БГ+", "min_price": 2800},
        {"id": 2, "artist_display": "БГ", "artist_names": ["БГ"], "min_price": 2400},
        {"id": 3, "artist_display": "Борис Гребенщиков", "min_price": 1900},
        {"id": 4, "artist_display": "Борис Гребенщиков, БГ", "artist_names": ["БГ", "Борис Гребенщиков"],
         "min_price": 2000},
    ]
    artist, = _artists(cards)
    assert (artist["name"], artist["slug"], artist["min_price"]) == (
        "Борис Гребенщиков", "борис-гребенщиков", 1900,
    )
    assert [card["id"] for card in artist["cards"]] == [3683547, 2, 3, 4]
    assert all(card["artist_links"] == [{"name": artist["name"], "slug": artist["slug"]}] for card in cards)
