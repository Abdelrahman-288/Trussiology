# Catalogue section files

One CSV per family, named as in `FAMILIES` in `src/trussiology/core/catalogue.py`
(for example `ipe.csv`). A family without a file is not offered in the Elements step.

Each file starts with `#` lines, then one header row and one row per size:

```
# Source: <the published standard or table, with its edition>
# Edition: <year and any amendment>
# Units: mm
name,A,Iy,Iz,Imin,Wel_y,Wpl_y,Wel_z,Wpl_z,iy,iz,It,Iw,mass,r
```

Values are copied from the published table in mm, mm², mm³, mm⁴, mm⁶ and kg/m. Enter a
value only from a table you can cite. Use 0 where the table has no value.

Status: no family is entered yet. See docs/verification.md (Sections, groups and materials).
