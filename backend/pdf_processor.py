# File: pdf_processor.py
import asyncio
from pypdf import PdfReader
import io
import chardet
from langdetect import detect
from typing import Tuple
import logging
##configure log
logging.basicConfig(level=logging.INFO)
logger= logging.getLogger(__name__)
## supported language map
ENCODING_MAP={
'zh': ['GBK', 'GB2312', 'GB18030', 'UTF-8'],
    'ja': ['Shift_JIS', 'EUC-JP', 'UTF-8'],
    'ko': ['EUC-KR', 'UTF-8'],
    'default': ['UTF-8', 'ISO-8859-1']
    }
def extract_multilingual_metdata(pdf_metdata:dict)->dict:
    processed={}
    for key in ['/Title','/Author','/Subject']:
        if key in pdf_metdata:
            try:
                value=pdf_metdata[key]
                if isinstance(value,bytes):
                    detected=chardet.detect(value)
                    processed[key[1:].lower()]=value.decode(detected['encoding']or 'utf-8')
                else:
                    processed[key[1:].lower()]=str(value)
            except Exception as e:
                logger.warning(f"Metadata decoding failed for {key}: {str(e)}")
                processed[key[1:].lower()]="[Encoded Metadata]"
        return processed
def detected_language_and_encoding(text:str,raw_bytes:bytes)->Tuple[str,str]:
        """decting text and code"""
        try:
           ## decting code for priority
           enc_dection =chardet.detect(raw_bytes)
           encoding =enc_dection['encoding'] or 'utf-8'

           ## decting language
           lang =detect(text) if text else 'en'
           return lang,encoding
        except:
            return 'en','utf-8'
def process_text_encoding(text: str, detected_encoding: str) -> str:
     """processing text for encoding"""
     try:
         return text.encode(detected_encoding).decode(detected_encoding)
     except UnicodeEncodeError:
         return text.encode(detected_encoding, errors='ignore').decode(detected_encoding)
     except:
         return text
def format_error_message(error_key: str, target_lang: str) -> str:
    """format error_messages"""
    error_messages = {
        "en": {
            "no_text_content": "This document appears to have no extractable text content.",
            "extraction_failed": "Failed to extract content from PDF.",
            "page_extraction_error": "[Page content unavailable]",
            "processing_failed": "PDF processing failed"
        },
        "zh": {
            "no_text_content": "该文档似乎没有可提取的文本内容。",
            "extraction_failed": "无法从PDF提取内容。",
            "page_extraction_error": "[页面内容不可用]",
            "processing_failed": "PDF处理失败"
        },
        "ja": {
            "no_text_content": "このドキュメントには抽出可能なテキストコンテンツが含まれていないようです。",
            "extraction_failed": "PDFからのコンテンツ抽出に失敗しました。",
            "page_extraction_error": "[ページの内容を取得できません]",
            "processing_failed": "PDFの処理に失敗しました"
        }
    }
    return error_messages.get(target_lang, error_messages['en']).get(error_key, "Unknown error")
async def process_pdf(file_path: str,target_lang:str='en') -> dict:
    """
    Extract text and structure from a PDF file
    Returns dictionary with raw text and metadata
    """
    async def extract_text_with_metadata()->Tuple[dict,str]:
        try:
            text_content=[]
            metadata={}
            raw_content= b""

            with open(file_path,"rb")as file:
                ##read content and code decting
                for chunk in iter(lambda:file.read(4096),b''):
                    raw_content+=chunk
                ## reset file seek
                file.seek(0)
                pdf=PdfReader(file)

                ##extract metdata
                metadata=extract_multilingual_metdata(pdf.metadata)
                metadata["pages"]=len(pdf.pages)

                ##extract text and detect language
                full_text=""
                for i, page in  enumerate(pdf.pages):
                    try:
                        text=page.extract_text()
                        if text:
                            full_text +="\n"
                            text_content.append({
                            "page":i+1,
                            "content":text,
                            "language":None})
                    except Exception as page_error:
                         logger.warning(f"Error extracting page {i+1}: {str(page_error)}")
                         text_content.append({
                          "page": i + 1,
                          "content": "",
                          "error": format_error_message("page_extraction_error", target_lang)
                         })
                #language detect
                if full_text:
                    detect_lang,detect_enc=detect_lang_and_encoding(full_text,raw_content)
                    processed_text=processed_text_encoding(full_text,detect_enc)
                    ##updated metadata
                    metadata.update({
                       "detected_language":detect_lang,
                       "orginal_encoding":detect_enc
                    })

                    ##processing text
                    for item in text_content:
                        if "content" in item:
                            item['content']=processed_text_encoding
                            item['language']=detected_lang
                    #adding some notes
                    if not text_content:
                        text_content.append({
                        "page":1,
                        "content":format_error_message("no_text_content",target_lang),
                        "language":target_lang})
                    return {
                    "metadata":metadata,
                    "content":text_content},
                    detect_lang if full_text else target_lang
        except Exception as e:
            logger.error(f"PDF processed error:{str(e)}")
            return {
            "metadata":{
            "title":"",
            "author":"",
            "pages":0,
            "error":format_error_message("processing_failed",target_lang)
            },
            "content":[{
            "page":1,
            "content":format_error_message("extract_failed",target_lang),
            "language":target_lang}]
            },target_lang
    #extract tasks
    result,detect_lang=await asyncio_to_thread(extract_text_with_metadata)

    #add metadata
    result["metadata"]["target_lang"]=target_lang
    result["metadata"][detected_language]=detect_lang
    return result
    ## dealing extract_multilingual_metdata

    # Run in thread pool to avoid blocking the event loop
    return await asyncio.to_thread(extract_text_with_metadata)
