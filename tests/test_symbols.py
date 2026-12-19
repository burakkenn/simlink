from simlink import report, symbols


def test_names_get_small_letters_below():
    assert symbols.html("kt_net [-]") == "K<sub>t,net</sub> [-]"
    assert symbols.html("Ölçü boyu L0; nu; numune") == "Ölçü boyu L<sub>0</sub>; ν; numune"
    assert symbols.segments("crack_dl", "en") == [("ΔL", False), ("crack", True)]
    assert symbols.html("<b>sigma_max</b>") == "&lt;b&gt;σ<sub>max</sub>&lt;/b&gt;"


def test_report_writes_subscripts():
    rep = report.Report(title="t", subtitle="s", lang="tr", blocks=[report.Table(["kt_net"], [["2.7"]]), report.Para("F_max 3")])
    assert "K<sub>t,net</sub>" in report.to_html(rep) and "F<sub>max</sub> 3" in report.to_html(rep)
    import io, docx
    d = docx.Document(io.BytesIO(report.to_docx(rep)))
    runs = d.tables[0].rows[0].cells[0].paragraphs[0].runs
    assert [(r.text, bool(r.font.subscript)) for r in runs] == [("K", False), ("t,net", True)]
