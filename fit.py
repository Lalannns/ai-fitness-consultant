import os, sqlite3, time
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI


BASE_DIR = Path(__file__).resolve().parent
FILE_PROMPT = BASE_DIR / "prompt.txt"
FILE_WELCOME = BASE_DIR / "welcome.txt"
FILE_HELP = BASE_DIR / "help.txt"
DB_PATH = BASE_DIR / "chat_history.db"


def load_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path.name}. Create it next to the script.")
    return path.read_text(encoding="utf-8").strip()


def print_slow(text: str, delay: float = 0.003):
    for ch in text:
        print(ch, end="", flush=True)
        time.sleep(delay)
    print()



PROMPT_TEMPLATE = load_text(FILE_PROMPT)
WELCOME = load_text(FILE_WELCOME)
HELP_TEXT = load_text(FILE_HELP)

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

DB = sqlite3.connect(DB_PATH)
DB.execute("""
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL,
    content TEXT NOT NULL
)
""")
DB.commit()


def save(role: str, content: str):
    DB.execute(
        "INSERT INTO messages (role, content) VALUES (?, ?)",
        (role, content)
    )
    DB.commit()


def fetch_all():
    return DB.execute(
        "SELECT role, content FROM messages ORDER BY id ASC"
    ).fetchall()


def delete_history():
    DB.execute("DELETE FROM messages")
    DB.commit()



# Memory builder

def build_memory() -> str:
    rows = fetch_all()
    if not rows:
        return "История пуста."

    lines = []
    for role, content in rows:
        who = "Пользователь" if role == "user" else "Бот"
        lines.append(f"{who}: {content}")
    return "\n".join(lines)





SESSION_VERSION = 0


def ask_llm(user_q: str) -> str:
    prompt = PROMPT_TEMPLATE.format(
        session_version=SESSION_VERSION,
        memory=build_memory(),
        user_q=user_q
    )

    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "Ты помогаешь только по вопросам тренировок и питания"
                },
                {
                    "role": "user",
                    "content": prompt
                },
            ],
            temperature=0.3,
            max_tokens=350,
        )
        return (resp.choices[0].message.content or "").strip()

    except Exception as e:
        return f"Ошибка API: {e}"



def main():
    global SESSION_VERSION

    print(WELCOME)

    while True:
        try:
            q = input("\nТы: ").strip()
        except KeyboardInterrupt:
            print("\nПока!")
            break

        if not q:
            continue

        low = q.lower()

        if low in ("/exit", "/quit"):
            print("Пока!")
            break

        if low == "/help":
            print(HELP_TEXT)
            save("assistant", HELP_TEXT)
            continue

        if low == "/reset":
            SESSION_VERSION += 1
            msg = (
                "Ок, начнём заново с другого ракурса. "
                "Что тебе нравится делать? Я задам один короткий вопрос."
            )
            print_slow(f"Бот: {msg}")
            save("assistant", msg)
            continue

        if low == "/delete":
            delete_history()
            SESSION_VERSION = 0
            print("История удалена. Начнём с чистого листа.")
            continue

        # Normal flow
        save("user", q)

        print("Бот печатает", end="", flush=True)
        for _ in range(3):
            time.sleep(0.25)
            print(".", end="", flush=True)
        print()

        ans = ask_llm(q)
        print_slow(f"Бот: {ans}")
        save("assistant", ans)


if __name__ == "__main__":
    main()
