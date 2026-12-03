import os
import html
from datetime import date
from urllib.parse import parse_qs

import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:2010@localhost:5432/construction_db"
)

app = FastAPI(title="Управление строительством")


def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def init_db():
    sql = """
     CREATE TABLE IF NOT EXISTS users (
      id SERIAL PRIMARY KEY,
      username TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL,
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );


    CREATE TABLE IF NOT EXISTS company (
        id SERIAL PRIMARY KEY,
        name TEXT NOT NULL,
        financer TEXT,
        description TEXT
    );

    CREATE TABLE IF NOT EXISTS projects (
        id SERIAL PRIMARY KEY,
        company_id INTEGER REFERENCES company(id) ON DELETE SET NULL,
        name TEXT NOT NULL,
        address TEXT,
        description TEXT,
        start_date DATE,
        end_date DATE,
        status TEXT NOT NULL DEFAULT 'Планируется'
    );

    CREATE TABLE IF NOT EXISTS teams (
        id SERIAL PRIMARY KEY,
        name TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Активна'
    );

    CREATE TABLE IF NOT EXISTS workers (
        id SERIAL PRIMARY KEY,
        team_id INTEGER REFERENCES teams(id) ON DELETE SET NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL,
        phone TEXT,
        status TEXT NOT NULL DEFAULT 'Работает'
    );

    CREATE TABLE IF NOT EXISTS attendance (
        id SERIAL PRIMARY KEY,
        worker_id INTEGER NOT NULL REFERENCES workers(id) ON DELETE CASCADE,
        work_date DATE NOT NULL,
        arrival TIME,
        departure TIME,
        status TEXT NOT NULL,
        note TEXT
    );

    CREATE TABLE IF NOT EXISTS purchases (
        id SERIAL PRIMARY KEY,
        project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
        item_name TEXT NOT NULL,
        quantity NUMERIC(12,2) NOT NULL DEFAULT 1,
        unit TEXT DEFAULT 'шт.',
        unit_price NUMERIC(12,2) NOT NULL DEFAULT 0,
        supplier TEXT,
        purchase_date DATE NOT NULL DEFAULT CURRENT_DATE,
        receipt_number TEXT,
        receipt_note TEXT
    );

    CREATE TABLE IF NOT EXISTS rentals (
        id SERIAL PRIMARY KEY,
        project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
        equipment_name TEXT NOT NULL,
        lessor TEXT,
        rent_from DATE,
        rent_to DATE,
        price NUMERIC(12,2) NOT NULL DEFAULT 0,
        receipt_number TEXT,
        receipt_note TEXT
    );

    CREATE TABLE IF NOT EXISTS funding (
        id SERIAL PRIMARY KEY,
        company_id INTEGER REFERENCES company(id) ON DELETE SET NULL,
        source_name TEXT NOT NULL,
        amount NUMERIC(14,2) NOT NULL DEFAULT 0,
        funding_date DATE NOT NULL DEFAULT CURRENT_DATE,
        purpose TEXT
    );
    """
    with db() as conn:
        conn.execute(sql)


@app.on_event("startup")
def startup():
    init_db()


def esc(value):
    return html.escape("" if value is None else str(value))


def page(title, content):
    return f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>
body{{font-family:Arial,sans-serif;background:#f4f6f8;color:#202733;margin:0}}
header{{background:#243447;color:white;padding:20px}}
nav{{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px}}
nav a{{color:white;text-decoration:none;background:#40566d;padding:8px 11px;border-radius:6px}}
main{{max-width:1100px;margin:22px auto;padding:0 14px}}
section,.panel{{background:white;padding:18px;margin-bottom:18px;border-radius:9px}}
form{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px}}
input,select,textarea,button{{padding:10px;border:1px solid #cbd2d9;border-radius:6px;font-size:14px}}
button{{background:#245b88;color:white;border:0;cursor:pointer}}
table{{border-collapse:collapse;width:100%;background:white}}
th,td{{border:1px solid #dce1e6;padding:8px;text-align:left}}
th{{background:#eaf0f5}}
.small{{color:#5d6874;font-size:13px}}
</style></head><body><header><h1>Строительство объектов</h1>
<div>Система учёта строительной компании</div>
<nav>
<a href="/">Главная</a><a href="/projects">Объекты</a><a href="/workers">Сотрудники</a>
<a href="/attendance">Посещаемость</a><a href="/purchases">Покупки и чеки</a>
<a href="/rentals">Аренда техники</a><a href="/funding">Финансирование</a>
<a href="/company">Компания</a>
</nav></header><main>{content}</main></body></html>"""


def rows_table(rows, columns):
    if not rows:
        return "<p>Записей пока нет.</p>"
    head = "".join(f"<th>{esc(label)}</th>" for _, label in columns)
    body = ""
    for row in rows:
        body += "<tr>" + "".join(
            f"<td>{esc(row.get(key))}</td>" for key, _ in columns
        ) + "</tr>"
    return f"<div style='overflow-x:auto'><table><tr>{head}</tr>{body}</table></div>"


async def form_data(request: Request):
    raw = (await request.body()).decode("utf-8")
    parsed = parse_qs(raw, keep_blank_values=True)
    return {key: values[0] for key, values in parsed.items()}


def val(data, key, default=None):
    value = data.get(key, "")
    return value if value != "" else default


def as_int(data, key):
    value = val(data, key)
    return int(value) if value is not None else None


def as_float(data, key, default=0):
    value = val(data, key)
    return float(value) if value is not None else default


@app.get("/", response_class=HTMLResponse)
def home():
    with db() as conn:
        projects = conn.execute("SELECT COUNT(*) AS n FROM projects").fetchone()["n"]
        workers = conn.execute("SELECT COUNT(*) AS n FROM workers").fetchone()["n"]
        purchases = conn.execute("SELECT COUNT(*) AS n FROM purchases").fetchone()["n"]
        rentals = conn.execute("SELECT COUNT(*) AS n FROM rentals").fetchone()["n"]
    content = f"""
    <section><h2>Главная панель</h2>
    <p>Сайт помогает хранить данные о строительных объектах, сотрудниках,
    рабочем времени, закупках, аренде техники и финансировании.</p>
    <ul><li>Строительных объектов: {projects}</li><li>Сотрудников: {workers}</li>
    <li>Записей о покупках: {purchases}</li><li>Записей об аренде: {rentals}</li></ul>
    </section>
    <section><h2>Что включает строительство объекта?</h2>
    <ol>
    <li>Подготовка: изучение участка, проекта, бюджета и разрешительной документации.</li>
    <li>Организация: назначение руководителя, бригад, сроков и поставщиков.</li>
    <li>Подготовка площадки: ограждение, временные коммуникации и подготовка территории.</li>
    <li>Основные работы: земляные работы, фундамент, каркас, стены, крыша.</li>
    <li>Инженерные системы: электричество, водоснабжение, отопление и вентиляция.</li>
    <li>Отделка и благоустройство территории.</li>
    <li>Контроль качества, устранение замечаний и сдача объекта.</li>
    </ol><p class="small">Конкретный состав работ зависит от типа объекта и проекта.</p>
    </section>"""
    return page("Главная", content)


@app.get("/projects", response_class=HTMLResponse)
def projects():
    with db() as conn:
        rows = conn.execute("""
            SELECT p.id,p.name,p.address,p.start_date,p.end_date,p.status,
                   c.name AS company
            FROM projects p LEFT JOIN company c ON c.id=p.company_id
            ORDER BY p.id DESC
        """).fetchall()
        companies = conn.execute("SELECT id,name FROM company ORDER BY name").fetchall()
    options = "<option value=''>Компания не выбрана</option>" + "".join(
        f"<option value='{c['id']}'>{esc(c['name'])}</option>" for c in companies
    )
    content = f"""<section><h2>Добавить строительный объект</h2>
    <form method="post" action="/projects">
    <input name="name" placeholder="Название объекта" required>
    <input name="address" placeholder="Адрес">
    <select name="company_id">{options}</select>
    <input name="start_date" type="date"><input name="end_date" type="date">
    <select name="status"><option>Планируется</option><option>В работе</option>
    <option>Приостановлен</option><option>Завершён</option></select>
    <textarea name="description" placeholder="Описание"></textarea>
    <button>Сохранить объект</button></form></section>
    <section><h2>Список объектов</h2>{rows_table(rows,[
    ('id','ID'),('name','Объект'),('address','Адрес'),('company','Компания'),
    ('start_date','Начало'),('end_date','Завершение'),('status','Статус')])}</section>"""
    return page("Объекты", content)


@app.post("/projects")
async def add_project(request: Request):
    d = await form_data(request)
    with db() as conn:
        conn.execute("""INSERT INTO projects
        (name,address,company_id,start_date,end_date,status,description)
        VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (d["name"], val(d,"address"), as_int(d,"company_id"),
         val(d,"start_date"), val(d,"end_date"),
         val(d,"status","Планируется"), val(d,"description")))
    return RedirectResponse("/projects", status_code=303)


@app.get("/workers", response_class=HTMLResponse)
def workers():
    with db() as conn:
        teams = conn.execute("SELECT id,name FROM teams ORDER BY name").fetchall()
        rows = conn.execute("""SELECT w.id,w.full_name,w.role,w.phone,w.status,
        t.name AS team FROM workers w LEFT JOIN teams t ON t.id=w.team_id
        ORDER BY w.id DESC""").fetchall()
    opts = "<option value=''>Без бригады</option>" + "".join(
        f"<option value='{t['id']}'>{esc(t['name'])}</option>" for t in teams)
    content = f"""<section><h2>Добавить бригаду</h2>
    <form method="post" action="/teams"><input name="name" placeholder="Название бригады" required>
    <button>Добавить бригаду</button></form></section>
    <section><h2>Добавить сотрудника</h2><form method="post" action="/workers">
    <input name="full_name" placeholder="ФИО" required>
    <input name="role" placeholder="Роль / должность" required>
    <input name="phone" placeholder="Телефон"><select name="team_id">{opts}</select>
    <select name="status"><option>Работает</option><option>В отпуске</option>
    <option>Уволен</option></select><button>Сохранить сотрудника</button></form></section>
    <section><h2>Сотрудники и команды</h2>{rows_table(rows,[
    ('id','ID'),('full_name','ФИО'),('role','Роль'),('team','Бригада'),
    ('phone','Телефон'),('status','Статус')])}</section>"""
    return page("Сотрудники", content)


@app.post("/teams")
async def add_team(request: Request):
    d = await form_data(request)
    with db() as conn:
        conn.execute("INSERT INTO teams(name) VALUES (%s)", (d["name"],))
    return RedirectResponse("/workers", status_code=303)


@app.post("/workers")
async def add_worker(request: Request):
    d = await form_data(request)
    with db() as conn:
        conn.execute("""INSERT INTO workers(full_name,role,phone,team_id,status)
        VALUES (%s,%s,%s,%s,%s)""",
        (d["full_name"],d["role"],val(d,"phone"),as_int(d,"team_id"),
         val(d,"status","Работает")))
    return RedirectResponse("/workers", status_code=303)


@app.get("/attendance", response_class=HTMLResponse)
def attendance():
    with db() as conn:
        workers = conn.execute("SELECT id,full_name FROM workers ORDER BY full_name").fetchall()
        rows = conn.execute("""SELECT a.id,w.full_name,a.work_date,a.arrival,
        a.departure,a.status,a.note FROM attendance a JOIN workers w
        ON w.id=a.worker_id ORDER BY a.work_date DESC,a.id DESC LIMIT 200""").fetchall()
    opts = "".join(f"<option value='{w['id']}'>{esc(w['full_name'])}</option>" for w in workers)
    content = f"""<section><h2>Учёт рабочего времени</h2>
    <form method="post" action="/attendance">
    <select name="worker_id" required>{opts}</select>
    <input type="date" name="work_date" value="{date.today().isoformat()}" required>
    <label>Приход <input type="time" name="arrival"></label>
    <label>Уход <input type="time" name="departure"></label>
    <select name="status"><option>Присутствовал</option>
    <option>Отсутствовал без причины</option><option>Отпросился</option>
    <option>Заболел</option><option>По состоянию здоровья</option></select>
    <input name="note" placeholder="Комментарий">
    <button>Сохранить запись</button></form>
    <p class="small">Указывайте только необходимые рабочие сведения. Медицинские подробности хранить не нужно.</p>
    </section><section><h2>Журнал посещаемости</h2>{rows_table(rows,[
    ('work_date','Дата'),('full_name','Сотрудник'),('arrival','Приход'),
    ('departure','Уход'),('status','Статус'),('note','Комментарий')])}</section>"""
    return page("Посещаемость", content)


@app.post("/attendance")
async def add_attendance(request: Request):
    d = await form_data(request)
    with db() as conn:
        conn.execute("""INSERT INTO attendance
        (worker_id,work_date,arrival,departure,status,note)
        VALUES (%s,%s,%s,%s,%s,%s)""",
        (as_int(d,"worker_id"),d["work_date"],val(d,"arrival"),
         val(d,"departure"),d["status"],val(d,"note")))
    return RedirectResponse("/attendance", status_code=303)


@app.get("/purchases", response_class=HTMLResponse)
def purchases():
    with db() as conn:
        projects = conn.execute("SELECT id,name FROM projects ORDER BY name").fetchall()
        rows = conn.execute("""SELECT p.id,p.item_name,p.quantity,p.unit,p.unit_price,
        p.supplier,p.purchase_date,p.receipt_number,p.receipt_note,pr.name AS project
        FROM purchases p LEFT JOIN projects pr ON pr.id=p.project_id
        ORDER BY p.id DESC""").fetchall()
    opts = "<option value=''>Объект не выбран</option>" + "".join(
        f"<option value='{p['id']}'>{esc(p['name'])}</option>" for p in projects)
    content = f"""<section><h2>Добавить покупку материала</h2>
    <form method="post" action="/purchases">
    <input name="item_name" placeholder="Название товара / материала" required>
    <input name="quantity" type="number" step="0.01" min="0" value="1" required>
    <input name="unit" placeholder="Единица (шт., кг, м³)">
    <input name="unit_price" type="number" step="0.01" min="0" placeholder="Цена за единицу" required>
    <input name="supplier" placeholder="Поставщик"><input name="purchase_date" type="date">
    <select name="project_id">{opts}</select>
    <input name="receipt_number" placeholder="Номер чека">
    <input name="receipt_note" placeholder="Название файла / примечание к чеку">
    <button>Сохранить покупку</button></form>
    <p class="small">Для MVP сохраняются реквизиты и описание чека, но не сам файл изображения/PDF.</p>
    </section><section><h2>Покупки и чеки</h2>{rows_table(rows,[
    ('purchase_date','Дата'),('project','Объект'),('item_name','Материал'),
    ('quantity','Количество'),('unit','Ед.'),('unit_price','Цена за ед.'),
    ('supplier','Поставщик'),('receipt_number','№ чека'),('receipt_note','Данные чека')])}</section>"""
    return page("Покупки", content)


@app.post("/purchases")
async def add_purchase(request: Request):
    d = await form_data(request)
    with db() as conn:
        conn.execute("""INSERT INTO purchases
        (project_id,item_name,quantity,unit,unit_price,supplier,purchase_date,
         receipt_number,receipt_note)
        VALUES (%s,%s,%s,%s,%s,%s,COALESCE(%s,CURRENT_DATE),%s,%s)""",
        (as_int(d,"project_id"),d["item_name"],as_float(d,"quantity",1),
         val(d,"unit","шт."),as_float(d,"unit_price"),val(d,"supplier"),
         val(d,"purchase_date"),val(d,"receipt_number"),val(d,"receipt_note")))
    return RedirectResponse("/purchases", status_code=303)


@app.get("/rentals", response_class=HTMLResponse)
def rentals():
    with db() as conn:
        projects = conn.execute("SELECT id,name FROM projects ORDER BY name").fetchall()
        rows = conn.execute("""SELECT r.id,r.equipment_name,r.lessor,r.rent_from,
        r.rent_to,r.price,r.receipt_number,r.receipt_note,p.name AS project
        FROM rentals r LEFT JOIN projects p ON p.id=r.project_id ORDER BY r.id DESC""").fetchall()
    opts = "<option value=''>Объект не выбран</option>" + "".join(
        f"<option value='{p['id']}'>{esc(p['name'])}</option>" for p in projects)
    content = f"""<section><h2>Добавить аренду техники</h2>
    <form method="post" action="/rentals">
    <input name="equipment_name" placeholder="Техника / оборудование" required>
    <input name="lessor" placeholder="Арендодатель">
    <label>Начало аренды <input type="date" name="rent_from"></label>
    <label>Конец аренды <input type="date" name="rent_to"></label>
    <input name="price" type="number" step="0.01" min="0" placeholder="Стоимость аренды" required>
    <select name="project_id">{opts}</select>
    <input name="receipt_number" placeholder="Номер чека / документа">
    <input name="receipt_note" placeholder="Данные документа">
    <button>Сохранить аренду</button></form></section>
    <section><h2>Арендованная техника</h2>{rows_table(rows,[
    ('equipment_name','Техника'),('lessor','Арендодатель'),('project','Объект'),
    ('rent_from','С'),('rent_to','По'),('price','Стоимость'),
    ('receipt_number','№ документа'),('receipt_note','Примечание')])}</section>"""
    return page("Аренда", content)


@app.post("/rentals")
async def add_rental(request: Request):
    d = await form_data(request)
    with db() as conn:
        conn.execute("""INSERT INTO rentals
        (project_id,equipment_name,lessor,rent_from,rent_to,price,receipt_number,receipt_note)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (as_int(d,"project_id"),d["equipment_name"],val(d,"lessor"),
         val(d,"rent_from"),val(d,"rent_to"),as_float(d,"price"),
         val(d,"receipt_number"),val(d,"receipt_note")))
    return RedirectResponse("/rentals", status_code=303)


@app.get("/funding", response_class=HTMLResponse)
def funding():
    with db() as conn:
        companies = conn.execute("SELECT id,name FROM company ORDER BY name").fetchall()
        rows = conn.execute("""SELECT f.id,c.name AS company,f.source_name,f.amount,
        f.funding_date,f.purpose FROM funding f LEFT JOIN company c
        ON c.id=f.company_id ORDER BY f.id DESC""").fetchall()
    opts = "<option value=''>Компания не выбрана</option>" + "".join(
        f"<option value='{c['id']}'>{esc(c['name'])}</option>" for c in companies)
    content = f"""<section><h2>Добавить финансирование</h2>
    <form method="post" action="/funding">
    <input name="source_name" placeholder="Кто финансирует" required>
    <input name="amount" type="number" step="0.01" min="0" placeholder="Сумма" required>
    <input name="funding_date" type="date">
    <select name="company_id">{opts}</select>
    <input name="purpose" placeholder="Назначение средств">
    <button>Сохранить</button></form></section>
    <section><h2>Источники финансирования</h2>{rows_table(rows,[
    ('company','Компания'),('source_name','Источник'),('amount','Сумма'),
    ('funding_date','Дата'),('purpose','Назначение')])}</section>"""
    return page("Финансирование", content)


@app.post("/funding")
async def add_funding(request: Request):
    d = await form_data(request)
    with db() as conn:
        conn.execute("""INSERT INTO funding(company_id,source_name,amount,funding_date,purpose)
        VALUES (%s,%s,%s,COALESCE(%s,CURRENT_DATE),%s)""",
        (as_int(d,"company_id"),d["source_name"],as_float(d,"amount"),
         val(d,"funding_date"),val(d,"purpose")))
    return RedirectResponse("/funding", status_code=303)


@app.get("/company", response_class=HTMLResponse)
def company():
    with db() as conn:
        rows = conn.execute("SELECT id,name,financer,description FROM company ORDER BY id DESC").fetchall()
    content = f"""<section><h2>Данные компании</h2>
    <form method="post" action="/company">
    <input name="name" placeholder="Название строительной компании" required>
    <input name="financer" placeholder="Основной финансирующий (если есть)">
    <input name="description" placeholder="Описание компании">
    <button>Сохранить компанию</button></form></section>
    <section><h2>Список компаний</h2>{rows_table(rows,[
    ('id','ID'),('name','Название'),('financer','Финансирует'),('description','Описание')])}</section>"""
    return page("Компания", content)


@app.post("/company")
async def add_company(request: Request):
    d = await form_data(request)
    with db() as conn:
        conn.execute("INSERT INTO company(name,financer,description) VALUES (%s,%s,%s)",
                     (d["name"],val(d,"financer"),val(d,"description")))
    return RedirectResponse("/company", status_code=303)


@app.get("/health")
def health():
    with db() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok", "database": "connected"}
