from dataclasses import dataclass
import math
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import numpy as np
from PIL import Image

MM = 1e-3


@dataclass
class Params:
    W: float = 5000.0
    H: float = 4000.0
    Wres: int = 500
    Hres: int = 400
    zO: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 1.0
    xC: float = 0.0
    yC: float = 0.0
    zC: float = 4000.0
    R: float = 1000.0
    xL1: float = -3000.0
    yL1: float = 0.0
    zL1: float = 4000.0
    I01: float = 1000.0
    xL2: float = 3000.0
    yL2: float = 0.0
    zL2: float = 4000.0
    I02: float = 1000.0
    kd: float = 0.4
    ks: float = 0.4
    shininess: float = 80.0


LIMITS = {
    'W': (100, 10000),
    'H': (100, 10000),
    'Wres': (200, 800),
    'Hres': (200, 800),
    'zO': (-30000, 30000),
    'xC': (-10000, 10000),
    'yC': (-10000, 10000),
    'zC': (100, 10000),
    'xL1': (-10000, 10000),
    'yL1': (-10000, 10000),
    'zL1': (100, 10000),
    'I01': (0.01, 10000),
    'xL2': (-10000, 10000),
    'yL2': (-10000, 10000),
    'zL2': (100, 10000),
    'I02': (0.01, 10000),
    'kd': (0, 1),
    'ks': (0, 2),
    'shininess': (1, 500),
}


def square_pixel(p):
    a = max(p.W / p.Wres, p.H / p.Hres)
    return a, p.Wres * a, p.Hres * a


def camera_basis(p):
    forward = np.array([p.vx, p.vy, p.vz], float)
    forward /= np.linalg.norm(forward)
    world_up = np.array([0., 1., 0.])
    if abs(np.dot(forward, world_up)) > 0.999:
        world_up = np.array([1., 0., 0.])
    right = np.cross(forward, world_up)
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    up /= np.linalg.norm(up)
    return forward, right, up


def silhouette_on_screen(O, C, R, forward, right, up):
    rel = C - O
    d = float(np.linalg.norm(rel))
    ax = rel / d
    ref = np.array([0., 1., 0.])
    if abs(np.dot(ax, ref)) > 0.999:
        ref = np.array([1., 0., 0.])
    e1 = np.cross(ref, ax)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)

    # окружность касания конуса лучей со сферой
    Q = O + ax * (d * d - R * R) / d
    rho = R * math.sqrt(d * d - R * R) / d
    ang = np.linspace(0.0, 2.0 * math.pi, 720, endpoint=False)
    T = Q + rho * (np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2)

    dirs = T - O
    den = dirs @ forward
    if np.any(den <= 1e-12):
        return None
    t = float(np.dot(rel, forward)) / den
    P = O + t[:, None] * dirs - C
    return float(np.abs(P @ right).max()), float(np.abs(P @ up).max())


def validate(p):
    errors = []
    for k, (lo, hi) in LIMITS.items():
        v = getattr(p, k)
        if not lo <= v <= hi:
            errors.append(f'{k} = {v:g}: допустимо [{lo:g}; {hi:g}]')
    for lx, ly, lz in [(p.xL1, p.yL1, p.zL1), (p.xL2, p.yL2, p.zL2)]:
        if np.linalg.norm([lx - p.xC, ly - p.yC, lz - p.zC]) <= p.R:
            errors.append('Источник света находится внутри сферы')
    if p.R <= 0:
        errors.append('Радиус сферы R должен быть больше нуля')
    if np.linalg.norm([p.vx, p.vy, p.vz]) < 1e-12:
        errors.append('Направление наблюдения не может быть нулевым')
    if not errors:
        forward, right, up = camera_basis(p)
        O = np.array([0., 0., p.zO])
        C = np.array([p.xC, p.yC, p.zC])
        rel = C - O
        if np.linalg.norm(rel) <= p.R:
            errors.append('Наблюдатель находится внутри сферы')
        elif np.dot(rel, forward) <= 0:
            errors.append(
                'Экран (плоскость через центр сферы) находится позади '
                'наблюдателя: измените направление наблюдения'
            )
        else:
            a, we, he = square_pixel(p)
            ext = silhouette_on_screen(O, C, p.R, forward, right, up)
            if ext is None:
                errors.append(
                    'Сфера слишком близко к наблюдателю: её проекция '
                    'не помещается на экран'
                )
            elif ext[0] > we / 2 or ext[1] > he / 2:
                errors.append(
                    'Сфера целиком не помещается в область экрана; '
                    'измените W/H или координаты центра'
                )
    return errors


def compute(p):
    err = validate(p)
    if err:
        raise ValueError('\n'.join(err))

    a, we, he = square_pixel(p)

    O = np.array([0., 0., p.zO]) * MM
    C = np.array([p.xC, p.yC, p.zC]) * MM
    R = p.R * MM
    forward, right, up = camera_basis(p)

    # центр экрана совпадает с центром сферы.
    xs = (-we / 2 + (np.arange(p.Wres) + 0.5) * a) * MM
    ys = (he / 2 - (np.arange(p.Hres) + 0.5) * a) * MM
    U, V = np.meshgrid(xs, ys)

    screen = (
        C[None, None, :]
        + U[:, :, None] * right
        + V[:, :, None] * up
    )

    D = screen - O
    D /= np.linalg.norm(D, axis=2, keepdims=True)

    # пересечение луча и сферы
    oc = O - C
    b = np.sum(D * oc, axis=2)
    disc = b * b - (np.dot(oc, oc) - R * R)
    hit = disc >= 0
    root = np.sqrt(np.maximum(disc, 0))
    t = -b - root
    t2 = -b + root
    t = np.where(t > 1e-9, t, t2)
    hit &= t > 1e-9

    P = O + t[:, :, None] * D

    N = P - C
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-15)

    Vdir = O - P
    Vdir /= np.maximum(np.linalg.norm(Vdir, axis=2, keepdims=True), 1e-15)

    Lout = np.zeros((p.Hres, p.Wres), dtype=float)

    sources = [
        (p.xL1, p.yL1, p.zL1, p.I01),
        (p.xL2, p.yL2, p.zL2, p.I02),
    ]

    for lx, ly, lz, I0 in sources:
        Lpos = np.array([lx, ly, lz]) * MM

        to_light = Lpos - P
        dist = np.linalg.norm(to_light, axis=2)
        Ldir = to_light / np.maximum(dist[:, :, None], 1e-15)

        axis = C - Lpos
        axis /= np.linalg.norm(axis)

        cos_emit = np.maximum(np.sum((-Ldir) * axis, axis=2), 0.0)
        ndotl = np.maximum(np.sum(N * Ldir, axis=2), 0.0)

        Hvec = Ldir + Vdir
        Hvec /= np.maximum(
            np.linalg.norm(Hvec, axis=2, keepdims=True), 1e-15
        )
        ndoth = np.maximum(np.sum(N * Hvec, axis=2), 0.0)

        spec = np.where(ndotl > 0, ndoth ** p.shininess, 0.0)

        irradiance = I0 * cos_emit * ndotl / np.maximum(dist * dist, 1e-20)
        Lout += irradiance * (p.kd / math.pi + p.ks * spec)

    Lout = np.where(hit, Lout, 0.0)
    vals = Lout[hit]

    if vals.size == 0:
        raise ValueError(
            'Сфера не пересекается лучами экрана. '
            'Проверьте положение камеры и направление наблюдения.'
        )

    maximum = float(vals.max())
    minimum = float(vals.min())

    image = np.zeros(Lout.shape, dtype=np.uint8)
    if maximum > 0:
        image[hit] = np.clip(
            np.rint(Lout[hit] / maximum * 255), 0, 255
        ).astype(np.uint8)

    return {
        'image': image,
        'L': Lout,
        'mask': hit,
        'maximum': maximum,
        'minimum': minimum,
        'count': int(hit.sum()),
        'pixel': a,
        'W_eff': we,
        'H_eff': he,
        'distance': float(np.dot(C - O, forward)) / MM,
        'O': O,
        'C': C,
        'R': R,
    }


def save_image(res, path):
    Image.fromarray(res['image'], mode='L').save(path)


def sample_points(p):
    C = np.array([p.xC, p.yC, p.zC], float)
    R = p.R
    O = np.array([0., 0., p.zO])
    n0 = O - C
    n0 /= np.linalg.norm(n0)
    ref = np.array([0., 1., 0.])
    if abs(np.dot(n0, ref)) > 0.999:
        ref = np.array([1., 0., 0.])
    tangent = np.cross(ref, n0)
    tangent /= np.linalg.norm(tangent)
    bitangent = np.cross(n0, tangent)
    n_t = (n0 + 0.45 * tangent) / np.linalg.norm(n0 + 0.45 * tangent)
    n_b = (n0 + 0.45 * bitangent) / np.linalg.norm(n0 + 0.45 * bitangent)
    normals = [n0, n_t, n_b]
    return [C + R * n for n in normals]


def brightness_at(P, p):
    C = np.array([p.xC, p.yC, p.zC]) * MM
    P = np.asarray(P) * MM
    N = P - C
    N /= np.linalg.norm(N)
    O = np.array([0., 0., p.zO]) * MM
    V = O - P
    V /= np.linalg.norm(V)
    total = 0.0
    for lx, ly, lz, I0 in [
        (p.xL1, p.yL1, p.zL1, p.I01),
        (p.xL2, p.yL2, p.zL2, p.I02),
    ]:
        LP = np.array([lx, ly, lz]) * MM
        q = LP - P
        d = np.linalg.norm(q)
        L = q / d
        axis = C - LP
        axis /= np.linalg.norm(axis)
        ce = max(float(np.dot(-L, axis)), 0)
        nl = max(float(np.dot(N, L)), 0)
        H = L + V
        H /= np.linalg.norm(H)
        nh = max(float(np.dot(N, H)), 0)
        spec = p.ks * (nh ** p.shininess if nl > 0 else 0)
        total += I0 * ce * nl / max(d * d, 1e-20) * (p.kd / math.pi + spec)
    return total


BG = '#000000'
FIELD = '#151515'
FG = '#e8e8e8'
EDGE = '#555555'


def run_gui(p0=Params()):
    root = tk.Tk()
    root.title('ЛР №2 — Яркость на сфере (Блинн–Фонг)')
    root.geometry('1180x760')
    root.configure(bg=BG)

    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background=BG, foreground=FG, fieldbackground=FIELD)
    style.configure('TFrame', background=BG)
    style.configure('TLabel', background=BG, foreground=FG)
    style.configure(
        'TEntry', fieldbackground=FIELD, foreground=FG, insertcolor=FG
    )
    style.configure('TButton', background='#292929', foreground=FG, padding=5)
    style.configure('TLabelframe', background=BG, foreground=FG)
    style.configure('TLabelframe.Label', background=BG, foreground=FG)

    controls = ttk.Frame(root, padding=6)
    controls.pack(side='left', fill='y')
    param_cols = ttk.Frame(controls)
    param_cols.pack(fill='x')
    col1 = ttk.Frame(param_cols)
    col1.grid(row=0, column=0, sticky='n')
    col2 = ttk.Frame(param_cols)
    col2.grid(row=0, column=1, sticky='n', padx=(6, 0))

    canvas_frame = ttk.Frame(root, padding=5)
    canvas_frame.pack(side='right', fill='both', expand=True)

    fields = [
        ('Экран', [
            ('W', 'Ширина W, мм'),
            ('H', 'Высота H, мм'),
            ('Wres', 'Wres, пикс.'),
            ('Hres', 'Hres, пикс.'),
        ]),
        ('Наблюдатель и направление', [
            ('zO', 'zO, мм'),
            ('vx', 'vx'),
            ('vy', 'vy'),
            ('vz', 'vz'),
        ]),
        ('Сфера', [
            ('xC', 'xC, мм'),
            ('yC', 'yC, мм'),
            ('zC', 'zC, мм'),
            ('R', 'Радиус R, мм'),
        ]),
        ('Источник 1', [
            ('xL1', 'xL1, мм'),
            ('yL1', 'yL1, мм'),
            ('zL1', 'zL1, мм'),
            ('I01', 'I01, Вт/ср'),
        ]),
        ('Источник 2', [
            ('xL2', 'xL2, мм'),
            ('yL2', 'yL2, мм'),
            ('zL2', 'zL2, мм'),
            ('I02', 'I02, Вт/ср'),
        ]),
        ('Блинн–Фонг', [
            ('kd', 'kd — диффузная доля'),
            ('ks', 'ks — зеркальная доля'),
            ('shininess', 'n — степень блеска'),
        ]),
    ]
    vars_ = {}
    column_groups = [fields[:3], fields[3:]]
    for col, groups in zip((col1, col2), column_groups):
        row = 0
        for section, items in groups:
            box = ttk.LabelFrame(col, text=section, padding=4)
            box.grid(row=row, column=0, sticky='ew', pady=2)
            row += 1
            for idx, (key, label) in enumerate(items):
                ttk.Label(box, text=label, width=19).grid(
                    row=idx, column=0, sticky='w'
                )
                var = tk.StringVar(value=str(getattr(p0, key)))
                vars_[key] = var
                ttk.Entry(box, textvariable=var, width=9).grid(
                    row=idx, column=1, padx=2, pady=1
                )

    info = tk.StringVar(value='Введите параметры и нажмите «Рассчитать».')
    ttk.Label(
        controls, textvariable=info, wraplength=450, justify='left'
    ).pack(fill='x', pady=4)

    result_text = tk.StringVar(value='')
    ttk.Label(
        controls, textvariable=result_text, wraplength=450, justify='left'
    ).pack(fill='x', pady=3)

    buttons = ttk.Frame(controls)
    buttons.pack(fill='x', pady=2)
    state = {'p': None, 'res': None}

    try:
        import matplotlib
        matplotlib.use('TkAgg')
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

        fig = Figure(figsize=(6, 5), dpi=90, facecolor=BG)
        ax = fig.add_subplot(111)
        ax.set_facecolor(BG)
        ax.tick_params(colors=FG)
        ax.xaxis.label.set_color(FG)
        ax.yaxis.label.set_color(FG)
        ax.title.set_color(FG)
        chart = FigureCanvasTkAgg(fig, master=canvas_frame)
        chart.get_tk_widget().pack(fill='both', expand=True)
    except Exception as e:
        messagebox.showerror(
            'Ошибка',
            'Для графического вывода нужен matplotlib: ' + str(e)
        )
        root.destroy()
        return

    def read():
        d = {}
        for k, v in vars_.items():
            s = v.get().strip().replace(',', '.')
            try:
                d[k] = float(s)
            except ValueError:
                raise ValueError(
                    f'{k}: значение «{s}» не является числом'
                )
        for k in ('Wres', 'Hres'):
            d[k] = int(round(d[k]))
        return Params(**d)

    def calc():
        try:
            p = read()
            res = compute(p)
        except Exception as e:
            messagebox.showerror('Ошибка расчёта', str(e))
            return
        state.update(p=p, res=res)
        ax.clear()
        ax.set_facecolor(BG)
        extent = (
            -res['W_eff'] / 2, res['W_eff'] / 2,
            -res['H_eff'] / 2, res['H_eff'] / 2,
        )
        ax.imshow(
            res['image'], cmap='gray', vmin=0, vmax=255,
            extent=extent, origin='upper', interpolation='nearest',
        )
        ax.set_title(
            f'Распределение яркости на сфере — {p.Wres}×{p.Hres}',
            color=FG,
        )
        ax.set_xlabel('Координата экрана, мм', color=FG)
        ax.set_ylabel('Координата экрана, мм', color=FG)
        ax.tick_params(colors=FG)
        fig.tight_layout()
        chart.draw()
        pts = sample_points(p)
        lines = ['Яркость в трёх точках поверхности, Вт/(м²·ср):']
        for i, q in enumerate(pts, 1):
            lines.append(
                f'  Точка {i} ({q[0]:.1f}; {q[1]:.1f}; {q[2]:.1f}) мм: '
                f'{brightness_at(q, p):.6g}'
            )
        lines += [
            f"Минимум по видимой сфере: {res['minimum']:.6g}",
            f"Максимум по видимой сфере: {res['maximum']:.6g}",
            f"Пикселей сферы: {res['count']}",
        ]
        result_text.set('\n'.join(lines))
        info.set(
            f"Квадратный пиксель: {res['pixel']:.4g} мм. "
            f"Фактический экран: {res['W_eff']:.4g} × "
            f"{res['H_eff']:.4g} мм. "
            f"Расстояние до экрана: {res['distance']:.5g} мм."
        )

    def save():
        if state['res'] is None:
            calc()
        if state['res'] is None:
            return
        path = filedialog.asksaveasfilename(
            defaultextension='.png',
            initialfile='sphere_brightness.png',
            filetypes=[
                ('PNG', '*.png'), ('BMP', '*.bmp'), ('TIFF', '*.tif')
            ],
        )
        if path:
            save_image(state['res'], path)
            messagebox.showinfo(
                'Сохранено', 'Изображение записано:\n' + path
            )

    def report():
        if state['res'] is None:
            calc()
        if state['res'] is None:
            return
        p = state['p']
        res = state['res']
        pts = sample_points(p)
        text = [
            'ЛР №2. Расчёт яркости на сфере',
            '',
            f'Экран: {p.W}×{p.H} мм, разрешение {p.Wres}×{p.Hres}',
            f'Наблюдатель: (0; 0; {p.zO}) мм, направление '
            f'({p.vx}; {p.vy}; {p.vz})',
            f"Экран проходит через центр сферы, расстояние до него "
            f"{res['distance']:.6g} мм",
            f'Сфера: центр ({p.xC}; {p.yC}; {p.zC}) мм, R={p.R} мм',
            'Источники:',
        ]
        text += [
            f'  L1=({p.xL1}; {p.yL1}; {p.zL1}), I01={p.I01}',
            f'  L2=({p.xL2}; {p.yL2}; {p.zL2}), I02={p.I02}',
            f'Блинн–Фонг: kd={p.kd}, ks={p.ks}, n={p.shininess}',
            '',
            'Яркость в трёх точках, Вт/(м²·ср):',
        ]
        for i, q in enumerate(pts, 1):
            text.append(
                f'  {i}. ({q[0]:.3f}; {q[1]:.3f}; {q[2]:.3f}) мм: '
                f'{brightness_at(q, p):.10g}'
            )
        text += [
            '',
            f"Минимум по видимым пикселям: {res['minimum']:.10g}",
            f"Максимум по видимым пикселям: {res['maximum']:.10g}",
        ]
        path = filedialog.asksaveasfilename(
            defaultextension='.txt',
            initialfile='sphere_values.txt',
            filetypes=[('Текст', '*.txt')],
        )
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(text))
            messagebox.showinfo(
                'Сохранено', 'Расчётные значения записаны:\n' + path
            )

    ttk.Button(buttons, text='Рассчитать', command=calc).pack(
        fill='x', pady=2
    )
    ttk.Button(
        buttons, text='Сохранить изображение…', command=save
    ).pack(fill='x', pady=2)
    ttk.Button(
        buttons, text='Сохранить расчётные значения…', command=report
    ).pack(fill='x', pady=2)

    calc()
    root.mainloop()


if __name__ == '__main__':
    run_gui()