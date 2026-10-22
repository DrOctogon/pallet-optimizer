"""Arrangements for the Case Designer solver (task P3).

Pure integer functions over primitive tuples (controller ruling,
global-constraints.md): product orientations, ordered factorizations of
a count into `nx*ny*nz`, fixed-case counts, inside-dim derivation, axis
fixing on inside dims, allowed case uprights and the canonical case key.

Spec sections: §4.2 (orientation rules), §4.3 ("Case axes are fixed on
inside dims"), §5.1 step 2 (fixed-case count formula), §5.3
(canonicalization details).
"""

from collections.abc import Sequence

from palletopt_solver.models import Upright

# The product dimension ("L", "W" or "H") placed along each case axis
# (x, y, z), e.g. ("L", "W", "H") means the product's length is along
# case x, width along case y, height along case z.
type Orientation = tuple[str, str, str]

# Slice 1 footprint order (shared wording with `limits.upright_footprint`):
# upright H -> product (L, W) on the footprint, H vertical;
# upright W -> product (L, H) on the footprint, W vertical;
# upright L -> product (W, H) on the footprint, L vertical.
_FOOTPRINT_FOR_UPRIGHT: dict[Upright, Orientation] = {
    "H": ("L", "W", "H"),
    "W": ("L", "H", "W"),
    "L": ("W", "H", "L"),
}

# §4.2: the case axis that becomes vertical when the case stands upright
# on a given face. H -> z (normal stance), W -> y, L -> x.
_VERTICAL_AXIS_FOR_CASE_UPRIGHT: dict[Upright, int] = {"H": 2, "W": 1, "L": 0}


def product_orientations(
    dims_um: tuple[int, int, int], allowed_upright: Sequence[Upright]
) -> list[Orientation]:
    """All distinct product orientations (§4.2) for `dims_um` (length,
    width, height, in micrometres), restricted to `allowed_upright`.

    Uprights are considered in H, W, L order, filtered by `allowed_upright`.
    For each, the slice 1 footprint orientation is tried first, then its
    x/y swap. An orientation is dropped if the (px, py, pz) micrometre
    triple it actually produces equals an earlier one's (e.g. a cube
    product collapses to a single orientation).
    """
    length_um, width_um, height_um = dims_um
    axis_value = {"L": length_um, "W": width_um, "H": height_um}

    result: list[Orientation] = []
    seen_triples: list[tuple[int, int, int]] = []
    for upright in ("H", "W", "L"):
        if upright not in allowed_upright:
            continue
        base = _FOOTPRINT_FOR_UPRIGHT[upright]
        swapped = (base[1], base[0], base[2])
        for orientation in (base, swapped):
            triple = (
                axis_value[orientation[0]],
                axis_value[orientation[1]],
                axis_value[orientation[2]],
            )
            if triple in seen_triples:
                continue
            seen_triples.append(triple)
            result.append(orientation)
    return result


def ordered_factorizations(n: int) -> list[tuple[int, int, int]]:
    """Every ordered `(nx, ny, nz)` with `nx * ny * nz == n`, in
    lexicographic order (nx ascending, then ny ascending; nz is then
    fully determined).
    """
    result: list[tuple[int, int, int]] = []
    for nx in range(1, n + 1):
        if n % nx != 0:
            continue
        remainder = n // nx
        for ny in range(1, remainder + 1):
            if remainder % ny != 0:
                continue
            nz = remainder // ny
            result.append((nx, ny, nz))
    return result


def fixed_counts(
    inside_um: tuple[int, int, int],
    p_um: tuple[int, int, int],
    clearance_um: tuple[int, int, int],
    divider_um: int,
) -> tuple[int, int, int]:
    """Maximum grid counts per axis for a fixed inside case size (§5.1
    step 2): `n = floor((inside - c + d) / (p + d))` for length and
    width (dividers apply), `n = floor((inside - c) / p)` for height
    (dividers never apply to height, §4.3). Each count is clamped to
    >= 0.
    """
    inside_x, inside_y, inside_z = inside_um
    px, py, pz = p_um
    cx, cy, cz = clearance_um

    nx = max(0, (inside_x - cx + divider_um) // (px + divider_um)) if px + divider_um > 0 else 0
    ny = max(0, (inside_y - cy + divider_um) // (py + divider_um)) if py + divider_um > 0 else 0
    nz = max(0, (inside_z - cz) // pz) if pz > 0 else 0
    return (nx, ny, nz)


def inside_for(
    arr: tuple[int, int, int],
    p_um: tuple[int, int, int],
    clearance_um: tuple[int, int, int],
    divider_um: int,
) -> tuple[int, int, int]:
    """Inside dims of an arrangement (§4.3): `L_in = nx*px + (nx-1)*d +
    cx`, `W_in = ny*py + (ny-1)*d + cy`, `H_in = nz*pz + cz` (dividers
    never apply to height).
    """
    nx, ny, nz = arr
    px, py, pz = p_um
    cx, cy, cz = clearance_um

    inside_x = nx * px + (nx - 1) * divider_um + cx
    inside_y = ny * py + (ny - 1) * divider_um + cy
    inside_z = nz * pz + cz
    return (inside_x, inside_y, inside_z)


def fix_axes(
    nxyz: tuple[int, int, int],
    orientation: Orientation,
    inside: tuple[int, int, int],
) -> tuple[tuple[int, int, int], Orientation, tuple[int, int, int]]:
    """Case axes are fixed on inside dims (§4.3): swap x and y (counts,
    orientation and inside dims together) when the inside width exceeds
    the inside length, so the case's length is always its longer inside
    horizontal dimension.
    """
    if inside[1] > inside[0]:
        nx, ny, nz = nxyz
        ox, oy, oz = orientation
        ix, iy, iz = inside
        return (ny, nx, nz), (oy, ox, oz), (iy, ix, iz)
    return nxyz, orientation, inside


def allowed_case_uprights(
    orientation: Orientation,
    product_allowed: Sequence[Upright],
    case_allowed: Sequence[Upright],
) -> tuple[Upright, ...]:
    """Case uprights allowed on the pallet (§4.2), in H, W, L order: a
    case upright `u` is allowed iff `u` is in `case_allowed` and the
    product dimension that ends up vertical when the case stands on `u`
    (case upright H -> z, W -> y, L -> x) is in `product_allowed`.
    """
    result: list[Upright] = []
    for u in ("H", "W", "L"):
        if u not in case_allowed:
            continue
        vertical_axis = _VERTICAL_AXIS_FOR_CASE_UPRIGHT[u]
        if orientation[vertical_axis] in product_allowed:
            result.append(u)  # type: ignore[arg-type]
    return tuple(result)


def _format_allowance(value: float) -> str:
    """Minimal formatting for an allowance multiple: `2` not `2.0`,
    `2.5` kept as-is.
    """
    return format(value, "g")


def canonical_key(
    style: str,
    board_key: str,
    caliper_um: int,
    allow: tuple[float, float, float],
    dividers_on: bool,
    divider_um: int,
    outside_um: tuple[int, int, int],
    units: int,
    uprights: Sequence[Upright],
) -> str:
    """The canonical case key's stable string form (§5.3):
    `"<style>|<board>|<caliper_um>|<lt>,<wt>,<ht>|<0 or divider_um>|<L>x<W>x<H>|<units>|<uprights>"`.

    `uprights` is sorted into H, W, L order here (spec §5.3: "sorted
    allowed case uprights"), so callers passing the same set in a
    different order still get an identical key. The uprights part keeps
    the existing separator, which is the empty string (e.g. `("L", "H")`
    and `("H", "L")` both render as `"HL"`).
    """
    length_t, width_t, height_t = (_format_allowance(v) for v in allow)
    divider_part = str(divider_um) if dividers_on else "0"
    outside_length, outside_width, outside_height = outside_um
    sorted_uprights = sorted(uprights, key=("H", "W", "L").index)
    uprights_part = "".join(sorted_uprights)
    return (
        f"{style}|{board_key}|{caliper_um}|{length_t},{width_t},{height_t}|"
        f"{divider_part}|{outside_length}x{outside_width}x{outside_height}|"
        f"{units}|{uprights_part}"
    )
