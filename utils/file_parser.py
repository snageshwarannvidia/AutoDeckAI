import os
import pandas as pd
import docx
import PyPDF2
from typing import Dict, Any, List, Optional
import io
from core.config import FILE_CONFIG
from utils.logger import logger

class DocumentParser:
    """Parser for various document formats"""
    
    def __init__(self):
        self.supported_formats = FILE_CONFIG["supported_formats"]
        self.max_file_size_mb = FILE_CONFIG["max_file_size_mb"]
        self.chunk_size = FILE_CONFIG["chunk_size"]
        self.overlap = FILE_CONFIG["overlap"]
    
    def parse_document(self, file_path: str, file_content: bytes = None) -> Dict[str, Any]:
        """Parse document and extract text content"""
        try:
            # Validate file size
            if file_content and len(file_content) > self.max_file_size_mb * 1024 * 1024:
                raise ValueError(f"File size exceeds {self.max_file_size_mb}MB limit")
            
            # Get file extension
            file_ext = os.path.splitext(file_path)[1].lower()
            
            if file_ext not in self.supported_formats:
                raise ValueError(f"Unsupported file format: {file_ext}")
            
            # Parse based on file type
            if file_ext == ".docx":
                content = self._parse_docx(file_path, file_content)
            elif file_ext == ".pdf":
                content = self._parse_pdf(file_path, file_content)
            elif file_ext == ".xlsx":
                content = self._parse_xlsx(file_path, file_content)
            elif file_ext == ".csv":
                content = self._parse_csv(file_path, file_content)
            elif file_ext == ".txt":
                content = self._parse_txt(file_path, file_content)
            else:
                raise ValueError(f"No parser available for {file_ext}")
            
            # Chunk the content
            chunks = self._chunk_text(content["text"])
            
            result = {
                "file_path": file_path,
                "file_type": file_ext,
                "text": content["text"],
                "chunks": chunks,
                "metadata": content.get("metadata", {}),
                "summary": self._create_summary(content["text"])
            }
            
            logger.info(f"Successfully parsed {file_ext} file: {len(content['text'])} characters")
            return result
            
        except Exception as e:
            logger.error(f"Error parsing document {file_path}: {str(e)}")
            raise
    
    def _parse_docx(self, file_path: str, file_content: bytes = None) -> Dict[str, Any]:
        """Parse DOCX file"""
        try:
            if file_content:
                doc = docx.Document(io.BytesIO(file_content))
            else:
                doc = docx.Document(file_path)
            
            text_content = []
            metadata = {
                "paragraphs": len(doc.paragraphs),
                "tables": len(doc.tables)
            }
            
            # Extract paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_content.append(paragraph.text.strip())
            
            # Extract tables
            for table in doc.tables:
                table_text = []
                for row in table.rows:
                    row_text = [cell.text.strip() for cell in row.cells]
                    table_text.append(" | ".join(row_text))
                text_content.extend(table_text)
            
            return {
                "text": "\n".join(text_content),
                "metadata": metadata
            }
            
        except Exception as e:
            logger.error(f"Error parsing DOCX: {str(e)}")
            raise
    
    def _parse_pdf(self, file_path: str, file_content: bytes = None) -> Dict[str, Any]:
        """Parse PDF file"""
        try:
            if file_content:
                pdf_reader = PyPDF2.PdfReader(io.BytesIO(file_content))
            else:
                with open(file_path, 'rb') as file:
                    pdf_reader = PyPDF2.PdfReader(file)
            
            text_content = []
            metadata = {
                "pages": len(pdf_reader.pages)
            }
            
            for page_num, page in enumerate(pdf_reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text.strip():
                        text_content.append(page_text.strip())
                except Exception as e:
                    logger.warning(f"Error extracting text from page {page_num}: {str(e)}")
                    continue
            
            return {
                "text": "\n".join(text_content),
                "metadata": metadata
            }
            
        except Exception as e:
            logger.error(f"Error parsing PDF: {str(e)}")
            raise
    
    def _parse_xlsx(self, file_path: str, file_content: bytes = None) -> Dict[str, Any]:
        """Parse Excel file"""
        try:
            if file_content:
                xl_file = pd.ExcelFile(io.BytesIO(file_content))
            else:
                xl_file = pd.ExcelFile(file_path)
            
            text_content = []
            metadata = {
                "sheets": xl_file.sheet_names,
                "sheet_count": len(xl_file.sheet_names)
            }
            
            for sheet_name in xl_file.sheet_names:
                try:
                    df = pd.read_excel(xl_file, sheet_name=sheet_name)
                    
                    # Convert dataframe to readable text
                    sheet_text = [f"Sheet: {sheet_name}"]
                    
                    # Add column headers
                    headers = " | ".join(str(col) for col in df.columns)
                    sheet_text.append(f"Headers: {headers}")
                    
                    # Add data rows (limit to prevent overwhelming)
                    for idx, row in df.head(100).iterrows():
                        row_text = " | ".join(str(val) for val in row.values)
                        sheet_text.append(row_text)
                    
                    if len(df) > 100:
                        sheet_text.append(f"... and {len(df) - 100} more rows")
                    
                    text_content.extend(sheet_text)
                    
                except Exception as e:
                    logger.warning(f"Error parsing sheet {sheet_name}: {str(e)}")
                    continue
            
            return {
                "text": "\n".join(text_content),
                "metadata": metadata
            }
            
        except Exception as e:
            logger.error(f"Error parsing Excel: {str(e)}")
            raise
    
    def _parse_csv(self, file_path: str, file_content: bytes = None) -> Dict[str, Any]:
        """Parse CSV file"""
        try:
            if file_content:
                df = pd.read_csv(io.BytesIO(file_content))
            else:
                df = pd.read_csv(file_path)
            
            text_content = []
            metadata = {
                "rows": len(df),
                "columns": len(df.columns),
                "column_names": list(df.columns)
            }
            
            # Add column headers
            headers = " | ".join(str(col) for col in df.columns)
            text_content.append(f"Headers: {headers}")
            
            # Add data rows (limit to prevent overwhelming)
            for idx, row in df.head(200).iterrows():
                row_text = " | ".join(str(val) for val in row.values)
                text_content.append(row_text)
            
            if len(df) > 200:
                text_content.append(f"... and {len(df) - 200} more rows")
            
            return {
                "text": "\n".join(text_content),
                "metadata": metadata
            }
            
        except Exception as e:
            logger.error(f"Error parsing CSV: {str(e)}")
            raise
    
    def _parse_txt(self, file_path: str, file_content: bytes = None) -> Dict[str, Any]:
        """Parse plain text file"""
        try:
            if file_content:
                text = file_content.decode('utf-8')
            else:
                with open(file_path, 'r', encoding='utf-8') as file:
                    text = file.read()
            
            metadata = {
                "character_count": len(text),
                "line_count": len(text.split('\n'))
            }
            
            return {
                "text": text,
                "metadata": metadata
            }
            
        except Exception as e:
            logger.error(f"Error parsing TXT: {str(e)}")
            raise
    
    def _chunk_text(self, text: str) -> List[str]:
        """Split text into overlapping chunks"""
        if len(text) <= self.chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + self.chunk_size
            
            if end >= len(text):
                chunks.append(text[start:])
                break
            
            # Try to break at word boundary
            while end > start and text[end] not in [' ', '\n', '.', '!', '?']:
                end -= 1
            
            if end == start:  # Couldn't find word boundary
                end = start + self.chunk_size
            
            chunks.append(text[start:end])
            start = end - self.overlap
        
        return chunks
    
    def _create_summary(self, text: str) -> str:
        """Create a brief summary of the document content"""
        if len(text) <= 500:
            return text
        
        # Simple summary - first 300 characters + last 200 characters
        summary = text[:300] + "...\n\n..." + text[-200:]
        return summary
    
    def validate_file(self, file_path: str, file_content: bytes = None) -> bool:
        """Validate if file can be processed"""
        try:
            file_ext = os.path.splitext(file_path)[1].lower()
            
            if file_ext not in self.supported_formats:
                return False
            
            if file_content and len(file_content) > self.max_file_size_mb * 1024 * 1024:
                return False
            
            return True
            
        except Exception:
            return False