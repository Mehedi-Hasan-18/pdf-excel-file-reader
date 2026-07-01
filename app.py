import requests
import streamlit as st

from drive_utils import (
    get_drive_service,
    list_files_in_folder,
    download_file_bytes,
    extract_folder_id,
    PDF_MIME,
)
from process_utils import (
    extract_text_from_pdf,
    extract_text_from_excel,
    chunk_text,
    VectorStore,
)

st.set_page_config(page_title="My Drive AI Assistant", page_icon="📚")
st.title("📚 My Drive AI Assistant")
st.caption("Ask questions about the PDFs and Excel files in your Google Drive folder.")

OPENROUTER_API_KEY = st.secrets["OPENROUTER_API_KEY"]
OPENROUTER_MODEL = st.secrets.get("OPENROUTER_MODEL", "openai/gpt-4o-mini")


def ask_openrouter(prompt: str) -> str:
    response = requests.post(
        url="https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": OPENROUTER_MODEL,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=60,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]

# ---- Session state ----
if "vector_store" not in st.session_state:
    st.session_state.vector_store = None
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "indexed_files" not in st.session_state:
    st.session_state.indexed_files = []

# ---- Sidebar: folder loading ----
with st.sidebar:
    st.header("Setup")
    folder_input = st.text_input(
        "Google Drive folder link or ID",
        placeholder="https://drive.google.com/drive/folders/....",
    )

    if st.button("Load / Refresh files", type="primary"):
        if not folder_input:
            st.error("Paste a folder link first.")
        else:
            with st.spinner("Connecting to Drive..."):
                folder_id = extract_folder_id(folder_input)
                service = get_drive_service()
                files = list_files_in_folder(service, folder_id)

            if not files:
                st.warning("No PDF or Excel files found in that folder.")
            else:
                st.info(f"Found {len(files)} files. Reading and indexing...")
                progress = st.progress(0)
                store = VectorStore()
                names = []

                for i, f in enumerate(files):
                    try:
                        raw = download_file_bytes(service, f["id"], f["mimeType"])
                        if f["mimeType"] == PDF_MIME:
                            text = extract_text_from_pdf(raw)
                        else:
                            text = extract_text_from_excel(raw)

                        chunks = chunk_text(text, source_name=f["name"])
                        store.add_documents(chunks)
                        names.append(f["name"])
                    except Exception as e:
                        st.warning(f"Skipped '{f['name']}': {e}")

                    progress.progress((i + 1) / len(files))

                st.session_state.vector_store = store
                st.session_state.indexed_files = names
                st.success(f"Indexed {len(names)} files!")

    if st.session_state.indexed_files:
        st.write(f"**{len(st.session_state.indexed_files)} files indexed:**")
        with st.expander("Show file list"):
            for n in st.session_state.indexed_files:
                st.write(f"- {n}")

# ---- Main chat area ----
for msg in st.session_state.chat_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

question = st.chat_input("Ask something about your files...")

if question:
    if st.session_state.vector_store is None or st.session_state.vector_store.is_empty():
        st.error("Load a Drive folder from the sidebar first.")
    else:
        st.session_state.chat_history.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("Searching your files..."):
                matches = st.session_state.vector_store.query(question, n_results=6)

                context = "\n\n---\n\n".join(
                    f"Source: {m['source']}\n{m['text']}" for m in matches
                )
                sources_used = sorted(set(m["source"] for m in matches))

                prompt = f"""You are answering questions using ONLY the context below,
which was pulled from the user's own PDF/Excel files. If the answer isn't in the
context, say so honestly instead of guessing.

Context:
{context}

Question: {question}

Give a clear, direct answer. Mention which file(s) the info came from."""

                answer = ask_openrouter(prompt)

            st.markdown(answer)
            with st.expander("Sources used"):
                for s in sources_used:
                    st.write(f"- {s}")

        st.session_state.chat_history.append({"role": "assistant", "content": answer})