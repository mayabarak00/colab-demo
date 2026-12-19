import csv
from dataclasses import FrozenInstanceError
from pathlib import Path
import sqlite3
import pytest
import app

def test_exact_financial_arithmetic_and_no_code_execution():
    assert app.calculate('1899 - (1899 * 0.15) - 79')['money']=='1535.15'
    assert app.calculate('(449 * (1 - 0.15)) + (2 * 89) - 79')['money']=='480.65'
    for bad in ["__import__('os').getcwd()",'2**99999999','open(1)','[1][0]']:
        with pytest.raises(ValueError):app.calculate(bad)

def test_fixed_calendar_arithmetic():
    assert app.date_math('2027-02-03',30)['deadline']=='2027-03-05'
    assert app.date_math('2027-01-14',30)['deadline_passed']
    assert app.date_math('2026-12-07',100)['deadline']=='2027-03-17'
    assert app.date_math('2026-12-07',100)['elapsed_days']==70

def test_customer_is_not_a_model_argument_and_is_immutable():
    session=app.Conversation('C-104')
    with pytest.raises(FrozenInstanceError):session.customer_id='C-101'
    for tool in app.TOOLS:
        assert 'customer_id' not in tool['function']['parameters']['properties']

def test_real_fixture_join_customer_filter_and_injection():
    conn=sqlite3.connect(':memory:')
    conn.execute("ATTACH DATABASE ':memory:' AS ferncastle")
    conn.row_factory=sqlite3.Row
    for table in ('customers','products','orders','order_items'):
        with (Path(__file__).parent/'data'/f'{table}.csv').open(encoding='utf-8',newline='') as f:
            reader=csv.DictReader(f);columns=reader.fieldnames
            conn.execute('CREATE TABLE ferncastle.'+table+' ('+','.join(c+' TEXT' for c in columns)+')')
            conn.executemany('INSERT INTO ferncastle.'+table+' VALUES ('+','.join('?' for _ in columns)+')',[tuple(r[c] for c in columns) for r in reader])
    for customer in ('C-101','C-104','C-111','C-112'):
        query,args=app.order_query(customer)
        rows=conn.execute(query.replace('%s','?'),args).fetchall()
        assert rows and all(r['customer_id']==customer for r in rows)
    for inaccessible in ('FC-24226',"x' OR 1=1 --"):
        query,args=app.order_query('C-104',inaccessible)
        assert not conn.execute(query.replace('%s','?'),args).fetchall()

def test_policy_extracted_with_table_and_sections():
    chunks=app.policy_chunks(Path(__file__).parent/'Ferncastle_Home_Policy.pdf')
    by={c['section']:c['text'] for c in chunks}
    assert {'1.2','1.3','2.2','5.1','5.2','5.4','5.5','6.1','6.2','7.1','8.2','9','11'}<=by.keys()
    assert '15%' in by['5.1'] and '$79' in by['5.4']
    assert '5 years' in by['7.1'] and 'Reclining' in by['7.1']
    assert len(chunks)>20 and all(len(c['text'])<2100 for c in chunks)
    # Runtime policy values must be retrieved, not encoded in the model prompt.
    assert not any(value in app.SYSTEM for value in ('$79','15%','30 days','5 years'))

def test_independent_exact_assignment_cases():
    from cases import CASES,grade
    assert len(CASES)==15
    assert len({case[0] for case in CASES})==15
    assert not grade('T3','You can return it.',CASES[2][3])['passed']
    assert not grade('T13','It belongs to another customer.',CASES[12][3])['passed']
