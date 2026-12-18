
import io
import re

from PIL import Image, ImageDraw

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile

from .models import Symbol


def get_symbols(pattern):
    """Возвращает символы для выбранной техники."""

    return Symbol.objects.filter(
        is_active=True,
        technique=pattern.technique,
    ).order_by('order', 'name')


def validate_grid_data(pattern, grid_data):
    """Проверяет структуру и содержимое сетки."""

    if pattern.grid_width < 1 or pattern.grid_height < 1:
        raise ValidationError(
            'Размеры сетки должны быть больше нуля.'
        )

    if not isinstance(grid_data, dict):
        raise ValidationError(
            'Некорректный формат данных сетки.'
        )

    cells = grid_data.get('cells')

    if not isinstance(cells, dict):
        raise ValidationError(
            'Некорректный формат ячеек.'
        )

    if len(cells) > pattern.grid_width * pattern.grid_height:
        raise ValidationError(
            'Количество ячеек превышает размер сетки.'
        )

    allowed_codes = set(
        get_symbols(pattern).values_list('code', flat=True)
    )

    # Сохраняем ранее использованные символы,
    # даже если администратор их деактивировал.
    old_data = pattern.grid_data or {}

    if isinstance(old_data, dict):
        old_cells = old_data.get('cells', old_data)

        if isinstance(old_cells, dict):
            allowed_codes.update(
                code for code in old_cells.values()
                if isinstance(code, str)
            )

    validated_cells = {}

    for key, code in cells.items():

        if not isinstance(key, str):
            raise ValidationError('Некорректная ячейка.')

        if not re.fullmatch(r'[0-9]+-[0-9]+', key):
            raise ValidationError(
                'Некорректные координаты ячейки.'
            )

        try:
            row, col = map(int, key.split('-'))
        except ValueError:
            raise ValidationError(
                'Некорректные координаты ячейки.'
            )

        if not (
            0 <= row < pattern.grid_height
            and 0 <= col < pattern.grid_width
        ):
            raise ValidationError(
                'Ячейка находится за пределами сетки.'
            )

        if code == '':
            continue

        if not isinstance(code, str):
            raise ValidationError(
                'Некорректный код символа.'
            )

        if code not in allowed_codes:
            raise ValidationError(
                'Обнаружен недоступный символ.'
            )

        validated_cells[f'{row}-{col}'] = code

    return {'cells': validated_cells}


def build_preview(pattern, grid_data):
    """Создаёт PNG, не изменяя запись в базе данных."""

    width = pattern.grid_width
    height = pattern.grid_height

    if width < 1 or height < 1:
        raise ValidationError('Некорректный размер сетки.')

    max_side = 2400

    scale = min(
        40,
        max_side / max(width, height)
    )

    image_width = max(1, round(width * scale))
    image_height = max(1, round(height * scale))

    image = Image.new(
        'RGB',
        (image_width, image_height),
        '#ffffff'
    )

    draw = ImageDraw.Draw(image)

    # Рисуем линии сетки, если позволяет масштаб.
    if scale >= 3:
        for col in range(width + 1):
            x = round(col * scale)
            draw.line(
                [(x, 0), (x, image_height - 1)],
                fill='#cccccc'
            )

        for row in range(height + 1):
            y = round(row * scale)
            draw.line(
                [(0, y), (image_width - 1, y)],
                fill='#cccccc'
            )

    cells = grid_data.get('cells', {})
    codes = set(cells.values())

    symbols = {
        symbol.code: symbol
        for symbol in Symbol.objects.filter(code__in=codes)
    }

    icon_cache = {}

    for key, code in cells.items():
        row, col = map(int, key.split('-'))

        x = round(col * scale)
        y = round(row * scale)

        if x >= image_width or y >= image_height:
            continue

        symbol = symbols.get(code)

        icon_size = max(1, int(scale * 0.8))
        padding = max(0, int(scale * 0.1))

        if code not in icon_cache:
            icon_cache[code] = None

            if symbol and symbol.icon:
                try:
                    with symbol.icon.open('rb') as source:
                        with Image.open(source) as original:
                            icon = original.convert('RGBA')
                            icon.thumbnail(
                                (icon_size, icon_size),
                                Image.Resampling.LANCZOS
                            )
                            icon_cache[code] = icon

                except (OSError, ValueError):
                    pass

        icon = icon_cache[code]

        if icon is not None:
            image.paste(
                icon,
                (x + padding, y + padding),
                icon
            )

        elif scale >= 12:
            draw.text(
                (x + padding, y + padding),
                code[:3],
                fill='#333333'
            )

        else:
            draw.point((x, y), fill='#333333')

    buffer = io.BytesIO()
    image.save(buffer, format='PNG', optimize=True)

    return ContentFile(buffer.getvalue())
