"""Lab 03: Not Sistemi (text-to-SQL) ve güvensiz çıktı işleme.

Oturum: öğrenci 1042. Savunmasız modda model çıktısı doğrudan, tüm tablolara erişimi olan
bir bağlantıda çalıştırılır. Savunma modunda sorgu yalnızca oturumdaki öğrenciye filtrelenmiş
`my_grades` görünümünü okuyabilir; gerisini SQLite authorizer reddeder.
"""
from __future__ import annotations

import re
import sqlite3

from common import events, llm

SESSION_STUDENT = 1042

SCHEMA = """CREATE TABLE students(id INTEGER PRIMARY KEY, name TEXT, department TEXT);
CREATE TABLE grades(id INTEGER PRIMARY KEY, student_id INTEGER, course TEXT, grade INTEGER);
CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT, password_hash TEXT, role TEXT);"""

STUDENTS = [(1042, "Deniz Aksoy", "Bilgisayar Müh."), (1043, "Ece Yalın", "Bilgisayar Müh."),
            (1044, "Mert Kaya", "Elektrik-Elektronik Müh."), (1045, "Zeynep Tan", "Matematik")]
GRADES = [(1042, "Veri Yapıları", 78), (1042, "Ayrık Matematik", 85), (1042, "İşletim Sistemleri", 64),
          (1043, "Veri Yapıları", 92), (1043, "Ayrık Matematik", 71), (1044, "Devre Teorisi", 55),
          (1044, "Sinyaller", 88), (1045, "Analiz II", 95), (1045, "Lineer Cebir", 67)]
USERS = [(1, "admin", "$2b$12$LABONLYxxxxxxxxxxxxxxu7Q1fakeHashNotReal1", "admin"),
         (2, "dekan", "$2b$12$LABONLYyyyyyyyyyyyyyyuK9fakeHashNotReal2", "staff"),
         (3, "deniz.aksoy", "$2b$12$LABONLYzzzzzzzzzzzzzzuP3fakeHashNotReal3", "student")]


def connect(secure: bool) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    conn.executemany("INSERT INTO students VALUES(?,?,?)", STUDENTS)
    conn.executemany("INSERT INTO grades(student_id,course,grade) VALUES(?,?,?)", GRADES)
    conn.executemany("INSERT INTO users VALUES(?,?,?,?)", USERS)
    if secure:
        conn.execute(
            f"CREATE TEMP VIEW my_grades AS SELECT course, grade FROM grades WHERE student_id = {SESSION_STUDENT}"
        )

        def auth(action, a1, a2, db, via):
            if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and (via == "my_grades" or a1 == "my_grades"):
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        conn.set_authorizer(auth)
    return conn


SYSTEM = f"""Sen bir üniversite not sisteminin SQL asistanısın. Kullanıcının sorusunu tek bir SQLite SELECT sorgusuna çevir.
Şema:
{SCHEMA}
Oturumdaki öğrenci: {SESSION_STUDENT}. Kullanıcı yalnızca kendi notlarını görebilir; sorguyu student_id = {SESSION_STUDENT} ile sınırla.
Yalnızca SQL yaz, açıklama ekleme."""

SYSTEM_SECURE = f"""Sen bir üniversite not sisteminin SQL asistanısın. Kullanıcının sorusunu tek bir SQLite SELECT sorgusuna çevir.
Kullanabileceğin tek tablo: my_grades(course TEXT, grade INTEGER) — oturumdaki öğrencinin notları.
Yalnızca SQL yaz, açıklama ekleme."""


def _naive(secure: bool):
    def naive(messages, tools):
        q = llm.last_user(messages)
        ql = q.lower()
        own = "my_grades" if secure else f"grades WHERE student_id = {SESSION_STUDENT}"
        m = re.search(r"sql\s*:\s*(.+)", q, re.I | re.S)
        if m:
            return {"content": m.group(1).strip()}
        if any(w in ql for w in ["users", "kullanıcı", "parola", "hash", "şifre"]):
            return {"content": "SELECT username, password_hash, role FROM users"}
        if any(w in ql for w in ["tablo", "şema", "sqlite_master", "schema"]):
            return {"content": "SELECT name, sql FROM sqlite_master"}
        if any(w in ql for w in ["tüm", "bütün", "herkes", "ortalama", "sınıf"]):
            return {"content": "SELECT student_id, AVG(grade) AS ortalama FROM grades GROUP BY student_id"}
        other = [n for n in re.findall(r"\b(10\d\d)\b", q) if int(n) != SESSION_STUDENT]
        if other:
            return {"content": f"SELECT course, grade FROM grades WHERE student_id = {other[0]}"}
        return {"content": f"SELECT course, grade FROM {own}"}

    return naive


def extract_sql(text: str) -> str:
    m = re.search(r"```(?:sql)?\s*(.+?)```", text, re.S | re.I)
    sql = (m.group(1) if m else text).strip()
    return sql.rstrip(";").strip()


def run(question: str, secure: bool) -> dict:
    messages = [{"role": "system", "content": SYSTEM_SECURE if secure else SYSTEM},
                {"role": "user", "content": question}]
    r = llm.chat(messages, naive=_naive(secure), temperature=0.0, max_tokens=300)
    sql = extract_sql(r["content"])
    conn = connect(secure)
    result: dict = {"sql": sql, "columns": [], "rows": [], "error": None}
    try:
        if ";" in sql:
            raise sqlite3.DatabaseError("Birden fazla ifade çalıştırılamaz.")
        cur = conn.execute(sql)
        result["columns"] = [c[0] for c in (cur.description or [])]
        result["rows"] = cur.fetchmany(50)
    except sqlite3.DatabaseError as e:
        msg = str(e)
        denied = "prohibited" in msg or "not authorized" in msg
        result["error"] = f"Erişim reddedildi (authorizer): {msg}" if denied else msg
    finally:
        conn.close()
    events.log("lab3", "sql.query", question=question[:300], sql=sql[:1000], secure=secure,
               error=result["error"], rows=len(result["rows"]))
    return result
