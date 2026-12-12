"""Benchmarks with closed-form answers from the mechanics of materials (listed in the README).

Each test builds the textbook structure and compares the solver with the hand formula. The
`verify` marker gives the title and source, and `bench.check` records the expected and the
computed value; scripts/make_verification_manual.py writes both into docs/verification-manual.pdf.
"""

import math

import pytest

from tests.bench import Bench
from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.solver import solve
from trussiology.core.templates import make

E, A, P = 2.0e7, 1.5, 1000.0


@pytest.fixture
def bench(request: pytest.FixtureRequest) -> Bench:
    return Bench(request.node.nodeid)


@pytest.mark.verify(title="Two equal bars at a joint", source="Statics of a symmetric two-bar "
                    "truss; δ = PL/(2EA sin²θ) from the bar elongations")
def test_two_bar_symmetric_truss(bench):
    """Two equal bars at θ to the horizontal carry a load P: N = P/(2 sin θ),
    δ = P·L / (2·E·A·sin²θ)."""
    a, h = 4.0, 3.0
    L, s = math.hypot(a, h), h / math.hypot(a, h)
    t = Truss(nodes=[Node(1, -a, 0, Support.NORMAL), Node(2, a, 0, Support.NORMAL),
                     Node(3, 0, -h, Fy=-P)],
              members=[Member(1, 1, 3, E, A), Member(2, 2, 3, E, A)])
    r = solve(t)
    bench.check("Force in bar 1", P / (2 * s), r.P[1], "N")
    bench.check("Force in bar 2", P / (2 * s), r.P[2], "N")
    bench.check("Downward displacement of the joint", P * L / (2 * E * A * s**2), -r.u[3][1],
                "cm")


@pytest.mark.verify(title="Statically indeterminate three-bar truss", source="Timoshenko, "
                    "Strength of Materials (classic three-bar problem)")
@pytest.mark.parametrize("theta", [20.0, 30.0, 45.0])
def test_three_bar_statically_indeterminate(theta, bench):
    """Classic three-bar problem (Timoshenko, Strength of Materials): a vertical bar of
    length h and two bars at θ to it, same EA, load P at the joint.
    N_mid = P/(1 + 2cos³θ), N_side = P·cos²θ/(1 + 2cos³θ), δ = P·h/(EA·(1 + 2cos³θ))."""
    h, c = 5.0, math.cos(math.radians(theta))
    w = h * math.tan(math.radians(theta))
    t = Truss(nodes=[Node(1, -w, 0, Support.NORMAL), Node(2, 0, 0, Support.NORMAL),
                     Node(3, w, 0, Support.NORMAL), Node(4, 0, -h, Fy=-P)],
              members=[Member(1, 1, 4, E, A), Member(2, 2, 4, E, A), Member(3, 3, 4, E, A)])
    r = solve(t)
    d = 1 + 2 * c**3
    bench.check(f"Force in the middle bar, θ = {theta:g}°", P / d, r.P[2], "N")
    bench.check(f"Force in a side bar, θ = {theta:g}°", P * c**2 / d, r.P[1], "N")
    bench.check(f"Force in the other side bar, θ = {theta:g}°", P * c**2 / d, r.P[3], "N")
    bench.check(f"Downward displacement of the joint, θ = {theta:g}°",
                P * h / (E * A * d), -r.u[4][1], "cm")
    assert r.determinacy == "Statically indeterminate (degree 1)"


@pytest.mark.verify(title="Bar held between two walls and heated", source="Thermal stress: "
                    "P = −EAαΔT (Timoshenko, Strength of Materials)")
def test_restrained_bar_heated(bench):
    """A bar held between two walls and heated by ΔT: P = −E·A·α·ΔT, no movement."""
    alpha, dT = 1.2e-5, 40.0
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.NORMAL)],
              members=[Member(1, 1, 2, E, A, alpha=alpha, dT=dT)])
    r = solve(t)
    bench.check("Force in the bar", -E * A * alpha * dT, r.P[1], "N")
    bench.check("Stress in the bar", -E * alpha * dT, r.sigma[1], "N/cm²")


@pytest.mark.verify(title="Pratt truss by the method of sections", source="Statics: moments "
                    "about the top node of a cut through the bottom chord (hand calculation)")
def test_pratt_method_of_sections(bench):
    """Pratt truss, 6 panels of 2, height h, P at each top node. Cutting panel 2–3 and taking
    moments about the top node at x = 4: N_bottom = M(4)/h = (2.5P·4 − P·2)/h = 8P/h."""
    h = 3.0
    t = Truss()
    make("Pratt", 12.0, h, 6, E, A, t)
    for n in t.nodes:
        if n.y > 0:
            n.Fy = -P
    r = solve(t)
    chord = next(m for m in t.members if {(t.node(m.i).x, t.node(m.i).y),
                                          (t.node(m.j).x, t.node(m.j).y)} == {(4, 0), (6, 0)})
    bench.check("Force in the bottom chord panel 2–3", 8 * P / h, r.P[chord.id], "N")


@pytest.mark.verify(title="Euler buckling of a pinned strut", source="Euler: P_cr = "
                    "π²EI/(KL)², K = 1 and K = 0.5 (Timoshenko & Gere)")
def test_euler_buckling_load(bench):
    """Pinned-pinned strut: P_cr = π²EI/(KL)²; K = 0.5 gives four times the load."""
    I = 0.2  # noqa: E741
    for K, factor in ((1.0, 1.0), (0.5, 4.0)):
        t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.ROLLER_Y,
                                                             Fx=-P)],
                  members=[Member(1, 1, 2, E, A, I, K=K)])
        r = solve(t)
        bench.check(f"Buckling load, K = {K:g}", factor * math.pi**2 * E * I / 100,
                    r.buckling[1][0], "N")


# ---- frame elements (beam-columns) ------------------------------------------------------
# Closed-form beam results: Roark's Formulas for Stress and Strain (8th ed.), table 8.1,
# and the AISC Steel Construction Manual, table 3-23 ("Shears, moments and deflections").

EI_E, EI_I, EI_A, SPAN, W = 2.0e7, 800.0, 1.0e6, 600.0, 10.0  # A large: no axial shortening


def _beam(left, right, w1=W, w2=W, hinge_j=False, angle=-90.0):
    from trussiology.core.model import MemberLoad
    return Truss(nodes=[Node(1, 0, 0, left), Node(2, SPAN, 0, right)],
                 members=[Member(1, 1, 2, EI_E, EI_A, EI_I, frame=True, hinge_j=hinge_j)],
                 member_loads=[MemberLoad(1, w1, w2, angle)])


@pytest.mark.verify(title="Fixed-fixed beam, uniform load", source="AISC Steel Construction "
                    "Manual table 3-23 case 15; Roark table 8.1")
def test_fixed_fixed_beam_uniform_load(bench):
    """Fixed-fixed beam, uniform w (AISC 3-23 case 15): M_end = −wL²/12, M_mid = wL²/24,
    δ_mid = wL⁴/(384EI), reactions wL/2."""
    r = solve(_beam(Support.FIXED, Support.FIXED))
    d, L = r.diagrams[1], SPAN
    bench.check("Moment at the left end", -W * L**2 / 12, d.M[0], "N·cm")
    bench.check("Moment at the right end", -W * L**2 / 12, d.M[-1], "N·cm")
    bench.check("Moment at mid-span", W * L**2 / 24, d.M[len(d.M) // 2], "N·cm")
    bench.check("Vertical reaction at the left end", W * L / 2, r.R[1][1], "N")
    bench.check("Fixed-end moment reaction", W * L**2 / 12, r.Rm[1], "N·cm")
    mid = Truss(nodes=[Node(1, 0, 0, Support.FIXED), Node(2, L / 2, 0),
                       Node(3, L, 0, Support.FIXED)],
                members=[Member(1, 1, 2, EI_E, EI_A, EI_I, frame=True),
                         Member(2, 2, 3, EI_E, EI_A, EI_I, frame=True)])
    from trussiology.core.model import MemberLoad
    mid.member_loads = [MemberLoad(1, W, W), MemberLoad(2, W, W)]
    bench.check("Deflection at mid-span", W * L**4 / (384 * EI_E * EI_I), -solve(mid).u[2][1],
                "cm")


@pytest.mark.verify(title="Propped cantilever, uniform load", source="AISC Steel Construction "
                    "Manual table 3-23 case 12")
def test_propped_cantilever_uniform_load(bench):
    """Fixed at one end, simply supported at the other (AISC 3-23 case 12): prop reaction
    3wL/8, fixed-end moment −wL²/8, largest sagging moment 9wL²/128 at 5L/8 from the fixed
    end. A rigid-end support with a moment release (hinge) gives the same answer."""
    L = SPAN
    for label, t in (("prop", _beam(Support.FIXED, Support.ROLLER_Y)),
                     ("moment release", _beam(Support.FIXED, Support.FIXED, hinge_j=True))):
        r = solve(t)
        d = r.diagrams[1]
        x, m = max(zip(d.x, d.M, strict=True), key=lambda p: p[1])
        bench.check(f"Reaction at the support ({label})", 3 * W * L / 8, r.R[2][1], "N")
        bench.check(f"Fixed-end moment ({label})", -W * L**2 / 8, d.M[0], "N·cm")
        bench.check(f"Largest sagging moment ({label})", 9 * W * L**2 / 128, m, "N·cm")
        bench.check(f"Position of the largest moment ({label})", 5 * L / 8, x, "cm")


@pytest.mark.verify(title="Fixed-fixed beam, trapezoidal load", source="Roark's Formulas, "
                    "table 8.1 (uniform plus triangular load)")
def test_fixed_fixed_beam_trapezoidal_load(bench):
    """Fixed-fixed beam, load rising linearly from w1 to w2 (Roark table 8.1 case 2, uniform
    plus triangular): M_A = −(w1L²/12 + (w2 − w1)L²/30), M_B = −(w1L²/12 + (w2 − w1)L²/20),
    R_A = w1L/2 + 3(w2 − w1)L/20."""
    w1, w2, L = 4.0, 10.0, SPAN
    r = solve(_beam(Support.FIXED, Support.FIXED, w1, w2))
    d = r.diagrams[1]
    bench.check("Moment at the left end", -(w1 * L**2 / 12 + (w2 - w1) * L**2 / 30), d.M[0],
                "N·cm")
    bench.check("Moment at the right end", -(w1 * L**2 / 12 + (w2 - w1) * L**2 / 20), d.M[-1],
                "N·cm")
    bench.check("Vertical reaction at the left end", w1 * L / 2 + 3 * (w2 - w1) * L / 20,
                r.R[1][1], "N")


@pytest.mark.verify(title="Simply supported beam: shear and moment", source="AISC Steel "
                    "Manual table 3-23 case 1; inclined beam by the cos φ rule")
def test_simple_beam_shear_and_moment_diagrams(bench):
    """Simply supported beam, uniform w: V = w(L/2 − x), M = wx(L − x)/2; N = 0. An inclined
    beam with a vertical load per unit length takes only its part across the beam,
    w·cos φ, so M_max = w·cos φ·L²/8."""
    L = SPAN
    d = solve(_beam(Support.NORMAL, Support.ROLLER_Y)).diagrams[1]
    dv = max(abs(v - W * (L / 2 - x)) for x, v in zip(d.x, d.V, strict=True))
    dm = max(abs(m - W * x * (L - x) / 2) for x, m in zip(d.x, d.M, strict=True))
    bench.check("Largest difference from V = w(L/2 − x) along the beam", 0.0, dv, "N",
                abs_tol=1e-9 * W * L)
    bench.check("Largest difference from M = wx(L − x)/2 along the beam", 0.0, dm, "N·cm",
                abs_tol=1e-9 * W * L**2)
    assert all(n == 0 for n in d.N)
    phi = math.radians(30)
    t = _beam(Support.NORMAL, Support.ROLLER_Y)
    t.nodes[1].x, t.nodes[1].y = L * math.cos(phi), L * math.sin(phi)
    t.nodes[1].support = Support.NORMAL
    bench.check("Largest moment of the inclined beam (30°)", W * math.cos(phi) * L**2 / 8,
                solve(t).diagrams[1].peak("M")[1], "N·cm")


@pytest.mark.verify(title="Cantilever with a tip load", source="Cantilever formulas: "
                    "δ = PL³/(3EI), θ = PL²/(2EI) (AISC table 3-23 case 22)")
def test_cantilever_tip_load(bench):
    """Cantilever, point load P at the tip: δ = PL³/(3EI), θ = PL²/(2EI), M_fixed = −PL."""
    L = SPAN
    t = Truss(nodes=[Node(1, 0, 0, Support.FIXED), Node(2, L, 0, Fy=-P)],
              members=[Member(1, 1, 2, EI_E, EI_A, EI_I, frame=True)])
    r = solve(t)
    bench.check("Downward deflection of the tip", P * L**3 / (3 * EI_E * EI_I), -r.u[2][1],
                "cm")
    bench.check("Rotation of the tip", P * L**2 / (2 * EI_E * EI_I), -r.rot[2], "rad")
    bench.check("Moment at the fixed end", -P * L, r.diagrams[1].M[0], "N·cm")
    assert r.determinacy == "Statically determinate"


def _portal(base, h, span, Ic, Ib):
    return Truss(nodes=[Node(1, 0, 0, base), Node(2, 0, h), Node(3, span, h),
                        Node(4, span, 0, base)],
                 members=[Member(1, 1, 2, EI_E, EI_A, Ic, frame=True),
                          Member(2, 2, 3, EI_E, EI_A, Ib, frame=True),
                          Member(3, 4, 3, EI_E, EI_A, Ic, frame=True)])


@pytest.mark.verify(title="Portal frame, fixed bases, sway", source="Kleinlogel, Rigid Frame "
                    "Formulas (rectangular frame, fixed bases)")
@pytest.mark.parametrize("ratio", [0.5, 1.0, 3.0])
def test_portal_frame_fixed_bases_sway(ratio, bench):
    """Fixed-base portal, horizontal load H at the beam (Kleinlogel, Rigid Frame Formulas,
    rectangular frame with fixed bases), k = (I_b/I_c)(h/L):
    M_base = H·h·(3k + 1)/(2(6k + 1)), M_knee = H·h·3k/(2(6k + 1))."""
    h, L, Ic = 400.0, 800.0, 1000.0
    Ib = ratio * Ic
    k = (Ib / Ic) * (h / L)
    t = _portal(Support.FIXED, h, L, Ic, Ib)
    t.nodes[1].Fx = P
    r = solve(t)
    bench.check(f"Base moment, I_b/I_c = {ratio:g}", P * h * (3 * k + 1) / (2 * (6 * k + 1)),
                abs(r.Rm[1]), "N·cm", rel=1e-4)
    bench.check(f"Knee moment, I_b/I_c = {ratio:g}", P * h * 3 * k / (2 * (6 * k + 1)),
                abs(r.diagrams[1].M[-1]), "N·cm", rel=1e-4)
    bench.check("Base moment, right against left (antisymmetric)", r.Rm[1], r.Rm[4], "N·cm",
                rel=1e-4)


@pytest.mark.verify(title="Portal frame, pinned bases, gravity", source="Kleinlogel, Rigid "
                    "Frame Formulas (rectangular frame, pinned bases)")
@pytest.mark.parametrize("ratio", [0.5, 1.0, 3.0])
def test_portal_frame_pinned_bases_gravity(ratio, bench):
    """Pinned-base portal, uniform w on the beam (Kleinlogel, rectangular frame with pinned
    bases):
    M_knee = −wL²/(4(2k + 3)), horizontal thrust H = wL²/(4h(2k + 3)), mid-span moment
    wL²/8 − |M_knee|."""
    from trussiology.core.model import MemberLoad
    h, L, Ic = 400.0, 800.0, 1000.0
    k = ratio * (h / L)
    t = _portal(Support.NORMAL, h, L, Ic, ratio * Ic)
    t.member_loads = [MemberLoad(2, W, W)]
    r = solve(t)
    mk = W * L**2 / (4 * (2 * k + 3))
    beam = r.diagrams[2]
    bench.check(f"Knee moment, I_b/I_c = {ratio:g}", -mk, beam.M[0], "N·cm", rel=1e-4)
    bench.check(f"Mid-span moment, I_b/I_c = {ratio:g}", W * L**2 / 8 - mk,
                beam.M[len(beam.M) // 2], "N·cm", rel=1e-4)
    bench.check(f"Horizontal thrust at the left base, I_b/I_c = {ratio:g}", mk / h,
                abs(r.R[1][0]), "N", rel=1e-4)


def _pratt(chord_I=None):
    t = Truss()
    make("Pratt", 1200.0, 200.0, 6, 2.0e7, 20.0, t)
    for n in t.nodes:
        if n.y == 0 and 0 < n.x < 1200:
            n.Fy = -P
    if chord_I is not None:  # chords continuous through the joints, webs still pinned
        for m in t.members:
            if t.node(m.i).y == t.node(m.j).y:
                m.frame, m.I = True, chord_I
    return t


@pytest.mark.verify(title="Pratt truss with continuous chords", source="Secondary stresses "
                    "in trusses (Timoshenko & Young, Theory of Structures); pin-jointed "
                    "truss as the check")
def test_pratt_with_continuous_chords_secondary_moments(bench):
    """A Pratt truss whose chords run continuously through the joints (rigid frame
    elements) against the same truss pin-jointed. The axial forces barely change, and the
    secondary bending stress M·c/I stays a small part of the axial stress P/A (the classic
    result for secondary stresses in trusses, e.g. Timoshenko & Young, Theory of
    Structures). As the chords' I goes to zero the pin-jointed answer comes back."""
    pinned = solve(_pratt())
    chord_I, c = 150.0, 4.0  # a 8 cm deep chord section of 20 cm²
    rigid = solve(_pratt(chord_I))
    # per member: the change must lie within 3 % of its force or 1 % of P (the allowance)
    change = max(abs(rigid.P[k] - p) / max(0.03 * abs(p), 0.01 * P)
                 for k, p in pinned.P.items())
    bench.limit("Largest axial-force change, as a fraction of its allowance (3 %, 1 % of P)",
                1.0, change)
    assert rigid.diagrams  # the chords carry moments now
    ratio = max(max(abs(v) for v in d.M) * c / chord_I / max(abs(rigid.P[k]) / 20.0, 1.0)
                for k, d in rigid.diagrams.items())
    bench.limit("Largest secondary stress as a fraction of the axial stress", 0.25, ratio)
    tiny = solve(_pratt(1e-6))
    back = max(abs(tiny.P[k] - p) / max(1e-5 * abs(p), 1e-6 * P) for k, p in pinned.P.items())
    bench.limit("Force with chord I → 0, as a fraction of its allowance (1e-5, 1e-6 of P)",
                1.0, back)


@pytest.mark.verify(title="Truss bars as frames pinned at both ends", source="Consistency "
                    "check: moment releases by static condensation (must equal the truss)")
def test_frame_pinned_at_both_ends_is_a_truss_bar(bench):
    """A frame element with a moment release at both ends has the stiffness of a truss bar:
    every result of a truss is unchanged when all its bars become pinned frames."""
    t = _pratt()
    base = solve(t)
    for m in t.members:
        m.frame, m.hinge_i, m.hinge_j, m.I = True, True, True, 50.0
    r = solve(t)
    bench.check("Largest force difference from the truss", 0.0,
                max(abs(r.P[k] - p) for k, p in base.P.items()), "N", abs_tol=1e-9 * P)
    bench.check("Largest displacement difference from the truss", 0.0,
                max(abs(r.u[k][i] - uv[i]) for k, uv in base.u.items() for i in (0, 1)), "cm",
                abs_tol=1e-12)
    assert r.determinacy == base.determinacy


# ---- stability (Phase 2): buckling, P-Δ, tension-only members ----------------------------

from trussiology.core.stability import buckling_modes  # noqa: E402

STAB_E, STAB_I, STAB_L = 2.0e7, 100.0, 300.0


def _column(n, base, top):
    """Frame column, n elements, pinned ends where a pin or a roller holds it."""
    from trussiology.core.model import Member as M
    from trussiology.core.model import Node as N
    from trussiology.core.model import Support as S

    nodes = [N(k + 1, 0.0, STAB_L * k / n) for k in range(n + 1)]
    nodes[0].support, nodes[-1].support = base, top
    members = [M(k + 1, k + 1, k + 2, STAB_E, 1.0e6, STAB_I, frame=True,
                 hinge_i=k == 0 and base == S.NORMAL,
                 hinge_j=k == n - 1 and top in (S.ROLLER_X, S.NORMAL)) for k in range(n)]
    return Truss(nodes=nodes, members=members)


@pytest.mark.verify(title="Euler column buckling for each end condition", source="Timoshenko "
                    "& Gere, Theory of Elastic Stability (K = 1, 0.699, 0.5, 2)")
@pytest.mark.parametrize(("base", "top", "K"), [
    ("NORMAL", "ROLLER_X", 1.0),  # pinned-pinned: sidesway held at the top
    ("FIXED", "ROLLER_X", math.pi / 4.493409),  # fixed-pinned: K = 0.699 (tan x = x)
    ("FIXED", "FIXED", 0.5),  # fixed-fixed: the top is held in u and θ
    ("FIXED", "FREE", 2.0),  # fixed-free cantilever
])
def test_euler_column_buckling_for_each_effective_length(base, top, K, bench):
    """P_cr = π²EI/(KL)² for K = 1, 0.7, 0.5 and 2 (Euler; Timoshenko & Gere, *Theory of
    Elastic Stability*). Ten elements per column. The fixed-fixed column is
    given its compression directly: an inextensible column buckles the same wherever
    the load is applied, and a fixed top cannot take the load in the same DOF."""
    from trussiology.core.model import Support as S

    t = _column(10, getattr(S, base), getattr(S, top))
    axial = {m.id: -1.0 for m in t.members}  # compression 1 in every element
    (mode,) = buckling_modes(t, 1, axial)
    bench.check(f"Buckling load, K = {K:.3f} (base {base}, top {top})",
                math.pi**2 * STAB_E * STAB_I / (K * STAB_L) ** 2, mode.load_factor, "N",
                rel=1e-3)


@pytest.mark.verify(title="Second buckling mode of a pinned column", source="Timoshenko & "
                    "Gere, Theory of Elastic Stability (sin 2πy/L)")
def test_euler_second_mode_of_a_pinned_column_is_four_times_the_first(bench):
    """The second pinned-pinned mode is sin(2πy/L): P = 4π²EI/L²."""
    from trussiology.core.model import Support as S

    t = _column(12, S.NORMAL, S.ROLLER_X)
    first, second = buckling_modes(t, 2, {m.id: -1.0 for m in t.members})
    bench.check("Second-mode load against four times the first", 4 * first.load_factor,
                second.load_factor, "N", rel=5e-3)


@pytest.mark.verify(title="Portal frame sway buckling with a rigid beam", source="Kleinlogel, "
                    "Rigid Frame Formulas (sway case, K = 1 per column)")
def test_portal_frame_sway_buckling_with_a_rigid_beam(bench):
    """Fixed-base portal, rigid beam, gravity on the column tops. The beam holds the column tops
    against rotation and lets them sway, so each column buckles as K = 1 (the top
    slope and the base slope are zero; the shear in the columns is zero): P_cr = π²EI/h²
    each. Kleinlogel, *Rigid Frame Formulas*; the sway case of the alignment chart."""
    from trussiology.core.model import Member as M
    from trussiology.core.model import Node as N
    from trussiology.core.model import Support as S

    h, w, P, EI = 300.0, 400.0, 1000.0, 2.0e7 * 100.0
    n = 10
    nodes = [N(k + 1, 0.0, h * k / n, S.FIXED if k == 0 else S.FREE) for k in range(n + 1)]
    nodes += [N(n + 2 + k, w, h * k / n, S.FIXED if k == 0 else S.FREE) for k in range(n + 1)]
    members = [M(k + 1, k + 1, k + 2, 2.0e7, 1.0e6, 100.0, frame=True) for k in range(n)]
    members += [M(n + k + 1, n + 2 + k, n + 3 + k, 2.0e7, 1.0e6, 100.0, frame=True)
                for k in range(n)]
    members.append(M(2 * n + 1, n + 1, 2 * n + 2, 2.0e7, 1.0e6, 1.0e4 * 100.0, frame=True))
    nodes[n].Fy = -P
    nodes[2 * n + 1].Fy = -P
    t = Truss(nodes=nodes, members=members)
    (mode,) = buckling_modes(t, 1)
    bench.check("Sway buckling load factor (load on both column tops)",
                math.pi**2 * EI / h**2 / P, mode.load_factor, rel=1e-3)


@pytest.mark.verify(title="Braced panel with a tension-only diagonal", source="Hand "
                    "calculation by the method of joints (diagonal BD slack)")
def test_braced_panel_with_tension_only_diagonal_against_the_hand_result(bench):
    """Square panel, pin at A (bottom left), roller at B (bottom right), H = 1000 to the right
    at D (top left). Under the sway, AC is in tension and BD in compression, so BD is
    slack. With BD gone the panel is determinate and by joints: N_AC = √2·H,
    N_CD = N_BC = −H, N_AB = N_AD = 0, R_Ax = −H, R_Ay = −H, R_By = H."""
    from trussiology.core.model import Member as M
    from trussiology.core.model import Node as N
    from trussiology.core.model import Support as S

    a, H = 300.0, 1000.0
    t = Truss(nodes=[N(1, 0, 0, S.NORMAL), N(2, a, 0, S.ROLLER_Y), N(3, a, a),
                     N(4, 0, a, Fx=H)],
              members=[M(1, 1, 2, E, 10.0), M(2, 2, 3, E, 10.0), M(3, 3, 4, E, 10.0),
                       M(4, 4, 1, E, 10.0), M(5, 1, 3, E, 10.0, only="tension"),
                       M(6, 2, 4, E, 10.0, only="tension")])
    r = solve(t)
    assert r.slack == [6]
    bench.check("Force in the tension diagonal AC", math.sqrt(2) * H, r.P[5], "N")
    bench.check("Force in the bar CD", -H, r.P[2], "N")
    bench.check("Force in the bar BC", -H, r.P[3], "N")
    bench.check("Force in the bar AB", 0.0, r.P[1], "N", abs_tol=1e-6)
    bench.check("Force in the bar AD", 0.0, r.P[4], "N", abs_tol=1e-6)
    bench.check("Horizontal reaction at A", -H, r.R[1][0], "N")
    bench.check("Vertical reaction at A", -H, r.R[1][1], "N")
    bench.check("Vertical reaction at B", H, r.R[2][1], "N")


@pytest.mark.verify(title="Cantilever under P-Δ", source="Timoshenko & Gere, Theory of "
                    "Elastic Stability (beam-column, exact closed form)")
@pytest.mark.parametrize("P", [2000.0, 5000.0])
def test_cantilever_pdelta_against_the_closed_form(P, bench):
    """Cantilever, tip load H sideways and compression P at the tip. Exact beam-column
    (Timoshenko & Gere, *Theory of Elastic Stability*): with u = L√(P/EI),
    δ = (HL³/3EI)·3(tan u − u)/u³. Ten frame elements give the same to 1e-6."""
    from trussiology.core.model import Support as S

    H, n = 10.0, 10
    t = _column(n, S.FIXED, S.FREE)
    t.nodes[-1].Fx, t.nodes[-1].Fy = H, -P
    t.second_order = True
    u = STAB_L * math.sqrt(P / (STAB_E * STAB_I))
    closed = H * STAB_L**3 / (3 * STAB_E * STAB_I) * 3 * (math.tan(u) - u) / u**3
    bench.check(f"Sideways tip deflection under P = {P:g} N", closed, solve(t).u[n + 1][0],
                "cm", rel=1e-6)
