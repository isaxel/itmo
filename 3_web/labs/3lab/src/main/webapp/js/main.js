'use strict';

const X_MIN = -4, X_MAX = 4;
const Y_MIN = -3, Y_MAX = 5;
const Y_RE = /^-?\d{1,12}([.,]\d{1,14})?$/;

const form = document.getElementById('pointForm');
const yInput = document.getElementById('yInput');
const xError = document.getElementById('xError');
const yError = document.getElementById('yError');
const rError = document.getElementById('rError');
const graphError = document.getElementById('graphError');
const xBoxes = document.querySelectorAll('input[name="x"]');
const rBoxes = document.querySelectorAll('input[name="r"]');
const canvas = document.getElementById('graph');
const ctx = canvas.getContext('2d');


function makeExclusive(boxes, onChange) {
    boxes.forEach(box => box.addEventListener('change', () => {
        if (box.checked) {
            boxes.forEach(other => { if (other !== box) other.checked = false; });
        }
        onChange();
    }));
}

function selected(boxes) {
    const c = Array.from(boxes).filter(b => b.checked);
    return c.length === 1 ? c[0].value : null;
}


function validateX() {
    const v = selected(xBoxes);
    return v === null ? { ok: false, message: 'Выберите X' } : { ok: true, value: v };
}

function validateY() {
    const raw = yInput.value.trim();
    if (raw === '') return { ok: false, message: 'Введите Y' };
    if (!Y_RE.test(raw)) return { ok: false, message: 'Y должен быть числом' };
    const v = Number(raw.replace(',', '.'));
    if (!(v >= Y_MIN && v <= Y_MAX)) {
        return { ok: false, message: `Y должен быть в диапазоне ${Y_MIN} … ${Y_MAX}` };
    }
    return { ok: true, value: raw.replace(',', '.') };
}

function validateR() {
    const v = selected(rBoxes);
    return v === null ? { ok: false, message: 'Выберите R' } : { ok: true, value: Number(v) };
}

function showError(el, check, input) {
    el.textContent = check.ok ? '' : check.message;
    if (input) input.classList.toggle('formInputInvalid', !check.ok);
}

yInput.addEventListener('input', () => {
    const cleaned = yInput.value.replace(/[^0-9.,-]/g, '');
    if (cleaned !== yInput.value) yInput.value = cleaned;
    if (yInput.value.trim() !== '') showError(yError, validateY(), yInput);
    else { yError.textContent = ''; yInput.classList.remove('formInputInvalid'); }
});

makeExclusive(xBoxes, () => { if (selected(xBoxes) !== null) xError.textContent = ''; });
makeExclusive(rBoxes, () => {
    if (selected(rBoxes) !== null) rError.textContent = '';
    graphError.textContent = '';
    drawGraph();
});

form.addEventListener('submit', (event) => {
    const x = validateX(), y = validateY(), r = validateR();
    showError(xError, x);
    showError(yError, y, yInput);
    showError(rError, r);
    if (!(x.ok && y.ok && r.ok)) {
        event.preventDefault();
        return;
    }
    yInput.value = y.value; // запятая -> точка
});


const SIZE = canvas.width;
const CENTER = SIZE / 2;
const R_PX_MAX = 150;
const EDGE = 20;
let R_PX = R_PX_MAX;
let currentR = null;

const HIT_COLOR = '#a8ff3e';
const MISS_COLOR = '#ff3b3b';

function updateScale(r) {
    let maxK = 1.15;
    if (r !== null) {
        for (const p of window.POINTS) {
            if (p.r !== r) continue;
            maxK = Math.max(maxK, Math.abs(p.x) / r, Math.abs(p.y) / r);
        }
    }
    R_PX = Math.min(R_PX_MAX, (CENTER - EDGE) / maxK);
}

function drawGraph() {
    const rc = validateR();
    currentR = rc.ok ? rc.value : null;
    updateScale(currentR);

    ctx.clearRect(0, 0, SIZE, SIZE);
    ctx.fillStyle = '#101d13';
    ctx.fillRect(0, 0, SIZE, SIZE);

    ctx.fillStyle = '#2fb57a';

    // прямоугольник
    ctx.fillRect(CENTER - R_PX, CENTER - R_PX, R_PX, R_PX);

    // треугольник
    ctx.beginPath();
    ctx.moveTo(CENTER, CENTER);
    ctx.lineTo(CENTER + R_PX, CENTER);
    ctx.lineTo(CENTER, CENTER - R_PX / 2);
    ctx.closePath();
    ctx.fill();

    // круг
    ctx.beginPath();
    ctx.moveTo(CENTER, CENTER);
    ctx.arc(CENTER, CENTER, R_PX / 2, Math.PI / 2, Math.PI, false);
    ctx.closePath();
    ctx.fill();

    // оси
    ctx.strokeStyle = '#d5dde6';
    ctx.fillStyle = '#d5dde6';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(10, CENTER);
    ctx.lineTo(SIZE - 10, CENTER);
    ctx.moveTo(CENTER, SIZE - 10);
    ctx.lineTo(CENTER, 10);
    ctx.stroke();

    ctx.beginPath();
    ctx.moveTo(SIZE - 10, CENTER);
    ctx.lineTo(SIZE - 20, CENTER - 5);
    ctx.lineTo(SIZE - 20, CENTER + 5);
    ctx.closePath();
    ctx.moveTo(CENTER, 10);
    ctx.lineTo(CENTER - 5, 20);
    ctx.lineTo(CENTER + 5, 20);
    ctx.closePath();
    ctx.fill();

    ctx.font = '14px Arial';
    ctx.fillText('x', SIZE - 18, CENTER - 10);
    ctx.fillText('y', CENTER + 10, 20);

    // отметки
    const marks = [
        { k: -1, label: '-R' },
        { k: -0.5, label: '-R/2' },
        { k: 0.5, label: 'R/2' },
        { k: 1, label: 'R' }
    ];
    ctx.font = '13px Arial';
    for (const { k, label } of marks) {
        if (R_PX < 60 && Math.abs(k) === 0.5) continue;
        const px = CENTER + k * R_PX;
        const py = CENTER - k * R_PX;

        ctx.beginPath();
        ctx.moveTo(px, CENTER - 4);
        ctx.lineTo(px, CENTER + 4);
        ctx.moveTo(CENTER - 4, py);
        ctx.lineTo(CENTER + 4, py);
        ctx.stroke();

        ctx.textAlign = 'center';
        ctx.fillText(label, px, CENTER - 10);
        ctx.textAlign = 'left';
        ctx.fillText(label, CENTER + 8, py + 4);
    }
    ctx.textAlign = 'left';

    drawPoints();
}

function drawPoints() {
    if (currentR === null) return;
    for (const p of window.POINTS) {
        if (p.r !== currentR) continue;
        const px = CENTER + (p.x / currentR) * R_PX;
        const py = CENTER - (p.y / currentR) * R_PX;
        const color = p.hit ? HIT_COLOR : MISS_COLOR;
        ctx.beginPath();
        ctx.arc(px, py, 4, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.fill();
        ctx.lineWidth = 2;
        ctx.strokeStyle = color;
        ctx.stroke();
        ctx.lineWidth = 1;
    }
}


canvas.addEventListener('click', async (event) => {
    graphError.textContent = '';
    const rc = validateR();
    if (!rc.ok) {
        graphError.textContent = 'Невозможно определить координаты: сначала выберите R';
        return;
    }

    const rect = canvas.getBoundingClientRect();
    const scale = SIZE / rect.width; // canvas может быть уменьшен CSS
    const mx = (event.clientX - rect.left) * scale;
    const my = (event.clientY - rect.top) * scale;
    const x = ((mx - CENTER) / R_PX) * rc.value;
    const y = ((CENTER - my) / R_PX) * rc.value;

    if (x < X_MIN || x > X_MAX || y < Y_MIN || y > Y_MAX) {
        graphError.textContent =
            `Точка вне допустимого диапазона (X: ${X_MIN} … ${X_MAX}, Y: ${Y_MIN} … ${Y_MAX})`;
        return;
    }

    const params = new URLSearchParams({ x: x.toFixed(3), y: y.toFixed(3), r: String(rc.value) });

    window.location.href = `${window.CONTROLLER_URL}?${params}`;
});

drawGraph();