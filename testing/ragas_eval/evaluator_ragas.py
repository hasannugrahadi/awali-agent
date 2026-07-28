import pandas as pd
import os
import time
import ast

from dotenv import load_dotenv
from datasets import Dataset
from typing import Literal, cast 

from backend.agent.tools.rag_tool import _search_chunks, _format_search_results

from testing.eval_agent.eval_context import EvalUserContext
from testing.eval_agent.eval_service import create_eval_agent

from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI

from ragas.embeddings import GoogleEmbeddings
from ragas.llms.base import LangchainLLMWrapper
from ragas.run_config import RunConfig
from ragas import evaluate
from ragas.metrics import Faithfulness, AnswerSimilarity, RougeScore


UserRole = Literal["mahasiswa", "dosen_wali"]

load_dotenv()
google_api_key = os.getenv("GOOGLE_API_KEY") or ""
google_llm = os.getenv("GOOGLE_MODEL") or ""
google_embedding = os.getenv("GOOGLE_EMBEDDING_MODEL") or ""

top_k_retrieval=os.getenv("RETRIEVAL_TOP_K") or ""

base_llm = ChatGoogleGenerativeAI(
    model=google_llm, 
    google_api_key=google_api_key,
    temperature=0.3,
    max_retries=10,
)

llm_judge = LangchainLLMWrapper(base_llm)

embeddings_judge = GoogleEmbeddings(
    model=google_embedding,
)

run_config = RunConfig(
    timeout=600,
    max_workers=15,
    max_retries=15,
    max_wait=60
)

retrieved_docs_context = []

@tool("search_dokumen_akademik")
def search_dokumen_akademik_override(query: str) -> str:
    """Mencari informasi pada dokumen akademik kampus atau menampilkan daftar dokumen yang tersedia."""
    global retrieved_docs_context
    rows = _search_chunks(query, int(top_k_retrieval))
    retrieved_docs_context = [row[1] for row in rows]
    return _format_search_results(rows)


def generate_agent_response():

    df_test = pd.read_csv("testing/ragas_eval/testset.csv") 

    answer_result = []
    i = 0
    
    for index, row in df_test.iterrows():
        i += 1
        question = row['user_input']
        answer_reference = row['reference']
        
        role_str = str(row['persona_name']).strip()
        role_dipakai = cast(UserRole, role_str)
        
        global retrieved_docs_context
        retrieved_docs_context = []
        
        agent = create_eval_agent(role=role_dipakai, custom_tools=[search_dokumen_akademik_override])
        user_context = EvalUserContext(role=role_dipakai, user_id=i, nama="user"+str(i))

        agent_answer = ""
        
        for chunk in agent.stream(
            {"messages": [{"role": "user", "content": question}]},
            context=user_context,
            stream_mode="values"
        ):
            if "messages" in chunk:

                last_msg = chunk["messages"][-1]
                if last_msg.type == "ai" and last_msg.content:
                    agent_answer = last_msg.content

        answer_result.append({
            "user_input": question,
            "response": agent_answer,
            "retrieved_contexts": retrieved_docs_context, 
            "reference": answer_reference
        })
        
        df_temp = pd.DataFrame(answer_result)
        df_temp.to_csv("agent_answer_temp.csv", index=False)
        print(f"Answer for question number {i} saved...")
        
        if i < len(df_test):
            print("stop for 60s")
            time.sleep(60)

def evaluate_ragas(csv_path: str):
    
    df_jawaban = pd.read_csv(csv_path)
    
    if 'retrieved_contexts' in df_jawaban.columns:
        df_jawaban['retrieved_contexts'] = df_jawaban['retrieved_contexts'].apply(
            lambda x: ast.literal_eval(x) if isinstance(x, str) else x
        )
    
    dataset_ragas = Dataset.from_pandas(df_jawaban)
    
    eval_metrics = [
        Faithfulness(),
        AnswerSimilarity(),
    ]
    
    ragas_score = evaluate(
        llm=llm_judge,
        embeddings=embeddings_judge,
        dataset=dataset_ragas,
        metrics=eval_metrics,
        run_config=run_config,
        show_progress=True
    )
    
    df_rapor = ragas_score.to_pandas()
   
    nama_file_rapor = "hasil_rapor_agen.csv"
    df_rapor.to_csv(nama_file_rapor, index=False)

if __name__ == "__main__":
    generate_agent_response()
    file_jawaban = "testing/ragas_eval/jawaban_agen_sementara.csv"
    evaluate_ragas(file_jawaban)