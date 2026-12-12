"""Elements step: the section picker by family and the design group field."""

import pytest

from trussiology.core.sections import section_in


@pytest.mark.gui
def test_family_then_size_and_group_field(app):
    from trussiology.resources import resource_path

    assert app.open_path(resource_path("examples", "example1.json"), example=True)
    app.own_EA.set(True)
    app.set_step("Elements")
    app.panel.rebuild_rows()
    app.update()
    row = app.panel.rows.rows[1]
    assert row.fam.get() == "Custom"  # example bars have a plain A and no I
    row.fam.set("Box")
    app.panel._family(row)
    assert "Box 40×40×3" in row.sec.cget("values")
    app.panel._section(1, "Box 40×40×3")
    app.update()
    assert (app.truss.member(1).A, app.truss.member(1).I) == pytest.approx(
        section_in("Box 40×40×3", app.truss.units))
    assert row.fam.get() == "Box" and row.sec.get() == "Box 40×40×3"

    app.edit(lambda t: t.groups.append("Top chord"), "add group")
    app.panel._group(1, "Top chord")
    app.update()
    assert app.truss.member(1).group == "Top chord"
    assert row.grp.get() == "Top chord"
    app.panel._group(1, "(none)")
    assert app.truss.member(1).group == ""
