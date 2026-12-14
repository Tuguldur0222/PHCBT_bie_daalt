"""Номын сангийн жижиг систем: өгөгдөл ба бизнес логик."""
import sqlite3
from contextlib import closing
from datetime import date, timedelta


class LibraryError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class Member:
    # Суурь класс: энгийн уншигчийн зээлэх хязгаар.
    limit = 2


class Student(Member):
    pass


class Teacher(Member):
    limit = 3


def loan_decision(available, active, limit, duplicate):
    """Ном зээлэх дүрэм. Нөхцөл бүрийг тусад нь тестлэнэ."""
    if duplicate:
        return 'duplicate'
    if not available:
        return 'unavailable'
    if active >= limit:
        return 'limit'
    return 'ok'


def validate_days(days):
    if type(days) is not int or not 1 <= days <= 14:
        raise LibraryError('Зээлийн хугацаа 1–14 хоногийн бүхэл тоо байна.')


def calculate_fine(due, returned):
    return max(0, (returned - due).days) * 500


class Library:
    def __init__(self, path, clock=date.today):
        self.path = str(path)
        self.clock = clock
        with closing(self.connect()) as db, db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS books(id INTEGER PRIMARY KEY, title TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS members(id TEXT PRIMARY KEY, kind TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS loans(id INTEGER PRIMARY KEY, book_id INTEGER REFERENCES books(id),
                    member_id TEXT REFERENCES members(id), due TEXT NOT NULL, returned TEXT, fine INTEGER DEFAULT 0);
                CREATE UNIQUE INDEX IF NOT EXISTS one_active_loan ON loans(book_id) WHERE returned IS NULL;
            ''')
            db.executemany('INSERT OR IGNORE INTO books VALUES (?,?)', [(1,'Python'),(2,'Алгоритм'),(3,'Өгөгдлийн сан'),(4,'Тестлэл'),(5,'Програм хангамж')])
            db.executemany('INSERT OR IGNORE INTO members VALUES (?,?)', [('S01','student'),('S02','student'),('T01','teacher')])

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        return db

    def books(self, query=''):
        if not isinstance(query, str) or len(query) > 100:
            raise LibraryError('Хайлтын утга 100 тэмдэгтээс хэтрэхгүй байна.')
        with closing(self.connect()) as db:
            rows = db.execute('''SELECT b.id,b.title,NOT EXISTS(SELECT 1 FROM loans l
                WHERE l.book_id=b.id AND l.returned IS NULL) AS available FROM books b ORDER BY b.id''')
            return [dict(r) for r in rows if query.casefold() in r['title'].casefold()]

    def loans(self):
        with closing(self.connect()) as db:
            return [dict(r) for r in db.execute('SELECT * FROM loans ORDER BY id')]

    def borrow(self, member_id, book_id, days):
        validate_days(days)
        if not isinstance(member_id,str) or type(book_id) is not int or book_id <= 0:
            raise LibraryError('Уншигч болон номын дугаар буруу байна.')
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            member = db.execute('SELECT kind FROM members WHERE id=?',(member_id,)).fetchone()
            if member is None or db.execute('SELECT 1 FROM books WHERE id=?',(book_id,)).fetchone() is None:
                raise LibraryError('Уншигч эсвэл ном олдсонгүй.',404)
            person = Student() if member['kind']=='student' else Teacher()
            current = db.execute('SELECT member_id FROM loans WHERE book_id=? AND returned IS NULL',(book_id,)).fetchone()
            active = db.execute('SELECT count(*) FROM loans WHERE member_id=? AND returned IS NULL',(member_id,)).fetchone()[0]
            decision = loan_decision(current is None, active, person.limit, current is not None and current['member_id']==member_id)
            if decision != 'ok':
                messages={'duplicate':'Энэ номыг өмнө нь зээлсэн байна.','unavailable':'Ном зээлэгдсэн байна.','limit':'Зээлэх номын хязгаарт хүрсэн байна.'}
                raise LibraryError(messages[decision],409)
            due = self.clock() + timedelta(days=days)
            cur = db.execute('INSERT INTO loans(book_id,member_id,due) VALUES (?,?,?)',(book_id,member_id,due.isoformat()))
            return {'id':cur.lastrowid,'due':due.isoformat()}

    def return_book(self, loan_id):
        if type(loan_id) is not int or loan_id <= 0:
            raise LibraryError('Зээлийн дугаар буруу байна.')
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            loan = db.execute('SELECT * FROM loans WHERE id=?',(loan_id,)).fetchone()
            if loan is None:
                raise LibraryError('Зээл олдсонгүй.',404)
            if loan['returned'] is not None:
                raise LibraryError('Номыг өмнө нь буцаасан байна.',409)
            today = self.clock()
            fine = calculate_fine(date.fromisoformat(loan['due']),today)
            db.execute('UPDATE loans SET returned=?,fine=? WHERE id=?',(today.isoformat(),fine,loan_id))
            return {'id':loan_id,'fine':fine}
