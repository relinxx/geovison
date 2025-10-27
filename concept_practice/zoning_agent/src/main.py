import pdfplumber
import docx2txt
import os
from dotenv import load_dotenv
import pypdf
from langchain_community.vectorstores import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import ChatOpenAI
from openai import OpenAI

def load_files(file_path :str):
    path = file_path.lower()
    if path.endswith(".pdf"):
        pdfText = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pdfText.append(text)
                return pdfText
        return "\n".join(pdfText)


def chunk_text(pdftext):
    chunk_size=400
    chunk_overlap=50
    Text_splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap, length_function=len)
    chunks = Text_splitter.split_text(pdftext)
    return chunks

def textEmbedder(chunks):
    client = OpenAI()

    response = client.embeddings.create(
        model="text-embedding-3-small", input=chunks
    )
    return [item.embedding for item in response.data]

def InsertInChroma():
    text = load_files(file_path=(os.path.dirname(__file__)))
    chunks=chunk_text(text)
    embeddings = textEmbedder(chunks)
    
    vectorstore = Chroma.from_texts(texts=chunks, embedding=embeddings,persist_directory="./chroma_db", collection_name="zoning/legal docs")
    vectorstore.persist()


def retrieve_context(query, top_k):
    embedded_query = textEmbedder(query)
    

def Generate_response(query, context):
    
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

    prompt = (
        "you are a government authority who is going to analyze legal documents for urban planners where you will focus on maintaining land-use plans related legal questions"
        "Answer only using the provided context."
        "If the answer is not in the context, reply with: I don't know based on the provided context. "
        "context:\n{context}\n\n"
        "question:\n{query}"
    )

    answer = llm.invoke(prompt)
    return getattr(answer, "content", str(answer))


if "__init__" == "__main__":
    def main():
        query= input("please ask your question related to zoning laws: \n")
        Generate_response(query, )
