from datetime import date, timedelta
import json
import threading
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import pytest
from library import Library, LibraryError, Member, Student, Teacher, validate_days, calculate_fine, loan_decision
from app import make_server

TODAY=date(2026,12,15)

@pytest.fixture
def lib(tmp_path):
    return Library(tmp_path/'test.db',clock=lambda:TODAY)

@pytest.fixture
def http(lib):
    server=make_server(lib,port=0)
    thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    base=f'http://127.0.0.1:{server.server_port}'
    def call(path,data=None):
        req=Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
        try:
            with urlopen(req,timeout=3) as r:
                return r.status, json.loads(r.read())
        except HTTPError as e:
            return e.code,json.loads(e.read())
    yield call
    server.shutdown(); server.server_close(); thread.join()

@pytest.mark.parametrize('days,valid',[(0,False),(1,True),(2,True),(13,True),(14,True),(15,False),(-1,False),(7,True),('7',False),(True,False)],ids=['B01','B02','B03','B04','B05','B06','B07','B08','B09','B10'])
def test_days(days,valid):
    if valid: validate_days(days)
    else:
        with pytest.raises(LibraryError): validate_days(days)

@pytest.mark.parametrize('available,active,limit,duplicate,expected',[(True,0,2,False,'ok'),(True,2,2,False,'limit'),(False,0,2,False,'unavailable'),(False,1,2,True,'duplicate')],ids=['W01','W02','W03','W04'])
def test_decision(available,active,limit,duplicate,expected):
    assert loan_decision(available,active,limit,duplicate)==expected

@pytest.mark.parametrize('offset,fine',[(-1,0),(0,0),(1,500),(3,1500)],ids=['U01','U02','U03','U04'])
def test_fine(offset,fine):
    assert calculate_fine(TODAY,TODAY+timedelta(days=offset))==fine

def test_U05_inheritance():
    assert isinstance(Student(),Member) and isinstance(Teacher(),Member)
    assert (Student().limit,Teacher().limit)==(2,3)

def test_C01_search(lib):
    assert [b['id'] for b in lib.books('python')]==[1]
    assert lib.books('notfound')==[]

def test_C02_student_limit(lib):
    lib.borrow('S01',1,7); lib.borrow('S01',2,7)
    with pytest.raises(LibraryError,match='хязгаарт'): lib.borrow('S01',3,7)
    assert len(lib.loans())==2 and lib.books()[2]['available']==1

def test_C03_teacher_limit(lib):
    for n in (1,2,3): lib.borrow('T01',n,7)
    with pytest.raises(LibraryError,match='хязгаарт'): lib.borrow('T01',4,7)
    assert len(lib.loans())==3

def test_C04_return_late(lib):
    loan=lib.borrow('S01',1,1)
    lib.clock=lambda:TODAY+timedelta(days=3) # Stub: бодит цаг хүлээхгүй.
    assert lib.return_book(loan['id'])['fine']==1000
    assert lib.books()[0]['available']==1
    assert lib.loans()[0]['fine']==1000

def test_C05_persistence(lib):
    lib.borrow('S01',1,7)
    reopened=Library(lib.path)
    assert reopened.books()[0]['available']==0 and len(reopened.loans())==1

def test_S01_main(http):
    assert http('/api/books?q=Python')[1][0]['available']==1
    status,loan=http('/api/borrow',{'member_id':'S01','book_id':1,'days':7})
    assert status==201 and loan['due']=='2026-12-22'
    assert http('/api/books')[1][0]['available']==0
    assert http('/api/return',{'loan_id':loan['id']})==(200,{'id':loan['id'],'fine':0})
    assert http('/api/books')[1][0]['available']==1

def test_S02_unavailable(http):
    http('/api/borrow',{'member_id':'S01','book_id':1,'days':7})
    status,_=http('/api/borrow',{'member_id':'S02','book_id':1,'days':7})
    assert status==409 and len(http('/api/loans')[1])==1

def test_S03_duplicate(http):
    data={'member_id':'S01','book_id':1,'days':7}
    assert http('/api/borrow',data)[0]==201 and http('/api/borrow',data)[0]==409
    assert len(http('/api/loans')[1])==1

def test_S04_double_return(http):
    loan=http('/api/borrow',{'member_id':'S01','book_id':1,'days':7})[1]
    assert http('/api/return',{'loan_id':loan['id']})[0]==200
    assert http('/api/return',{'loan_id':loan['id']})[0]==409

def test_S05_unknown(http):
    assert http('/api/borrow',{'member_id':'X','book_id':1,'days':7})[0]==404
    assert http('/api/borrow',{'member_id':'S01','book_id':99,'days':7})[0]==404
    assert http('/api/return',{'loan_id':99})[0]==404

def test_S06_bad_input(http):
    assert http('/api/borrow',{'member_id':'S01','book_id':1,'days':0})[0]==400
    assert http('/api/borrow',{'member_id':'S01','book_id':'1','days':7})[0]==400
    assert http('/api/return',{'loan_id':-1})[0]==400
    assert http('/api/borrow',[])[0]==400
    assert http('/api/loans')[1]==[]

def test_S07_long_search(http):
    assert http('/api/books?q='+'a'*101)[0]==400

def test_S08_health(http):
    assert http('/health')==(200,{'status':'ok'})

def test_S09_reborrow(http):
    data={'member_id':'S01','book_id':1,'days':7}
    loan=http('/api/borrow',data)[1]
    http('/api/return',{'loan_id':loan['id']})
    status,new=http('/api/borrow',data)
    assert status==201 and new['id']!=loan['id']
