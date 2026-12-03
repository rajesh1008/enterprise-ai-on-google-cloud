# gcplab/documents/docai.py (plan; the API was disabled in the sandbox)
def ocr_request(processor_name, content, mime="image/png"):
    from google.cloud import documentai_v1 as dai
    return dai.ProcessRequest(
        name=processor_name,
        raw_document=dai.RawDocument(content=content, mime_type=mime),
        process_options=dai.ProcessOptions(ocr_config=dai.OcrConfig(
            enable_image_quality_scores=True,
            hints=dai.OcrConfig.Hints(language_hints=["en", "cy"]))))

def route_on_quality(document, floor=0.5):
    """Send a page to a person when Enterprise Document OCR scores it under the floor."""
    out = []
    for i, page in enumerate(document.pages):
        q = page.image_quality_scores
        if q and q.quality_score < floor:
            out.append({"page": i + 1, "score": q.quality_score,
                        "defects": [d.type_ for d in q.detected_defects]})
    return out
