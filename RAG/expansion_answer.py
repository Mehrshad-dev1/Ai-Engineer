import textwrap
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import umap

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    SentenceTransformersTokenTextSplitter,
)
from config import EMBEDDING_MODEL, TOP_K, CLIENT
from data.northstar_annual_report import report_sections

# read_data(list)
report_sections = report_sections
 
def word_wrap(text, width=95):
    return "\n".join(
        textwrap.fill(line, width=width) if line else ""
        for line in text.splitlines()
    )

# charcter spliter (from up to down : paragraph -> line -> sentence -> word/space -> char)
charcter_spliter = RecursiveCharacterTextSplitter(
    separators = ["\n\n", "\n", " ", ""], 
    chunk_size = 900,
    chunk_overlap = 50,    
)

#token spliter (notice to max_seq_length or contex_window of the embedding model)
token_spliter = SentenceTransformersTokenTextSplitter(
    model_name=EMBEDDING_MODEL,
    tokens_per_chunk=200,
    chunk_overlap=20,
)

def chunks_and_metadata():
    chunks = []
    chunk_metadata = []

    for section_name, section_text in report_sections:
        charcter_chunks = charcter_spliter.split_text(section_text.strip())
        for charcter_chunk in charcter_chunks:
            token_chunks = token_spliter.split_text(charcter_chunk.strip())
            for token_chunk in token_chunks:
                chunks.append(token_chunk)
                chunk_metadata.append({"section_name": section_name})
                
    print(f"\nNumber of chunks: {len(chunks)}")

    for index, (chunk, metadata) in enumerate(zip(chunks, chunk_metadata) ):
        print(
            f"Chunk {index:02d} | "
            f"Section: {metadata['section_name']} | "
            f"Characters: {len(chunk)}" )
    
    return chunks, chunk_metadata



