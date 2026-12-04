from __future__ import annotations

import csv
import tkinter as tk
from dataclasses import dataclass
from math import floor, hypot, pi
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import numpy as np
from PIL import Image, ImageTk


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

BLACK_BODY_6500 = np.array([
    0.936778172151, 0.955662912271, 0.970908129342, 0.982707660623, 0.991272653465,
    0.996824807644, 0.999590781366, 0.999797650518, 0.997669292127, 0.993423577575,
    0.98727025509, 0.979409410552, 0.97003041778, 0.959311281385, 0.947418307447,
    0.934506023195, 0.920717305018, 0.906183655078, 0.891025596903, 0.875353150793,
    0.859266366469, 0.842855892853, 0.826203560923, 0.80938297709, 0.792460106043,
    0.775493842048, 0.758536562673, 0.741634652393, 0.724829010127, 0.708155517125,
    0.691645486774, 0.675326076249, 0.659220674579, 0.643349262088, 0.627728739722,
    0.612373236782, 0.597294390554, 0.582501601326, 0.568002272865, 0.553802023256,
    0.539904881697,
])

XYZ_WEIGHTS = WEIGHTS[:, None] * CIE_XYZ
IMAGE_FILENAMES = ("image_1.png", "image_1_gray.png", "image_2.png", "image_2_gray.png")


def gaussian(peak: float, spread: float) -> np.ndarray:
    return np.exp(-0.5 * ((WAVELENGTHS - peak) / spread) ** 2)


LIGHT_SPECTRA = {
    "Белый D65": D65,
    "Чёрное тело 6500 K": BLACK_BODY_6500,
    "Красный": gaussian(615, 24),
    "Зелёный": gaussian(535, 25),
    "Синий": gaussian(465, 23),
    "Равномерный": np.ones_like(D65),
}
WHITE_SPECTRA = {
    name: LIGHT_SPECTRA[name]
    for name in ("Белый D65", "Чёрное тело 6500 K", "Равномерный")
}
REFLECTANCE_SPECTRA = {
    "Цветная": 0.11 + 0.58 * gaussian(565, 47) + 0.20 * gaussian(465, 24),
    "Серая (50 %)": np.full_like(D65, 0.5),
    "Белая (100 %)": np.ones_like(D65),
    "Красная": 0.05 + 0.82 * gaussian(635, 55),
    "Синяя": 0.05 + 0.82 * gaussian(465, 38),
}


@dataclass
class Source:
    position: tuple[float, float, float]
    direction: tuple[float, float, float] | None
    intensity: float
    spectrum: np.ndarray
    name: str


@dataclass
class Scene:
    center: tuple[float, float, float]
    radius: float
    observer_z: float
    view: tuple[float, float, float] | None
    width: float
    height: float
    requested_size: tuple[int, int]
    reflectance: np.ndarray
    white: np.ndarray
    sources: list[Source]


@dataclass(frozen=True)
class Raster:
    width: int
    height: int
    step: float


@dataclass
class Comparison:
    images: tuple[Image.Image, Image.Image, Image.Image, Image.Image]
    luminance: tuple[np.ndarray, np.ndarray]


@dataclass
class Result:
    raster: Raster
    positions: np.ndarray
    sphere: np.ndarray
    comparisons: dict[str, Comparison]


def norm_vector(vector: np.ndarray) -> np.ndarray:
    scale = np.max(np.abs(vector))
    if scale == 0 or not np.isfinite(scale):
        raise ValueError("Вектор направления должен быть конечным и ненулевым.")
    scaled = vector / scale
    return scaled / np.linalg.norm(scaled)


def square_raster(width: float, height: float, wres: int, hres: int) -> Raster:
    # Сохраняет одну сторону разрешения и задаёт равный шаг по обеим осям.
    dx, dy = width / wres, height / hres
    keep_width = Raster(wres, floor(height / dx + 0.5), dx)
    keep_height = Raster(floor(width / dy + 0.5), hres, dy)
    return min(
        (r for r in (keep_height, keep_width) if r.width and r.height),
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
    if not sphere.any():
        raise ValueError("Сфера не попала в центры пикселей. Увеличьте разрешение.")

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


def spectrum_with_unit_power(spectrum: np.ndarray) -> np.ndarray:
    peak = spectrum.max()
    if peak <= 0 or not np.isfinite(peak):
        raise ValueError("Интегральная мощность спектра источника должна быть положительной.")
    relative = spectrum / peak
    return relative / (relative @ WEIGHTS)


def calculate_xyz(
    factors: np.ndarray, spectra: np.ndarray, reflectance: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    # Метод 1. Спектральное изображение вычисляется блоками.
    spectral_xyz = np.empty((len(factors), 3))
    for start in range(0, len(factors), 8192):
        section = slice(start, start + 8192)
        spectral_image = (factors[section] @ spectra) * reflectance
        spectral_xyz[section] = spectral_image @ XYZ_WEIGHTS

    # Метод 2. Преобразование источников и материала в CIE RGB до расчёта.
    rgb_weights = XYZ_WEIGHTS @ XYZ_TO_CIE_RGB.T
    kd_rgb = ((D65 * reflectance) @ rgb_weights) / (D65 @ rgb_weights)
    rgb_lights = spectra @ rgb_weights
    rgb_image = (factors @ rgb_lights) * kd_rgb
    return spectral_xyz, rgb_image @ CIE_RGB_TO_XYZ.T


def to_srgb8(values: np.ndarray) -> np.ndarray:
    values = np.clip(values, 0.0, 1.0)
    encoded = np.where(
        values <= 0.0031308, 12.92 * values, 1.055 * values ** (1 / 2.4) - 0.055
    )
    return np.rint(encoded * 255).astype(np.uint8)


def compare(sphere: np.ndarray, xyz: tuple[np.ndarray, np.ndarray]) -> Comparison:
    # Общий максимум Y для обоих методов в одном варианте освещения.
    reference = max(0.0, *(float(values[:, 1].max()) for values in xyz)) or 1.0
    images = []
    luminance = []
    for values in xyz:
        pixels = np.zeros((*sphere.shape, 3), dtype=np.uint8)
        pixels[sphere] = to_srgb8((values @ XYZ_TO_SRGB.T) / reference)
        gray = np.zeros(sphere.shape, dtype=np.uint8)
        gray[sphere] = to_srgb8(values[:, 1] / reference)
        measurements = np.full(sphere.shape, np.nan)
        measurements[sphere] = 683.0 * values[:, 1]
        images.extend((Image.fromarray(pixels), Image.fromarray(gray)))
        luminance.append(measurements)
    return Comparison(tuple(images), tuple(luminance))


def render(scene: Scene) -> Result:
    raster = square_raster(scene.width, scene.height, *scene.requested_size)
    if raster.width * raster.height > 2_560_000:
        raise ValueError("После коррекции разрешение превышает 2,56 млн пикселей.")

    sphere, positions = trace_sphere(scene, raster)
    factors = lighting(scene, positions)
    white = spectrum_with_unit_power(scene.white)
    spectra = np.array([spectrum_with_unit_power(source.spectrum) for source in scene.sources])
    comparisons = {}
    for case, spd in (("white", np.broadcast_to(white, spectra.shape)), ("color", spectra)):
        comparisons[case] = compare(sphere, calculate_xyz(factors, spd, scene.reflectance))

    world = np.full((*sphere.shape, 3), np.nan)
    world[sphere] = positions
    return Result(raster, world, sphere, comparisons)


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


def parse_spectrum(text: str, is_reflectance: bool) -> np.ndarray:
    data = {}
    for index, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        fields = line.replace(";", " ").split()
        try:
            if len(fields) != 2:
                raise ValueError
            wavelength, value = map(number, fields)
        except ValueError as exc:
            raise ValueError(
                f"Строка {index} должна содержать длину волны и значение."
            ) from exc
        if wavelength not in WAVELENGTHS or wavelength in data:
            raise ValueError(
                f"Строка {index} содержит повтор или длину волны вне сетки 380–780 нм."
            )
        if not np.isfinite(value) or value < 0 or (is_reflectance and value > 1):
            bound = "от 0 до 1" if is_reflectance else "конечным и неотрицательным"
            raise ValueError(f"Значение в строке {index} должно быть {bound}.")
        data[wavelength] = value

    if len(data) != len(WAVELENGTHS):
        raise ValueError("Для спектра нужна 41 строка (380–780 нм, шаг 10 нм).")

    result = np.array([data[w] for w in WAVELENGTHS])
    if not is_reflectance:
        spectrum_with_unit_power(result)
    return result


def save_comparison(directory: Path, result: Result, samples: list[tuple[int, int]]) -> None:
    for case, comparison in result.comparisons.items():
        folder = directory / case
        folder.mkdir(parents=True, exist_ok=True)
        for filename, image in zip(IMAGE_FILENAMES, comparison.images):
            image.save(folder / filename)

    with (directory / "luminance.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow((
            "Источники", "Метод", "Измерение", "Столбец (с 0)", "Строка (с 0)",
            "X, мм", "Y, мм", "Z, мм", "Яркость, кд/м²",
        ))
        for case, comparison in result.comparisons.items():
            for method, measured in enumerate(comparison.luminance, 1):
                points = [
                    ("Минимум", np.unravel_index(np.nanargmin(measured), measured.shape)),
                    ("Максимум", np.unravel_index(np.nanargmax(measured), measured.shape)),
                ]
                points.extend((f"Точка {i}", point) for i, point in enumerate(samples, 1))
                for label, (row, col) in points:
                    coords = result.positions[row, col]
                    writer.writerow((
                        case, method, label, col, row, *(f"{value:.8g}" for value in coords),
                        f"{measured[row, col]:.8g}",
                    ))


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


class SpectrumEditor(ttk.Frame):
    def __init__(self, parent, spectrum, presets, *, reflectance=False):
        super().__init__(parent)
        self.presets = presets
        self.reflectance = reflectance
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        self.preset = ttk.Combobox(self, values=list(presets), state="readonly")
        self.preset.set("Выберите готовый спектр")
        self.preset.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.preset.bind("<<ComboboxSelected>>", self.set_preset)

        label = "Длина волны, нм     Kd (0–1)" if reflectance else (
            "Длина волны, нм     Относительная мощность"
        )
        ttk.Label(self, text=label, style="Muted.TLabel").grid(
            row=1, column=0, sticky="w", pady=(8, 4),
        )
        self.table = tk.Text(
            self, width=38, height=13, wrap="none", undo=True,
            font="TkFixedFont", relief="solid", borderwidth=1,
            padx=8, pady=4, highlightthickness=0,
        )
        self.table.grid(row=2, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.table.yview)
        scroll.grid(row=2, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scroll.set)
        self.show(spectrum)

    def set_preset(self, _event):
        self.show(self.presets[self.preset.get()])

    def show(self, spectrum):
        self.table.delete("1.0", "end")
        self.table.insert(
            "1.0", "\n".join(f"{w:<12}{v:.12g}" for w, v in zip(WAVELENGTHS, spectrum))
        )

    def read(self):
        return parse_spectrum(self.table.get("1.0", "end"), self.reflectance)


def spectrum_dialog(parent, title, spectrum, presets, on_save, *, reflectance=False):
    window = tk.Toplevel(parent)
    window.title(title)
    window.transient(parent)
    window.columnconfigure(0, weight=1)
    window.rowconfigure(0, weight=1)

    editor = SpectrumEditor(window, spectrum, presets, reflectance=reflectance)
    editor.grid(row=0, column=0, sticky="nsew", padx=16, pady=(16, 8))

    def apply():
        try:
            on_save(editor.read())
        except ValueError as exc:
            messagebox.showerror("Проверьте спектр", str(exc), parent=window)
            return
        window.destroy()

    ttk.Button(window, text="Применить", command=apply, style="Accent.TButton").grid(
        row=1, column=0, sticky="e", padx=16, pady=(0, 16),
    )
    window.bind("<Escape>", lambda _event: window.destroy())
    window.grab_set()


def source_dialog(parent, source: Source, on_save):
    window = tk.Toplevel(parent)
    window.title("Ламбертовский источник")
    window.transient(parent)
    window.columnconfigure(0, weight=1)
    window.rowconfigure(1, weight=1)

    fields = ttk.Frame(window, padding=(16, 12, 16, 0))
    fields.grid(row=0, column=0, sticky="ew")
    fields.columnconfigure(1, weight=1)
    name = entry_field(fields, 0, "Название", source.name)
    position = vector_fields(fields, 1, "Положение X, Y, Z, мм", source.position)
    direction = vector_fields(fields, 2, "Направление X, Y, Z", source.direction)
    ttk.Label(
        fields, text="Пустое направление нацеливает источник в центр сферы.",
        style="Muted.TLabel",
    ).grid(row=3, columnspan=2, sticky="w")
    intensity = entry_field(fields, 4, "Сила излучения I₀, Вт/ср", source.intensity)

    editor = SpectrumEditor(window, source.spectrum, LIGHT_SPECTRA)
    editor.grid(row=1, column=0, sticky="nsew", padx=16, pady=12)

    def apply():
        try:
            xyz = tuple(bounded(v.get(), -10000, 10000, "Координата источника") for v in position)
            axis = read_direction([v.get() for v in direction], "Направление источника")
            watts = bounded(intensity.get(), 0.01, 10000, "Сила излучения")
            spectrum = editor.read()
        except ValueError as exc:
            messagebox.showerror("Проверьте источник", str(exc), parent=window)
            return
        on_save(Source(xyz, axis, watts, spectrum, name.get().strip() or "Источник"))
        window.destroy()

    ttk.Button(window, text="Применить", command=apply, style="Accent.TButton").grid(
        row=2, column=0, sticky="e", padx=16, pady=(0, 16),
    )
    window.bind("<Escape>", lambda _event: window.destroy())
    window.grab_set()


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Освещение диффузной сферы")
        root.geometry("1160x750")
        root.minsize(890, 685)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        self.configure_style()

        self.reflectance = REFLECTANCE_SPECTRA["Цветная"].copy()
        self.white = D65.copy()
        self.sources = [
            Source((-1350, 1350, 2350), None, 18, LIGHT_SPECTRA["Красный"].copy(), "Источник 1"),
            Source((1400, 450, 1800), None, 13, LIGHT_SPECTRA["Синий"].copy(), "Источник 2"),
        ]
        self.result = None
        self.samples = []
        self.selected_sample = 0
        self.resize_job = None
        self.dirty = True

        top = ttk.Frame(root, padding=(20, 12))
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)
        ttk.Label(top, text="Освещение диффузной сферы", style="Title.TLabel").grid(sticky="w")
        self.export = ttk.Button(top, text="Сохранить PNG и CSV", command=self.save)
        self.export.grid(row=0, column=1, padx=(12, 0), sticky="e")
        self.export.state(["disabled"])

        body = ttk.Frame(root, padding=(20, 0, 20, 14))
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        panel = ttk.Frame(body)
        panel.grid(row=0, column=0, sticky="new", padx=(0, 16))
        panel.columnconfigure(0, weight=1)
        self.build_controls(panel)

        preview = ttk.Frame(body)
        preview.grid(row=0, column=1, sticky="nsew")
        preview.columnconfigure(0, weight=1)
        preview.rowconfigure(1, weight=1)
        self.build_preview(preview)
        self.refresh_sources()

        for value in (
            self.screen_w, self.screen_h, self.wres, self.hres, self.radius,
            self.observer, *self.center, *self.view,
        ):
            value.trace_add("write", self.mark_dirty)
        root.after_idle(self.compute)

    def configure_style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        bg, ink = "#f3f5f7", "#182430"
        self.root.configure(bg=bg)
        style.configure(".", background=bg, foreground=ink)
        style.configure("Title.TLabel", font=("TkDefaultFont", 20, "bold"))
        style.configure("Section.TLabel", font=("TkDefaultFont", 11, "bold"))
        style.configure("Muted.TLabel", foreground="#536577")
        style.configure("TLabelframe", bordercolor="#d3dce4")
        style.configure("TLabelframe.Label", font=("TkDefaultFont", 10, "bold"))
        style.configure("TEntry", padding=3, fieldbackground="#ffffff", bordercolor="#afbbc9")
        style.configure("TButton", padding=(8, 6), bordercolor="#b5c3cf")
        style.configure(
            "Accent.TButton", background="#155a78", foreground="#ffffff", bordercolor="#155a78",
        )
        style.map(
            "Accent.TButton", background=[("pressed", "#103e54"), ("active", "#216e8d")],
            foreground=[("disabled", "#d0dbe0")],
        )
        style.configure("TNotebook", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(14, 7))
        style.map("TNotebook.Tab", background=[("selected", "#d7e8f1")])

    def build_controls(self, panel):
        geometry = ttk.LabelFrame(panel, text="Экран и сфера", padding=(9, 4))
        geometry.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        geometry.columnconfigure(1, weight=1)
        self.screen_w = entry_field(geometry, 0, "Ширина экрана, мм", 2400)
        self.screen_h = entry_field(geometry, 1, "Высота экрана, мм", 2000)
        self.wres = entry_field(geometry, 2, "Разрешение X, пикс.", 600)
        self.hres = entry_field(geometry, 3, "Разрешение Y, пикс.", 480)
        self.center = vector_fields(geometry, 4, "Центр X, Y, Z, мм", (0, 0, 600))
        self.radius = entry_field(geometry, 5, "Радиус, мм", 720)
        self.resolution_label = ttk.Label(geometry, wraplength=286, style="Muted.TLabel")
        self.resolution_label.grid(row=6, column=0, columnspan=2, sticky="w", pady=(3, 5))

        camera = ttk.LabelFrame(panel, text="Наблюдатель", padding=(9, 4))
        camera.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        camera.columnconfigure(1, weight=1)
        self.observer = entry_field(camera, 0, "Координата Z, мм", 3500)
        self.view = vector_fields(camera, 1, "Взгляд X, Y, Z", None)
        ttk.Label(
            camera, text="Пустые поля направляют взгляд в центр.", style="Muted.TLabel",
        ).grid(row=2, columnspan=2, sticky="w", pady=(0, 4))

        lights = ttk.LabelFrame(panel, text="Источники света", padding=(9, 6))
        lights.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        lights.columnconfigure(0, weight=1)
        self.source_list = tk.Listbox(
            lights, height=3, width=28, relief="flat", borderwidth=0,
            highlightthickness=1, highlightbackground="#cdd8e1",
            background="#ffffff", foreground="#182430",
            selectbackground="#155a78", selectforeground="#ffffff",
            activestyle="none", exportselection=False,
        )
        self.source_list.grid(row=0, column=0, sticky="ew")
        self.source_list.bind("<Double-1>", lambda _event: self.edit_source())
        actions = ttk.Frame(lights)
        actions.grid(row=1, column=0, sticky="ew", pady=(5, 0))
        for col, (text, action) in enumerate((
            ("Добавить", self.add_source), ("Изменить", self.edit_source),
            ("Удалить", self.remove_source),
        )):
            ttk.Button(actions, text=text, command=action).grid(row=0, column=col, padx=(0, 3))

        spectra = ttk.Frame(panel)
        spectra.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        spectra.columnconfigure((0, 1), weight=1)
        ttk.Button(spectra, text="Спектр сферы", command=self.edit_reflectance).grid(
            row=0, column=0, sticky="ew", padx=(0, 3),
        )
        ttk.Button(spectra, text="Белый спектр", command=self.edit_white).grid(
            row=0, column=1, sticky="ew", padx=(3, 0),
        )
        ttk.Button(panel, text="Рассчитать", command=self.compute, style="Accent.TButton").grid(
            row=4, column=0, sticky="ew",
        )

    def build_preview(self, parent):
        self.tabs = ttk.Notebook(parent)
        self.tabs.grid(row=0, column=0, sticky="ew")
        for case in ("Белые источники", "Цветные источники"):
            self.tabs.add(ttk.Frame(self.tabs), text=case)
        self.tabs.bind("<<NotebookTabChanged>>", lambda _event: self.refresh_preview())

        tiles = ttk.Frame(parent)
        tiles.grid(row=1, column=0, sticky="nsew", pady=(7, 8))
        tiles.columnconfigure((0, 1), weight=1, uniform="tile")
        tiles.rowconfigure((0, 1), weight=1, uniform="tile")
        self.tiles = []
        for index, caption in enumerate((
            "Спектральный · цвет", "RGB · цвет", "Спектральный · серый", "RGB · серый",
        )):
            tile = ttk.Frame(tiles)
            tile.grid(
                row=index // 2, column=index % 2, sticky="nsew",
                padx=(6 if index % 2 else 0, 0), pady=(4 if index >= 2 else 0, 0),
            )
            tile.columnconfigure(0, weight=1)
            tile.rowconfigure(1, weight=1)
            ttk.Label(tile, text=caption, style="Section.TLabel").grid(
                row=0, column=0, sticky="w", pady=(0, 3),
            )
            canvas = tk.Canvas(tile, background="#101820", highlightthickness=0, width=150, height=105)
            canvas.grid(row=1, column=0, sticky="nsew")
            canvas.bind("<Configure>", self.schedule_preview)
            canvas.bind("<Button-1>", lambda event, n=index: self.inspect(event, n))
            self.tiles.append(canvas)

        footer = ttk.Frame(parent)
        footer.grid(row=2, column=0, sticky="ew")
        ttk.Label(footer, text="Точка").grid(row=0, column=0, sticky="w")
        self.sample_choice = ttk.Combobox(footer, values=("1", "2", "3"), width=3, state="readonly")
        self.sample_choice.current(0)
        self.sample_choice.grid(row=0, column=1, padx=(5, 8), sticky="w")
        self.sample_choice.bind("<<ComboboxSelected>>", self.choose_sample)
        self.point_label = ttk.Label(footer, style="Muted.TLabel")
        self.point_label.grid(row=0, column=2, sticky="w")
        self.range_label = ttk.Label(footer, style="Muted.TLabel")
        self.range_label.grid(row=1, column=0, columnspan=3, sticky="w", pady=(3, 0))
        self.status = ttk.Label(
            footer, text="Щелчок по сфере задаёт точку измерения.", style="Muted.TLabel",
        )
        self.status.grid(row=2, column=0, columnspan=3, sticky="w", pady=(3, 0))

    def mark_dirty(self, *_):
        self.dirty = True
        self.export.state(["disabled"])
        self.resolution_label.configure(text="Итоговое разрешение после расчёта")
        self.status.configure(text="Параметры изменились. Нажмите «Рассчитать».")

    def refresh_sources(self, selected=0):
        self.source_list.delete(0, tk.END)
        for source in self.sources:
            self.source_list.insert(tk.END, f"{source.name}  ·  {source.intensity:g} Вт/ср")
        if self.sources:
            self.source_list.selection_set(min(selected, len(self.sources) - 1))

    def add_source(self):
        index = len(self.sources) + 1
        source = Source((1800, 1200, 2400), None, 10, D65.copy(), f"Источник {index}")

        def apply(value):
            self.sources.append(value)
            self.refresh_sources(len(self.sources) - 1)
            self.mark_dirty()

        source_dialog(self.root, source, apply)

    def edit_source(self):
        selection = self.source_list.curselection()
        if selection:
            index = selection[0]

            def apply(value):
                self.sources[index] = value
                self.refresh_sources(index)
                self.mark_dirty()

            source_dialog(self.root, self.sources[index], apply)

    def remove_source(self):
        selection = self.source_list.curselection()
        if selection:
            del self.sources[selection[0]]
            self.refresh_sources(selection[0])
            self.mark_dirty()

    def edit_reflectance(self):
        def apply(value):
            self.reflectance = value
            self.mark_dirty()

        spectrum_dialog(
            self.root, "Спектр отражения сферы", self.reflectance, REFLECTANCE_SPECTRA,
            apply, reflectance=True,
        )

    def edit_white(self):
        def apply(value):
            self.white = value
            self.mark_dirty()

        spectrum_dialog(self.root, "Спектр белого света", self.white, WHITE_SPECTRA, apply)

    def get_scene(self):
        width = bounded(self.screen_w.get(), 100, 10000, "Ширина экрана")
        height = bounded(self.screen_h.get(), 100, 10000, "Высота экрана")
        wres = bounded(self.wres.get(), 1, 1600, "Разрешение X")
        hres = bounded(self.hres.get(), 1, 1600, "Разрешение Y")
        if not (wres.is_integer() and hres.is_integer()):
            raise ValueError("Разрешение задаётся целыми числами.")
        center = tuple(
            bounded(v.get(), start, 10000, "Координата центра сферы")
            for v, start in zip(self.center, (-10000, -10000, 0))
        )
        radius = bounded(self.radius.get(), 0.001, 10000, "Радиус")
        observer = bounded(self.observer.get(), -1000000, 1000000, "Координата наблюдателя Z")
        view = read_direction([v.get() for v in self.view], "Направление взгляда")
        if not self.sources:
            raise ValueError("Добавьте хотя бы один источник света.")
        return Scene(
            center, radius, observer, view, width, height, (int(wres), int(hres)),
            self.reflectance, self.white, self.sources,
        )

    def compute(self):
        self.status.configure(text="Выполняется расчёт…")
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            scene = self.get_scene()
            result = render(scene)
        except ValueError as exc:
            self.status.configure(text="Проверьте параметры сцены.")
            messagebox.showerror("Расчёт сцены", str(exc), parent=self.root)
            return
        finally:
            self.root.configure(cursor="")

        self.result = result
        self.samples = initial_samples(result.sphere)
        self.sample_choice.configure(values=tuple(str(n + 1) for n in range(len(self.samples))))
        self.sample_choice.current(0)
        self.selected_sample = 0
        self.dirty = False
        self.export.state(["!disabled"])

        raster = result.raster
        corrected = (
            " · скорректировано" if (raster.width, raster.height) != scene.requested_size else ""
        )
        self.resolution_label.configure(
            text=f"{raster.width} × {raster.height} пикс. · шаг {raster.step:.5g} мм{corrected}"
        )
        self.status.configure(text="Щелчок по сфере задаёт выбранную точку измерения.")
        self.refresh_preview()

    def current_comparison(self):
        case = ("white", "color")[self.tabs.index(self.tabs.select())]
        return self.result.comparisons[case]

    def schedule_preview(self, _event):
        if self.resize_job is not None:
            self.root.after_cancel(self.resize_job)
        self.resize_job = self.root.after(70, self.draw_preview)

    def choose_sample(self, _event):
        self.selected_sample = self.sample_choice.current()
        self.refresh_preview()

    def refresh_preview(self):
        if self.result is None:
            return

        comparison = self.current_comparison()
        row, col = self.samples[self.selected_sample]
        coords = self.result.positions[row, col]
        a, b = (measured[row, col] for measured in comparison.luminance)
        self.point_label.configure(text=(
            f"({coords[0]:.1f}, {coords[1]:.1f}, {coords[2]:.1f}) мм"
            f"   ·   Спектр {a:.4g} / RGB {b:.4g} кд/м²"
        ))
        ranges = [f"{np.nanmin(m):.4g}–{np.nanmax(m):.4g}" for m in comparison.luminance]
        self.range_label.configure(
            text=f"Мин.–макс., кд/м²   ·   Спектр {ranges[0]}   ·   RGB {ranges[1]}"
        )
        self.draw_preview()

    def draw_preview(self):
        if self.resize_job is not None:
            self.root.after_cancel(self.resize_job)
            self.resize_job = None
        if self.result is None:
            return

        self.preview_bounds = []
        self.photos = []
        size = self.result.raster
        row, col = self.samples[self.selected_sample]
        color_1, gray_1, color_2, gray_2 = self.current_comparison().images

        for canvas, picture in zip(self.tiles, (color_1, color_2, gray_1, gray_2)):
            cw, ch = canvas.winfo_width(), canvas.winfo_height()
            scale = min(cw / size.width, ch / size.height)
            w, h = max(1, round(size.width * scale)), max(1, round(size.height * scale))
            left, top = (cw - w) // 2, (ch - h) // 2
            photo = ImageTk.PhotoImage(picture.resize((w, h), Image.Resampling.LANCZOS))
            self.photos.append(photo)
            self.preview_bounds.append((left, top, w, h))
            canvas.delete("all")
            canvas.create_image(left, top, image=photo, anchor="nw")

            x = left + (col + 0.5) * w / size.width
            y = top + (row + 0.5) * h / size.height
            canvas.create_oval(x - 5, y - 5, x + 5, y + 5, outline="#111827", width=3)
            canvas.create_oval(x - 5, y - 5, x + 5, y + 5, outline="#ffffff", width=1)

    def inspect(self, event, index):
        if self.result is None:
            return
        left, top, w, h = self.preview_bounds[index]
        local_x, local_y = event.x - left, event.y - top
        if not (0 <= local_x < w and 0 <= local_y < h):
            return
        col = int((local_x + 0.5) * self.result.raster.width / w)
        row = int((local_y + 0.5) * self.result.raster.height / h)
        if self.result.sphere[row, col]:
            point = (row, col)
            if point in self.samples:
                self.selected_sample = self.samples.index(point)
                self.sample_choice.current(self.selected_sample)
            else:
                self.samples[self.selected_sample] = point
            self.refresh_preview()

    def save(self):
        if self.result is None or self.dirty:
            return
        selected = filedialog.askdirectory(title="Папка для изображений и измерений", parent=self.root)
        if not selected:
            return

        directory = Path(selected)
        paths = [
            directory / case / name
            for case in self.result.comparisons
            for name in IMAGE_FILENAMES
        ]
        paths.append(directory / "luminance.csv")
        if any(path.exists() for path in paths) and not messagebox.askyesno(
            "Заменить файлы",
            "В выбранной папке уже есть файлы результатов. Заменить их?",
            parent=self.root,
        ):
            return
        try:
            save_comparison(directory, self.result, self.samples)
        except OSError as exc:
            messagebox.showerror("Сохранение файлов", str(exc), parent=self.root)
            return
        self.status.configure(text="Сохранены PNG в папках white и color и файл luminance.csv.")


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()