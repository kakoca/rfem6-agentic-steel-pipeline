"""Projeção geométrica 2D das seções reais (Ue e RHS) para vistas DXF e SVG."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import assert_never

from detalhamento_garagem.domain import CrossSectionSpec, MemberRole, ProfileKind

type Point2D = tuple[float, float]
type Segment2D = tuple[Point2D, Point2D]


class ViewPlane(StrEnum):
    """Plano de projeção ortográfica para cálculo da largura real visível."""

    ELEVATION_XZ = "X-Z"
    FRONT_YZ = "Y-Z"
    PLAN_XY = "X-Y"


@dataclass(frozen=True, slots=True)
class BarRect2D:
    """Contorno real da barra projetada e suas linhas de abas/parede."""

    outer_poly: tuple[Point2D, Point2D, Point2D, Point2D]
    inner_segments: tuple[Segment2D, ...]
    hidden_segments: tuple[Segment2D, ...]
    centerline: Segment2D
    depth_mm: float


def _rot_point(x: float, y: float, angle_rad: float) -> Point2D:
    ca = math.cos(angle_rad)
    sa = math.sin(angle_rad)
    return (x * ca - y * sa, x * sa + y * ca)


def _offset_line(
    p1: Point2D,
    p2: Point2D,
    nx: float,
    ny: float,
    offset: float,
) -> Segment2D:
    return (
        (p1[0] + nx * offset, p1[1] + ny * offset),
        (p2[0] + nx * offset, p2[1] + ny * offset),
    )


def _visible_depth(
    sec: CrossSectionSpec,
    role: MemberRole,
    view: ViewPlane,
    rotation_rad: float,
) -> tuple[float, bool]:
    """Retorna (largura_visível_mm, está_vendo_alma_ou_largura_maior)."""
    rotated_90 = abs(math.sin(rotation_rad)) > 0.7
    match view:
        case ViewPlane.ELEVATION_XZ:
            if rotated_90:
                return (sec.width_mm, False)
            return (sec.height_mm, True)
        case ViewPlane.FRONT_YZ:
            match role:
                case MemberRole.PURLIN:
                    return (sec.height_mm, True)
                case MemberRole.BASE_STIFFENED | MemberRole.BASE_CLOSURE | MemberRole.COLUMN | MemberRole.CONTINUOUS_COLUMN:
                    return (sec.width_mm, False)
                case MemberRole.TRANSVERSE_BRACE:
                    return (sec.width_mm, False) if rotated_90 else (sec.height_mm, True)
                case MemberRole.MAIN_BEAM | MemberRole.LONGITUDINAL_BRACE | MemberRole.OTHER:
                    return (sec.width_mm, False)
                case unreachable:
                    assert_never(unreachable)
        case ViewPlane.PLAN_XY:
            return (sec.width_mm, False)
        case unreachable:
            assert_never(unreachable)


def project_bar_2d(
    p1: Point2D,
    p2: Point2D,
    sec: CrossSectionSpec,
    role: MemberRole,
    view: ViewPlane,
    rotation_rad: float,
) -> BarRect2D:
    """Projeta uma barra como polígono de dimensões reais com linhas de abas/parede."""
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    length = math.hypot(dx, dy)
    if length <= 1e-6:
        return BarRect2D(
            outer_poly=(p1, p1, p1, p1),
            inner_segments=(),
            hidden_segments=(),
            centerline=(p1, p2),
            depth_mm=0.0,
        )

    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    depth_mm, is_web_view = _visible_depth(sec, role, view, rotation_rad)
    half = depth_mm / 2.0

    top = _offset_line(p1, p2, nx, ny, half)
    bot = _offset_line(p1, p2, nx, ny, -half)
    outer_poly: tuple[Point2D, Point2D, Point2D, Point2D] = (top[0], top[1], bot[1], bot[0])

    inner_segments: list[Segment2D] = []
    hidden_segments: list[Segment2D] = []
    t = max(sec.thickness_mm, 1.0)

    match sec.profile_kind:
        case ProfileKind.RHS:
            wall_off = max(half - t, 1.0)
            hidden_segments.append(_offset_line(p1, p2, nx, ny, wall_off))
            hidden_segments.append(_offset_line(p1, p2, nx, ny, -wall_off))
        case ProfileKind.PLATE:
            pass
        case ProfileKind.UE:
            if is_web_view:
                flange_in = max(half - t, 1.0)
                inner_segments.append(_offset_line(p1, p2, nx, ny, flange_in))
                inner_segments.append(_offset_line(p1, p2, nx, ny, -flange_in))
                if sec.lip_mm > t:
                    lip_off = max(half - sec.lip_mm, 1.0)
                    hidden_segments.append(_offset_line(p1, p2, nx, ny, lip_off))
                    hidden_segments.append(_offset_line(p1, p2, nx, ny, -lip_off))
            else:
                web_in = max(half - t, 1.0)
                hidden_segments.append(_offset_line(p1, p2, nx, ny, -web_in))
        case unreachable:
            assert_never(unreachable)

    return BarRect2D(
        outer_poly=outer_poly,
        inner_segments=tuple(inner_segments),
        hidden_segments=tuple(hidden_segments),
        centerline=(p1, p2),
        depth_mm=depth_mm,
    )


def section_outline_polygons(
    sec: CrossSectionSpec,
    center: Point2D,
    scale: float = 1.0,
    angle_deg: float = 0.0,
) -> tuple[tuple[Point2D, ...], ...]:
    """Retorna os polígonos fechados da seção transversal real (CORTE AA / vista de topo)."""
    h = sec.height_mm * scale
    b = sec.width_mm * scale
    t = max(sec.thickness_mm * scale, 0.5)
    d = max(sec.lip_mm * scale, t * 2.0)
    ang = math.radians(angle_deg)
    cx, cy = center

    def place(pts: tuple[Point2D, ...]) -> tuple[Point2D, ...]:
        return tuple(
            (cx + rp[0], cy + rp[1])
            for lx, ly in pts
            for rp in (_rot_point(lx, ly, ang),)
        )

    match sec.profile_kind:
        case ProfileKind.RHS:
            hx, hy = b / 2.0, h / 2.0
            ihx, ihy = max(hx - t, 0.5), max(hy - t, 0.5)
            outer = ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
            inner = ((-ihx, -ihy), (ihx, -ihy), (ihx, ihy), (-ihx, ihy))
            return (place(outer), place(inner))
        case ProfileKind.PLATE:
            hx = max(t / 2.0, 1.0)
            hy = h / 2.0
            plate = ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))
            return (place(plate),)
        case ProfileKind.UE:
            x0, x1 = -b / 2.0, b / 2.0
            y0, y1 = -h / 2.0, h / 2.0
            lip_top = max(y1 - d, 0.0)
            lip_bot = min(y0 + d, 0.0)
            pts: tuple[Point2D, ...] = (
                (x0, y0),
                (x1, y0),
                (x1, lip_bot),
                (x1 - t, lip_bot),
                (x1 - t, y0 + t),
                (x0 + t, y0 + t),
                (x0 + t, y1 - t),
                (x1 - t, y1 - t),
                (x1 - t, lip_top),
                (x1, lip_top),
                (x1, y1),
                (x0, y1),
            )
            return (place(pts),)
        case unreachable:
            assert_never(unreachable)
