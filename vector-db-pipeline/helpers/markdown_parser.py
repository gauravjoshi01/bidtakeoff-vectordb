import re  
  
def chunk_by_section_and_subsection(text):  
    section_pat = re.compile(r'^##\s+(.+)$')  
    subsection_pat = re.compile(r'^###\s+(.+)$')  
    table_pat = re.compile(r'<table.*?>.*?</table>', re.DOTALL)  
    pagebreak_pat = re.compile(r'<!-- PageBreak -->')  
  
    lines = text.splitlines()  
    chunks = []  
    chunk_no = 1  
    section = None  
    subsection = None  
    buffer = []  
    chunk_page_no = 1  
  
    current_page_no = 1  
  
    def flush_buffer():  
        nonlocal chunk_no, chunks, buffer, section, subsection, chunk_page_no  
        if buffer:  
            content = '\n'.join(buffer).strip()  
            if content:  
                chunks.append({  
                    'Page_No': chunk_page_no,  
                    'Chunk': chunk_no,  
                    'chunk type': 'text',  
                    'Section': section,  
                    'Sub section': subsection,  
                    'Content': content  
                })  
                chunk_no += 1  
            buffer = []  
  
    for idx, line in enumerate(lines):  
        # Check for pagebreak  
        if pagebreak_pat.match(line):  
            current_page_no += 1  
            continue  
  
        # Table detection (only works for table that is on a single line)  
        m_table = table_pat.match(line.strip())  
        if m_table:  
            flush_buffer()  
            table_html = m_table.group(0)  
            chunks.append({  
                'Page_No': current_page_no,  
                'Chunk': chunk_no,  
                'chunk type': 'Table',  
                'Section': section,  
                'Sub section': subsection,  
                'Content': table_html  
            })  
            chunk_no += 1  
            continue  
  
        # Section heading  
        m_sec = section_pat.match(line)  
        if m_sec:  
            flush_buffer()  
            section = m_sec.group(1).strip()  
            subsection = None  
            chunk_page_no = current_page_no  
            continue  
  
        # Subsection heading  
        m_sub = subsection_pat.match(line)  
        if m_sub:  
            flush_buffer()  
            subsection = m_sub.group(1).strip()  
            chunk_page_no = current_page_no  
            continue  
  
        # Regular line (text)  
        if not buffer:  
            chunk_page_no = current_page_no  
        buffer.append(line)  
  
    # Flush any remaining buffer  
    flush_buffer()  
  
    return chunks  
  
# # Example usage:
# file_path = 'raw_data/Indoor - YORK Semi-Custom Guide Specification - Mar 2025.txt'  
# with open(file_path, 'r', encoding='utf-8') as f:
#     text = f.read()  
# chunks = chunk_by_section_and_subsection(text)  
