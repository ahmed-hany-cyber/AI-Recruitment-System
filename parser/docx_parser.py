from docx import Document


def extract_text_from_docx(file):
    """
    Extract text from a Word document.
    """

    document = Document(file)

    text = []

    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            text.append(paragraph.text)

    return "\n".join(text)