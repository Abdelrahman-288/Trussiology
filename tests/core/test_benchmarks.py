"""Benchmarks with closed-form answers from the mechanics of materials (listed in the README).

Each test builds the textbook structure and compares the solver with the hand formula. The
`verify` marker gives the title and source, and `bench.check` records the expected and the
computed value; scripts/make_verification_manual.py writes both into docs/verification-manual.pdf.
"""

import math

import pytest

from tests.bench import Bench
from trussiology.core.model import Member, MemberLoad, Node, Support, Truss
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
    t = Truss(
        nodes=[
            Node(1, -a, 0, Support.NORMAL),
            Node(2, a, 0, Support.NORMAL),
            Node(3, 0, -h, Fy=-P),
        ],
        members=[Member(1, 1, 3, E, A), Member(2, 2, 3, E, A)],
    )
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
    t = Truss(
        nodes=[
            Node(1, -w, 0, Support.NORMAL),
            Node(2, 0, 0, Support.NORMAL),
            Node(3, w, 0, Support.NORMAL),
            Node(4, 0, -h, Fy=-P),
        ],
        members=[Member(1, 1, 4, E, A), Member(2, 2, 4, E, A), Member(3, 3, 4, E, A)],
    )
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
    t = Truss(
        nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.NORMAL)],
        members=[Member(1, 1, 2, E, A, alpha=alpha, dT=dT)],
    )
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
        t = Truss(
            nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.ROLLER_Y, Fx=-P)],
            members=[Member(1, 1, 2, E, A, I, K=K)],
        )
        r = solve(t)
        bench.check(f"Buckling load, K = {K:g}", factor * math.pi**2 * E * I / 100,
                    r.buckling[1][0], "N")


# ---- frame elements (beam-columns) ------------------------------------------------------
# Closed-form beam results: Roark's Formulas for Stress and Strain (8th ed.), table 8.1,
# and the AISC Steel Construction Manual, table 3-23 ("Shears, moments and deflections").

EI_E, EI_I, EI_A, SPAN, W = 2.0e7, 800.0, 1.0e6, 600.0, 10.0  # A large: no axial shortening


def _beam(left, right, w1=W, w2=W, hinge_j=False, angle=-90.0):
    from trussiology.core.model import MemberLoad

    return Truss(
        nodes=[Node(1, 0, 0, left), Node(2, SPAN, 0, right)],
        members=[Member(1, 1, 2, EI_E, EI_A, EI_I, frame=True, hinge_j=hinge_j)],
        member_loads=[MemberLoad(1, w1, w2, angle)],
    )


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
    t = Truss(
        nodes=[Node(1, 0, 0, Support.FIXED), Node(2, L, 0, Fy=-P)],
        members=[Member(1, 1, 2, EI_E, EI_A, EI_I, frame=True)],
    )
    r = solve(t)
    bench.check("Downward deflection of the tip", P * L**3 / (3 * EI_E * EI_I), -r.u[2][1],
                "cm")
    bench.check("Rotation of the tip", P * L**2 / (2 * EI_E * EI_I), -r.rot[2], "rad")
    bench.check("Moment at the fixed end", -P * L, r.diagrams[1].M[0], "N·cm")
    assert r.determinacy == "Statically determinate"


def _portal(base, h, span, Ic, Ib):
    return Truss(
        nodes=[Node(1, 0, 0, base), Node(2, 0, h), Node(3, span, h), Node(4, span, 0, base)],
        members=[
            Member(1, 1, 2, EI_E, EI_A, Ic, frame=True),
            Member(2, 2, 3, EI_E, EI_A, Ib, frame=True),
            Member(3, 4, 3, EI_E, EI_A, Ic, frame=True),
        ],
    )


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
    members = [
        M(
            k + 1,
            k + 1,
            k + 2,
            STAB_E,
            1.0e6,
            STAB_I,
            frame=True,
            hinge_i=k == 0 and base == S.NORMAL,
            hinge_j=k == n - 1 and top in (S.ROLLER_X, S.NORMAL),
        )
        for k in range(n)
    ]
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
    members += [
        M(n + k + 1, n + 2 + k, n + 3 + k, 2.0e7, 1.0e6, 100.0, frame=True) for k in range(n)
    ]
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
    t = Truss(
        nodes=[N(1, 0, 0, S.NORMAL), N(2, a, 0, S.ROLLER_Y), N(3, a, a), N(4, 0, a, Fx=H)],
        members=[
            M(1, 1, 2, E, 10.0),
            M(2, 2, 3, E, 10.0),
            M(3, 3, 4, E, 10.0),
            M(4, 4, 1, E, 10.0),
            M(5, 1, 3, E, 10.0, only="tension"),
            M(6, 2, 4, E, 10.0, only="tension"),
        ],
    )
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


# ---- Phase 3: dynamics (mass, modal analysis, EN 1998-1 response spectrum) ----

RHO = 7850.0  # kg/m³ in N·m units: unit weight γ = ρ·g, so mass = γ·A·L / g = ρ·A·L
G_SI = 9.80665


def _simple_beam(n: int, consistent: bool = True):
    from trussiology.core.dynamics import modal
    from trussiology.core.units import N_M

    L, E, A, I = 4.0, 2.0e11, 0.01, 1.0e-4
    t = Truss(units=N_M, unit_weight=RHO * G_SI)
    t.nodes = [
        Node(
            k + 1,
            L * k / n,
            0.0,
            Support.NORMAL if k == 0 else Support.ROLLER_Y if k == n else Support.FREE,
        )
        for k in range(n + 1)
    ]
    t.members = [Member(k + 1, k + 1, k + 2, E, A, I, frame=True) for k in range(n)]
    exact = [(k * math.pi / L) ** 2 * math.sqrt(E * I / (RHO * A)) for k in (1, 3, 5)]
    return modal(t, consistent=consistent), exact


@pytest.mark.verify(title="Simply supported beam: natural frequencies and effective mass",
                    source="Chopra, Dynamics of Structures (ω_n = (nπ/L)²√(EI/ρA); m_eff = "
                    "8/(n²π²))")
def test_simply_supported_beam_frequencies_and_participation():
    """Simply supported beam: ω_n = (nπ/L)²·√(EI/ρA) for the symmetric modes n = 1, 3, 5.
    Their effective mass ratio in the bending direction is 8/(n²π²) (0.811, 0.090, 0.032)."""
    md, exact = _simple_beam(80, consistent=True)
    bending = [m for m in md.modes if m.ratio[1] > 1e-3][:3]
    for mode, w in zip(bending, exact, strict=True):
        assert mode.omega == pytest.approx(w, rel=1e-3)  # 80 elements
    for mode, n in zip(bending, (1, 3, 5), strict=True):
        assert mode.ratio[1] == pytest.approx(8 / (n * n * math.pi**2), rel=2e-2)  # O(h²), 80 el.


@pytest.mark.verify(title="Lumped mass: first bending frequency of a simple beam",
                    source="Chopra, Dynamics of Structures (closed form)")
def test_lumped_beam_frequencies_converge():
    """Lumped mass (translation only) with 10 elements still gives the first bending mode
    within 0.1 %, because a rotation with no mass is condensed out exactly."""
    md, exact = _simple_beam(10, consistent=False)
    first = next(m for m in md.modes if m.ratio[1] > 1e-3)
    assert first.omega == pytest.approx(exact[0], rel=1e-3)


@pytest.mark.verify(title="Two-storey shear frame frequencies",
                    source="Chopra, Dynamics of Structures (ω² = (3 ∓ √5)/2 · k/m)")
def test_two_storey_shear_frame_frequencies():
    """Two-storey shear building, equal floors (mass m) and equal storey stiffness k, with
    rigid floor beams (Chopra, Dynamics of Structures): ω² = (3 ∓ √5)/2 · k/m."""
    from trussiology.core.dynamics import modal
    from trussiology.core.units import N_M

    E, A, I, h, w, m = 2.0e11, 0.01, 2.0e-5, 3.0, 4.0, 5000.0
    t = Truss(units=N_M)
    t.nodes = [
        Node(1, 0, 0, Support.FIXED),
        Node(2, w, 0, Support.FIXED),
        Node(3, 0, h, mass=m / 2),
        Node(4, w, h, mass=m / 2),
        Node(5, 0, 2 * h, mass=m / 2),
        Node(6, w, 2 * h, mass=m / 2),
    ]
    t.members = [
        Member(1, 1, 3, E, A, I, frame=True),
        Member(2, 2, 4, E, A, I, frame=True),
        Member(3, 3, 5, E, A, I, frame=True),
        Member(4, 4, 6, E, A, I, frame=True),
        Member(5, 3, 4, E, A, I * 1e6, frame=True),
        Member(6, 5, 6, E, A, I * 1e6, frame=True),
    ]
    k = 2 * 12 * E * I / h**3  # two columns per storey, each 12EI/h³
    exact = [math.sqrt((3 - math.sqrt(5)) / 2 * k / m), math.sqrt((3 + math.sqrt(5)) / 2 * k / m)]
    md = modal(t)
    for mode, w_exact in zip(md.modes[:2], exact, strict=True):
        assert mode.omega == pytest.approx(w_exact, rel=1e-2)


@pytest.mark.verify(title="Base shear = effective mass × spectral acceleration",
                    source="Chopra, Dynamics of Structures; EN 1998-1 cl. 3.2.2.2")
def test_base_shear_is_effective_mass_times_spectral_acceleration():
    """For one mode the base shear is V = m_eff · Sa(T) (Chopra); with the spectrum of
    EN 1998-1 at T = 0.38 s (ground C, ag = 0.25 g, TB < T ≤ TC) Sa = 0.25 · 1.15 · 2.5 · g."""
    from trussiology.core.spectrum import Spectrum, analyse

    E, A, I, h, w, m = 2.0e11, 0.01, 2.0e-5, 3.0, 4.0, 5000.0
    from trussiology.core.units import N_M

    t = Truss(units=N_M)
    t.nodes = [
        Node(1, 0, 0, Support.FIXED),
        Node(2, w, 0, Support.FIXED),
        Node(3, 0, h, mass=m / 2),
        Node(4, w, h, mass=m / 2),
        Node(5, 0, 2 * h, mass=m / 2),
        Node(6, w, 2 * h, mass=m / 2),
    ]
    t.members = [
        Member(1, 1, 3, E, A, I, frame=True),
        Member(2, 2, 4, E, A, I, frame=True),
        Member(3, 3, 5, E, A, I, frame=True),
        Member(4, 4, 6, E, A, I, frame=True),
        Member(5, 3, 4, E, A, I * 1e6, frame=True),
        Member(6, 5, 6, E, A, I * 1e6, frame=True),
    ]
    s = analyse(t, Spectrum(0.25, "C", 1, "II", q=1.0), n_modes=1)
    mode = s.modal.modes[0]
    assert s.x.Sa[0] == pytest.approx(0.25 * 1.15 * 2.5 * G_SI, rel=1e-9)
    # the sign of a mode is arbitrary, so the size of the base shear is compared
    assert abs(s.x.base_modes[0]) == pytest.approx(mode.eff_mass[0] * s.x.Sa[0], rel=1e-9)


@pytest.mark.verify(title="EN 1998-1 elastic spectrum, type 1, ground C",
                    source="EN 1998-1:2004 cl. 3.2.2.2, table 3.2")
@pytest.mark.parametrize(
    ("T", "expected"),
    [
        (0.1, 0.25 * 1.15 * (1 + 0.1 / 0.2 * 1.5)),  # 0 ≤ T ≤ TB
        (0.3, 0.25 * 1.15 * 2.5),  # TB ≤ T ≤ TC (plateau)
        (1.0, 0.25 * 1.15 * 2.5 * 0.6 / 1.0),  # TC ≤ T ≤ TD
        (3.0, 0.25 * 1.15 * 2.5 * 0.6 * 2.0 / 9.0),  # T ≥ TD
    ],
)
def test_en1998_elastic_spectrum_branches(T, expected):
    """EN 1998-1 cl. 3.2.2.2, type 1, ground C (S = 1.15, TB = 0.2, TC = 0.6, TD = 2.0), η = 1."""
    from trussiology.core.spectrum import Spectrum

    assert Spectrum(0.25, "C", 1).elastic(T) == pytest.approx(expected, rel=1e-12)


@pytest.mark.verify(title="EN 1998-1 design spectrum and lower bound β·ag",
                    source="EN 1998-1:2004 cl. 3.2.2.5")
def test_en1998_design_spectrum_and_lower_bound():
    """cl. 3.2.2.5 with q = 2: Sd = ag·S·2.5/q on the plateau; on the descending branch the
    value is not below β·ag = 0.2·ag (β = 0.2), which governs for T = 3 s."""
    from trussiology.core.spectrum import Spectrum

    s = Spectrum(0.25, "C", 1, q=2.0)
    assert s.design(0.3) == pytest.approx(0.25 * 1.15 * 2.5 / 2, rel=1e-12)
    assert s.design(1.0) == pytest.approx(0.25 * 1.15 * 2.5 / 2 * 0.6, rel=1e-12)
    assert s.design(3.0) == pytest.approx(0.2 * 0.25, rel=1e-12)


@pytest.mark.verify(title="EN 1998-1 importance factor and type 2 spectrum",
                    source="EN 1998-1:2004 cl. 3.2.2.2, table 3.3, cl. 4.2.5")
def test_en1998_importance_and_type2_spectrum():
    """Importance class IV multiplies agR by γI = 1.4. Type 2, ground D (S = 1.8, TB = 0.1,
    TC = 0.3): the plateau for 0.1 s < T ≤ 0.3 s is 2.5·S·ag."""
    from trussiology.core.spectrum import Spectrum

    assert Spectrum(0.25, "C", 1, "IV").ag == pytest.approx(0.35, rel=1e-12)
    assert Spectrum(0.25, "D", 2).elastic(0.2) == pytest.approx(0.25 * 1.8 * 2.5, rel=1e-12)


# ---- 3D (core.space): closed forms for space trusses and frames ----
from trussiology.core import space as sp  # noqa: E402


@pytest.mark.verify(title="3D tripod under an apex load",
                    source="Statics of a space truss (closed form, method of joints)")
def test_space_tripod_closed_form():
    """Three pinned legs to an apex loaded straight down: each leg N = P·L/(3h) (compression),
    the apex drops δ = P·L³/(3h²·E·A), and the horizontal legs' pulls cancel."""
    a, h, P_ = 200.0, 300.0, 1000.0
    base = [(a, 0.0), (-a / 2, a * math.sqrt(3) / 2), (-a / 2, -a * math.sqrt(3) / 2)]
    nodes = [sp.SNode(1, 0.0, 0.0, h, F=(0.0, 0.0, -P_, 0.0, 0.0, 0.0))]
    nodes += [sp.SNode(k + 2, x, y, 0.0, fix=sp.PRESETS["pin"]) for k, (x, y) in enumerate(base)]
    members = [sp.SMember(k + 1, 1, k + 2, E, A) for k in range(3)]
    r = sp.solve(sp.Space(nodes=nodes, members=members))
    L = math.hypot(a, h)
    for k in (1, 2, 3):
        assert r.N[k] == pytest.approx(-P_ * L / (3 * h))
    assert r.u[1][2] == pytest.approx(-P_ * L**3 / (3 * h * h * E * A))
    assert r.u[1][0] == pytest.approx(0.0, abs=1e-12) and r.u[1][1] == pytest.approx(0.0, abs=1e-12)


@pytest.mark.verify(title="3D cantilever: tip bending and twist",
                    source="Gere & Goodno, Mechanics of Materials (beam deflection tables); φ = "
                    "ML/(GJ)")
def test_space_cantilever_with_torsion_and_bending():
    """A 3D cantilever along x: a tip force in z bends it about its local z axis
    (δ = P·L³/(3E·Iz)); a tip torque M about x twists it by φ = M·L/(G·J)."""
    E3, nu = 2.0e7, 0.3
    G, A, J, Iy, Iz, L = E3 / (2 * (1 + nu)), 10.0, 40.0, 20.0, 30.0, 100.0
    P_, M = 10.0, 5000.0
    nodes = [
        sp.SNode(1, 0.0, 0.0, 0.0, fix=sp.PRESETS["fixed"]),
        sp.SNode(2, 50.0, 0.0, 0.0),
        sp.SNode(3, L, 0.0, 0.0, F=(0.0, 0.0, -P_, M, 0.0, 0.0)),
    ]
    members = [
        sp.SMember(1, 1, 2, E3, A, G, J, Iy, Iz, frame=True),
        sp.SMember(2, 2, 3, E3, A, G, J, Iy, Iz, frame=True),
    ]
    r = sp.solve(sp.Space(nodes=nodes, members=members))
    assert r.u[3][2] == pytest.approx(-P_ * L**3 / (3 * E3 * Iz))
    assert r.u[3][3] == pytest.approx(M * L / (G * J))


@pytest.mark.verify(title="3D four-leg tower under an apex load",
                    source="Statics by symmetry (closed form)")
def test_space_four_leg_tower_closed_form():
    """A four-leg tower: four pinned legs from the corners of a square to one apex, loaded
    straight down at the apex. The load and the geometry are symmetric, so each leg carries
    P/4 of the vertical load: N = P·L/(4h) (compression), and the apex drops
    δ = P·L³/(4h²·E·A). No textbook tower was found: this is a symmetry check."""
    a, h, P_ = 150.0, 400.0, 2000.0
    corners = [(a, a), (-a, a), (-a, -a), (a, -a)]
    nodes = [sp.SNode(1, 0.0, 0.0, h, F=(0.0, 0.0, -P_, 0.0, 0.0, 0.0))]
    nodes += [sp.SNode(k + 2, x, y, 0.0, fix=sp.PRESETS["pin"]) for k, (x, y) in enumerate(corners)]
    members = [sp.SMember(k + 1, k + 2, 1, E, A) for k in range(4)]
    r = sp.solve(sp.Space(nodes=nodes, members=members))
    L = math.dist((a, a, 0.0), (0.0, 0.0, h))
    for k in range(1, 5):
        assert r.N[k] == pytest.approx(-P_ * L / (4 * h))
    assert r.u[1][2] == pytest.approx(-P_ * L**3 / (4 * h * h * E * A))
    assert r.u[1][0] == pytest.approx(0.0, abs=1e-9) and r.u[1][1] == pytest.approx(0.0, abs=1e-9)


# ---- 3D loads (Phase 9, item 3): closed forms, and the 2D solver as cross-check ----


E, A = 2.0e7, 50.0
IY, IZ, J, G = 500.0, 800.0, 1000.0, 7.7e6  # local y bends about Iz, local z about Iy


def _cantilever(load_lines: str, length: float = 300.0, elements: int = 1) -> sp.Space:
    nodes = ["node 1 0 0 0 fix=fixed"]
    members = []
    for k in range(1, elements + 1):
        nodes.append(f"node {k + 1} {length * k / elements:g} 0 0")
        members.append(
            f"member {k} {k} {k + 1} {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g}"
        )
    return sp.parse("\n".join(nodes + members) + "\n" + load_lines)


@pytest.mark.verify(title="3D cantilever under uniform load",
                    source="Gere & Goodno, Mechanics of Materials (beam deflection tables) "
                    "(qL⁴/8EI)")
def test_cantilever_under_uniform_load_matches_qL4_over_8EI():
    q, L = 2.0, 300.0
    m = _cantilever(f"mload member=1 uniform q=0,0,{-q:g}", L)
    tip = sp.solve(m).u[2][2]
    assert tip == pytest.approx(-q * L**4 / (8 * E * IZ), rel=1e-9)


@pytest.mark.verify(title="3D cantilever under a tip load",
                    source="Gere & Goodno, Mechanics of Materials (beam deflection tables) "
                    "(PL³/3EI)")
def test_cantilever_tip_load_matches_PL3_over_3EI():
    P, L = 50.0, 300.0
    m = _cantilever(f"nload node=2 load=0,0,{-P:g},0,0,0", L)
    assert sp.solve(m).u[2][2] == pytest.approx(-P * L**3 / (3 * E * IZ), rel=1e-9)


@pytest.mark.verify(title="3D member point load at the tip equals a nodal load",
                    source="Equivalence of loads (closed form)")
def test_cantilever_point_load_on_the_member_gives_the_same_tip_as_at_the_tip():
    # a point load at the free end of a member is the same as the nodal load there
    P, L = 50.0, 300.0
    on_member = _cantilever(f"mload member=1 point P=0,0,{-P:g} at={L:g}", L)
    assert sp.solve(on_member).u[2][2] == pytest.approx(-P * L**3 / (3 * E * IZ), rel=1e-9)


@pytest.mark.verify(title="3D self-weight of a frame equals its uniform load",
                    source="Definition of self-weight γA (closed form)")
def test_self_weight_of_a_frame_is_the_same_as_its_uniform_load():
    # gamma·A = q per length, the weight pulling down (−z): the same tip as a uniform load
    q, L = 2.0, 300.0
    gamma = q / A
    m = _cantilever("selfweight dir=0,0,-1", L)
    m.members[0].gamma = gamma
    assert sp.solve(m).u[2][2] == pytest.approx(-q * L**4 / (8 * E * IZ), rel=1e-9)


@pytest.mark.verify(title="3D simple beam with a mid-span load",
                    source="Gere & Goodno, Mechanics of Materials (beam deflection tables) "
                    "(PL³/48EI)")
def test_midspan_load_on_a_pinned_pinned_beam_matches_PL3_over_48EI():
    P, L = 40.0, 400.0
    text = f"""
node 1 0 0 0 fix=xxxx--
node 2 {L / 2:g} 0 0
node 3 {L:g} 0 0 fix=pin
member 1 1 2 {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g} relI=--r
member 2 2 3 {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g} relJ=--r
nload node=2 load=0,0,{-P:g},0,0,0
"""
    res = sp.solve(sp.parse(text))
    assert res.u[2][2] == pytest.approx(-P * L**3 / (48 * E * IZ), rel=1e-9)


@pytest.mark.verify(title="3D simple span: reactions under a point load",
                    source="Statics (Pb/L, Pa/L)")
def test_point_load_on_a_pinned_span_gives_the_statical_reactions_exactly():
    # P at a = L/4 on a pin-pin span: R1 = P·b/L, R2 = P·a/L, whatever the mesh
    P, L, a = 40.0, 400.0, 100.0
    text = f"""
node 1 0 0 0 fix=xxxx--
node 2 {L:g} 0 0 fix=pin
member 1 1 2 {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g} relI=--r relJ=--r
mload member=1 point P=0,0,{-P:g} at={a:g}
"""
    r = sp.solve(sp.parse(text)).reactions
    assert r[1][2] == pytest.approx(P * (L - a) / L, rel=1e-9)
    assert r[2][2] == pytest.approx(P * a / L, rel=1e-9)


@pytest.mark.verify(title="3D truss bar self-weight at its ends",
                    source="Statics (γAL/2 at each end)")
def test_hanging_truss_bar_carries_half_its_weight_at_each_end():
    # a bar from a fixed top to a free bottom: W = gamma·A·L in total; lumped at its ends
    gamma, A_, L = 0.001, 2.0, 500.0
    text = f"""
node 1 0 0 {L:g} fix=fixed
node 2 0 0 0 fix=xx----
member 1 1 2 {E:g} {A_:g} gamma={gamma:g}
selfweight dir=0,0,-1
"""
    res = sp.solve(sp.parse(text))
    W = gamma * A_ * L
    assert res.N[1] == pytest.approx(W / 2, rel=1e-9)  # the bottom half is carried by the bar
    assert res.reactions[1][2] == pytest.approx(W, rel=1e-9)


@pytest.mark.verify(title="3D planar frame with member loads",
                    source="Cross-check: the same model solved by the verified 2D solver")
def test_planar_frame_with_member_load_matches_the_2d_solver():
    # a cantilever along x with a uniform load: the 3D z is the 2D y (the bending plane)
    q, L = 3.0, 300.0
    m3 = _cantilever(
        f"mload member=1 uniform q=0,0,{-q:g}\nmload member=2 uniform q=0,0,{-q:g}", L, elements=2
    )
    res3 = sp.solve(m3)
    t2 = Truss(
        nodes=[Node(1, 0, 0, Support.FIXED), Node(2, L / 2, 0), Node(3, L, 0)],
        members=[Member(1, 1, 2, E, A, IZ, frame=True), Member(2, 2, 3, E, A, IZ, frame=True)],
        member_loads=[
            MemberLoad(1, q, q, angle=-90.0, case="D"),
            MemberLoad(2, q, q, angle=-90.0, case="D"),
        ],
    )
    res2 = solve(t2)  # the 2D solver
    assert res3.u[3][2] == pytest.approx(res2.u[3][1], rel=1e-9)
    assert res3.u[2][2] == pytest.approx(res2.u[2][1], rel=1e-9)


# ---- 3D internal forces (Phase 9, item 4): closed forms along a member ----
@pytest.mark.verify(title="3D moment diagrams under uniform load",
                    source="Gere & Goodno, Mechanics of Materials (beam deflection tables) "
                    "(qx²/2, qx(L−x)/2)")
def test_internal_moment_of_a_cantilever_and_a_simple_span_under_uniform_load():
    from trussiology.core.space_results import member_profile

    q, L = 2.0, 300.0
    cant = _cantilever(f"mload member=1 uniform q=0,0,{-q:g}", L)
    p = member_profile(cant, sp.solve(cant), 1, None, 11)
    assert p["Mz"][0] == pytest.approx(-q * L * L / 2, rel=1e-9)  # hogging at the wall
    assert p["Mz"][-1] == pytest.approx(0.0, abs=1e-6)
    assert p["Vy"][0] == pytest.approx(q * L, rel=1e-9)
    span = sp.parse(f"""
node 1 0 0 0 fix=xxxx--
node 2 {L:g} 0 0 fix=pin
member 1 1 2 {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g} relJ=--r
mload member=1 uniform q=0,0,{-q:g}
""")
    span_p = member_profile(span, sp.solve(span), 1, None, 11)
    assert span_p["Mz"][5] == pytest.approx(q * L * L / 8, rel=1e-9)  # sagging at midspan


@pytest.mark.verify(title="3D moment under a point load, dM/dx = V",
                    source="Gere & Goodno, Mechanics of Materials (beam deflection tables) (Pab/L)")
def test_internal_moment_of_a_point_load_is_Pab_over_L_and_dM_dx_is_the_shear():
    from trussiology.core.space_results import member_profile

    P, L, a = 40.0, 400.0, 100.0
    text = f"""
node 1 0 0 0 fix=xxxx--
node 2 {L:g} 0 0 fix=pin
member 1 1 2 {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g} relI=--r relJ=--r
mload member=1 point P=0,0,{-P:g} at={a:g}
"""
    m = sp.parse(text)
    p = member_profile(m, sp.solve(m), 1, None, 5)  # stations 0, 100, 200, 300, 400
    assert p["Mz"][1] == pytest.approx(P * a * (L - a) / L, rel=1e-9)
    # between the stations, dM/dx matches the shear (exact for a linear shear with stations)
    step = L / 4
    assert (p["Mz"][2] - p["Mz"][1]) / step == pytest.approx(
        (p["Vy"][1] + p["Vy"][2]) / 2, rel=1e-9
    )


# ---- 3D design checks (Phase 9, item 5): the 2D rules, and a closed form ----
def _triangle_3d(code: str = "") -> sp.Space:
    suffix = " code=en" if code else ""
    return sp.parse(f"""node 1 0 0 0 fix=pin
node 2 400 0 0 fix=-xx---
node 3 200 300 0 fix=--x---
member 1 1 3 2e7 1
member 2 2 3 2e7 1
member 3 1 2 2e7 1
nload node=3 load=0,-20000,0,0,0,0
design allowable=23500{suffix}
""")


@pytest.mark.verify(title="3D auto-size of a planar truss",
                    source="Cross-check: the same model solved by the verified 2D solver")
@pytest.mark.parametrize("code", ["", "EN 1993-1-1"])
def test_space_auto_size_matches_the_2d_auto_size_on_a_planar_truss(code):
    from trussiology.core.design import auto_size as auto_size_2d
    from trussiology.core.space_design import auto_size as auto_size_3d

    t = Truss(
        nodes=[
            Node(1, 0, 0, Support.NORMAL),
            Node(2, 400, 0, Support.ROLLER_Y),
            Node(3, 200, 300, Fy=-20000.0),
        ],
        members=[Member(1, 1, 3, 2e7, 1.0), Member(2, 2, 3, 2e7, 1.0), Member(3, 1, 2, 2e7, 1.0)],
    )
    t.allowable, t.design_code = 23500.0, code
    choice2d, failing2d = auto_size_2d(t)
    _model, choice3d, failing3d = auto_size_3d(_triangle_3d(code))
    assert failing2d == [] and failing3d == []
    assert choice3d == choice2d  # the same section for every bar, under both rules


@pytest.mark.verify(title="3D tension bar utilisation",
                    source="Definition: N/(A·σ_allow) (closed form)")
def test_tension_bar_utilisation_is_N_over_A_times_allowable():
    from trussiology.core.space_design import utilisation

    text = """node 1 0 0 0 fix=pin
node 2 300 0 0 fix=-xx---
member 1 1 2 2e7 4 Iy=10 Iz=10
nload node=2 load=8000,0,0,0,0,0
design allowable=2500
"""
    m = sp.parse(text)
    util = utilisation(m, sp.solve(m))
    assert util[1] == pytest.approx(8000 / (4.0 * 2500), rel=1e-9)


# ---- 3D stability and templates (Phase 9, item 6): closed forms and the 2D solver ----
def _column_3d(
    n: int,
    L: float,
    E: float,
    I: float,
    P: float = 0.0,
    H: float = 0.0,  # noqa: N803
    pdelta: bool = False,
) -> sp.Space:
    """A cantilever column along x, fixed at node 1, cut into n frame elements (E, I square)."""
    lines = ["node 1 0 0 0 fix=fixed"]
    lines += [f"node {k + 1} {L * k / n:g} 0 0" for k in range(1, n + 1)]
    lines += [
        f"member {k} {k} {k + 1} {E:g} 1 frame G=1 J=1 Iy={I:g} Iz={I:g}" for k in range(1, n + 1)
    ]
    lines.append(f"nload node={n + 1} load={-P:g},{H:g},0,0,0,0")
    if pdelta:
        lines.append("pdelta")
    return sp.parse("\n".join(lines) + "\n")


@pytest.mark.verify(title="3D Euler buckling of a cantilever column",
                    source="Timoshenko & Gere, Theory of Elastic Stability (K = 2)")
def test_euler_buckling_of_a_cantilever_column_in_3d():
    from trussiology.core.space import buckling_factors

    E, I, L, P = 1000.0, 1.0, 4.0, 100.0  # noqa: N806
    pcr = math.pi**2 * E * I / (4 * L * L)  # cantilever: π²EI/(4L²)
    lam = buckling_factors(_column_3d(8, L, E, I, P=P), count=3)
    assert lam[0] == pytest.approx(pcr / P, rel=1e-3)  # both bending planes give it
    assert lam[1] == pytest.approx(pcr / P, rel=1e-3)
    assert lam[2] == pytest.approx(9 * pcr / P, rel=1e-2)  # the next mode: (3π/2)² / (π/2)²


@pytest.mark.verify(title="3D P-Δ tip deflection of a cantilever",
                    source="Timoshenko & Gere, Theory of Elastic Stability (beam-column)")
def test_pdelta_tip_deflection_matches_the_beam_column_closed_form():
    E, I, L, P, H = 1000.0, 1.0, 4.0, 100.0, 1.0  # noqa: N806
    k = math.sqrt(P / (E * I))
    exact = H / P * (math.tan(k * L) / k - L)  # tip sway of a cantilever with axial compression
    r = sp.solve(_column_3d(8, L, E, I, P=P, H=H, pdelta=True))
    tip = max(r.u, key=lambda nid: nid)
    assert r.u[tip][1] == pytest.approx(exact, rel=1e-4)
    assert r.u[tip][1] > H * L**3 / (3 * E * I)  # larger than the first-order sway


@pytest.mark.verify(title="3D tension-only bracing",
                    source="Cross-check: the same model solved by the verified 2D solver")
def test_tension_only_bars_match_the_2d_solver():
    from trussiology.core.model import Member, Node, Support, Truss
    from trussiology.core.solver import solve as solve_2d

    L, H, F = 400.0, 300.0, 20000.0  # noqa: N806
    t = Truss(
        nodes=[
            Node(1, 0, 0, Support.NORMAL),
            Node(2, L, 0, Support.ROLLER_Y),
            Node(3, 0, H, Support.FREE, Fx=F),
            Node(4, L, H, Support.FREE),
        ],
        members=[
            Member(1, 1, 2, 2e7, 1.0),
            Member(2, 3, 4, 2e7, 1.0),
            Member(3, 1, 3, 2e7, 1.0),
            Member(4, 2, 4, 2e7, 1.0),
            Member(5, 1, 4, 2e7, 1.0, only="tension"),
            Member(6, 2, 3, 2e7, 1.0, only="tension"),
        ],
    )
    r2 = solve_2d(t)
    text = f"""node 1 0 0 0 fix=xxx---
node 2 {L:g} 0 0 fix=-xx---
node 3 0 {H:g} 0 fix=--x--- load={F:g},0,0,0,0,0
node 4 {L:g} {H:g} 0 fix=--x---
member 1 1 2 2e7 1
member 2 3 4 2e7 1
member 3 1 3 2e7 1
member 4 2 4 2e7 1
member 5 1 4 2e7 1 only=tension
member 6 2 3 2e7 1 only=tension
"""
    r3 = sp.solve(sp.parse(text))
    assert r3.slack == r2.slack == [6]
    for mid in r2.P:
        assert r3.N[mid] == pytest.approx(r2.P[mid], abs=1e-6)


@pytest.mark.verify(title="3D symmetric tower shares the load equally",
                    source="Statics by symmetry (closed form)")
@pytest.mark.parametrize("levels", [1, 3])
def test_symmetric_tower_shares_a_symmetric_load_equally(levels):
    from trussiology.core.space_templates import tower

    m = tower(4.0, 6.0, levels, 2e7, 1e-3)
    top = levels * 4
    P = 100.0  # noqa: N806
    loads = "".join(f"nload node={top + c} load=0,0,{-P / 4:g},0,0,0\n" for c in (1, 2, 3, 4))
    r = sp.solve(sp.parse(sp.to_text(m) + loads))
    for base in (1, 2, 3, 4):  # four equal legs by symmetry: each carries P/4 upward
        assert r.reactions[base][2] == pytest.approx(P / 4, rel=1e-9)
    # a horizontal reaction turns with its corner, so only the four together must balance
    assert sum(r.reactions[k][0] for k in (1, 2, 3, 4)) == pytest.approx(0.0, abs=1e-6)
    assert sum(r.reactions[k][1] for k in (1, 2, 3, 4)) == pytest.approx(0.0, abs=1e-6)
    assert sum(r.reactions[b][2] for b in (1, 2, 3, 4)) == pytest.approx(P, rel=1e-9)
