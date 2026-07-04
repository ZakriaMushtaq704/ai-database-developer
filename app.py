import streamlit as st
from groq import Groq
import pymysql
from pymongo import MongoClient
from gridfs import GridFS
import matplotlib.pyplot as plt
import networkx as nx
from audio_recorder_streamlit import audio_recorder
import speech_recognition as sr
import io
import spacy
from sqlalchemy import create_engine, text

# spaCy Load
nlp = spacy.load("en_core_web_sm")

# Intent Detection
def detect_intent(text):
    text_lower = text.lower()            
    if any(word in text_lower for word in ["create", "make", "banao", "banana", "new", "generate", "build"]):
        return "CREATE"
    elif any(word in text_lower for word in ["add", "insert", "likho", "daalo", "store"]):
        return "INSERT"
    elif any(word in text_lower for word in ["show", "select", "dikhao", "find", "get", "fetch", "list"]):
        return "SELECT"
    elif any(word in text_lower for word in ["delete", "remove", "drop", "hatao", "mitao"]):
        return "DELETE"
    elif any(word in text_lower for word in ["update", "change", "modify", "badlo"]):
        return "UPDATE"
    else:
        return "UNKNOWN"

# Entity Extraction
def extract_entities(text):
    doc = nlp(text)
    entities = {"names": [], "numbers": [], "tables": []}
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            entities["names"].append(ent.text)
        elif ent.label_ == "CARDINAL":
            entities["numbers"].append(ent.text)
    return entities

# Groq Setup
client = Groq(api_key="")

# MongoDB Setup
mongo_client = MongoClient("mongodb://localhost:27017/")
mongo_db = mongo_client["ai_database"]
fs = GridFS(mongo_db)

# SQLAlchemy Setup
def get_sqlalchemy_engine(db_type="MySQL"):
    if db_type == "MySQL":
        return create_engine("mysql+pymysql://root:@127.0.0.1:3307/ai_database")
    elif db_type == "Oracle":
        return None  # Oracle future mein
    return None

def execute_with_sqlalchemy(sql, db_type="MySQL"):
    engine = get_sqlalchemy_engine(db_type)
    if engine is None:
        return False, "Engine not available"
    try:
        with engine.connect() as conn:
            conn.execute(text(sql))
            conn.commit()
        return True, "Success"
    except Exception as e:
        return False, str(e)

def get_db():
    return pymysql.connect(host='127.0.0.1', port=3307, user='root', password='', database='ai_database')

def save_chat(role, message):
    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute("INSERT INTO chat_history (role, message) VALUES (%s, %s)", (role, message))
        db.commit()
        db.close()
    except:
        pass

def load_chat():
    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT role, message FROM chat_history WHERE role='user' ORDER BY created_at DESC LIMIT 20")
        rows = cursor.fetchall()
        db.close()
        return rows
    except:
        return []

st.set_page_config(page_title="AI Database Developer", page_icon="🗄️", layout="wide")

st.markdown("""
<style>
.main-title { text-align: center; color: #2C3E50; font-size: 2.5em; font-weight: bold; }
.sub-title { text-align: center; color: gray; margin-bottom: 20px; }
.history-item { background: #f0f2f6; border-radius: 8px; padding: 8px 12px; margin: 5px 0; font-size: 0.85em; border-left: 3px solid #2C3E50; }
.intent-box { background: #e8f4f8; border-radius: 8px; padding: 8px 12px; margin: 5px 0; font-size: 0.85em; }
</style>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.markdown("## 🗄️ AI DB Developer")
    st.divider()

    if st.button("➕ New Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.markdown("### 💬 Recent Chats")
    history = load_chat()
    if history:
        for role, message in history:
            short_msg = message[:35] + "..." if len(message) > 35 else message
            st.markdown(f"<div class='history-item'>💬 {short_msg}</div>", unsafe_allow_html=True)
    else:
        st.markdown("*No history yet!*")

    st.divider()
    st.markdown("### ⚙️ Database")
    db_choice = st.selectbox("Select:", ["MySQL", "MongoDB", "Oracle"])
    st.info(f"Connected: **{db_choice}**")

    st.divider()
    if st.button("🗑️ Clear History", use_container_width=True):
        try:
            db = get_db()
            cursor = db.cursor()
            cursor.execute("DELETE FROM chat_history")
            db.commit()
            db.close()
            st.success("✅ Cleared!")
            st.rerun()
        except Exception as e:
            st.error(f"❌ {str(e)}")

# Main
st.markdown("<h1 class='main-title'>🗄️ AI Database Developer</h1>", unsafe_allow_html=True)
st.markdown("<p class='sub-title'>Hamdard University FYP — Powered by spaCy + Groq AI + SQLAlchemy</p>", unsafe_allow_html=True)

col1, col2 = st.columns([1, 1])

with col1:
    st.markdown("### 💡 Examples")
    examples = [
        "Create university database with students and courses",
        "Generate hospital system with patients and doctors",
        "students ka table banao name aur age ke saath",
        "Build e-commerce store with products and orders",
    ]
    for example in examples:
        if st.button(f"▶ {example}", use_container_width=True, key=example):
            st.session_state['selected_example'] = example
            st.rerun()

with col2:
    st.markdown("### 📁 Upload Image to MongoDB")
    uploaded_file = st.file_uploader("Choose an image...", type=["jpg", "png", "jpeg"])
    if uploaded_file is not None:
        st.image(uploaded_file, width=150)
        if st.button("💾 Store in MongoDB", use_container_width=True):
            try:
                file_id = fs.put(uploaded_file.read(), filename=uploaded_file.name, content_type=uploaded_file.type)
                st.success(f"✅ Stored! ID: {file_id}")
            except Exception as e:
                st.error(f"❌ {str(e)}")

st.divider()

if st.button("📊 Show ER Diagram", use_container_width=True):
    try:
        engine = get_sqlalchemy_engine("MySQL")
        with engine.connect() as conn:
            tables_result = conn.execute(text("SHOW TABLES"))
            tables = tables_result.fetchall()
            table_dict = {}
            for table in tables:
                table_name = table[0]
                cols_result = conn.execute(text(f"SHOW COLUMNS FROM {table_name}"))
                columns = [col[0] for col in cols_result.fetchall()]
                table_dict[table_name] = columns
        if table_dict:
            G = nx.DiGraph()
            for table, columns in table_dict.items():
                G.add_node(table)
                for col in columns:
                    G.add_node(f"{table}.{col}")
                    G.add_edge(table, f"{table}.{col}")
            fig, ax = plt.subplots(figsize=(10, 6))
            pos = nx.spring_layout(G)
            nx.draw(G, pos, with_labels=True, node_color='lightblue', node_size=2000, font_size=8, ax=ax)
            st.pyplot(fig)
        else:
            st.warning("⚠️ Koi table nahi mili!")
    except Exception as e:
        st.error(f"❌ Error: {str(e)}")

st.divider()

if "messages" not in st.session_state:
    st.session_state.messages = []
if 'voice_input' not in st.session_state:
    st.session_state['voice_input'] = None
if 'selected_example' not in st.session_state:
    st.session_state['selected_example'] = None

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

st.write("🎤 **Voice Input:**")
wav_audio_data = audio_recorder(
    text="",
    recording_color="#e74c3c",
    neutral_color="#2C3E50",
    icon_name="microphone",
    icon_size="2x"
)

if wav_audio_data is not None:
    recognizer = sr.Recognizer()
    audio_file = sr.AudioFile(io.BytesIO(wav_audio_data))
    with audio_file as source:
        audio = recognizer.record(source)
    try:
        voice_text = recognizer.recognize_google(audio)
        st.session_state['voice_input'] = voice_text
        st.rerun()
    except:
        st.error("❌ Could not understand audio")

if st.session_state['selected_example']:
    user_input = st.session_state['selected_example']
    st.session_state['selected_example'] = None
elif st.session_state['voice_input']:
    user_input = st.session_state['voice_input']
    st.session_state['voice_input'] = None
else:
    user_input = st.chat_input("Type your command...")

if user_input:
    with st.chat_message("user"):
        st.write(user_input)
    st.session_state.messages.append({"role": "user", "content": user_input})
    save_chat("user", user_input)

    # spaCy Analysis
    intent = detect_intent(user_input)
    entities = extract_entities(user_input)

    st.markdown(f"""
        <div class='intent-box'>
            🧠 <b>spaCy:</b> Intent = <b>{intent}</b> | 
            Entities = {entities['names']} | 
            Numbers = {entities['numbers']}
        </div>
    """, unsafe_allow_html=True)

    # Groq SQL Generate
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": f"You are a {db_choice} database expert. Intent is {intent}. Convert to {db_choice} query only. No explanation, no markdown."},
            {"role": "user", "content": user_input}
        ]
    )
    sql = response.choices[0].message.content.strip()

    if db_choice == "MySQL":
        success, message = execute_with_sqlalchemy(sql, "MySQL")
        if success:
          bot_reply = f"🧠 spaCy: {intent} | ⚡ Groq | 🔧 SQLAlchemy | ✅ Done on MySQL!\n```sql\n{sql}\n```"
        else:
            bot_reply = f"🧠 spaCy: {intent} | ❌ Error: {message}\n```sql\n{sql}\n```"

    elif db_choice == "MongoDB":
        try:
            mongo_db["queries"].insert_one({"query": user_input, "generated": sql, "intent": intent})
            bo
            t_reply = f"🧠 spaCy: {intent} | ⚡ Groq | ✅ Done on MongoDB!\n```\n{sql}\n```"
        except Exception as e:
            bot_reply = f"🧠 spaCy: {intent} | ❌ Error: {str(e)}"

    elif db_choice == "Oracle":
        bot_reply = f"🧠 spaCy: {intent} | ⚡ Groq | 🔶 Oracle Query:\n```sql\n{sql}\n```"

    with st.chat_message("assistant"):
        st.write(bot_reply)
    st.session_state.messages.append({"role": "assistant", "content": bot_reply})
    save_chat("assistant", bot_reply)
    st.rerun()