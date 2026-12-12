"""Benchmarks with closed-form answers from the mechanics of materials (listed in the README).

Each test builds the textbook structure and compares the solver with the hand formula.
"""

import math

import pytest

from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.solver import solve
from trussiology.core.templates import make

E, A, P = 2.0e7, 1.5, 1000.0


def test_two_bar_symmetric_truss():
    """Two equal bars at θ to the horizontal carry a load P: N = P/(2 sin θ),
    δ = P·L / (2·E·A·sin²θ)."""
    a, h = 4.0, 3.0
    L, s = math.hypot(a, h), h / math.hypot(a, h)
    t = Truss(nodes=[Node(1, -a, 0, Support.NORMAL), Node(2, a, 0, Support.NORMAL),
                     Node(3, 0, -h, Fy=-P)],
              members=[Member(1, 1, 3, E, A), Member(2, 2, 3, E, A)])
    r = solve(t)
    assert r.P[1] == pytest.approx(P / (2 * s)) and r.P[2] == pytest.approx(P / (2 * s))
    assert -r.u[3][1] == pytest.approx(P * L / (2 * E * A * s**2))


@pytest.mark.parametrize("theta", [20.0, 30.0, 45.0])
def test_three_bar_statically_indeterminate(theta):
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
    assert r.P[2] == pytest.approx(P / d)
    assert r.P[1] == pytest.approx(P * c**2 / d) and r.P[3] == pytest.approx(P * c**2 / d)
    assert -r.u[4][1] == pytest.approx(P * h / (E * A * d))
    assert r.determinacy == "Statically indeterminate (degree 1)"


def test_restrained_bar_heated():
    """A bar held between two walls and heated by ΔT: P = −E·A·α·ΔT, no movement."""
    alpha, dT = 1.2e-5, 40.0
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.NORMAL)],
              members=[Member(1, 1, 2, E, A, alpha=alpha, dT=dT)])
    r = solve(t)
    assert r.P[1] == pytest.approx(-E * A * alpha * dT)
    assert r.sigma[1] == pytest.approx(-E * alpha * dT)


def test_pratt_method_of_sections():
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
    assert r.P[chord.id] == pytest.approx(8 * P / h)


def test_euler_buckling_load():
    """Pinned-pinned strut: P_cr = π²EI/(KL)²; K = 0.5 gives four times the load."""
    I = 0.2  # noqa: E741
    for K, factor in ((1.0, 1.0), (0.5, 4.0)):
        t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.ROLLER_Y,
                                                             Fx=-P)],
                  members=[Member(1, 1, 2, E, A, I, K=K)])
        r = solve(t)
        assert r.buckling[1][0] == pytest.approx(factor * math.pi**2 * E * I / 100)


# ---- frame elements (beam-columns) ------------------------------------------------------
# Closed-form beam results: Roark's Formulas for Stress and Strain (8th ed.), table 8.1,
# and the AISC Steel Construction Manual, table 3-23 ("Shears, moments and deflections").

EI_E, EI_I, EI_A, SPAN, W = 2.0e7, 800.0, 1.0e6, 600.0, 10.0  # A large: no axial shortening


def _beam(left, right, w1=W, w2=W, hinge_j=False, angle=-90.0):
    from trussiology.core.model import MemberLoad
    return Truss(nodes=[Node(1, 0, 0, left), Node(2, SPAN, 0, right)],
                 members=[Member(1, 1, 2, EI_E, EI_A, EI_I, frame=True, hinge_j=hinge_j)],
                 member_loads=[MemberLoad(1, w1, w2, angle)])


def test_fixed_fixed_beam_uniform_load():
    """Fixed-fixed beam, uniform w (AISC 3-23 case 15): M_end = −wL²/12, M_mid = wL²/24,
    δ_mid = wL⁴/(384EI), reactions wL/2."""
    r = solve(_beam(Support.FIXED, Support.FIXED))
    d, L = r.diagrams[1], SPAN
    assert d.M[0] == pytest.approx(-W * L**2 / 12) and d.M[-1] == pytest.approx(-W * L**2 / 12)
    assert d.M[len(d.M) // 2] == pytest.approx(W * L**2 / 24)
    assert r.R[1][1] == pytest.approx(W * L / 2) and r.Rm[1] == pytest.approx(W * L**2 / 12)
    mid = Truss(nodes=[Node(1, 0, 0, Support.FIXED), Node(2, L / 2, 0),
                       Node(3, L, 0, Support.FIXED)],
                members=[Member(1, 1, 2, EI_E, EI_A, EI_I, frame=True),
                         Member(2, 2, 3, EI_E, EI_A, EI_I, frame=True)])
    from trussiology.core.model import MemberLoad
    mid.member_loads = [MemberLoad(1, W, W), MemberLoad(2, W, W)]
    assert -solve(mid).u[2][1] == pytest.approx(W * L**4 / (384 * EI_E * EI_I))


def test_propped_cantilever_uniform_load():
    """Fixed at one end, simply supported at the other (AISC 3-23 case 12): prop reaction
    3wL/8, fixed-end moment −wL²/8, largest sagging moment 9wL²/128 at 5L/8 from the fixed
    end. A rigid-end support with a moment release (hinge) gives the same answer."""
    L = SPAN
    for t in (_beam(Support.FIXED, Support.ROLLER_Y), _beam(Support.FIXED, Support.FIXED,
                                                            hinge_j=True)):
        r = solve(t)
        d = r.diagrams[1]
        assert r.R[2][1] == pytest.approx(3 * W * L / 8)
        assert d.M[0] == pytest.approx(-W * L**2 / 8)
        x, m = max(zip(d.x, d.M, strict=True), key=lambda p: p[1])
        assert m == pytest.approx(9 * W * L**2 / 128) and x == pytest.approx(5 * L / 8)


def test_fixed_fixed_beam_trapezoidal_load():
    """Fixed-fixed beam, load rising linearly from w1 to w2 (Roark table 8.1 case 2, uniform
    plus triangular): M_A = −(w1L²/12 + (w2 − w1)L²/30), M_B = −(w1L²/12 + (w2 − w1)L²/20),
    R_A = w1L/2 + 3(w2 − w1)L/20."""
    w1, w2, L = 4.0, 10.0, SPAN
    r = solve(_beam(Support.FIXED, Support.FIXED, w1, w2))
    d = r.diagrams[1]
    assert d.M[0] == pytest.approx(-(w1 * L**2 / 12 + (w2 - w1) * L**2 / 30))
    assert d.M[-1] == pytest.approx(-(w1 * L**2 / 12 + (w2 - w1) * L**2 / 20))
    assert r.R[1][1] == pytest.approx(w1 * L / 2 + 3 * (w2 - w1) * L / 20)


def test_simple_beam_shear_and_moment_diagrams():
    """Simply supported beam, uniform w: V = w(L/2 − x), M = wx(L − x)/2; N = 0. An inclined
    beam with a vertical load per unit length takes only its part across the beam,
    w·cos φ, so M_max = w·cos φ·L²/8."""
    L = SPAN
    d = solve(_beam(Support.NORMAL, Support.ROLLER_Y)).diagrams[1]
    for x, v, m, n in zip(d.x, d.V, d.M, d.N, strict=True):
        assert v == pytest.approx(W * (L / 2 - x), abs=1e-9 * W * L)
        assert m == pytest.approx(W * x * (L - x) / 2, abs=1e-9 * W * L**2)
        assert n == 0
    phi = math.radians(30)
    t = _beam(Support.NORMAL, Support.ROLLER_Y)
    t.nodes[1].x, t.nodes[1].y = L * math.cos(phi), L * math.sin(phi)
    t.nodes[1].support = Support.NORMAL
    assert solve(t).diagrams[1].peak("M")[1] == pytest.approx(W * math.cos(phi) * L**2 / 8)


def test_cantilever_tip_load():
    """Cantilever, point load P at the tip: δ = PL³/(3EI), θ = PL²/(2EI), M_fixed = −PL."""
    L = SPAN
    t = Truss(nodes=[Node(1, 0, 0, Support.FIXED), Node(2, L, 0, Fy=-P)],
              members=[Member(1, 1, 2, EI_E, EI_A, EI_I, frame=True)])
    r = solve(t)
    assert -r.u[2][1] == pytest.approx(P * L**3 / (3 * EI_E * EI_I))
    assert -r.rot[2] == pytest.approx(P * L**2 / (2 * EI_E * EI_I))
    assert r.diagrams[1].M[0] == pytest.approx(-P * L)
    assert r.determinacy == "Statically determinate"


def _portal(base, h, span, Ic, Ib):
    return Truss(nodes=[Node(1, 0, 0, base), Node(2, 0, h), Node(3, span, h),
                        Node(4, span, 0, base)],
                 members=[Member(1, 1, 2, EI_E, EI_A, Ic, frame=True),
                          Member(2, 2, 3, EI_E, EI_A, Ib, frame=True),
                          Member(3, 4, 3, EI_E, EI_A, Ic, frame=True)])


@pytest.mark.parametrize("ratio", [0.5, 1.0, 3.0])
def test_portal_frame_fixed_bases_sway(ratio):
    """Fixed-base portal, horizontal load H at the beam (Kleinlogel, Rigid Frame Formulas,
    rectangular frame with fixed bases), k = (I_b/I_c)(h/L):
    M_base = H·h·(3k + 1)/(2(6k + 1)), M_knee = H·h·3k/(2(6k + 1))."""
    h, L, Ic = 400.0, 800.0, 1000.0
    Ib = ratio * Ic
    k = (Ib / Ic) * (h / L)
    t = _portal(Support.FIXED, h, L, Ic, Ib)
    t.nodes[1].Fx = P
    r = solve(t)
    assert abs(r.Rm[1]) == pytest.approx(P * h * (3 * k + 1) / (2 * (6 * k + 1)), rel=1e-4)
    assert abs(r.diagrams[1].M[-1]) == pytest.approx(P * h * 3 * k / (2 * (6 * k + 1)),
                                                     rel=1e-4)
    assert r.Rm[1] == pytest.approx(r.Rm[4], rel=1e-4)  # antisymmetric: equal base moments


@pytest.mark.parametrize("ratio", [0.5, 1.0, 3.0])
def test_portal_frame_pinned_bases_gravity(ratio):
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
    assert beam.M[0] == pytest.approx(-mk, rel=1e-4)
    assert beam.M[len(beam.M) // 2] == pytest.approx(W * L**2 / 8 - mk, rel=1e-4)
    assert abs(r.R[1][0]) == pytest.approx(mk / h, rel=1e-4)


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


def test_pratt_with_continuous_chords_secondary_moments():
    """A Pratt truss whose chords run continuously through the joints (rigid frame
    elements) against the same truss pin-jointed. The axial forces barely change, and the
    secondary bending stress M·c/I stays a small part of the axial stress P/A (the classic
    result for secondary stresses in trusses, e.g. Timoshenko & Young, Theory of
    Structures). As the chords' I goes to zero the pin-jointed answer comes back."""
    pinned = solve(_pratt())
    chord_I, c = 150.0, 4.0  # a 8 cm deep chord section of 20 cm²
    rigid = solve(_pratt(chord_I))
    for k, p in pinned.P.items():
        assert rigid.P[k] == pytest.approx(p, rel=0.03, abs=0.01 * P)
    assert rigid.diagrams  # the chords carry moments now
    for k, d in rigid.diagrams.items():
        m = max(abs(v) for v in d.M)
        assert m > 0
        assert m * c / chord_I < 0.25 * max(abs(rigid.P[k]) / 20.0, 1.0)
    tiny = solve(_pratt(1e-6))
    for k, p in pinned.P.items():
        assert tiny.P[k] == pytest.approx(p, rel=1e-5, abs=1e-6 * P)


def test_frame_pinned_at_both_ends_is_a_truss_bar():
    """A frame element with a moment release at both ends has the stiffness of a truss bar:
    every result of a truss is unchanged when all its bars become pinned frames."""
    t = _pratt()
    base = solve(t)
    for m in t.members:
        m.frame, m.hinge_i, m.hinge_j, m.I = True, True, True, 50.0
    r = solve(t)
    for k, p in base.P.items():
        assert r.P[k] == pytest.approx(p, abs=1e-9 * P)
    for k, (u, v) in base.u.items():
        assert r.u[k] == pytest.approx((u, v), abs=1e-12)
    assert r.determinacy == base.determinacy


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


def test_simply_supported_beam_frequencies_and_participation():
    """Simply supported beam: ω_n = (nπ/L)²·√(EI/ρA) for the symmetric modes n = 1, 3, 5.
    Their effective mass ratio in the bending direction is 8/(n²π²) (0.811, 0.090, 0.032)."""
    md, exact = _simple_beam(80, consistent=True)
    bending = [m for m in md.modes if m.ratio[1] > 1e-3][:3]
    for mode, w in zip(bending, exact, strict=True):
        assert mode.omega == pytest.approx(w, rel=1e-3)  # 80 elements
    for mode, n in zip(bending, (1, 3, 5), strict=True):
        assert mode.ratio[1] == pytest.approx(8 / (n * n * math.pi**2), rel=2e-2)  # O(h²), 80 el.


def test_lumped_beam_frequencies_converge():
    """Lumped mass (translation only) with 10 elements still gives the first bending mode
    within 0.1 %, because a rotation with no mass is condensed out exactly."""
    md, exact = _simple_beam(10, consistent=False)
    first = next(m for m in md.modes if m.ratio[1] > 1e-3)
    assert first.omega == pytest.approx(exact[0], rel=1e-3)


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


def test_en1998_design_spectrum_and_lower_bound():
    """cl. 3.2.2.5 with q = 2: Sd = ag·S·2.5/q on the plateau; on the descending branch the
    value is not below β·ag = 0.2·ag (β = 0.2), which governs for T = 3 s."""
    from trussiology.core.spectrum import Spectrum

    s = Spectrum(0.25, "C", 1, q=2.0)
    assert s.design(0.3) == pytest.approx(0.25 * 1.15 * 2.5 / 2, rel=1e-12)
    assert s.design(1.0) == pytest.approx(0.25 * 1.15 * 2.5 / 2 * 0.6, rel=1e-12)
    assert s.design(3.0) == pytest.approx(0.2 * 0.25, rel=1e-12)


def test_en1998_importance_and_type2_spectrum():
    """Importance class IV multiplies agR by γI = 1.4. Type 2, ground D (S = 1.8, TB = 0.1,
    TC = 0.3): the plateau for 0.1 s < T ≤ 0.3 s is 2.5·S·ag."""
    from trussiology.core.spectrum import Spectrum

    assert Spectrum(0.25, "C", 1, "IV").ag == pytest.approx(0.35, rel=1e-12)
    assert Spectrum(0.25, "D", 2).elastic(0.2) == pytest.approx(0.25 * 1.8 * 2.5, rel=1e-12)
