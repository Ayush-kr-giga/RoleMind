from io import BytesIO
import pytest
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from services.resume_parser import parse_resume, ResumeError
from services.resume_extractor import validate_extraction
from schemas import Resume
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

def test_docx_and_table():
    doc = Document()
    doc.add_paragraph("Ada Example")
    doc.add_table(rows=1, cols=1).cell(0,0).text = "Python"
    out = BytesIO()
    doc.save(out)
    assert "Python" in parse_resume("cv.docx",out.getvalue())

def test_docx_header_and_link_target():
    doc = Document()
    doc.sections[0].header.paragraphs[0].text = "Ada Example"
    p = doc.add_paragraph()
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), p.part.relate_to("https://example.com/portfolio", RT.HYPERLINK, is_external=True))
    run = OxmlElement("w:r")
    label = OxmlElement("w:t")
    label.text = "Portfolio"
    run.append(label)
    link.append(run)
    p._p.append(link)
    out = BytesIO()
    doc.save(out)
    text = parse_resume("cv.docx",out.getvalue())
    assert "Ada Example" in text and "Portfolio" in text
    assert "https://example.com/portfolio" in text

def test_pdf_text():
    writer = PdfWriter()
    page = writer.add_blank_page(width=300,height=300)
    font = DictionaryObject({NameObject("/Type"):NameObject("/Font"),
        NameObject("/Subtype"):NameObject("/Type1"),NameObject("/BaseFont"):NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"):DictionaryObject({NameObject("/F1"):writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 200 Td (Python Developer) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    out = BytesIO()
    writer.write(out)
    assert "Python Developer" in parse_resume("cv.pdf",out.getvalue())

@pytest.mark.parametrize("name,data",[("cv.pdf",b""),("cv.pdf",b"broken"),("cv.docx",b"broken"),("cv.txt",b"text")])
def test_invalid_documents(name,data):
    with pytest.raises(ResumeError):
        parse_resume(name,data)

def test_empty_pdf():
    writer = PdfWriter()
    writer.add_blank_page(width=100,height=100)
    out = BytesIO()
    writer.write(out)
    with pytest.raises(ResumeError,match="No readable text"):
        parse_resume("scan.pdf",out.getvalue())

def test_extraction_validation_and_evidence():
    with pytest.raises(ResumeError):
        validate_extraction('{"skills":42}',"Python")
    r = validate_extraction('{"personal":{"name":"Ada","email":"fake@example.com"},'
        '"skills":["Python","Rust"],"education":[{"graduation_year":2027}],'
        '"years_experience":5}',"Ada uses Python. Graduated in 2027.")
    assert r.personal.name == "Ada"
    assert r.personal.email is None and r.skills == ["Python"]
    assert r.education[0].graduation_year is None and r.years_experience is None
    assert Resume.model_validate(r.model_dump()) == r

def test_grounded_description_and_pdf_typography():
    source = "Built a search engine — using Python. Used ﬁnance data."
    r = validate_extraction(
        '{"projects":[{"name":"Search","description":"Created a search system"}],'
        '"skills":["Python","Rust"],"evidence":{"projects.0.description":"Built a search engine — using Python."}}',
        source)
    assert r.projects[0].description == "Built a search engine — using Python."
    assert r.skills == ["Python"]
    r = validate_extraction('{"experience":[{"description":"Used finance data."}]}',source)
    assert r.experience[0].description == "Used finance data."
    r = validate_extraction('{"projects":[{"description":"Invented"}],'
                            '"evidence":{"projects.0.description":"Also invented"}}',source)
    assert r.projects[0].description is None
