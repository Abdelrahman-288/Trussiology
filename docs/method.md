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

## Checks

- **Equilibrium residual:** the largest of |K_ff·U_f − F_f|, |ΣFx + ΣRx| and |ΣFy + ΣRy|. It should be close to zero.
- **Structure type:** with m elements, r restraints and n nodes, m + r = 2n is statically determinate. m + r > 2n is indeterminate, of degree m + r − 2n.
- **Conditioning:** the condition number of K_ff. Very large values mean the results are sensitive to round-off.
