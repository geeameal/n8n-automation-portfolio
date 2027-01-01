"""Maintainer-only: regenerate the Word-compatible blank template with python-docx.

Runtime uses the generated, generic template JSON; no python-docx dependency.
No applicant information is stored in the template.
"""
import base64, io, json
from pathlib import Path
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt, Mm, RGBColor
from docx.oxml.ns import qn

root=Path(__file__).resolve().parents[1]
d=Document()
sec=d.sections[0]
sec.page_width=Mm(210);sec.page_height=Mm(297)
sec.top_margin=Mm(20);sec.bottom_margin=Mm(20);sec.left_margin=Mm(20);sec.right_margin=Mm(20)
sec.header_distance=Mm(8);sec.footer_distance=Mm(8)
props=d.core_properties
props.title="Application document";props.subject="Generic application document template";props.author="";props.last_modified_by="";props.keywords="";props.comments=""
def style(name,size,bold=False,color='222222',before=0,after=6,keep=False,base=None):
    s=d.styles[name] if name in d.styles else d.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
    if base:s.base_style=d.styles[base]
    s.font.name="Arial";s.font.size=Pt(size);s.font.bold=bold;s.font.italic=False;s.font.color.rgb=RGBColor.from_string(color)
    fonts=s.element.rPr.rFonts
    for attr in ('asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme','csTheme'):
        fonts.attrib.pop(qn('w:'+attr),None)
    for attr in ('ascii','hAnsi','eastAsia','cs'):fonts.set(qn('w:'+attr),'Arial')
    f=s.paragraph_format;f.space_before=Pt(before);f.space_after=Pt(after);f.line_spacing=1.12
    f.keep_with_next=keep;f.keep_together=False;f.widow_control=True
    for border in s.element.xpath('./w:pPr/w:pBdr'):border.getparent().remove(border)
    return s
style("Normal",11,after=8)
style("Title",22,True,'182D43',after=3,keep=True,base='Normal')
style("Heading 1",12,True,'182D43',before=10,after=4,keep=True,base='Normal')
style("App Headline",12,True,'404B56',after=3,keep=True,base='Normal')
style("App Summary",11,False,'222222',after=6,base='Normal')
style("App Role",11,True,'222222',before=4,after=3,keep=True,base='Normal')
style("List Bullet",10.5,False,'222222',after=3,base='Normal')
style("App Contact",10,False,'404B56',after=8,keep=True,base='Normal')
style("App Item",10.5,False,'222222',after=4,base='Normal')
style("App Subject",12,True,'182D43',before=8,after=12,keep=True,base='Normal')
style("App Notice",9,True,'9C382A',after=8,keep=True,base='Normal')
style("App Salutation",11,False,'222222',after=10,keep=True,base='Normal')
style("App Signature",11,False,'222222',before=6,after=0,base='Normal').paragraph_format.keep_together=True
# These fixed IDs are the only styles emitted by production code.
mapping={"headline":"App Headline","summary":"App Summary","role":"App Role","bullet":"List Bullet","title":"Title","heading":"Heading 1","contact":"App Contact","item":"App Item","subject":"App Subject","notice":"App Notice","salutation":"App Salutation","signature":"App Signature","body":"Normal"}
d.add_paragraph('__APPLICATION_BODY__')
b=io.BytesIO();d.save(b)
import zipfile
with zipfile.ZipFile(b) as z:
    xml=z.read('word/document.xml').decode('utf-8')
start=xml.index('<w:p>');end=xml.index('</w:p>',start)+len('</w:p>')
assert '__APPLICATION_BODY__' in xml[start:end]
# Direct run properties complement paragraph styles for mobile DOCX readers.
# Use explicit on/off values, including the complex-script equivalents.
def run_properties(name):
    font=d.styles[name].font
    size=round(font.size.pt*2);bold=int(bool(font.bold));color=str(font.color.rgb)
    return f'<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="Arial" w:cs="Arial"/><w:b w:val="{bold}"/><w:bCs w:val="{bold}"/><w:i w:val="0"/><w:iCs w:val="0"/><w:color w:val="{color}"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr>'
metadata={'version':3,'run_properties':{k:run_properties(v) for k,v in mapping.items()},'style_ids':{k:d.styles[v].style_id for k,v in mapping.items()},
          'prefix':xml[:start],'suffix':xml[end:],'archive':base64.b64encode(b.getvalue()).decode('ascii')}
(root/'personal_agents'/'docx-template.json').write_text(json.dumps(metadata,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
