# Owl UI

Аддоны для WoW 3.3.5a, клиент 12340, Interface 30300.

| Аддон | Назначение |
| --- | --- |
| **OwlStyle** | Общая палитра, шрифты и текстуры. |
| **OwlNameplates** | Плейты врагов: HP и процент, классовые цвета игроков, выбор цели, наведение, агро, свои дебаффы и касты врагов. Требует OwlStyle. |

## Структура

```text
addon/
  OwlStyle/
    OwlStyle.toc
    Style.lua
    Media/Fonts/
      PTSansNarrow.ttf
      OFL.txt
  OwlNameplates/
    OwlNameplates.toc
    OwlNameplates.lua
docs/
  style-guide.md             # Принятый стиль и палитра
tests/
  addon_loader.py            # Загрузка реальных TOC в тестах
  addon_layout_test.py       # Структура и зависимость аддонов
  nameplate_ui_test.py       # HP, оформление и переходы состояний
  nameplate_auras_test.py     # Свои дебаффы
  nameplate_castbar_test.py   # Кастбары врагов
  nameplate_cast_tracking_test.py # Продолжение кастов без цели
  nameplate_players_test.py  # Цвета классов игроков
  requirements.txt
  run_tests.py
```

## Установка

Скопируй обе папки из `addon/` в `Interface/AddOns/` клиента и включи оба аддона. При первой установке перезапусти клиент; последующие изменения Lua применяются через `/reload`.

## Тесты

Python 3.10+:

```powershell
python -m pip install -r tests/requirements.txt
python tests/run_tests.py
```

Тесты выполняют Lua 5.1 с заменами игрового API. Отображение и реальные игровые события проверяются в клиенте.

[Единый стиль и палитра](docs/style-guide.md).
