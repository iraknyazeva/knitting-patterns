
'use strict';

const editor = document.getElementById('pattern-editor');

const WIDTH = Number(editor.dataset.width);
const HEIGHT = Number(editor.dataset.height);

const canvas = document.getElementById('grid-canvas');
const ctx = canvas.getContext('2d');

const container = document.getElementById('canvas-container');
const gridSpace = document.getElementById('grid-space');

const $ = id => document.getElementById(id);

const initialData = JSON.parse(
    $('grid-data').textContent
);

let cells = Object.assign(
    Object.create(null),
    initialData.cells || {}
);

let tool = 'brush';
let selectedCode = '';
let selection = null;
let selectionStart = null;

let zoom = 1;
const BASE_SIZE = 32;

let drawing = false;
let activePointer = null;
let lastCell = null;
let strokeBefore = null;
let saving = false;

const undoStack = [];
const redoStack = [];
const HISTORY_LIMIT = 30;

const symbolImages = new Map();

let savedState = JSON.stringify(cells);

function cellSize() {
    return BASE_SIZE * zoom;
}

function snapshot() {
    return Object.assign(Object.create(null), cells);
}

function isDirty() {
    return JSON.stringify(cells) !== savedState;
}

function updateStatus() {
    $('undo-btn').disabled = undoStack.length === 0;
    $('redo-btn').disabled = redoStack.length === 0;

    $('save-status').textContent = isDirty()
        ? 'Есть несохранённые изменения'
        : 'Нет изменений';

    $('save-status').classList.toggle(
        'unsaved', isDirty()
    );

    if (selection) {
        const count =
            (selection.bottom - selection.top + 1) *
            (selection.right - selection.left + 1);

        $('selection-info').textContent =
            `Выделено ячеек: ${count}`;
    } else {
        $('selection-info').textContent = 'Нет выделения';
    }
}

function remember(before) {
    if (JSON.stringify(before) === JSON.stringify(cells)) {
        return;
    }

    undoStack.push(before);

    if (undoStack.length > HISTORY_LIMIT) {
        undoStack.shift();
    }

    redoStack.length = 0;
    updateStatus();
}

function undo() {
    if (drawing || saving || !undoStack.length) return;

    redoStack.push(snapshot());
    cells = undoStack.pop();

    draw();
    updateStatus();
}

function redo() {
    if (drawing || saving || !redoStack.length) return;

    undoStack.push(snapshot());
    cells = redoStack.pop();

    draw();
    updateStatus();
}

function setTool(value) {
    tool = value;

    document.querySelectorAll('[data-tool]').forEach(btn => {
        btn.classList.toggle(
            'active', btn.dataset.tool === value
        );
    });

    canvas.style.cursor =
        value === 'eraser' ? 'cell' : 'crosshair';
}

// Загрузка иконок из существующей палитры.

document.querySelectorAll('.symbol-btn').forEach(btn => {
    const code = btn.dataset.code;
    const source = btn.querySelector('img');

    if (source) {
        const img = new Image();

        img.onload = draw;
        img.src = source.src;

        symbolImages.set(code, img);
    }

    btn.addEventListener('click', () => {
        selectedCode = code;

        document.querySelectorAll('.symbol-btn').forEach(b => {
            b.classList.remove('active');
        });

        btn.classList.add('active');

        $('selected-symbol').textContent =
            `Выбран символ: ${btn.title}`;

        if (tool !== 'select') {
            setTool('brush');
        }
    });
});

const firstSymbol = document.querySelector('.symbol-btn');

if (firstSymbol) {
    firstSymbol.click();
}

// Отрисовка отдельного символа.

function drawSymbol(context, code, x, y, size) {
    const img = symbolImages.get(code);
    const padding = size * 0.1;
    const available = size - padding * 2;

    if (img && img.complete && img.naturalWidth > 0) {
        const ratio = Math.min(
            available / img.naturalWidth,
            available / img.naturalHeight
        );

        const w = img.naturalWidth * ratio;
        const h = img.naturalHeight * ratio;

        context.drawImage(
            img,
            x + (size - w) / 2,
            y + (size - h) / 2,
            w,
            h
        );
    } else {
        context.fillStyle = '#333333';
        context.font =
            `${Math.max(5, Math.floor(size * 0.45))}px sans-serif`;

        context.textAlign = 'center';
        context.textBaseline = 'middle';

        context.fillText(
            code,
            x + size / 2,
            y + size / 2,
            available
        );
    }
}

// Canvas занимает только видимую область.
// Полная сетка существует виртуально.

function resizeCanvas() {
    const size = cellSize();

    gridSpace.style.width = `${WIDTH * size}px`;
    gridSpace.style.height = `${HEIGHT * size}px`;

    canvas.width = Math.max(
        1,
        Math.min(container.clientWidth, WIDTH * size)
    );

    canvas.height = Math.max(
        1,
        Math.min(container.clientHeight, HEIGHT * size)
    );

    draw();
}

function draw() {
    const size = cellSize();

    const offsetX = container.scrollLeft;
    const offsetY = container.scrollTop;

    const startCol = Math.max(
        0, Math.floor(offsetX / size)
    );

    const startRow = Math.max(
        0, Math.floor(offsetY / size)
    );

    const endCol = Math.min(
        WIDTH,
        Math.ceil((offsetX + canvas.width) / size)
    );

    const endRow = Math.min(
        HEIGHT,
        Math.ceil((offsetY + canvas.height) / size)
    );

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    // Рисуем только видимые линии.

    ctx.strokeStyle = '#dddddd';
    ctx.lineWidth = 1;
    ctx.beginPath();

    for (let c = startCol; c <= endCol; c++) {
        const x = c * size - offsetX;

        ctx.moveTo(x, 0);
        ctx.lineTo(x, canvas.height);
    }

    for (let r = startRow; r <= endRow; r++) {
        const y = r * size - offsetY;

        ctx.moveTo(0, y);
        ctx.lineTo(canvas.width, y);
    }

    ctx.stroke();

    // Рисуем символы только в видимых ячейках.

    for (let r = startRow; r < endRow; r++) {
        for (let c = startCol; c < endCol; c++) {
            const code = cells[`${r}-${c}`];

            if (!code) continue;

            drawSymbol(
                ctx,
                code,
                c * size - offsetX,
                r * size - offsetY,
                size
            );
        }
    }

    // Подсветка выделения.

    if (selection) {
        const x = selection.left * size - offsetX;
        const y = selection.top * size - offsetY;

        const w =
            (selection.right - selection.left + 1) * size;

        const h =
            (selection.bottom - selection.top + 1) * size;

        ctx.fillStyle = 'rgba(107, 143, 113, 0.18)';
        ctx.fillRect(x, y, w, h);

        ctx.strokeStyle = '#6b8f71';
        ctx.lineWidth = 2;

        ctx.setLineDash([5, 3]);
        ctx.strokeRect(x, y, w, h);
        ctx.setLineDash([]);
    }
}

container.addEventListener('scroll', draw);

window.addEventListener('resize', resizeCanvas);

// Определение координат ячейки.

function getCell(event) {
    const rect = canvas.getBoundingClientRect();
    const size = cellSize();

    const x = event.clientX - rect.left +
        container.scrollLeft;

    const y = event.clientY - rect.top +
        container.scrollTop;

    const c = Math.floor(x / size);
    const r = Math.floor(y / size);

    if (r < 0 || c < 0 || r >= HEIGHT || c >= WIDTH) {
        return null;
    }

    return { r, c };
}

function paintCell(r, c) {
    const key = `${r}-${c}`;

    if (tool === 'eraser') {
        delete cells[key];
    } else if (selectedCode) {
        cells[key] = selectedCode;
    }
}

// Заполнение промежуточных ячеек при быстром движении.

function paintLine(from, to) {
    let x = from.c;
    let y = from.r;

    const dx = Math.abs(to.c - x);
    const dy = -Math.abs(to.r - y);

    const sx = x < to.c ? 1 : -1;
    const sy = y < to.r ? 1 : -1;

    let error = dx + dy;

    while (true) {
        paintCell(y, x);

        if (x === to.c && y === to.r) break;

        const e2 = 2 * error;

        if (e2 >= dy) {
            error += dy;
            x += sx;
        }

        if (e2 <= dx) {
            error += dx;
            y += sy;
        }
    }
}

function updateSelection(from, to) {
    selection = {
        top: Math.min(from.r, to.r),
        bottom: Math.max(from.r, to.r),
        left: Math.min(from.c, to.c),
        right: Math.max(from.c, to.c)
    };
}

// Рисование мышью и выделение.

canvas.addEventListener('pointerdown', event => {
    if (saving || drawing || event.button !== 0) return;

    const cell = getCell(event);

    if (!cell) return;

    event.preventDefault();

    drawing = true;
    activePointer = event.pointerId;

    canvas.setPointerCapture(event.pointerId);

    lastCell = cell;

    if (tool === 'select') {
        selectionStart = cell;
        updateSelection(cell, cell);
    } else {
        strokeBefore = snapshot();
        paintCell(cell.r, cell.c);
    }

    draw();
    updateStatus();
});

canvas.addEventListener('pointermove', event => {
    const cell = getCell(event);

    if (!cell) return;

    $('cell-info').textContent =
        `Ряд: ${cell.r + 1}, столбец: ${cell.c + 1}`;

    if (!drawing || event.pointerId !== activePointer) {
        return;
    }

    if (tool === 'select') {
        updateSelection(selectionStart, cell);
    } else {
        paintLine(lastCell, cell);
    }

    lastCell = cell;

    draw();
});

function finishDrawing(event) {
    if (!drawing || event.pointerId !== activePointer) {
        return;
    }

    drawing = false;
    activePointer = null;

    if (strokeBefore) {
        remember(strokeBefore);
    }

    strokeBefore = null;
    lastCell = null;

    draw();
    updateStatus();
}

canvas.addEventListener('pointerup', finishDrawing);
canvas.addEventListener('pointercancel', finishDrawing);
canvas.addEventListener('lostpointercapture', finishDrawing);

document.querySelectorAll('[data-tool]').forEach(btn => {
    btn.addEventListener('click', () => {
        if (!drawing && !saving) {
            setTool(btn.dataset.tool);
        }
    });
});

// Массовое заполнение и очистка выделения.

function fillSelection(erase = false) {
    if (drawing || saving) return;

    if (!selection) {
        alert('Сначала выделите область сетки.');
        return;
    }

    if (!erase && !selectedCode) {
        alert('Выберите символ.');
        return;
    }

    const count =
        (selection.bottom - selection.top + 1) *
        (selection.right - selection.left + 1);

    if (count > 100000 && !confirm(
        `Изменить ${count} ячеек? Это может занять время.`
    )) {
        return;
    }

    const before = snapshot();

    for (let r = selection.top; r <= selection.bottom; r++) {
        for (let c = selection.left; c <= selection.right; c++) {
            const key = `${r}-${c}`;

            if (erase) {
                delete cells[key];
            } else {
                cells[key] = selectedCode;
            }
        }
    }

    remember(before);
    draw();
    updateStatus();
}

$('fill-selection').onclick = () => fillSelection(false);

$('erase-selection').onclick = () => fillSelection(true);

$('clear-selection').onclick = () => {
    if (drawing || saving) return;

    selection = null;

    draw();
    updateStatus();
};

$('clear-all').onclick = () => {
    if (drawing || saving) return;

    if (!confirm('Очистить всю схему?')) return;

    const before = snapshot();

    cells = Object.create(null);

    remember(before);
    draw();
    updateStatus();
};

// Зеркальное отражение выделения или всей схемы.

function mirror(horizontal) {
    if (drawing || saving) return;

    const before = snapshot();

    const area = selection || {
        top: 0,
        bottom: HEIGHT - 1,
        left: 0,
        right: WIDTH - 1
    };

    const result = Object.create(null);

    for (const [key, code] of Object.entries(cells)) {
        let [r, c] = key.split('-').map(Number);

        const inside =
            r >= area.top && r <= area.bottom &&
            c >= area.left && c <= area.right;

        if (inside) {
            if (horizontal) {
                c = area.left + area.right - c;
            } else {
                r = area.top + area.bottom - r;
            }
        }

        result[`${r}-${c}`] = code;
    }

    cells = result;

    remember(before);
    draw();
    updateStatus();
}

$('mirror-horizontal').onclick = () => mirror(true);
$('mirror-vertical').onclick = () => mirror(false);

$('undo-btn').onclick = undo;
$('redo-btn').onclick = redo;

// Масштабирование.

function changeZoom(value) {
    if (drawing || saving) return;

    const oldSize = cellSize();

    const col = container.scrollLeft / oldSize;
    const row = container.scrollTop / oldSize;

    zoom = Math.max(0.25, Math.min(3, value));

    $('zoom-level').textContent =
        `${Math.round(zoom * 100)}%`;

    resizeCanvas();

    container.scrollLeft = col * cellSize();
    container.scrollTop = row * cellSize();

    draw();
}

$('zoom-in').onclick = () => changeZoom(zoom + 0.25);
$('zoom-out').onclick = () => changeZoom(zoom - 0.25);
$('zoom-reset').onclick = () => changeZoom(1);

// Предпросмотр без сохранения в базу.

$('preview-btn').onclick = () => {
    const preview = $('preview-canvas');
    const context = preview.getContext('2d');

    const size = Math.min(
        32,
        1600 / Math.max(WIDTH, HEIGHT)
    );

    preview.width = Math.max(1, Math.round(WIDTH * size));
    preview.height = Math.max(1, Math.round(HEIGHT * size));

    context.fillStyle = '#ffffff';

    context.fillRect(
        0, 0, preview.width, preview.height
    );

    if (size >= 3) {
        context.strokeStyle = '#dddddd';
        context.beginPath();

        for (let c = 0; c <= WIDTH; c++) {
            context.moveTo(c * size, 0);
            context.lineTo(c * size, preview.height);
        }

        for (let r = 0; r <= HEIGHT; r++) {
            context.moveTo(0, r * size);
            context.lineTo(preview.width, r * size);
        }

        context.stroke();
    }

    for (const [key, code] of Object.entries(cells)) {
        const [r, c] = key.split('-').map(Number);

        drawSymbol(
            context, code,
            c * size, r * size, size
        );
    }

    $('preview-dialog').showModal();
};

$('close-preview').onclick = () => {
    $('preview-dialog').close();
};

// Сохранение JSON через существующую функцию Django.

async function save() {
    if (saving || drawing) return;

    saving = true;

    const button = $('save-btn');

    button.disabled = true;
    button.textContent = 'Сохранение...';

    $('editor-message').textContent = '';

    try {
        const csrfToken = editor.querySelector(
            '[name=csrfmiddlewaretoken]'
        ).value;

        const response = await fetch(window.location.href, {
            method: 'POST',

            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },

            body: JSON.stringify({
                grid_data: { cells }
            })
        });

        const data = await response.json();

        if (!response.ok || data.status !== 'ok') {
            throw new Error(
                data.message || 'Ошибка сохранения.'
            );
        }

        savedState = JSON.stringify(cells);

        updateStatus();

        window.location.href = editor.dataset.detailUrl;

    } catch (error) {
        $('editor-message').textContent =
            `Не удалось сохранить: ${error.message}`;

    } finally {
        saving = false;
        button.disabled = false;
        button.textContent = 'Сохранить схему';
    }
}

$('save-btn').onclick = save;

// Предупреждение при выходе без сохранения.

window.addEventListener('beforeunload', event => {
    if (isDirty()) {
        event.preventDefault();
        event.returnValue = '';
    }
});

// Горячие клавиши.

document.addEventListener('keydown', event => {
    if (event.target.matches(
        'input, textarea, select, [contenteditable]'
    )) return;

    if (event.ctrlKey || event.metaKey) {
        const key = event.key.toLowerCase();

        if (key === 'z') {
            event.preventDefault();

            if (event.shiftKey) {
                redo();
            } else {
                undo();
            }
        }

        if (key === 'y') {
            event.preventDefault();
            redo();
        }

        if (key === 's') {
            event.preventDefault();
            save();
        }
    }

    if (event.key === 'Escape') {
        selection = null;
        draw();
        updateStatus();
    }

    if (event.key === 'Delete' && selection) {
        event.preventDefault();
        fillSelection(true);
    }
});

// Запуск редактора.

resizeCanvas();
updateStatus();
