# Method: direct stiffness method for 2D trusses

Trussiology follows the 10 lecture steps exactly. The **Stiffness matrix** step in the app shows each step with the numbers of the current truss, so every result can be traced back to a step.

Each element runs from node *i* to node *j*. Degrees of freedom (DOFs) are ordered u1, v1, u2, v2, …, where *u* is horizontal and *v* is vertical.

## Per element

1. **Length**
   L = √((xⱼ − xᵢ)² + (yⱼ − yᵢ)²)
2. **Angle** (in degrees)
   φ = atan2(yⱼ − yᵢ, xⱼ − xᵢ)
3. **Direction cosines**
   l = cos φ = Δx / L,  m = sin φ = Δy / L
4. **Axial stiffness**
   k = EA / L
5. **Element stiffness in global coordinates**, DOF order (uᵢ, vᵢ, uⱼ, vⱼ):

   ```
   k_e = (EA/L) · [  l²   lm  −l²  −lm
                     lm   m²  −lm  −m²
                    −l²  −lm   l²   lm
                    −lm  −m²   lm   m² ]
   ```

## Whole truss

6. **Assemble** the global stiffness matrix K (2n × 2n) by adding each k_e into the rows and columns of its four DOFs.
7. **Partition and solve.** DOFs blocked by a support are *restrained*. The rest are *free*. Solve
   K_ff · U_f = F_f.
   A load on a restrained DOF is an input error. If K_ff is singular, the truss is a mechanism. The app names the free DOFs that can move and stops. It never adds supports for you.
8. **Reactions** at restrained DOFs:
   R = K · U − F
9. **Element force:**
   P = (EA/L) · [ l(uⱼ − uᵢ) + m(vⱼ − vᵢ) ]
   Positive P is tension. Negative P is compression.
10. **Stress:**
    σ = P / A

## Extensions

- **Inclined roller** at angle α: the node's DOFs are rotated with
  T = [cos α  sin α; −sin α  cos α] into t (along the surface) and n (normal). The whole system becomes
  K' = T K Tᵀ, F' = T F, and n is restrained. After solving, U = Tᵀ U'. The reaction at the node is
  normal to the surface.
- **Settlement** U_s at restrained DOFs: K_ff · U_f = F_f − K_fs · U_s.
- **Temperature** ΔT with expansion coefficient α: the element's ends get the forces
  EA·α·ΔT · (−l, −m, l, m), added to F, and
  P = (EA/L) · [ l(uⱼ − uᵢ) + m(vⱼ − vᵢ) ] − EA·α·ΔT.
- **Buckling** (Euler, pinned ends): P_cr = π²EI / L². A compression element buckles when |P| ≥ P_cr.
  With I left blank, I = A² / (4π), a solid round bar of area A.

## Frame elements (beam-columns)

A frame element has three DOFs at each end, (u, v, θ). Nodes get a rotation θ only where a
frame end is rigidly joined to them, so a truss keeps u1, v1, u2, v2, … and a mixed model
numbers u, v, θ node by node.

- **Local stiffness**, DOF order (u'ᵢ, v'ᵢ, θᵢ, u'ⱼ, v'ⱼ, θⱼ), axial plus Euler-Bernoulli
  bending (no shear deformation):

  ```
  k' = [  EA/L      0         0      −EA/L      0         0
           0     12EI/L³    6EI/L²     0     −12EI/L³   6EI/L²
           0      6EI/L²    4EI/L      0      −6EI/L²   2EI/L
        −EA/L      0         0       EA/L      0         0
           0    −12EI/L³   −6EI/L²     0      12EI/L³  −6EI/L²
           0      6EI/L²    2EI/L      0      −6EI/L²   4EI/L  ]
  ```
- **Pinned end** (moment release): static condensation of the released rotation r,
  k'_c = k'_cc − k'_cr k'_rr⁻¹ k'_rc, and the same for the fixed-end loads. With both ends
  pinned this leaves the truss bar's EA/L.
- **Global**: k = Tᵀ k' T with T = diag(R, R), R = [l m 0; −m l 0; 0 0 1].
- **Loads along the element**, linear from w₁ to w₂ per unit length, split into an axial part
  q and a transverse part p in local axes. Fixed-end equivalent loads (local):
  F'ᵢ = L(2q₁ + q₂)/6, V'ᵢ = L(7p₁ + 3p₂)/20, Mᵢ = L²(3p₁ + 2p₂)/60,
  F'ⱼ = L(q₁ + 2q₂)/6, V'ⱼ = L(3p₁ + 7p₂)/20, Mⱼ = −L²(2p₁ + 3p₂)/60
  (wL/2 and ±wL²/12 for a uniform load). Tᵀ times them is added to F.
- **End forces**: f' = k' T d − f_eq = (f₁, …, f₆), local, acting on the element.
- **Internal forces** from end i: N(x) = −f₁ − ∫₀ˣ q, V(x) = f₂ + ∫₀ˣ p,
  M(x) = −f₃ + f₂ x + ∫₀ˣ (x − s) p(s) ds. N > 0 is tension, M > 0 sags (tension on the
  local −y side), V = dM/dx. They are exact for linear loads; the diagrams are sampled at
  21 points plus the point of zero shear, where M peaks.
- **Fixed support**: restrains u, v and θ; its moment reaction is K·U − F at θ.
- **Determinacy**: each element adds (its DOFs − 3) unknown end forces: 1 for a truss bar,
  3 for a rigid frame, 2 with one pinned end.

## Checks

- **Equilibrium residual:** the largest of |K_ff·U_f − F_f|, |ΣFx + ΣRx| and |ΣFy + ΣRy|. It should be close to zero.
- **Structure type:** with m elements, r restraints and n nodes, m + r = 2n is statically determinate. m + r > 2n is indeterminate, of degree m + r − 2n. With frames, each element counts its unknown end forces (see above) and the DOFs include the rotations.
- **Conditioning:** the condition number of K_ff. Very large values mean the results are sensitive to round-off.

## Stability (Phase 2)

- **Geometric stiffness.** With an element force P (tension positive): a truss bar adds
  (P/L)·[[S, −S], [−S, S]], S = [[m², −lm], [−lm, l²]]. A frame adds the local 6 × 6
  (P/30L)·[[0,0,0,0,0,0], [0,36,3L,0,−36,3L], [0,3L,4L²,0,−3L,−L²], [0,0,0,0,0,0],
  [0,−36,−3L,0,36,−3L], [0,3L,−L²,0,−3L,4L²]] before the hinges are condensed; with both
  ends pinned this is the bar's (P/L)·[1 −1; −1 1] in v.
- **P-Δ.** K_t(P) u = F, with P from the previous pass, repeated until u converges. Converged
  when K + K_g is positive definite on the free DOFs (Cholesky).
- **Buckling.** K φ = λ(−K_g) φ with K_g from the analysed loads. With K = LLᵀ and
  C = L⁻¹(−K_g)L⁻ᵀ, the eigenvalues of C are 1/λ; the positive ones give the load factors,
  and φ = L⁻ᵀy.
- **Tension-only / compression-only.** Each pass: a member is slack when the force its
  elongation gives, EA/L·(l Δu + m Δv) − EAαΔT, has the wrong sign; it is switched back on
  when the sign is right. The passes stop when no state changes.

## 3D (Phase 6)

The 3D model (`core/space.py`) has 3 DOF per node for truss bars and 6 for frame elements.
Each element's 12 × 12 local stiffness (axial, torsion, bending in the x-y and x-z planes;
the x-z coupling changes sign) is rotated with the 3 × 3 axes (x from node i to j, y in the
vertical plane with positive global Z, then the roll) and assembled. Released rotations
are condensed out per member, as in 2D. A rotation that every member releases has no
stiffness and is not a DOF. The stiffness is solved densely; a failed scaled Cholesky
pivot is a mechanism. Member forces are N (tension positive), and frame end actions are
the forces the node exerts on the member, in local axes.
