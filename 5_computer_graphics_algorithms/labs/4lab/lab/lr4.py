from __future__ import annotations
# сделать по y нормированию
import argparse
import csv
import tkinter as tk
from dataclasses import dataclass
from functools import lru_cache
from math import floor, hypot, pi
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import numpy as np
from matplotlib.figure import Figure
from PIL import Image, ImageTk
from scipy.optimize import linprog, minimize


WAVELENGTHS = np.arange(380, 781, 10)
WEIGHTS = np.full(WAVELENGTHS.size, 10.0)
WEIGHTS[[0, -1]] = 5.0

# CIE RGB 1931. Для монитора используется отдельное преобразование в sRGB.
CIE_RGB_TO_XYZ = np.array([
    [0.49000, 0.31000, 0.20000],
    [0.17697, 0.81240, 0.01063],
    [0.00000, 0.01000, 0.99000],
]) / 0.17697
XYZ_TO_CIE_RGB = np.linalg.inv(CIE_RGB_TO_XYZ)

XYZ_TO_SRGB = np.array([
    [3.2404542, -1.5371385, -0.4985314],
    [-0.9692660, 1.8760108, 0.0415560],
    [0.0556434, -0.2040259, 1.0572252],
])
CIE_RGB_TO_SRGB = XYZ_TO_SRGB @ CIE_RGB_TO_XYZ

D65 = np.array([
    49.9755, 54.6482, 82.7549, 91.4860, 93.4318, 86.6823, 104.865, 117.008,
    117.812, 114.861, 115.923, 108.811, 109.354, 107.802, 104.790, 107.689,
    104.405, 104.046, 100.000, 96.3342, 95.7880, 88.6856, 90.0062, 89.5991,
    87.6987, 83.2886, 83.6992, 80.0268, 80.2146, 82.2778, 78.2842, 69.7213,
    71.6091, 74.3490, 61.6040, 69.8856, 75.0870, 63.5927, 46.4182, 66.8054,
    63.3828,
])

# Значения из таблицы CIE на сетке 380–780 нм с шагом 10 нм.
CIE_XYZ = np.array([
    (0.0014, 0, 0.0065),
    (0.0042, 0.0001, 0.0201),
    (0.0143, 0.0004, 0.0679),
    (0.0435, 0.0012, 0.2074),
    (0.1344, 0.004, 0.6456),
    (0.2839, 0.0116, 1.3856),
    (0.3483, 0.023, 1.7471),
    (0.3362, 0.038, 1.7721),
    (0.2908, 0.06, 1.6692),
    (0.1954, 0.091, 1.2876),
    (0.0956, 0.139, 0.813),
    (0.032, 0.208, 0.4652),
    (0.0049, 0.323, 0.272),
    (0.0093, 0.503, 0.1582),
    (0.0633, 0.71, 0.0782),
    (0.1655, 0.862, 0.0422),
    (0.2904, 0.954, 0.0203),
    (0.4334, 0.995, 0.0087),
    (0.5945, 0.995, 0.0039),
    (0.7621, 0.952, 0.0021),
    (0.9163, 0.87, 0.0017),
    (1.0263, 0.757, 0.0011),
    (1.0622, 0.631, 0.0008),
    (1.0026, 0.503, 0.0003),
    (0.8544, 0.381, 0.0002),
    (0.6424, 0.265, 0),
    (0.4479, 0.175, 0),
    (0.2835, 0.107, 0),
    (0.1649, 0.061, 0),
    (0.0874, 0.032, 0),
    (0.0468, 0.017, 0),
    (0.0227, 0.0082, 0),
    (0.0114, 0.0041, 0),
    (0.0058, 0.0021, 0),
    (0.0029, 0.001, 0),
    (0.0014, 0.0005, 0),
    (0.0007, 0.0002, 0),
    (0.0003, 0.0001, 0),
    (0.0002, 0.0001, 0),
    (0.0001, 0, 0),
    (0, 0, 0),
])

XYZ_WEIGHTS = WEIGHTS[:, None] * CIE_XYZ
RGB_WEIGHTS = XYZ_WEIGHTS @ XYZ_TO_CIE_RGB.T
WHITE_SPD = D65 / (D65 @ WEIGHTS)
WHITE_RGB = WHITE_SPD @ RGB_WEIGHTS
WHITE_REFLECTANCE = np.ones_like(D65)
SECOND_DIFFERENCE = np.diff(np.eye(len(WAVELENGTHS)), n=2, axis=0)
SMOOTHNESS = SECOND_DIFFERENCE.T @ SECOND_DIFFERENCE + 0.001 * np.eye(len(WAVELENGTHS))
IMAGE_LABELS = ("image_A · ЛР 4", "image_1 · ЛР 3, спектры", "image_2 · ЛР 3, RGB")
MAX_RESOLUTION = 800


def gaussian(peak: float, spread: float) -> np.ndarray:
    return np.exp(-0.5 * ((WAVELENGTHS - peak) / spread) ** 2)


LR3_REFLECTANCE = 0.11 + 0.58 * gaussian(565, 47) + 0.20 * gaussian(465, 24)


@dataclass(frozen=True)
class Source:
    position: tuple[float, float, float]
    direction: tuple[float, float, float] | None
    intensity: float
    rgb: tuple[float, float, float]
    reference_index: int | None = None


@dataclass(frozen=True)
class Scene:
    center: tuple[float, float, float]
    radius: float
    observer_z: float
    view: tuple[float, float, float] | None
    width: float
    height: float
    requested_size: tuple[int, int]
    sources: tuple[Source, ...]


@dataclass(frozen=True)
class Raster:
    width: int
    height: int
    step: float


@dataclass(frozen=True)
class SpectrumComparison:
    label: str
    unit: str
    original: np.ndarray
    recovered: np.ndarray


@dataclass
class Result:
    raster: Raster
    sphere: np.ndarray
    positions: np.ndarray
    spectra: tuple[SpectrumComparison, ...]
    spectral_image: np.ndarray  # Видимые пиксели в порядке маски sphere.
    rgb_a: np.ndarray  # CIE RGB в абсолютном масштабе, в порядке маски sphere.
    image: Image.Image
    luminance: np.ndarray


def material_rgb(reflectance: np.ndarray) -> tuple[float, float, float]:
    return tuple(((WHITE_SPD * reflectance) @ RGB_WEIGHTS) / WHITE_RGB)


LR3_SOURCES = (
    Source((-1350, 1350, 2350), None, 18, tuple(WHITE_RGB), reference_index=0),
    Source((1400, 450, 1800), None, 13, tuple(WHITE_RGB), reference_index=1),
)


def default_scene() -> Scene:
    return Scene((0, 0, 600), 720, 3500, None, 2400, 2000, (600, 480),
                 LR3_SOURCES)


def norm_vector(vector: np.ndarray) -> np.ndarray:
    scale = np.max(np.abs(vector))
    if scale == 0 or not np.isfinite(scale):
        raise ValueError("Вектор направления должен быть конечным и ненулевым.")
    scaled = vector / scale
    return scaled / np.linalg.norm(scaled)


def square_raster(width: float, height: float, wres: int, hres: int) -> Raster:
    # Растр центрирован внутри экрана, остаток меньше одного шага.
    dx, dy = width / wres, height / hres
    keep_width = Raster(wres, floor(height / dx + 1e-10), dx)
    keep_height = Raster(floor(width / dy + 1e-10), hres, dy)
    candidates = [
        r for r in (keep_height, keep_width)
        if 1 <= r.width <= MAX_RESOLUTION and 1 <= r.height <= MAX_RESOLUTION
    ]
    if not candidates:
        step = max(width, height) / MAX_RESOLUTION
        return Raster(floor(width / step + 1e-10), floor(height / step + 1e-10), step)
    return min(
        candidates,
        key=lambda r: (
            abs(r.width - wres) + abs(r.height - hres),
            abs(r.width * r.height - wres * hres),
        ),
    )


def trace_sphere(scene: Scene, raster: Raster) -> tuple[np.ndarray, np.ndarray]:
    center = np.asarray(scene.center)
    eye = np.array([0.0, 0.0, scene.observer_z])
    to_center = center - eye
    forward = norm_vector(to_center if scene.view is None else np.asarray(scene.view))
    world_up = np.array([0.0, 1.0, 0.0])
    if abs(world_up @ forward) > 0.999:
        world_up = np.array([0.0, 0.0, 1.0])
    right = norm_vector(np.cross(forward, world_up))
    up = np.cross(right, forward)

    depth = to_center @ forward
    if depth <= scene.radius:
        raise ValueError("Сфера должна целиком находиться перед наблюдателем.")

    for offset, extent in (
        (to_center @ right, min(scene.width, raster.width * raster.step)),
        (to_center @ up, min(scene.height, raster.height * raster.step)),
    ):
        half = extent / 2
        if scene.radius > min(
            half / hypot(1, (offset - half) / depth),
            half / hypot(1, (offset + half) / depth),
        ):
            raise ValueError(
                "Сфера выходит за границы экрана. Увеличьте экран или уменьшите радиус."
            )

    # Центральная точка плоскости экрана совпадает с центром сферы.
    u = (np.arange(raster.width) + 0.5 - raster.width / 2) * raster.step
    v = (raster.height / 2 - np.arange(raster.height) - 0.5) * raster.step
    rays = to_center + u[None, :, None] * right + v[:, None, None] * up
    rays /= np.linalg.norm(rays, axis=-1, keepdims=True)

    mid = rays @ to_center
    discriminant = mid**2 - (to_center @ to_center - scene.radius**2)
    sphere = (discriminant >= 0) & (mid > 0)
    if np.count_nonzero(sphere) < 3:
        raise ValueError("Для трёх измерений нужны хотя бы три пикселя на сфере.")

    distance = mid[sphere] - np.sqrt(discriminant[sphere])
    positions = eye + rays[sphere] * distance[:, None]
    return sphere, positions


def lighting(scene: Scene, positions: np.ndarray) -> np.ndarray:
    # Вклад I₀ cos(θ) cos(σ) / (π r²) каждого источника
    center = np.asarray(scene.center)
    normals = (positions - center) / scene.radius
    factors = []
    for index, source in enumerate(scene.sources, 1):
        origin = np.asarray(source.position)
        if np.linalg.norm(origin - center) <= scene.radius:
            raise ValueError(f"Источник {index} должен находиться снаружи сферы.")
        axis = norm_vector(
            center - origin if source.direction is None else np.asarray(source.direction)
        )

        from_light = (positions - origin) / 1000  # Метры.
        dist_sq = np.einsum("ij,ij->i", from_light, from_light)
        rays = from_light / np.sqrt(dist_sq)[:, None]
        emission = np.maximum(0, rays @ axis)
        incidence = np.maximum(0, -np.einsum("ij,ij->i", rays, normals))
        factors.append(source.intensity * emission * incidence / (pi * dist_sq))
    return np.column_stack(factors)


def to_srgb8(values: np.ndarray) -> np.ndarray:
    values = np.clip(values, 0.0, 1.0)
    encoded = np.where(
        values <= 0.0031308, 12.92 * values, 1.055 * values ** (1 / 2.4) - 0.055
    )
    return np.rint(encoded * 255).astype(np.uint8)


def number(value: str) -> float:
    return float(value.strip().replace(",", "."))


def bounded(value: str, lower: float, upper: float, name: str) -> float:
    try:
        result = number(value)
    except ValueError:
        result = float("nan")
    if not lower <= result <= upper:
        raise ValueError(f"{name} — число от {lower:g} до {upper:g}.")
    return result


def read_direction(values: list[str], name: str) -> tuple[float, float, float] | None:
    if not any(value.strip() for value in values):
        return None
    try:
        vector = tuple(map(number, values))
    except ValueError as exc:
        raise ValueError(f"{name} — укажите все три компоненты.") from exc
    if not np.all(np.isfinite(vector)) or not any(vector):
        raise ValueError(f"{name} — нужен конечный ненулевой вектор.")
    return vector


def initial_samples(mask: np.ndarray) -> list[tuple[int, int]]:
    rows, cols = np.nonzero(mask)
    center_row = np.median(rows)
    center_col = (cols.min() + cols.max()) / 2
    span = cols.max() - cols.min()
    samples = []
    for fraction in (-0.25, 0, 0.25):
        distance = (rows - center_row) ** 2 + (cols - center_col - fraction * span) ** 2
        for row, col in samples:
            distance[(rows == row) & (cols == col)] = np.inf
        index = int(distance.argmin())
        samples.append((int(rows[index]), int(cols[index])))
        if len(samples) == len(rows):
            break
    return samples


def vector_fields(parent, row: int, title: str, values: tuple | None) -> list[tk.StringVar]:
    ttk.Label(parent, text=title).grid(row=row, column=0, sticky="w", pady=4)
    line = ttk.Frame(parent)
    line.grid(row=row, column=1, sticky="ew", padx=(8, 0), pady=4)
    variables = [tk.StringVar(value=value) for value in (values or ("", "", ""))]
    for index, variable in enumerate(variables):
        line.columnconfigure(index, weight=1)
        ttk.Entry(line, textvariable=variable, width=6).grid(
            row=0, column=index, sticky="ew", padx=(0 if index == 0 else 4, 0),
        )
    return variables


def entry_field(parent, row: int, title: str, value: str | float) -> tk.StringVar:
    variable = tk.StringVar(value=value)
    ttk.Label(parent, text=title).grid(row=row, column=0, sticky="w", pady=4)
    ttk.Entry(parent, textvariable=variable, width=10).grid(
        row=row, column=1, sticky="ew", padx=(8, 0),
    )
    return variable


@lru_cache(maxsize=32)
def recover_source(rgb: tuple[float, float, float]) -> np.ndarray:
    """Минимизирует кривизну спектра при заданных XYZ и физических ограничениях."""
    # Четвёртое равенство сохраняет интеграл, поэтому I₀ остаётся заданным в Вт/ср.
    span = WEIGHTS.sum()
    matrix = np.vstack((XYZ_WEIGHTS.T, WEIGHTS)) / span
    target = np.r_[CIE_RGB_TO_XYZ @ rgb, 1.0]
    if not np.isfinite(target).all():
        raise ValueError("Координаты RGB должны быть конечными числами допустимого диапазона.")

    bounds = [(0.0, None)] * len(WAVELENGTHS)
    feasible = linprog(
        np.zeros(len(WAVELENGTHS)), A_eq=matrix, b_eq=target, bounds=bounds,
        method="highs", options={"primal_feasibility_tolerance": 1e-9},
    )
    if feasible.status == 2:
        raise ValueError("Этот CIE RGB не представим физически допустимым спектром.")
    if not feasible.success:
        raise ValueError("Не удалось проверить допустимость спектра.")

    fit = minimize(
        lambda values: 0.5 * (values @ SMOOTHNESS @ values),
        feasible.x, jac=lambda values: SMOOTHNESS @ values, bounds=bounds,
        constraints=[{
            "type": "eq", "fun": lambda values: matrix @ values - target,
            "jac": lambda _values: matrix,
        }],
        method="SLSQP", options={"ftol": 1e-12, "maxiter": 500},
    )
    if not fit.success or not np.allclose(matrix @ fit.x, target, atol=1e-8, rtol=1e-8):
        raise ValueError("Не удалось восстановить спектр с заданными координатами RGB.")
    return fit.x / span


def monitor_image(sphere: np.ndarray, linear_srgb: np.ndarray, peak: float) -> Image.Image:
    pixels = np.zeros((*sphere.shape, 3), dtype=np.uint8)
    pixels[sphere] = to_srgb8(linear_srgb / (peak or 1.0))
    return Image.fromarray(pixels)


@lru_cache(maxsize=1)
def lr3_images() -> tuple[Image.Image, Image.Image]:
    # Параметры опыта с белыми источниками из предыдущей работы.
    scene = default_scene()
    raster = square_raster(scene.width, scene.height, *scene.requested_size)
    sphere, positions = trace_sphere(scene, raster)
    illumination = lighting(scene, positions).sum(axis=1)
    xyz_1 = illumination[:, None] * ((WHITE_SPD * LR3_REFLECTANCE) @ XYZ_WEIGHTS)
    rgb_2 = illumination[:, None] * WHITE_RGB * material_rgb(LR3_REFLECTANCE)
    xyz_2 = rgb_2 @ CIE_RGB_TO_XYZ.T
    peak = float(max(xyz_1[:, 1].max(), xyz_2[:, 1].max()))
    return (monitor_image(sphere, xyz_1 @ XYZ_TO_SRGB.T, peak),
            monitor_image(sphere, xyz_2 @ XYZ_TO_SRGB.T, peak))


def render(scene: Scene) -> Result:
    if not scene.sources:
        raise ValueError("Добавьте хотя бы один источник света.")
    raster = square_raster(scene.width, scene.height, *scene.requested_size)
    sphere, positions = trace_sphere(scene, raster)
    factors = lighting(scene, positions)

    # Для белого материала при D65 коэффициенты CIE RGB равны (1, 1, 1).
    # Единичное отражение во всём диапазоне воспроизводит эти коэффициенты.
    spectra = [SpectrumComparison("Сфера", "Коэффициент отражения",
                                  LR3_REFLECTANCE, WHITE_REFLECTANCE)]
    recovered_lights = []
    for index, source in enumerate(scene.sources, 1):
        try:
            recovered = recover_source(source.rgb)
        except ValueError as exc:
            raise ValueError(f"Источник {index}. {exc}") from exc
        recovered_lights.append(recovered)
        if source.reference_index is not None:
            reference = LR3_SOURCES[source.reference_index]
            spectra.append(SpectrumComparison(
                f"Источник {index} / ЛР 3 № {source.reference_index + 1}", "Вт/(ср·нм)",
                reference.intensity * WHITE_SPD, source.intensity * recovered,
            ))
    light_spectra = np.asarray(recovered_lights)

    # Абсолютная спектральная яркость в Вт/(м²·ср·нм), отдельно для каждой точки.
    spectral_image = np.empty((len(positions), len(WAVELENGTHS)))
    xyz_a = np.empty((len(positions), 3))
    for start in range(0, len(positions), 8192):
        section = slice(start, start + 8192)
        spectral_image[section] = (factors[section] @ light_spectra) * WHITE_REFLECTANCE
        xyz_a[section] = spectral_image[section] @ XYZ_WEIGHTS
    rgb_a = xyz_a @ XYZ_TO_CIE_RGB.T

    peak = float(xyz_a[:, 1].max())
    luminance = np.full(sphere.shape, np.nan)
    luminance[sphere] = 683.0 * xyz_a[:, 1]
    image = monitor_image(sphere, rgb_a @ CIE_RGB_TO_SRGB.T, peak)

    world = np.full((*sphere.shape, 3), np.nan)
    world[sphere] = positions
    return Result(raster, sphere, world, tuple(spectra), spectral_image, rgb_a, image, luminance)


def plot_spectrum(axes, spectrum: SpectrumComparison) -> None:
    axes.plot(WAVELENGTHS, spectrum.original, label="ЛР 3", color="#64748b", linestyle="--")
    axes.plot(WAVELENGTHS, spectrum.recovered, label="ЛР 4", color="#036c9b")
    axes.set(title=spectrum.label, xlabel="Длина волны, нм", ylabel=spectrum.unit, xlim=(380, 780))
    axes.grid(alpha=0.25)
    axes.legend(loc="best")


def measurements(result: Result, samples):
    values = result.luminance
    yield "Минимум", np.unravel_index(np.nanargmin(values), values.shape)
    yield "Максимум", np.unravel_index(np.nanargmax(values), values.shape)
    for i, point in enumerate(samples, 1):
        yield f"Точка {i}", point


OUTPUT_NAMES = ("image_A.png", "luminance.csv", "spectra.csv", "spectra.png")


def save_results(directory: Path, result: Result, samples) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    result.image.save(directory / "image_A.png")

    with (directory / "luminance.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(("Измерение", "Строка (с 0)", "Столбец (с 0)",
                         "X, мм", "Y, мм", "Z, мм", "Яркость, кд/м²"))
        for label, (row, col) in measurements(result, samples):
            writer.writerow((label, row, col,
                             *(f"{v:.10g}" for v in result.positions[row, col]),
                             f"{result.luminance[row, col]:.10g}"))

    with (directory / "spectra.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(("Объект", "Длина волны, нм", "Единица", "ЛР 3",
                         "ЛР 4", "Абсолютная разница"))
        for spectrum in result.spectra:
            for wavelength, original, recovered in zip(
                WAVELENGTHS, spectrum.original, spectrum.recovered,
            ):
                writer.writerow((spectrum.label, wavelength, spectrum.unit, f"{original:.10g}",
                                 f"{recovered:.10g}", f"{abs(recovered - original):.10g}"))

    columns = min(2, len(result.spectra))
    rows = (len(result.spectra) + columns - 1) // columns
    figure = Figure(figsize=(5.4 * columns, 3.25 * rows), layout="constrained")
    for i, spectrum in enumerate(result.spectra, 1):
        plot_spectrum(figure.add_subplot(rows, columns, i), spectrum)
    figure.savefig(directory / "spectra.png", dpi=150)


def read_rgb(variables) -> tuple[float, float, float]:
    try:
        rgb = tuple(number(v.get()) for v in variables)
    except ValueError as exc:
        raise ValueError("Укажите три числовые компоненты CIE RGB.") from exc
    if not np.isfinite(rgb).all():
        raise ValueError("Компоненты CIE RGB должны быть конечными.")
    return rgb


def source_dialog(root, source, index, on_save):
    window = tk.Toplevel(root, padx=14, pady=10)
    window.title(f"Источник {index}")
    window.transient(root)
    window.columnconfigure(1, weight=1)
    position = vector_fields(window, 0, "Положение X, Y, Z, мм", source.position)
    direction = vector_fields(window, 1, "Направление X, Y, Z", source.direction)
    ttk.Label(window, text="Пустые поля направляют источник в центр сферы.").grid(
        row=2, columnspan=2, sticky="w")
    intensity = entry_field(window, 3, "Сила излучения I₀, Вт/ср", source.intensity)
    rgb = vector_fields(window, 4, "CIE RGB на 1 Вт/ср", source.rgb)

    def apply():
        try:
            origin = tuple(bounded(v.get(), -10000, 10000, "Координата источника")
                           for v in position)
            axis = read_direction([v.get() for v in direction], "Направление источника")
            watts = bounded(intensity.get(), 0.01, 10000, "Сила излучения")
            coordinates = read_rgb(rgb)
            recover_source(coordinates)
        except ValueError as exc:
            messagebox.showerror("Параметры источника", str(exc), parent=window)
            return
        on_save(Source(origin, axis, watts, coordinates, source.reference_index))
        window.destroy()

    ttk.Button(window, text="Применить", command=apply).grid(
        row=5, column=1, sticky="e", pady=(12, 0))
    window.bind("<Escape>", lambda _event: window.destroy())
    window.grab_set()


class App:
    def __init__(self, root: tk.Tk, scene: Scene):
        self.root = root
        self.sources = list(scene.sources)
        self.result = None
        self.samples = []
        self.previews = []
        self.resize_job = None

        root.title("ЛР 4 · Восстановление спектра по цвету")
        root.geometry("1220x740")
        root.minsize(890, 650)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)
        ttk.Style(root).configure("Heading.TLabel", font=("TkDefaultFont", 10, "bold"))

        panel = ttk.Frame(root, padding=12)
        panel.grid(row=0, column=0, sticky="ns")
        panel.columnconfigure(0, weight=1)
        self.build_controls(panel, scene)

        tabs = ttk.Notebook(root)
        tabs.grid(row=0, column=1, padx=(0, 12), pady=12, sticky="nsew")
        image_tab = ttk.Frame(tabs, padding=9)
        spectra_tab = ttk.Frame(tabs, padding=9)
        tabs.add(image_tab, text="Изображения и яркость")
        tabs.add(spectra_tab, text="Спектрограммы")
        self.build_images(image_tab)
        self.build_spectra(spectra_tab)

        for field in (self.width, self.height, self.wres, self.hres, self.radius, self.observer,
                      *self.center, *self.view):
            field.trace_add("write", self.mark_dirty)
        root.after_idle(self.compute)

    def build_controls(self, panel, scene):
        geometry = ttk.LabelFrame(panel, text="Экран и белая сфера", padding=8)
        geometry.grid(row=0, column=0, sticky="ew")
        geometry.columnconfigure(1, weight=1)
        self.width = entry_field(geometry, 0, "Ширина, мм", scene.width)
        self.height = entry_field(geometry, 1, "Высота, мм", scene.height)
        self.wres = entry_field(geometry, 2, "Столбцы, пикс.", scene.requested_size[0])
        self.hres = entry_field(geometry, 3, "Строки, пикс.", scene.requested_size[1])
        self.center = vector_fields(geometry, 4, "Центр X, Y, Z, мм", scene.center)
        self.radius = entry_field(geometry, 5, "Радиус, мм", scene.radius)
        self.raster_label = ttk.Label(geometry)
        self.raster_label.grid(row=6, column=0, columnspan=2, sticky="w", pady=(5, 0))

        camera = ttk.LabelFrame(panel, text="Наблюдатель", padding=8)
        camera.grid(row=1, column=0, sticky="ew", pady=(7, 0))
        camera.columnconfigure(1, weight=1)
        self.observer = entry_field(camera, 0, "Координата Z, мм", scene.observer_z)
        self.view = vector_fields(camera, 1, "Взгляд X, Y, Z", scene.view)
        ttk.Label(camera, text="Пустые поля направляют взгляд в центр.").grid(
            row=2, column=0, columnspan=2, sticky="w")

        lights = ttk.LabelFrame(panel, text="Источники света", padding=8)
        lights.grid(row=2, column=0, sticky="ew", pady=(7, 0))
        lights.columnconfigure(0, weight=1)
        source_frame = ttk.Frame(lights)
        source_frame.grid(row=0, column=0, sticky="ew")
        source_frame.columnconfigure(0, weight=1)
        self.source_list = tk.Listbox(source_frame, height=3, width=25, exportselection=False)
        self.source_list.grid(row=0, column=0, sticky="ew")
        scroll = ttk.Scrollbar(source_frame, command=self.source_list.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.source_list.configure(yscrollcommand=scroll.set)
        self.source_list.bind("<Double-1>", lambda _event: self.edit_source())
        actions = ttk.Frame(lights)
        actions.grid(row=1, column=0, sticky="ew", pady=(5, 0))
        for col, (title, action) in enumerate((
            ("Добавить", self.add_source), ("Изменить", self.edit_source),
            ("Удалить", self.remove_source),
        )):
            ttk.Button(actions, text=title, command=action).grid(row=0, column=col)
        self.list_sources()

        ttk.Button(panel, text="Рассчитать", command=self.compute).grid(
            row=3, column=0, sticky="ew", pady=(9, 0))
        self.export = ttk.Button(panel, text="Сохранить PNG и CSV", command=self.save)
        self.export.grid(row=4, column=0, sticky="ew", pady=(4, 0))
        self.export.state(["disabled"])

    def build_images(self, tab):
        tab.rowconfigure(1, weight=1)
        tab.columnconfigure(0, weight=1)
        ttk.Label(tab, text="Щёлкните по image_A, чтобы задать точку измерения.").grid(
            row=0, column=0, sticky="w", pady=(0, 6))

        figures = ttk.Frame(tab)
        figures.grid(row=1, column=0, sticky="nsew")
        figures.columnconfigure((0, 1, 2), weight=1, uniform="image")
        figures.rowconfigure(1, weight=1)
        self.canvases = []
        for i, caption in enumerate(IMAGE_LABELS):
            ttk.Label(figures, text=caption, wraplength=150, style="Heading.TLabel").grid(
                row=0, column=i, padx=(0, 4), pady=(0, 4), sticky="w")
            canvas = tk.Canvas(figures, background="#101820", highlightthickness=0, width=110)
            canvas.grid(row=1, column=i, padx=(0, 4), sticky="nsew")
            canvas.bind("<Configure>", self.schedule_preview)
            if i == 0:
                canvas.bind("<Button-1>", self.inspect)
            self.canvases.append(canvas)

        point_panel = ttk.Frame(tab)
        point_panel.grid(row=2, column=0, pady=(8, 4), sticky="ew")
        ttk.Label(point_panel, text="Точка измерения").pack(side="left")
        self.point = ttk.Combobox(point_panel, width=3, values=("1", "2", "3"), state="readonly")
        self.point.current(0)
        self.point.pack(side="left", padx=6)
        self.point.bind("<<ComboboxSelected>>", lambda _event: self.refresh_measurements())
        self.coords = ttk.Label(point_panel)
        self.coords.pack(side="left")

        self.luminance_table = ttk.Treeview(
            tab, columns=("label", "value"), show="headings", height=5, selectmode="none")
        for key, title in (("label", "Измерение"), ("value", "Яркость image_A, кд/м²")):
            self.luminance_table.heading(key, text=title)
            self.luminance_table.column(key, width=102, minwidth=77, anchor="center")
        self.luminance_table.grid(row=3, column=0, sticky="ew")
        self.status = ttk.Label(tab, wraplength=540)
        self.status.grid(row=4, column=0, sticky="w", pady=(5, 0))

    def build_spectra(self, tab):
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=2)
        tab.rowconfigure(2, weight=1)
        self.spectral_choice = ttk.Combobox(tab, state="readonly")
        self.spectral_choice.grid(row=0, column=0, sticky="w")
        self.spectral_choice.bind("<<ComboboxSelected>>", self.refresh_spectra)
        self.figure = Figure(figsize=(5, 2.5), layout="constrained")
        self.axes = self.figure.add_subplot()
        self.graph = FigureCanvasTkAgg(self.figure, master=tab)
        self.graph.get_tk_widget().grid(row=1, column=0, sticky="nsew")
        self.spectral_table = ttk.Treeview(tab, columns=("wave", "ref", "fit", "diff"),
                                           show="headings", height=7)
        for key, title in zip(self.spectral_table["columns"], (
            "Длина волны, нм", "ЛР 3", "ЛР 4", "Абсолютная разница",
        )):
            self.spectral_table.heading(key, text=title)
            self.spectral_table.column(key, width=110, minwidth=85, anchor="e")
        self.spectral_table.grid(row=2, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(tab, command=self.spectral_table.yview)
        scroll.grid(row=2, column=1, sticky="ns")
        self.spectral_table.configure(yscrollcommand=scroll.set)

    def mark_dirty(self, *_):
        self.export.state(["disabled"])
        self.status.configure(text="Параметры изменились. Нажмите «Рассчитать».")

    def list_sources(self, selected=0):
        self.source_list.delete(0, tk.END)
        for i, source in enumerate(self.sources, 1):
            self.source_list.insert(tk.END, f"Источник {i} · {source.intensity:g} Вт/ср")
        if self.sources:
            self.source_list.selection_set(min(selected, len(self.sources) - 1))

    def add_source(self):
        def apply(value):
            self.sources.append(value)
            self.list_sources(len(self.sources) - 1)
            self.mark_dirty()

        source = Source((1800, 1200, 2400), None, 10, tuple(WHITE_RGB))
        source_dialog(self.root, source, len(self.sources) + 1, apply)

    def edit_source(self):
        selection = self.source_list.curselection()
        if selection:
            index = selection[0]

            def apply(value):
                self.sources[index] = value
                self.list_sources(index)
                self.mark_dirty()

            source_dialog(self.root, self.sources[index], index + 1, apply)

    def remove_source(self):
        selection = self.source_list.curselection()
        if selection:
            del self.sources[selection[0]]
            self.list_sources(selection[0])
            self.mark_dirty()

    def get_scene(self) -> Scene:
        width = bounded(self.width.get(), 100, 10000, "Ширина экрана")
        height = bounded(self.height.get(), 100, 10000, "Высота экрана")
        wres = bounded(self.wres.get(), 1, MAX_RESOLUTION, "Число столбцов")
        hres = bounded(self.hres.get(), 1, MAX_RESOLUTION, "Число строк")
        if not (wres.is_integer() and hres.is_integer()):
            raise ValueError("Разрешение задаётся целыми числами.")
        center = tuple(bounded(v.get(), lower, 10000, "Координата центра сферы")
                       for v, lower in zip(self.center, (-10000, -10000, 0)))
        radius = bounded(self.radius.get(), 0.001, 10000, "Радиус сферы")
        observer = bounded(self.observer.get(), -1000000, 1000000, "Координата наблюдателя Z")
        view = read_direction([v.get() for v in self.view], "Направление наблюдения")
        return Scene(center, radius, observer, view, width, height, (int(wres), int(hres)),
                     tuple(self.sources))

    def compute(self):
        self.root.configure(cursor="watch")
        self.status.configure(text="Выполняется расчёт…")
        self.root.update_idletasks()
        try:
            scene = self.get_scene()
            result = render(scene)
        except ValueError as exc:
            self.status.configure(text="Расчёт не выполнен.")
            messagebox.showerror("Расчёт сцены", str(exc), parent=self.root)
            return
        finally:
            self.root.configure(cursor="")

        self.result = result
        self.samples = initial_samples(result.sphere)
        self.point.current(0)
        raster = result.raster
        self.raster_label.configure(
            text=f"{raster.width} × {raster.height} пикс. · шаг {raster.step:.5g} мм")
        self.spectral_choice.configure(values=tuple(item.label for item in result.spectra))
        self.spectral_choice.current(0)
        self.status.configure(text="")
        self.export.state(["!disabled"])
        self.refresh_measurements()
        self.refresh_spectra()

    def refresh_spectra(self, _event=None):
        if self.result is None:
            return
        spectrum = self.result.spectra[self.spectral_choice.current()]
        self.axes.clear()
        plot_spectrum(self.axes, spectrum)
        self.graph.draw_idle()
        self.spectral_table.delete(*self.spectral_table.get_children())
        for wavelength, original, recovered in zip(
            WAVELENGTHS, spectrum.original, spectrum.recovered,
        ):
            self.spectral_table.insert("", "end", values=(
                wavelength, f"{original:.7g}", f"{recovered:.7g}", f"{abs(recovered - original):.7g}"))

    def refresh_measurements(self):
        if self.result is None:
            return
        row, col = self.samples[self.point.current()]
        coordinates = ", ".join(f"{value:.2f}" for value in self.result.positions[row, col])
        self.coords.configure(text=f"({coordinates}) мм")
        self.luminance_table.delete(*self.luminance_table.get_children())
        for label, (r, c) in measurements(self.result, self.samples):
            self.luminance_table.insert("", "end", values=(label, f"{self.result.luminance[r, c]:.6g}"))
        self.draw_previews()

    def schedule_preview(self, _event):
        if self.resize_job is not None:
            self.root.after_cancel(self.resize_job)
        self.resize_job = self.root.after(70, self.draw_previews)

    def draw_previews(self):
        if self.resize_job is not None:
            self.root.after_cancel(self.resize_job)
            self.resize_job = None
        if self.result is None:
            return
        row, col = self.samples[self.point.current()]
        images = (self.result.image, *lr3_images())
        self.previews = []
        for index, (canvas, picture) in enumerate(zip(self.canvases, images)):
            cw, ch = canvas.winfo_width(), canvas.winfo_height()
            scale = min(cw / picture.width, ch / picture.height)
            w, h = max(1, round(picture.width * scale)), max(1, round(picture.height * scale))
            left, top = (cw - w) // 2, (ch - h) // 2
            photo = ImageTk.PhotoImage(picture.resize((w, h), Image.Resampling.LANCZOS))
            self.previews.append((photo, left, top, w, h))
            canvas.delete("all")
            canvas.create_image(left, top, image=photo, anchor="nw")
            if index == 0:
                x = left + (col + 0.5) * w / picture.width
                y = top + (row + 0.5) * h / picture.height
                canvas.create_oval(x - 5, y - 5, x + 5, y + 5, outline="#111827", width=3)
                canvas.create_oval(x - 5, y - 5, x + 5, y + 5, outline="white")

    def inspect(self, event):
        if not self.previews:
            return
        _, left, top, w, h = self.previews[0]
        x, y = event.x - left, event.y - top
        if not (0 <= x < w and 0 <= y < h):
            return
        raster = self.result.raster
        point = (int((y + 0.5) * raster.height / h), int((x + 0.5) * raster.width / w))
        if self.result.sphere[point]:
            if point in self.samples:
                self.point.current(self.samples.index(point))
            else:
                self.samples[self.point.current()] = point
            self.refresh_measurements()

    def save(self):
        selected = filedialog.askdirectory(title="Папка для результатов", parent=self.root)
        if not selected:
            return
        directory = Path(selected)
        if any((directory / name).exists() for name in OUTPUT_NAMES) and not messagebox.askyesno(
            "Заменить результаты", "В этой папке уже есть файлы расчёта. Заменить их?",
            parent=self.root,
        ):
            return
        try:
            save_results(directory, self.result, self.samples)
        except OSError as exc:
            messagebox.showerror("Сохранение файлов", str(exc), parent=self.root)
            return
        self.status.configure(text="Изображение, спектрограммы и таблицы сохранены.")


def main():
    parser = argparse.ArgumentParser(description="ЛР 4. Восстановление спектра по цвету.")
    parser.add_argument("--export", type=Path, help="рассчитать и сохранить результаты без окна")
    parser.add_argument("--overwrite", action="store_true", help="разрешить замену при --export")
    args = parser.parse_args()
    scene = default_scene()
    if args.export is not None:
        if not args.overwrite and any((args.export / name).exists() for name in OUTPUT_NAMES):
            parser.error("В папке уже есть результаты. Выберите другую папку или укажите --overwrite.")
        try:
            result = render(scene)
            save_results(args.export, result, initial_samples(result.sphere))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        return

    root = tk.Tk()
    App(root, scene)
    root.mainloop()


if __name__ == "__main__":
    main()
