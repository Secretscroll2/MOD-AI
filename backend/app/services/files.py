import os
import zipfile
import csv
import io
import base64
from typing import List, Dict, Any
from app.config import settings

# Lazy import helpers for heavy file types to keep Startup fast
try:
    import pypdf
except ImportError:
    pypdf = None

try:
    import docx
except ImportError:
    docx = None

try:
    import openpyxl
except ImportError:
    openpyxl = None

class FileService:
    def extract_text(self, file_path: str, file_type: str) -> str:
        """
        Main routing function to extract text content from any supported file format.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found at {file_path}")

        file_ext = os.path.splitext(file_path)[1].lower().replace(".", "")

        if file_ext == "txt" or file_ext == "md":
            return self._parse_text_file(file_path)
        elif file_ext == "pdf":
            return self._parse_pdf_file(file_path)
        elif file_ext == "docx":
            return self._parse_docx_file(file_path)
        elif file_ext == "csv":
            return self._parse_csv_file(file_path)
        elif file_ext in ["xlsx", "xls"]:
            return self._parse_excel_file(file_path)
        elif file_ext in ["png", "jpg", "jpeg"]:
            return self._parse_image_ocr(file_path)
        elif file_ext == "zip":
            return self._parse_zip_file(file_path)
        else:
            # Basic textual decode attempt
            try:
                return self._parse_text_file(file_path)
            except Exception:
                return f"[Unsupported File Type: {file_type}]"

    def _parse_text_file(self, file_path: str) -> str:
        for encoding in ["utf-8", "latin-1", "cp1252"]:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        raise ValueError("Could not decode text file with standard encodings.")

    def _parse_pdf_file(self, file_path: str) -> str:
        if not pypdf:
            return "[PDF parser dependency 'pypdf' is not installed. Fallback simple binary read failed.]"
        
        text_content = []
        try:
            with open(file_path, "rb") as f:
                reader = pypdf.PdfReader(f)
                for page_num, page in enumerate(reader.pages):
                    text = page.extract_text()
                    if text:
                        text_content.append(text)
            return "\n\n--- Page Break ---\n\n".join(text_content)
        except Exception as e:
            return f"[Error parsing PDF: {str(e)}]"

    def _parse_docx_file(self, file_path: str) -> str:
        if not docx:
            return "[Word parser dependency 'python-docx' is not installed.]"
        
        try:
            doc = docx.Document(file_path)
            text_content = []
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_content.append(paragraph.text)
            return "\n".join(text_content)
        except Exception as e:
            return f"[Error parsing DOCX: {str(e)}]"

    def _parse_csv_file(self, file_path: str) -> str:
        try:
            output = io.StringIO()
            writer = csv.writer(output)
            
            for encoding in ["utf-8", "latin-1"]:
                try:
                    with open(file_path, "r", encoding=encoding) as f:
                        reader = csv.reader(f)
                        for row in reader:
                            writer.writerow(row)
                    break
                except UnicodeDecodeError:
                    continue
            return output.getvalue()
        except Exception as e:
            return f"[Error parsing CSV: {str(e)}]"

    def _parse_excel_file(self, file_path: str) -> str:
        if not openpyxl:
            return "[Excel parser dependency 'openpyxl' is not installed.]"
            
        try:
            wb = openpyxl.load_workbook(file_path, data_only=True)
            output = []
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                output.append(f"--- Sheet: {sheet} ---")
                for row in ws.iter_rows(values_only=True):
                    if any(x is not None for x in row):
                        row_str = ", ".join(str(cell) if cell is not None else "" for cell in row)
                        output.append(row_str)
            return "\n".join(output)
        except Exception as e:
            return f"[Error parsing Excel file: {str(e)}]"

    def _parse_image_ocr(self, file_path: str) -> str:
        """
        Fallbacks to using our vision services if keys are configured, otherwise provides a basic description
        with a manual instruction to configure visual models.
        """
        try:
            with open(file_path, "rb") as image_file:
                encoded_string = base64.b64encode(image_file.read()).decode("utf-8")
                
            # If we have OpenAI key, run vision description
            if settings.OPENAI_API_KEY:
                from app.services.ai_service import ai_service
                import asyncio
                
                loop = asyncio.get_event_loop()
                task = ai_service.generate_chat_response(
                    messages=[{"role": "user", "content": "Extract and transcribe all text from this image exactly. If there is no text, describe the image in detail."}],
                    mode="general",
                    images_base64=[encoded_string]
                )
                if loop.is_running():
                    # Running in FastAPI thread, await directly
                    res = loop.run_until_complete(task)
                else:
                    res = asyncio.run(task)
                return res["content"]
        except Exception as e:
            return f"[OCR/Vision parsing failed: {str(e)}]"
            
        return "[Image uploaded successfully. Configure visual/vision LLM models to perform OCR and detailed visual extractions.]"

    def _parse_zip_file(self, file_path: str) -> str:
        try:
            extracted_texts = []
            with zipfile.ZipFile(file_path, "r") as zip_ref:
                for file_info in zip_ref.infolist():
                    if file_info.is_dir():
                        continue
                    
                    # Extract single file to temporary location to parse
                    filename = os.path.basename(file_info.filename)
                    if filename.startswith(".") or "__MACOSX" in file_info.filename:
                        continue
                        
                    zip_ref.extract(file_info, path=os.path.join(settings.UPLOAD_DIR, "extracted"))
                    temp_path = os.path.join(settings.UPLOAD_DIR, "extracted", file_info.filename)
                    
                    try:
                        ext_text = self.extract_text(temp_path, file_info.date_time)
                        extracted_texts.append(f"=== File inside ZIP: {file_info.filename} ===\n{ext_text}\n")
                    except Exception:
                        continue
                    finally:
                        if os.path.exists(temp_path):
                            try:
                                os.remove(temp_path)
                            except Exception:
                                pass
            return "\n\n".join(extracted_texts)
        except Exception as e:
            return f"[Error parsing ZIP archive: {str(e)}]"

    def chunk_text(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
        """
        Splits long string content into overlapping chunks.
        """
        if not text:
            return []
            
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunks.append(text[start:end])
            start += chunk_size - overlap
            
        return chunks

file_service = FileService()
